"""Each evaluator check named by the audit decides on its own.

One test per check: pre-sharing field disposition (tenant-private references, first-party service
fields, excluded purposes), request tenant scope, unlisted fields in a non-value role, the
lifecycle stage a sharing channel needs, and the channel and personal clauses of the unresolved-use
guard. Each case differs from an admitted baseline in exactly the fact its check reads, so the
test fails when the check is removed (findings E1-01-003, E1-01-004, E1-01-r2-003/-004).
"""

from __future__ import annotations

from typing import Any

import pytest

from engine.use_policy import (
    AdmissionDecision,
    Evaluation,
    FieldPolicy,
    evaluate_use,
    field_disposition,
    lifecycle_admits,
)
from engine.use_policy.scope_rules import unresolved_use_guarded
from tests.support.use_policy import (
    FP_ID,
    R1,
    T1,
    World,
    decision_json,
    field_policy_json,
    scope_json,
    value_input,
)


def _policy(data_class: str, **kw: Any) -> FieldPolicy:
    return FieldPolicy.from_json(
        field_policy_json("FP-t", [R1], ["F"], data_class=data_class, **kw)
    )


def _disposition(
    world: World, policy: FieldPolicy, *, same_tenant: bool = True, purpose_class: str = "general",
    **scope: Any,
) -> str | None:  # fmt: skip
    request = world.request(purpose_class=purpose_class, **scope)
    return field_disposition(policy, request, contact_ok=True, same_tenant=same_tenant)


def _run(world: World, request: Any) -> Evaluation:
    outcome = evaluate_use(request, world.registry, world.control, T1)
    assert isinstance(outcome, Evaluation), outcome
    return outcome


def _reasons(outcome: Evaluation) -> set[str]:
    return set(outcome.to_json()["reason_codes"])


# -- field disposition --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("same_tenant", "channels", "withheld"),
    [
        pytest.param(True, ["pull_api"], False, id="same-tenant-customer-channel"),
        pytest.param(False, ["pull_api"], True, id="another-tenant"),
        pytest.param(True, ["public_release"], True, id="public-release"),
        pytest.param(True, ["docs_preview"], True, id="docs-preview"),
    ],
)
def test_a_tenant_private_reference_is_shared_only_with_its_tenant_privately(
    policy_world: World, same_tenant: bool, channels: list[str], withheld: bool
) -> None:
    """A tenant-private reference field is withheld without the same tenant, and on a public
    channel even with it."""
    policy = _policy("tenant_private_reference")
    outcome = _disposition(policy_world, policy, same_tenant=same_tenant, channels=channels)
    assert outcome == ("field_withheld" if withheld else None)


@pytest.mark.parametrize(
    ("act", "channels", "withheld"),
    [
        pytest.param("notify_service", ["service_notice"], False, id="service-notice"),
        pytest.param("notify_correction", ["correction_notice"], False, id="correction-notice"),
        pytest.param("serve", ["pull_api"], True, id="serving"),
    ],
)
def test_a_first_party_service_field_is_shared_only_by_a_notice(
    policy_world: World, act: str, channels: list[str], withheld: bool
) -> None:
    """A first-party service field is withheld outside the notice acts."""
    outcome = _disposition(policy_world, _policy("first_party_service"), act=act,
                           channels=channels)  # fmt: skip
    assert outcome == ("field_withheld" if withheld else None)


@pytest.mark.parametrize(
    ("excluded", "purpose_class", "withheld"),
    [
        pytest.param((), "general", False, id="not-excluded"),
        pytest.param(("reference-sync",), "general", True, id="excluded-scope-purpose"),
        pytest.param(("campaign",), "campaign", True, id="excluded-purpose-class"),
        pytest.param(("campaign",), "general", False, id="another-class-excluded"),
    ],
)
def test_an_excluded_purpose_withholds_by_scope_purpose_or_purpose_class(
    policy_world: World, excluded: tuple[str, ...], purpose_class: str, withheld: bool
) -> None:
    """A field excluded for a purpose is withheld when the scope purpose or the request's
    purpose class names it, on an internal channel too."""
    policy = _policy("native_factual_linkable", excluded_purposes=excluded)
    outcome = _disposition(policy_world, policy, purpose_class=purpose_class,
                           channels=["internal_research"])  # fmt: skip
    assert outcome == ("field_withheld" if withheld else None)


# -- request tenant scope -----------------------------------------------------------------


@pytest.fixture
def ready(policy_world: World) -> World:
    policy_world.decide()
    policy_world.entitle()
    return policy_world


@pytest.mark.parametrize(
    ("input_tenant", "channels", "scoped"),
    [
        pytest.param("tenant-a", ["pull_api"], False, id="the-request-tenant-privately"),
        pytest.param("tenant-b", ["pull_api"], True, id="another-tenant"),
        pytest.param("tenant-a", ["public_release"], True, id="a-tenant-input-in-public"),
    ],
)
def test_a_tenant_input_stays_in_its_tenant_and_out_of_public_channels(
    ready: World, input_tenant: str, channels: list[str], scoped: bool
) -> None:
    """An input carrying a tenant is denied with ``tenant_scope`` for another tenant or on a
    public channel."""
    request = ready.request([value_input(R1, ["PERMIT_NUM"], tenant_id=input_tenant)],
                            channels=channels)  # fmt: skip
    assert ("tenant_scope" in _reasons(_run(ready, request))) is scoped


# -- unlisted fields ----------------------------------------------------------------------


def test_an_unlisted_field_in_a_selection_role_denies(ready: World) -> None:
    """An unlisted field used to select rows is an influence that cannot be omitted: it denies
    with ``unknown_field`` (audit probe M2)."""
    selection = value_input(R1, ["PERMIT_NUM", "UNMAPPED"], roles=["value", "selection"])
    request = ready.request([selection])
    assert _reasons(_run(ready, request)) == {"unknown_field"}


def test_an_optional_unlisted_value_field_is_omitted(ready: World) -> None:
    """An unlisted optional value-only field is omitted from the projection, and the rest is
    permitted."""
    outcome = _run(ready, ready.request([value_input(R1, ["PERMIT_NUM", "UNMAPPED"])]))
    assert outcome.result == "permit"
    assert outcome.projection is not None
    assert outcome.projection.omitted == ((R1, "UNMAPPED"),)


# -- lifecycle stage of a sharing channel -------------------------------------------------


@pytest.mark.parametrize(
    ("state", "sharing", "admitted"),
    [
        pytest.param("qualified", False, True, id="internal-before-activation"),
        pytest.param("qualified", True, False, id="sharing-before-activation"),
        pytest.param("active", True, True, id="sharing-when-active"),
    ],
)
def test_a_sharing_channel_needs_activation_even_for_an_internal_act(
    state: str, sharing: bool, admitted: bool
) -> None:
    """``derive`` is not an operational act, yet on a sharing channel it needs ``active``."""
    assert lifecycle_admits(state, "derive", sharing) is admitted


# -- the unresolved-use guard -------------------------------------------------------------


def _decision(unresolved: list[str]) -> AdmissionDecision:
    return AdmissionDecision.from_json(
        decision_json("DU", scope_json([R1], [FP_ID]), unresolved=unresolved)
    )


@pytest.mark.parametrize(
    ("unresolved", "act", "channels", "personal", "guarded"),
    [
        pytest.param(["U05"], "derive", {"docs_preview"}, False, True, id="U05-guarded-channel"),
        pytest.param(
            ["U05"], "derive", {"internal_research"}, False, False, id="U05-other-channel"
        ),
        pytest.param(["U06"], "derive", {"internal_research"}, True, True, id="U06-personal"),
        pytest.param(["U06"], "derive", {"internal_research"}, False, False, id="U06-not-personal"),
    ],
)
def test_the_unresolved_use_guard_has_a_channel_and_a_personal_clause(
    unresolved: list[str], act: str, channels: set[str], personal: bool, guarded: bool
) -> None:
    """An unresolved use guards its channels whatever the act, and U06 guards personal use."""
    decision = _decision(unresolved)
    assert unresolved_use_guarded(decision, act, frozenset(channels), personal) is guarded


def test_derive_on_docs_preview_with_u05_open_denies(policy_world: World) -> None:
    """Through the evaluator: ``derive`` on ``docs_preview`` under a decision still listing U05
    denies with ``unresolved_use`` (audit probe M3)."""
    scope = {"act": "derive", "purpose": "research", "channels": ["docs_preview"]}
    policy_world.decide("DU", unresolved=["U05"], **scope)
    request = policy_world.request(entitlement=None, **scope)
    assert _reasons(_run(policy_world, request)) == {"unresolved_use"}
