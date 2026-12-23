"""Every acquisition request goes through the one egress guard (D-SEC01-2 (b); REQ-POL-0008;
ADR-151 §3): a fresh ``NativeContracts.egress_plan`` before each request (never cached), the
plan's typed template, one origin token of the shared origin budget, the pinned peer only,
``Connection.limit_next_read`` with the time left before every read, the bounded read and the
one classification; a redirect only through ``RedirectChain`` (none is admitted, so it is
refused). Isolated synthetic fixtures: engineered and fixture-verified only (ADR-152)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from engine.acquisition import AcquisitionRefusal
from tests.support.acquisition import (
    AcquisitionWorld,
    Scripted,
    acquisition_world,
    ok,
    page,
)

T0 = datetime(2030, 1, 1, 12, tzinfo=UTC)


def _two_pages(world: AcquisitionWorld) -> None:
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=True))]
    world.exchange.script["/api/permits?offset=10"] = [ok(page(1, more=False, start=10))]


def test_each_request_asks_for_a_fresh_egress_plan(acquisition: AcquisitionWorld) -> None:
    """The route owner's seam is asked once per request (plus planning): a plan is a snapshot
    the collector never caches across requests."""
    world = acquisition
    _two_pages(world)
    run = world.plan()
    asked = len(world.contracts.routes.calls)
    world.step(run.run_id)
    assert len(world.exchange.sent) == 2
    assert len(world.contracts.routes.calls) - asked == 2


def test_every_read_is_bounded_by_the_time_left_of_the_request(
    acquisition: AcquisitionWorld,
) -> None:
    """``limit_next_read`` runs before the response head and before every body chunk (and the
    end of the body), each bound no larger than the request's own."""
    world = acquisition
    _two_pages(world)
    run = world.plan()
    world.step(run.run_id)
    stream = world.exchange.streams[0]
    # open_connection's request bound, then head + two chunks + the end of the body
    assert len(stream.timeouts) == 5
    assert all(0 < t <= 30 for t in stream.timeouts)
    assert stream.closed is True  # the connection is closed after its one exchange


def test_only_the_pinned_public_peer_is_dialled(acquisition: AcquisitionWorld) -> None:
    """The resolver is asked for the plan host only and the dial goes to its pinned answer."""
    world = acquisition
    _two_pages(world)
    run = world.plan()
    world.step(run.run_id)
    assert set(world.resolver.calls) == {"data.example.invalid"}
    assert {call[:2] for call in world.dialer.calls} == {("93.184.216.34", 443)}


def test_a_prohibited_answer_quarantines_and_dials_nothing() -> None:
    """A host resolving to a private address is never dialled; the partition is quarantined."""
    world = acquisition_world(T0)
    world.resolver.answers[:] = [["10.0.0.7"]]
    world.exchange.script["/api/permits?offset=0"] = [ok(page(1, more=False))]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1:] == ("quarantined", "egress:prohibited_answer")
    assert world.dialer.calls == [] and world.exchange.sent == []


def test_a_redirect_is_refused_through_the_redirect_chain(acquisition: AcquisitionWorld) -> None:
    """A 3xx goes to ``RedirectChain``; a qualified plan admits no hop, so it is refused and
    nothing else is requested."""
    world = acquisition
    location = (("Location", "https://data.example.invalid/elsewhere"),)
    world.exchange.script["/api/permits?offset=0"] = [Scripted(302, location, (b"",))]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1] == "failed"
    assert str(view.partition_states[0][2]).startswith("redirect:")
    assert len(world.exchange.sent) == 1


@pytest.mark.parametrize(
    ("tokens", "unanswered", "reason"),
    [
        pytest.param(1, False, "origin_budget_exhausted", id="exhausted"),
        pytest.param(1000, True, "origin_budget_unavailable", id="unanswered"),
    ],
)
def test_no_request_is_sent_without_an_origin_token(
    acquisition: AcquisitionWorld, tokens: int, unanswered: bool, reason: str
) -> None:
    """The one shared origin budget is reserved before dispatch; none left (or no answer) sends
    nothing, leaves the partition open and records nothing."""
    world = acquisition
    _two_pages(world)
    world.origins.tokens = tokens
    world.origins.unanswered = unanswered
    run = world.plan()
    report = world.step(run.run_id)
    assert report.stopped_reason == reason
    view = world.view(run.run_id)
    assert view.partition_states[0][1] in ("planned", "requesting")
    assert len(world.exchange.sent) == (1 if tokens == 1 and not unanswered else 0)


def test_the_origin_budget_is_shared_by_every_run_of_the_origin(
    acquisition: AcquisitionWorld,
) -> None:
    """Two runs of the stream draw from one origin authority (the one shared counter)."""
    world = acquisition
    _two_pages(world)
    first, second = world.plan("slot:a"), world.plan("slot:b")
    world.step(first.run_id)
    world.step(second.run_id, fence=2, holder="job-b")
    assert world.origins.taken == [("https://data.example.invalid", world.tenant)] * 4


def test_a_broken_exchange_is_a_failed_attempt_never_a_hidden_retry(
    acquisition: AcquisitionWorld,
) -> None:
    """A reset connection fails the attempt; the collector does not retry by itself."""
    world = acquisition
    world.exchange.broken = True
    run = world.plan()
    world.step(run.run_id)
    assert len(world.exchange.sent) == 1
    assert world.view(run.run_id).partition_states[0][1:] == (
        "failed",
        "exchange:ConnectionResetError",
    )


def test_a_body_beyond_the_wire_bound_is_never_truncated() -> None:
    """A response larger than the plan's wire bound is a budget stop with no body retained."""
    world = acquisition_world(T0, wire_bytes=100, decoded_bytes=100)
    world.exchange.script["/api/permits?offset=0"] = [ok(page(10, more=False))]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1:] == ("partial", "budget:wire_bytes")
    assert view.attempts[0]["evidence_object_refs"] == []


def test_a_resolver_failure_refuses_without_fallback() -> None:
    """A resolver that cannot answer refuses the request; nothing is dialled."""
    world = acquisition_world(T0)
    world.resolver.answers[:] = [OSError("no answer")]
    world.exchange.script["/api/permits?offset=0"] = [ok(page(1, more=False))]
    run = world.plan()
    world.step(run.run_id)
    assert world.view(run.run_id).partition_states[0][2] == "egress:resolver_error"
    assert world.dialer.calls == []


def test_an_unknown_template_or_parameter_never_becomes_a_request(
    acquisition: AcquisitionWorld,
) -> None:
    """The collector renders only plan templates; another name is refused before any token."""
    world = acquisition
    with pytest.raises(AcquisitionRefusal) as refused:
        world.runs.collector.fetch(
            "synthetic",
            world.tenant,
            world.stream.ref.id,
            "bulk",
            world.stream.ref,
            "page",
            {"offset": "1;rm"},
            (),
            1,
            world.now,
        )
    assert refused.value.code.startswith("request_refused")
    assert world.origins.taken == []


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(b'<html><form><input type=password name="p"></form></html>',
                     id="unquoted-password"),
        pytest.param(b"<html><p>Sign&#32;in</p><input type=&quot;password&quot;></html>",
                     id="entity-login"),
        pytest.param(b'<html><form action="/login"><input type="password"></form></html>',
                     id="quoted-password"),
    ],
)  # fmt: skip
def test_a_login_page_answered_200_is_never_a_committed_page(
    acquisition: AcquisitionWorld, body: bytes
) -> None:
    """SEC01's classification residue (D-SEC01-2 note): whether or not the classifier names a
    200 login page a challenge, it is never ingested here: a challenge suspends the route
    (owner-sections §57; the partition stays open at no checkpoint), an unreadable page is
    quarantined; nothing of it is retained as evidence or checkpointed."""
    world = acquisition
    world.exchange.script["/api/permits?offset=0"] = [ok(body, media="text/html")]
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert view.partition_states[0][1] == "quarantined" or (
        view.state == "suspended" and str(view.reason).startswith("route_denied:")
    )
    assert view.checkpoints == ()
    assert world.runs.evidence_list("synthetic", tenant_id=world.tenant) == ()


def test_a_numeric_label_plan_host_is_never_resolved() -> None:
    """A route whose host is ``foo.0x7f`` (a label a WHATWG parser reads as an address; the
    D-SEC01-2 residue) builds a plan, but SEC01's request check refuses it as an IP literal
    before any lookup: the run is suspended, nothing is resolved or dialled."""
    from tests.support.acquisition import PAGE, route

    world = acquisition_world(T0)
    admitted = route(world.contracts, (PAGE,))
    world.contracts.routes.routes[:] = [
        type(admitted)(admitted.origin_policy_ref, admitted.deployment_ref, "foo.0x7f",
                       admitted.templates, admitted.limits)
    ]  # fmt: skip
    run = world.plan()
    world.step(run.run_id)
    view = world.view(run.run_id)
    assert (view.state, view.reason) == ("suspended", "request_refused:ip_literal")
    assert world.resolver.calls == [] and world.dialer.calls == []
