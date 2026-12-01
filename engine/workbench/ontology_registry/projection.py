"""The ONT-REG wire documents: E201 ``OntologyVersion`` pages, the module ``ResourceState`` and
``HistoryEntry`` values, projected from the registry under the caller's current grant scope.

A module's state repeats the caller's exact scoped permission on every lifecycle action and why
an action is blocked (the registry's own blockers: independent review or activation, held
family, inactive dependency, undeclared breaking change, ...). Each review, activation,
suspension and retirement action names, as its prerequisites, exactly the references the command
must cite, in order: the exact version it acts on, the published review rubric, the digest-bound
impact of that action on that version and, for activation, the approving review in force
(``ReviewInput``: ``candidate_ref``, ``rubric_ref``, ``impact_ref``, ``readout_refs``); a revision
names the exact head it extends. A client echoes them; it never computes them.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

from engine.ontology import (
    REVIEW_RUBRIC,
    ContractRef,
    Event,
    ModuleState,
    VersionRecord,
    activation_blockers,
    activation_target,
    impact,
    review_blockers,
)

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, wire_time

OWNER_ROLE: Final = "ontology registry"


def wire(ref: ContractRef) -> Ref:
    return Ref(ref.schema_uri, ref.kind, ref.id, ref.version, ref.digest)


def contract(ref: Ref) -> ContractRef:
    return ContractRef(ref.schema_uri, ref.kind, ref.id, ref.version, ref.digest)


def document(record: VersionRecord) -> dict[str, Any]:
    """The exact registered ``OntologyVersion`` document of ``record``."""
    return record.version.document()


def _first(blockers: list[str]) -> str | None:
    return blockers[0] if blockers else None


def omissions(state: ModuleState, dependency_active: Any) -> list[str]:
    """What the head cannot serve yet, in words a reader can act on."""
    out = []
    head = state.head.version
    if any(not dependency_active(dep) for dep in head.dependency_refs):
        out.append("dependency_not_active")
    if state.active is None:
        out.append("no_active_version")
    elif state.active.ref != state.head.ref:
        out.append("head_not_active")
    return out


def module_state(
    state: ModuleState,
    grant: GrantScope,
    catalog: Catalog,
    now: datetime,
    dependency_active: Any,
) -> dict[str, Any]:
    """The E201 ``ResourceState`` of one module for the caller."""
    actor = grant.principal_id
    head = state.head
    retired = ["module_retired"] if state.retired else []
    review_impact, _ = impact(state, head, "activate")
    target = activation_target(state)
    target_impact, _ = impact(state, target, "activate")
    approval = state.approval(target)
    active = state.active
    rubric = wire(REVIEW_RUBRIC)
    suspend_prerequisites: list[Ref] = []
    if active is not None:
        suspend_prerequisites = [
            wire(active.ref),
            rubric,
            wire(impact(state, active, "suspend")[0]),
        ]
    actions = [
        action(catalog, grant, "ont_reg_5", _first(retired), OWNER_ROLE, [wire(head.ref)]),
        action(
            catalog, grant, "ont_reg_6", _first(review_blockers(state, actor)), OWNER_ROLE,
            [wire(head.ref), rubric, wire(review_impact)],
        ),
        action(
            catalog, grant, "ont_reg_7",
            _first(activation_blockers(state, target, actor, dependency_active)), OWNER_ROLE,
            [wire(target.ref), rubric, wire(target_impact)]
            + ([] if approval is None else [wire(approval.ref)]),
        ),
        action(
            catalog, grant, "ont_reg_8",
            _first(retired) or (None if active is not None else "no_active_version"), OWNER_ROLE,
            suspend_prerequisites,
        ),
        action(
            catalog, grant, "ont_reg_9", _first(retired), OWNER_ROLE,
            [wire(head.ref), rubric, wire(impact(state, head, "retire")[0])],
        ),
    ]  # fmt: skip
    links = [{"rel": "history", "operation_id": "ont_reg_3", "resource_id": state.module_id}]
    links.append(
        {
            "rel": "activation_target",
            "operation_id": "ont_reg_7",
            "resource_id": target.version.version,
        }
    )
    if active is not None:
        links.append(
            {
                "rel": "active_version",
                "operation_id": "ont_reg_1",
                "resource_id": active.version.version,
            }
        )
    missing = omissions(state, dependency_active)
    return {
        "ref": wire(head.ref).wire(),
        "etag": state.etag,
        "lifecycle": state.lifecycle,
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "partial" if "dependency_not_active" in missing else "available",
        "omissions": missing,
        "actions": actions,
        "links": links,
    }


def history(state: ModuleState, receipt: Any) -> list[dict[str, Any]]:
    """The module's lifecycle events as E201 ``HistoryEntry`` values, in order;
    ``receipt(command_id)`` names each one's receipt operation ID when the caller retains it."""
    reviews = {r.command_id: r for r in state.reviews}
    out = []
    for event in state.events:
        out.append(_entry(event, receipt, reviews.get(event.command_id)))
    return out


def _entry(event: Event, receipt: Any, review: Any) -> dict[str, Any]:
    remaining = [] if review is None else [wire(r).wire() for r in review.remaining_obligation_refs]
    return {
        "sequence": event.sequence,
        "at": wire_time(event.at),
        "actor_display": event.actor_id,
        "action": event.action,
        "before_ref": None if event.before is None else wire(event.before).wire(),
        "after_ref": None if event.after is None else wire(event.after).wire(),
        "operation_id": receipt(event.command_id) or event.command_id,
        "evidence_refs": [wire(r).wire() for r in event.evidence],
        "outstanding_obligation_refs": remaining,
    }
