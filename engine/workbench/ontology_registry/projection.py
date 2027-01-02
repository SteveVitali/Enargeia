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
from engine.security import DigestKey

from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import action, actor_display, wire_time

OWNER_ROLE: Final = "ontology registry"
# The history ``operation_id`` of another principal's action: its command identifier is never
# served (ADR-124 §6); the reader's own retained receipt is.
WITHHELD_OPERATION: Final = "withheld"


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
    dependents: tuple[str, ...],
    pinned: Any,
    served: Any,
) -> dict[str, Any]:
    """The E201 ``ResourceState`` of one module for the caller. ``dependents`` are the modules
    whose active version depends on this one (it is neither suspended nor retired while any
    exists). The head's activation impact (the one its reviewer approves) is served as links:
    its classification, the version it compares with and each change. ``dependency_active``
    answers whether a dependency's exact version is active (the registry's activation guard),
    ``pinned`` whether another active module pins an exact version, and ``served`` whether an
    exact version serves answers (active, or superseded and pinned by an active dependent), for
    the omissions."""
    actor = grant.principal_id
    head = state.head
    retired = ["module_retired"] if state.retired else []
    review_impact, compatibility = impact(state, head, "activate")
    target = activation_target(state)
    target_impact, _ = impact(state, target, "activate")
    held = "dependents_active" if dependents else None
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
            _first(activation_blockers(state, target, actor, dependency_active, pinned)),
            OWNER_ROLE,
            [wire(target.ref), rubric, wire(target_impact)]
            + ([] if approval is None else [wire(approval.ref)]),
        ),
        action(
            catalog, grant, "ont_reg_8",
            _first(retired) or (None if active is not None else "no_active_version") or held,
            OWNER_ROLE, suspend_prerequisites,
        ),
        action(
            catalog, grant, "ont_reg_9", _first(retired) or held, OWNER_ROLE,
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
    # The version consumers are served (named apart from the ``served`` predicate the omissions
    # use: ADR-234 §8 repairs the shadowing that made a head with dependencies unreadable).
    serving = state.serving
    links.append(_link("impact_classification", compatibility.classification))
    if serving is not None and serving.ref != head.ref:
        links.append(_link("impact_base", serving.version.version))
    links += [_link("impact_change", f"{c.subject} {c.change}") for c in compatibility.changes]
    links += [_link("dependent", module_id, "ont_reg_2") for module_id in dependents]
    missing = omissions(state, served)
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


def _link(rel: str, resource_id: str, operation_id: str = "ont_reg_7") -> dict[str, str]:
    return {"rel": rel, "operation_id": operation_id, "resource_id": resource_id[:256]}


def history(
    state: ModuleState, receipt: Any, reader: GrantScope, key: DigestKey
) -> list[dict[str, Any]]:
    """The module's lifecycle events as E201 ``HistoryEntry`` values, in order. The reader's own
    actions say ``you``; another principal is a tenant-scoped pseudonym under ``key`` (the
    registry is read across tenants: a principal identifier is never disclosed or confirmable).
    ``receipt(command_id)`` names an entry's receipt operation ID when the caller retains it;
    any other command identifier is withheld."""
    reviews = {r.command_id: r for r in state.reviews}
    out = []
    for event in state.events:
        out.append(_entry(event, receipt, reviews.get(event.command_id), reader, key))
    return out


def _entry(
    event: Event, receipt: Any, review: Any, reader: GrantScope, key: DigestKey
) -> dict[str, Any]:
    remaining = [] if review is None else [wire(r).wire() for r in review.remaining_obligation_refs]
    return {
        "sequence": event.sequence,
        "at": wire_time(event.at),
        "actor_display": actor_display(event.actor_id, reader, key),
        "action": event.action,
        "before_ref": None if event.before is None else wire(event.before).wire(),
        "after_ref": None if event.after is None else wire(event.after).wire(),
        "operation_id": receipt(event.command_id) or WITHHELD_OPERATION,
        "evidence_refs": [wire(r).wire() for r in event.evidence],
        "outstanding_obligation_refs": remaining,
    }
