"""The E201 shapes of one relation plan: its state and its history. Its document is the D202
``RelationPlan`` itself, exactly as it was recorded.

E201 has no member for what became of a plan after it was decided, so the lifecycle of the resource
says it: the decision of a plan that stands, ``superseded``, ``applied``, or ``outcome_unknown``
while nobody knows whether the change that holds it was accepted.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any, Final

from engine.relation_planning import APPLIED, SUPERSEDED, Plan
from engine.schemas import C202, D201, D202
from engine.security import DigestKey

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, actor_display, digest_of, wire_time

LIST: Final = "res_c07_1"
INSPECT: Final = "res_c07_2"
HISTORY: Final = "res_c07_3"
CREATE: Final = "res_c07_4"
APPLY: Final = "res_c07_5"
CONTRACT: Final = "e201_semantic_joins_get"
READ_MAX: Final = 200  # the plans that one list tells
JUDGE_MAX: Final = 1000  # the latest plans that one list judges for it
UNSETTLED: Final = "outcome_unknown"
OWNER_ROLE: Final = "the relation planner"
# What every answer says whatever it holds, so that saying it tells nothing.
ALWAYS: Final = (
    "only_what_this_reader_may_be_told",
    "a_supported_association_is_not_verified_and_is_no_identity",
)
LATER: Final = "a_later_plan_is_not_named_and_shows_only_if_it_may_be_told"
COVERS: Final = f"at_most_{READ_MAX}_from_the_latest_{JUDGE_MAX}_relation_plans"
_OPERATION: Final = {"created": CREATE, SUPERSEDED: CREATE}


def plan_ref(plan: Plan) -> Ref:
    return exact_ref(D202.uri, plan.ref)


def exact_ref(uri: str, ref: Mapping[str, Any]) -> Ref:
    return Ref(uri, *(str(ref[member]) for member in ("kind", "id", "version", "digest")))


def lifecycle(plan: Plan, unsettled: bool) -> str:
    return UNSETTLED if unsettled else plan.state.lifecycle


def etag(plan: Plan, unsettled: bool) -> str:
    """A digest of the plan and of all that has become of it, whoever asks and whenever."""
    said = [dict(plan.ref), lifecycle(plan, unsettled), len(plan.state.events)]
    return f'"{digest_of(said)}"'


def state(
    plan: Plan, unsettled: bool, blocked: str | None, grant: GrantScope, now: datetime,
    catalog: Catalog,
) -> dict[str, Any]:  # fmt: skip
    """``blocked``: why an apply could only be refused (``PlanApplication.blocked``). It may say
    that the same relation is open or accepted, and never by which plan."""
    return {
        "ref": plan_ref(plan).wire(),
        "etag": etag(plan, unsettled),
        "lifecycle": lifecycle(plan, unsettled),
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": list(ALWAYS),
        "actions": [
            action(catalog, grant, APPLY, blocked, OWNER_ROLE),
            action(catalog, grant, CREATE, None, OWNER_ROLE),  # a later plan, stated from this one
        ],
        "links": [
            {"rel": "history", "operation_id": HISTORY, "resource_id": plan.plan_id},
            {"rel": "join_contract", "operation_id": CONTRACT,
             "resource_id": plan.body()["join_contract_ref"]["id"]},
        ],
    }  # fmt: skip


def history(
    plan: Plan, grant: GrantScope, key: DigestKey, *, later: bool
) -> list[dict[str, Any]]:  # fmt: skip
    """What became of the plan, in order. The plan that took its place is another record, which
    its own reading judges: it is not named here, and who made it and when is said only where that
    ``later`` plan may be told (``LATER``)."""
    own = plan_ref(plan).wire()
    entries = []
    for event in plan.state.events:
        if event.action == SUPERSEDED and not later:
            continue
        before = None if event.before is None else own
        after: dict[str, Any] | None = own
        if event.action == APPLIED and event.after is not None:
            after = exact_ref(D201.uri, event.after).wire()  # the receipt of the accepted group
        elif event.action == SUPERSEDED:
            after = None
        entries.append({
            "sequence": event.sequence, "at": wire_time(event.at),
            "actor_display": actor_display(event.actor_id, grant, key), "action": event.action,
            "before_ref": before, "after_ref": after,
            "operation_id": _OPERATION.get(event.action, APPLY),
            "evidence_refs": [exact_ref(C202.uri, plan.body()["join_contract_ref"]).wire()],
            "outstanding_obligation_refs": [],
        })  # fmt: skip
    return entries


def names(plan: Plan) -> frozenset[str]:
    """The IDs that ``filter_ref`` finds a plan by."""
    body = plan.body()
    members = ("left", "right", "predicate", "join_contract_ref")
    return frozenset({plan.plan_id, *(str(body[m]["id"]) for m in members)})


__all__ = [
    "ALWAYS",
    "APPLY",
    "COVERS",
    "CREATE",
    "HISTORY",
    "INSPECT",
    "JUDGE_MAX",
    "LATER",
    "LIST",
    "READ_MAX",
    "etag",
    "exact_ref",
    "history",
    "names",
    "plan_ref",
    "state",
]
