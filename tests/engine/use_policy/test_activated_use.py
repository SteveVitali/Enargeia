"""An active version admits only the uses its activation named (ADR-141 §1), what remains after
a lifecycle step is reported beside it (ADR-141 §5), and a transition can be a compare-and-set
on the epoch it was judged at (ADR-141 §5). Runs on both registry backends (``policy_backend``)."""

from __future__ import annotations

from typing import Any

import pytest

from engine.use_policy import EpochChanged, Evaluation, evaluate_use
from tests.support.use_policy import (
    FP_EXCLUDED,
    FP_ID,
    LIFECYCLE_PATH,
    R1,
    T0,
    T1,
    World,
    decision_json,
    ref,
    scope_json,
    transition_json,
    value_input,
)

USE = {"act": "acquire_recurring", "channels": ("internal_research",), "purpose": "reference-sync"}


def scope(**kw: Any) -> dict[str, Any]:
    return scope_json([R1], [FP_ID], **{**USE, **kw})


def evaluate(world: World, fields: tuple[str, ...] = ("PERMIT_NUM",), **kw: Any) -> Evaluation:
    use = {**USE, **kw}
    request = world.request(
        (value_input(R1, fields),), entitlement=None, act=use["act"], channels=use["channels"],
        purpose=use["purpose"], **{k: v for k, v in kw.items() if k not in USE},
    )  # fmt: skip
    outcome = evaluate_use(request, world.registry, world.control, T1)
    assert isinstance(outcome, Evaluation), outcome
    return outcome


def reasons(outcome: Evaluation) -> set[str]:
    return {str(r) for r in outcome.record["reason_codes"]}


def test_an_activation_admits_only_the_uses_its_decisions_name(policy_world: World) -> None:
    w = policy_world
    w.decide("D-a", scope=scope(), activate=False)
    w.decide("D-b", scope=scope(purpose="other-purpose", actors=("svc-b",)), activate=False)
    w.activate(R1, ref("D-a"))
    assert evaluate(w).result == "permit"
    # Use B has its own effective decision but no activation of its own: still not admitted.
    other = evaluate(w, purpose="other-purpose", actors=("svc-b",))
    assert other.result == "deny" and "lifecycle_not_admitted" in reasons(other)


def test_a_superseding_decision_never_widens_the_activated_use(policy_world: World) -> None:
    w = policy_world
    w.decide("D-a", scope=scope(), activate=False)
    w.activate(R1, ref("D-a"))
    w.registry.record_decision(
        decision_json("D-a", scope(actors=("svc-api", "svc-wide")), version="2",
                      supersedes=ref("D-a")),
        actor="assessor", purpose_class="general", now=T0,
    )  # fmt: skip
    assert evaluate(w).result == "permit"  # the activated tuple, now under D-a@2
    wider = evaluate(w, actors=("svc-wide",))
    assert "lifecycle_not_admitted" in reasons(wider)


def test_a_resumption_admits_only_the_uses_its_own_decisions_name(policy_world: World) -> None:
    """A suspension of use A is not lifted by the resumption of the version for use B."""
    w = policy_world
    w.decide("D-a", scope=scope(), activate=False)
    w.decide("D-b", scope=scope(purpose="other-purpose"), activate=False)
    w.activate(R1, ref("D-a"))
    for frm, to, role in (("active", "suspended", "accountable_operator"),
                          ("suspended", "active", "accountable_operator")):  # fmt: skip
        w.registry.record_transition(
            transition_json(R1, frm, to, "operator", role, T0, decisions=[ref("D-b")]), now=T0
        )
    assert evaluate(w, purpose="other-purpose").result == "permit"
    assert "lifecycle_not_admitted" in reasons(evaluate(w))


def test_an_empty_projection_is_reported_beside_the_lifecycle_reason(
    policy_world: World,
) -> None:
    w = policy_world
    excluded = scope_json([R1], [FP_EXCLUDED], **USE)
    w.decide("D-x", scope=excluded, activate=False)
    for frm, to, actor, role, reviewer in LIFECYCLE_PATH[:-1]:
        w.registry.record_transition(
            transition_json(R1, frm, to, actor, role, T0, decisions=[ref("D-x")]),
            now=T0, reviewer=reviewer,
        )  # fmt: skip
    outcome = evaluate(w, fields=("DESCRIPTION",))
    assert reasons(outcome) == {"lifecycle_not_admitted", "empty_projection"}


def test_a_transition_can_compare_and_set_the_epoch(policy_world: World) -> None:
    w = policy_world
    step = transition_json(R1, "discovered", "provenance_checked", "assessor", "source_assessor",
                           T0)  # fmt: skip
    judged = w.registry.epoch
    w.decide("D-a", scope=scope(), activate=False)  # policy moves on
    with pytest.raises(EpochChanged):
        w.registry.record_transition(step, now=T0, expected_epoch=judged)
    assert w.registry.snapshot().lifecycle[R1] == "discovered"  # type: ignore[union-attr]
    w.registry.record_transition(step, now=T0, expected_epoch=w.registry.epoch)
    assert w.registry.snapshot().lifecycle[R1] == "provenance_checked"  # type: ignore[union-attr]


def test_a_sharing_use_of_an_active_version_needs_its_own_activation(policy_world: World) -> None:
    """The rule holds for a sharing channel as for an operational act: ``derive`` is no
    operational act, ``docs_preview`` is not an internal channel."""
    w = policy_world
    shared = {"act": "derive", "channels": ("docs_preview",)}
    w.decide("D-a", scope=scope(**shared), activate=False)
    w.decide("D-b", scope=scope(purpose="other-purpose", **shared), activate=False)
    w.activate(R1, ref("D-a"))
    assert "lifecycle_not_admitted" not in reasons(evaluate(w, **shared))
    other = evaluate(w, purpose="other-purpose", **shared)
    assert other.result != "permit" and "lifecycle_not_admitted" in reasons(other)
