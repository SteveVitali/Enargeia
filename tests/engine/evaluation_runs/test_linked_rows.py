"""A readout, its lock and its reads over rows that are one independent group (ADR-263).

The two pinned studies and the binomial study link nothing: their metrics keep the exact bytes they
had before the rule changed.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from engine.evaluation_design import DesignRefusal, content_digest
from engine.evaluation_runs import Observation, RowOutcome, RunRefusal
from engine.evaluation_runs.locking import independent_groups, metric_problems
from tests.support.evaluation_design import (
    REALM,
    binomial_protocol,
    http_protocol,
    one_unit_protocol,
    over_sources,
    sharing,
)
from tests.support.evaluation_runs import (
    REVIEWER,
    RunWorld,
    claim,
    compute_stated,
    count_by_split_keys,
    run_world,
)

Doc = dict[str, Any]
BOTH = {"u1": "supported", "u2": "supported"}
OLD_COUNT = "readout_not_frozen:independent_group_count:accuracy"


def _metric(run: Any, index: int = 0) -> Doc:
    (metric,) = run.outcomes[index].readout.document()["document"]["metrics"]
    found: Doc = metric
    return found


def _planned(minimum: int, *member: str) -> Any:
    """The binomial study of one planned unit with this minimum; u1 and u2 share ``member``."""

    def protocol(refs: Any) -> Doc:
        body = one_unit_protocol(refs)
        body["interval_plans"][0]["minimum_independent_groups"] = minimum
        for name in member:
            sharing(body, name, "u1", "u2")
        return body

    return protocol


def _refuses(kind: str, code: str, act: Any) -> None:
    with pytest.raises(RunRefusal) as caught:
        act()
    assert (caught.value.kind, caught.value.code) == (kind, code)


# --- unlinked rows keep their bytes ---------------------------------------------------------------

EXPECTED: Doc = {
    "estimand_id": "accuracy",
    "analytic_role": "untouched_representative",
    "sampling_design_id": "sample",
    "estimator": "hajek_ipw_ratio",
    "opportunity_ids": ["u1", "u2"],
    "weighted_numerator": Decimal(1),
    "weighted_denominator": Decimal(11),
    "estimate": Decimal(1 / 11),
    "identification_lower": Decimal(1 / 11),
    "identification_upper": Decimal(1 / 11),
    "confidence_lower": None,
    "confidence_upper": None,
    "interval_plan_index": 0,
    "independent_group_count": 2,
    "unknown_outcome_ids": [],
    "disposition": "inconclusive",
    "reason_codes": ["insufficient_independent_groups", "missing_power"],
}
STUDIES: dict[str, tuple[Doc, Doc]] = {
    "A": ({}, {}),
    "B": ({}, {"weighted_numerator": Decimal(10)} | dict.fromkeys(
        ("estimate", "identification_lower", "identification_upper"), Decimal(10 / 11))),
    "binomial": (
        {"protocol": lambda refs: binomial_protocol(http_protocol(refs))},
        {
            "weighted_numerator": Decimal(2), "weighted_denominator": Decimal(2),
            "estimate": Decimal(1), "identification_lower": Decimal(1),
            "identification_upper": Decimal(1), "confidence_lower": Decimal("0.5"),
            "confidence_upper": Decimal(1), "disposition": "eligible_scoped",
            "reason_codes": ["none"],
        },
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", STUDIES)
def test_a_frame_with_no_links_keeps_its_readouts_byte_for_byte(name: str) -> None:
    """Written out by hand: 1/11 and 10/11 with no interval under a minimum of ten, and two
    independent units with no miss, whose lower bound at alpha 0.25 is 0.25 ** (1/2)."""
    changes, expected = STUDIES[name]
    world = run_world("B" if name == "B" else "A", **changes)
    run = world.completed(BOTH if name == "binomial" else None)
    for index in range(len(run.outcomes)):
        assert content_digest(_metric(run, index)) == content_digest(EXPECTED | expected)


# --- linked rows ----------------------------------------------------------------------------------

LINKS: dict[str, tuple[Doc, tuple[str, ...]]] = {
    "two declared copies": ({}, ("copy_cluster_id",)),
    "one entity": ({}, ("entity_cluster_id",)),
    "two revisions": ({}, ("revision_family_id",)),
    "a correction": ({}, ("correction_family_id",)),
    "one sampled unit": ({}, ("sampling_unit_id",)),
    "a publisher lineage the plan names": ({}, ("publisher_lineage_id",)),
    "a shared source": (over_sources(u1=("s-1",), u2=("s-1",)), ()),
    "a chain through the exposed row": (
        over_sources(u1=("s-1",), u2=("s-2",), challenge=("s-1", "s-2")), ()
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", LINKS)
def test_two_linked_rows_are_one_group_and_give_no_bound(name: str) -> None:
    """Two correct rows, one group, a minimum of one: the ratio is still 2 of 2, but two linked
    rows are no two Bernoulli units, and no outcome of their group is invented. The lock accepts
    exactly that readout."""
    frame, member = LINKS[name]
    world = run_world("A", protocol=_planned(1, *member), **frame)
    run = world.reviewed(BOTH)
    metric = _metric(run)
    assert (metric["weighted_numerator"], metric["estimate"]) == (2, 1)
    assert metric["independent_group_count"] == 1
    assert (metric["confidence_lower"], metric["confidence_upper"]) == (None, None)
    assert metric["disposition"] == "inconclusive"
    assert metric["reason_codes"] == ["invalid_sampling_design"]
    assert run.outcomes[0].readout.document()["document"]["current_eligibility"] == "inconclusive"  # type: ignore[union-attr]
    _, locked = world.lock(run)
    assert locked.lock is not None


def test_one_group_of_a_minimum_of_two_is_too_few() -> None:
    world = run_world("A", protocol=_planned(2, "copy_cluster_id"))
    metric = _metric(world.completed(BOTH))
    assert metric["independent_group_count"] == 1
    assert metric["reason_codes"] == ["insufficient_independent_groups"]


def test_a_lineage_the_plan_does_not_name_joins_nothing() -> None:
    """The plan groups by sampling unit alone, so the shared lineage is only stated."""

    def protocol(refs: Any) -> Doc:
        body: Doc = _planned(2, "publisher_lineage_id")(refs)
        body["interval_plans"][0]["grouping_dimensions"] = ["sampling_unit"]
        return body

    metric = _metric(run_world("A", protocol=protocol).completed(BOTH))
    assert (metric["independent_group_count"], metric["confidence_lower"]) == (2, Decimal("0.5"))


def test_a_grouped_bootstrap_counts_the_same_groups() -> None:
    """Two linked rows do not reach its minimum of two, so its missing procedure is not reached."""

    def protocol(refs: Any) -> Doc:
        body = sharing(http_protocol(refs), "copy_cluster_id", "u1", "u2")
        body["interval_plans"][0]["minimum_independent_groups"] = 2
        return body

    run = run_world("A", protocol=protocol).completed()
    assert run.outcomes[0].readout is not None
    assert "insufficient_independent_groups" in _metric(run)["reason_codes"]
    assert run.outcomes[0].readout.document()["omissions"] == []


# --- a readout counted by another rule ------------------------------------------------------------


@pytest.mark.parametrize("name", LINKS)
def test_a_readout_counted_by_split_keys_never_locks(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """It says two groups, a bound of 0.5 and ``eligible_scoped``. It keeps its bytes and is
    refused, never read again under the rule that is in force."""
    frame, member = LINKS[name]
    world = run_world("A", protocol=_planned(1, *member), **frame)
    with monkeypatch.context() as earlier:
        count_by_split_keys(earlier)
        run = world.reviewed(BOTH)
    metric = _metric(run)
    assert (metric["independent_group_count"], metric["disposition"]) == (2, "eligible_scoped")
    _refuses("conflict", OLD_COUNT, lambda: world.lock(run))
    blocker = world.runs.lock_blocker(
        REALM, str(run.outcomes[0].binding.ref["id"]), tenant_id=world.design.tenant,
        actor=REVIEWER, now=world.design.tick(),
    )  # fmt: skip
    assert blocker == OLD_COUNT
    held = world.runs.run(REALM, run.run_id, tenant_id=world.design.tenant)
    assert held is not None and held.outcomes == run.outcomes


@pytest.mark.parametrize("answer", ["none", "refusal"])
def test_without_the_groups_nothing_is_produced_or_locked(
    monkeypatch: pytest.MonkeyPatch, answer: str
) -> None:
    """The design owner has no answer: that is unknown, never a count of rows."""

    def silent(self: Any, *args: Any, **kwargs: Any) -> None:
        if answer == "refusal":
            raise DesignRefusal("absent", "frame_unresolved")

    world = run_world("A")
    for opportunity, verdict in BOTH.items():
        world.label_truth(opportunity, verdict)
    pending = world.admit(world.charter())
    unknown = ("unavailable", "independent_groups_unavailable")
    with monkeypatch.context() as outage:
        outage.setattr(type(world.design.designs), "study_groups", silent)
        _refuses(*unknown, lambda: world.stage(pending))
    done = run_world("A")
    run = done.reviewed()
    monkeypatch.setattr(type(done.design.designs), "study_groups", silent)
    _refuses(*unknown, lambda: done.lock(run))


# --- a lock recorded on an earlier count (ADR-264 §2) ---------------------------------------------

EARLIER = "lock_counted_by_earlier_rule:accuracy"


def _locked_on_split_keys(
    monkeypatch: pytest.MonkeyPatch, name: str = "two declared copies"
) -> tuple[RunWorld, Any]:
    """A run whose first readout was counted, bounded and locked while split keys alone counted.
    Its promotion has not expired, so nothing else ends the readout's eligibility."""
    frame, member = LINKS[name]
    world = run_world("A", protocol=_planned(1, *member), promotion_expires=86_400, **frame)
    with monkeypatch.context() as earlier:
        count_by_split_keys(earlier)
        run, _ = world.lock(world.reviewed(BOTH))
    return world, run


@pytest.mark.parametrize("name", LINKS)
def test_a_lock_on_an_earlier_count_is_named_and_serves_no_bound(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    world, run = _locked_on_split_keys(monkeypatch, name)
    stored = run.outcomes[0].head_readout.document()
    (old,) = stored["document"]["metrics"]
    assert (old["confidence_lower"], old["disposition"]) == (Decimal("0.5"), "eligible_scoped")
    document, reasons = world.current(run)
    assert reasons.count(EARLIER) == 1
    assert document["locked"] is True and document["current_eligibility"] == "inconclusive"
    (metric,) = document["metrics"]
    assert metric == old | {
        "confidence_lower": None, "confidence_upper": None, "disposition": "inconclusive",
        "reason_codes": ["invalid_sampling_design"],
    }  # fmt: skip
    held = world.runs.run(REALM, run.run_id, tenant_id=world.design.tenant)
    assert held is not None and held.outcomes == run.outcomes
    assert held.outcomes[0].head_readout.document() == stored  # type: ignore[union-attr]


def test_a_lock_on_an_earlier_count_is_named_after_its_invalidation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    world, run = _locked_on_split_keys(monkeypatch)
    run, _ = world.invalidate(run)
    document, reasons = world.current(run)
    assert EARLIER in reasons and document["current_eligibility"] == "invalidated"
    assert document["metrics"][0]["confidence_lower"] is None


def test_a_lock_on_an_earlier_count_is_named_though_it_never_had_a_bound(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two copies counted as two groups under a minimum of three: no bound then and none now, and
    the count alone is wrong."""
    protocol = _planned(3, "copy_cluster_id")
    world = run_world("A", protocol=protocol, promotion_expires=86_400)
    with monkeypatch.context() as earlier:
        count_by_split_keys(earlier)
        run, _ = world.lock(world.reviewed(BOTH))
    old = _metric(run)
    assert (old["independent_group_count"], old["confidence_lower"]) == (2, None)
    document, reasons = world.current(run)
    assert reasons.count(EARLIER) == 1
    assert document["metrics"] == [old]


def test_a_lock_on_a_bound_the_rule_does_not_allow_is_named_though_its_count_is_right(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """ADR-263 still served a bound of two units when neither row states the lineage its plan
    groups by, and authoring accepted that plan."""

    def protocol(refs: Any) -> Doc:
        body: Doc = _planned(2)(refs)
        for row in body["opportunities"]:
            row["publisher_lineage_id"] = None
        return body

    with monkeypatch.context() as earlier:
        for module in ("evaluation_design.study_methods", "evaluation_runs.estimation"):
            earlier.setattr(f"engine.{module}.unstated_dimensions", lambda *_: [])
        world = run_world("A", protocol=protocol, promotion_expires=86_400)
        run, _ = world.lock(world.reviewed(BOTH))
    old = _metric(run)
    assert (old["independent_group_count"], old["confidence_lower"]) == (2, Decimal("0.5"))
    document, reasons = world.current(run)
    assert EARLIER in reasons and document["current_eligibility"] == "inconclusive"
    assert document["metrics"][0]["confidence_lower"] is None


def test_a_sound_lock_keeps_its_bound_and_names_no_earlier_rule() -> None:
    world = run_world("A", protocol=_planned(2), promotion_expires=86_400)
    run, _ = world.lock(world.reviewed(BOTH))
    document, reasons = world.current(run)
    assert not [r for r in reasons if r.startswith("lock_counted")]
    assert document["metrics"][0]["confidence_lower"] == Decimal("0.5")
    assert document["current_eligibility"] == "eligible_scoped"


# --- several plans of one estimand (ADR-264 §3) ---------------------------------------------------


def _body(*members: str) -> Doc:
    """The binomial study's body with a minimum of one; u1 and u2 share ``members``."""
    return run_world("A", protocol=_planned(1, *members)).protocol.head.body()  # type: ignore[union-attr]


def _computed(body: Doc, *plans: Doc) -> tuple[Doc, tuple[str, ...]]:
    """The metric of two correct rows under these plans; its own lock check accepts it."""
    body["interval_plans"] = list(plans)
    outcomes = {name: RowOutcome("correct") for name in BOTH}
    found = compute_stated(body, body["estimands"][0], outcomes, harm_stopped=False)
    return found.result, found.omissions


def _said(metric: Doc) -> Doc:
    """A metric without the position its plan happens to have."""
    return {k: v for k, v in metric.items() if k != "interval_plan_index"}


DESCRIPTIVE: Doc = {
    "method": "none_descriptive", "confidence_level": None, "alpha": None, "tail": "none",
    "variance_basis": "not_applicable", "independence_evidence_refs": [],
}  # fmt: skip
SECOND_PLAN: dict[str, tuple[Doc, tuple[Any, ...], tuple[str, ...]]] = {
    "the same bound": ({}, (2, Decimal("0.5"), ["none"]), ()),
    "the lineage they share": (
        {"grouping_dimensions": ["publisher_lineage"]}, (1, None, ["invalid_sampling_design"]), ()
    ),
    "a higher minimum": (
        {"minimum_independent_groups": 3}, (2, None, ["insufficient_independent_groups"]), ()
    ),
    "the other tail": (
        {"tail": "upper"}, (2, None, ["invalid_sampling_design"]),
        ("interval_plans_differ:accuracy",),
    ),
    "another alpha": (
        {"alpha": Decimal("0.125"), "confidence_level": Decimal("0.875")},
        (2, None, ["invalid_sampling_design"]), ("interval_plans_differ:accuracy",),
    ),
    "a descriptive plan": (
        DESCRIPTIVE, (2, None, ["invalid_sampling_design"]), ("interval_plans_differ:accuracy",)
    ),
}  # fmt: skip


@pytest.mark.parametrize("name", SECOND_PLAN)
def test_the_order_of_two_plans_decides_nothing(name: str) -> None:
    """u1 and u2 share a lineage the first plan does not name. A bound is served only when both
    plans allow that one bound, on the fewest groups either counts."""
    change, expected, omitted = SECOND_PLAN[name]
    body = _body("publisher_lineage_id")
    first = body["interval_plans"][0] | {"grouping_dimensions": ["sampling_unit"]}
    second = first | change
    found = [_computed(body, *plans) for plans in ((first, second), (second, first))]
    for metric, omissions in found:
        assert (
            metric["independent_group_count"], metric["confidence_lower"], metric["reason_codes"],
        ) == expected  # fmt: skip
        assert omissions == omitted
    assert _said(found[0][0]) == _said(found[1][0])


@pytest.mark.parametrize("order", [1, -1])
def test_a_lock_holds_a_bound_to_every_plan(order: int) -> None:
    """The lineage plan counts one group, wherever it stands: a readout that says two, or serves
    the other plan's bound, is refused."""

    def protocol(refs: Any) -> Doc:
        body: Doc = _planned(1, "publisher_lineage_id")(refs)
        lineage = body["interval_plans"][0]
        unit = lineage | {"grouping_dimensions": ["sampling_unit"]}
        body["interval_plans"] = [unit, lineage][::order]
        return body

    world = run_world("A", protocol=protocol)
    run = world.reviewed(BOTH)
    document = run.outcomes[0].readout.document()["document"]  # type: ignore[union-attr]
    groups = independent_groups(
        world.design.designs, REALM, world.design.tenant, document["study_protocol_ref"]
    )
    assert metric_problems(document, groups) == []
    (metric,) = document["metrics"]
    assert (metric["independent_group_count"], metric["confidence_lower"]) == (1, None)
    metric["confidence_lower"], metric["confidence_upper"] = Decimal("0.5"), Decimal(1)
    assert metric_problems(document, groups) == ["confidence:accuracy"]
    metric["independent_group_count"] = 2
    assert "independent_group_count:accuracy" in metric_problems(document, groups)


# --- a dimension some counted row does not state (ADR-264 §4) -------------------------------------


@pytest.mark.parametrize("silent", [("u1",), ("u1", "u2")])
def test_a_dimension_a_counted_row_does_not_state_gives_no_bound(silent: tuple[str, ...]) -> None:
    body = _body()
    for row in body["opportunities"]:
        if row["opportunity_id"] in silent:
            row["publisher_lineage_id"] = None
    metric, omissions = _computed(body, body["interval_plans"][0])
    assert (metric["independent_group_count"], metric["estimate"]) == (2, 1)
    assert (metric["confidence_lower"], metric["confidence_upper"]) == (None, None)
    assert metric["disposition"] == "inconclusive"
    assert metric["reason_codes"] == ["invalid_sampling_design"]
    assert omissions == ("grouping_dimension_not_carried:accuracy:publisher_lineage",)


def test_a_dimension_no_row_can_state_gives_no_bound() -> None:
    body = _body()
    plan = body["interval_plans"][0] | {"grouping_dimensions": ["sampling_unit", "source_cycle"]}
    metric, omissions = _computed(body, plan)
    assert metric["reason_codes"] == ["invalid_sampling_design"]
    assert omissions == ("grouping_dimension_not_carried:accuracy:source_cycle",)


# --- what a producer did not say ------------------------------------------------------------------

UNDECLARED: dict[str, Any] = {
    "another status": Observation("emitting", claim("u1")),
    "a status that is no text": Observation(["emitted"], claim("u1")),  # type: ignore[arg-type]
    "a claim that is no reference": Observation("emitted", {"id": "claim-u1"}),
    "a claim that is a name": Observation("emitted", "claim-u1"),  # type: ignore[arg-type]
    "a harm stop that is a word": Observation("emitted", claim("u1"), harm_stop="no"),  # type: ignore[arg-type]
    "an instant with no offset": Observation(
        "emitted", claim("u1"), features_at=datetime(2026, 1, 1)
    ),
    "another object": "emitted",
}


@pytest.mark.parametrize("name", UNDECLARED)
def test_an_undeclared_report_is_unknown_when_produced_and_when_read(
    world: RunWorld, name: str
) -> None:
    for opportunity, verdict in BOTH.items():
        world.label_truth(opportunity, verdict)
    pending = world.admit(world.charter())
    key = (world.arms[0]["id"], "u1")
    world.observations.reports[key] = UNDECLARED[name]
    _refuses("unavailable", "observation_authority_unknown", lambda: world.stage(pending))
    world.observations.reports.clear()
    run = world.produce(pending)
    world.observations.reports[key] = UNDECLARED[name]
    _refuses("unavailable", "observation_authority_unknown", lambda: world.current(run))


def test_a_report_missing_for_a_moment_is_unknown_and_changes_nothing(world: RunWorld) -> None:
    run = world.completed()
    before = world.current(run)
    arm = world.arms[0]["id"]
    world.observations.reports[(arm, "u1")] = None
    _refuses("unavailable", f"observations_unreported:{arm}/u1", lambda: world.current(run))
    world.observations.reports[(arm, "u1")] = Observation("emitted")
    _refuses("unavailable", f"claim_missing:{arm}/u1", lambda: world.current(run))
    world.observations.reports.clear()
    assert world.current(run) == before


@pytest.mark.parametrize("status", ["abstained", "failed", "cancelled", "unexecuted"])
def test_a_producer_that_now_reports_no_output_invalidates(world: RunWorld, status: str) -> None:
    """A declared answer, and another one than the run counted, with or without its claim."""
    run = world.completed()
    for held in (None, claim("u1")):
        world.observations.reports[(world.arms[0]["id"], "u1")] = Observation(status, held)
        document, reasons = world.current(run)
        assert document["current_eligibility"] == "invalidated"
        assert "invalidated:observation_changed:u1" in reasons


@pytest.mark.parametrize("member", ["features_at", "output_refs", "cost_refs"])
def test_a_report_that_leaves_out_what_it_said_is_unknown(world: RunWorld, member: str) -> None:
    """The run counted the member; the same report without it is no other truth (ADR-264 §1)."""
    run = world.completed()
    before = world.current(run)
    arm = world.arms[0]
    said = world.observations.observe(REALM, world.design.tenant, run.run_id, arm, "u1")
    assert said is not None
    empty: Any = None if member == "features_at" else ()
    world.observations.reports[(arm["id"], "u1")] = replace(said, **{member: empty})
    _refuses(
        "unavailable", f"observation_incomplete:{member}:{arm['id']}/u1",
        lambda: world.current(run),
    )  # fmt: skip
    world.observations.reports.clear()
    assert world.current(run) == before


def test_a_member_nobody_reads_or_that_was_never_stated_changes_nothing(world: RunWorld) -> None:
    """``useful`` is never read, a harm stop always has an answer (the recorded stop stays), and
    what the producer left out of the run too is no new silence."""
    arm = world.arms[0]["id"]
    bare = Observation("emitted", claim("u1"), useful=True, harm_stop=True)
    world.observations.reports[(arm, "u1")] = bare
    run = world.completed()
    before = world.current(run)
    world.observations.reports[(arm, "u1")] = replace(bare, useful=None, harm_stop=False)
    assert world.current(run) == before


def test_a_later_feature_time_is_another_truth_not_a_silence(world: RunWorld) -> None:
    run = world.completed()
    arm = world.arms[0]
    said = world.observations.observe(REALM, world.design.tenant, run.run_id, arm, "u1")
    assert said is not None and said.features_at is not None
    late = replace(said, features_at=said.features_at + timedelta(days=1))
    world.observations.reports[(arm["id"], "u1")] = late
    document, reasons = world.current(run)
    assert document["current_eligibility"] == "invalidated"
    assert "invalidated:truth_changed:u1" in reasons
