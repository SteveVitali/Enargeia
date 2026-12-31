"""The ARCH-C15/C16 wire documents: E201 ``BarrierInspection``, ``RecoveryInspection``,
``ResourceState``, ``HistoryEntry`` and the bounded page around them.

Every document is projected from the controller's current state or the rehearsal book under the
caller's current grant scope: each action's availability repeats the caller's exact scoped
permission (``disabled``/``permission_denied`` when the grant lacks the operation or its
permission). Barrier impact (``arch_c16_4``) is ``unsupported``, with the omission
``impact_unavailable``, unless its semantic owner is connected (``connected``); then the document of
a scope that a semantic barrier contains names what is owed in each layer (ADR-297). A restore
manifest and restore readiness are never claimed (``null``): the candidate restore is not built
(D-OPS01-3).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Final

from engine.causal_lineage import obligations

from .. import resources
from ..capability_catalog import Catalog
from ..commands import Ref
from ..registration import GrantScope
from ..resources import digest_of, permitted, wire_time
from .control_state import ControlEvent, ControlOutcome, ScopeControl
from .rehearsals import Record

SCOPE_SCHEMA: Final = "urn:enargeia:schema:G2:control_scope"
G5: Final = "urn:enargeia:schema:G5:1.0.0"
FLOOR_SCHEMA: Final = "urn:enargeia:schema:J1:recovery_floor"
OWNER_ROLE: Final = "operations controller"
IMPACT_OWNER: Final = "semantic impact provider"
# A recorded decision is a readout only: cutover also needs a still-live original session.
MISSING_RESTORE: Final = (
    "restore_manifest", "restore_readiness", "candidate_database", "live_original_session",
)  # fmt: skip


def action(
    catalog: Catalog, grant: GrantScope, operation_id: str, blocked: str | None
) -> dict[str, Any]:
    """One E201 ``ActionAvailability`` under the caller's exact scoped permission."""
    return resources.action(catalog, grant, operation_id, blocked, OWNER_ROLE)


IMPACT_ACTION: Final[dict[str, Any]] = {
    "operation_id": "arch_c16_4",
    "state": "unsupported",
    "reason_code": "impact_provider_unavailable",
    "prerequisite_refs": [],
    "owner_role": IMPACT_OWNER,
    "precondition_operation_id": None,
}


# --- ARCH-C16 barriers ---------------------------------------------------------------------


def scope_ref(scope_id: str) -> Ref:
    return Ref(SCOPE_SCHEMA, "ControlScope", scope_id)


def lifecycle(scope: ScopeControl) -> str:
    """The scope's control phase: an open intent's phase, else its settled control."""
    if scope.retired:
        return "retired"
    if scope.open_phase is not None:
        return scope.open_phase
    if scope.recovery_fenced:
        return "recovery_fenced"
    if scope.deployment_blocked:
        return "deployment_denied"
    if scope.barrier_installed:
        return "barrier_installed"
    return "available" if scope.control_available else "denied"


_REASONS: Final = {
    "available": "Current control permits this scope; no barrier is installed.",
    "denied": "Current control denies this scope.",
    "barrier_installed": "A semantic barrier contains this scope.",
    "deployment_denied": (
        "The deployment is denied (a cross-scope control mutation or restriction); every scope is"
        " denied."
    ),
    "retired": (
        "RB7 retired this scope: its data is never served again and its old history and replay"
        " are lost; new scopes were readmitted in its place."
    ),
    "recovery_fenced": (
        "The deployment is under the recovery fence (lost context): every scope is denied until"
        " RB7 retires every scope and readmits new ones."
    ),
}


def _blocked(scope: ScopeControl, connected: bool) -> str | None:
    if scope.retired:
        return "scope_retired"
    if scope.recovery_fenced:
        return "recovery_fenced"
    if scope.deployment_blocked:
        return "deployment_denied"
    if scope.open_phase is not None:
        return "open_intent"
    if scope.barrier_installed:
        # Reopening a semantic barrier relies on a complete impact, which nobody can give yet.
        return "impact_incomplete" if connected else "impact_provider_unavailable"
    return None


def floor_ref(scope: ScopeControl) -> Ref | None:
    floor = scope.floor
    if floor is None:
        return None
    return Ref(
        FLOOR_SCHEMA,
        "RecoveryFloor",
        f"{scope.scope_id}@{floor.incarnation}",
        f"knowledge:{floor.knowledge_ceiling}/publication:{floor.publication_ceiling}",
        floor.witness_digest,
    )


def required_obligations(
    scope: ScopeControl, events: tuple[ControlEvent, ...], connected: bool
) -> list[dict[str, Any]]:
    """What is owed before the semantic barrier of ``scope`` may go: one ``RepairObligation`` a
    layer, each not started, over the scope as its last recorded control names it. Empty where that
    cannot be said, which ``barrier_omissions`` declares: it never means that nothing is owed."""
    if not (connected and scope.barrier_installed and not scope.retired and events):
        return []
    last = evidence_ref(events[-1])
    named = {"kind": last.kind, "id": last.id, "version": last.version, "digest": last.digest}
    return obligations(scope_ref=named, evidence=[named], prefix=f"barrier:{scope.scope_id}")


def barrier_omissions(shown: list[tuple[ScopeControl, dict[str, Any]]]) -> list[str]:
    """What the barrier documents ``shown`` cannot state (ADR-113 §7, ADR-297): required repair
    obligations where a document has none (not "none required"), and the installation time of a
    scope with no recorded control evidence (its ``installed_at`` is then only the scope's review
    time)."""
    found = []
    if not shown or any(not document["required_obligations"] for _, document in shown):
        found.append("required_obligations_unavailable")
    if any(scope.installed_at is None for scope, _ in shown):
        found.append("barrier_installed_at_unknown")
    return sorted(found)


def barrier(
    scope: ScopeControl, events: tuple[ControlEvent, ...], grant: GrantScope, catalog: Catalog,
    connected: bool,
) -> dict[str, Any]:  # fmt: skip
    """The E201 ``BarrierInspection`` of one control scope (read with ``barrier_omissions``)."""
    phase = lifecycle(scope)
    evidence = [evidence_ref(e).wire() for e in events[-1:]]
    floor = floor_ref(scope)
    if floor is not None:
        evidence.append(floor.wire())
    reason = _REASONS.get(phase, f"A control mutation is open in phase {phase}; denied.")
    return {
        "id": scope.scope_id,
        "scope_refs": [scope_ref(scope.scope_id).wire()],
        "reason": reason,
        "installed_at": wire_time(scope.installed_at or scope.review_at),
        "current_generation": scope.settled_generation,
        "required_obligations": required_obligations(scope, events, connected),
        "repair_refs": [],
        "reopen_eligible": (
            not scope.control_available
            and _blocked(scope, connected) is None
            and permitted(catalog, grant, "arch_c16_5")
        ),
        "evidence_refs": evidence,
    }


def barrier_head(scope: ScopeControl) -> tuple[str, Ref]:
    """The ETag and reference of one control scope's current state."""
    floor = floor_ref(scope)
    state = {
        "phase": lifecycle(scope),
        "generations": [scope.prepare_generation, scope.settled_generation],
        "revision": scope.witness_revision,
        "pending": scope.mirror_pending,
        "floor": None if floor is None else floor.wire(),
    }
    return digest_of(state)[:32], scope_ref(scope.scope_id)


def barrier_state(
    scope: ScopeControl, document: dict[str, Any], grant: GrantScope, catalog: Catalog,
    now: datetime, connected: bool,
) -> dict[str, Any]:  # fmt: skip
    """The E201 ``ResourceState`` of one control scope and its ``document``."""
    etag, ref = barrier_head(scope)
    omissions = sorted(
        ["impact_incomplete" if connected else "impact_unavailable"]
        + barrier_omissions([(scope, document)])
        + ([] if scope.floor else ["recovery_floor_absent"])
    )
    impact = dict(IMPACT_ACTION)
    if connected:
        impact = action(catalog, grant, "arch_c16_4", "scope_retired" if scope.retired else None)
    return {
        "ref": ref.wire(),
        "etag": etag,
        "lifecycle": lifecycle(scope),
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": omissions,
        "actions": [action(catalog, grant, "arch_c16_5", _blocked(scope, connected)), impact],
        "links": [{"rel": "history", "operation_id": "arch_c16_3", "resource_id": scope.scope_id}],
    }


def evidence_ref(event: ControlEvent) -> Ref:
    return Ref(
        G5, "G5.ControlMutation", event.evidence_id, str(event.sequence), event.evidence_digest
    )


def control_history(event: ControlEvent, operation_id: str | None) -> dict[str, Any]:
    """One E201 ``HistoryEntry`` of a scope's control intent."""
    return {
        "sequence": event.sequence,
        "at": wire_time(event.recorded_at),
        "actor_display": event.actor_id,
        "action": f"{event.operation} ({event.phase})",
        "before_ref": None,
        "after_ref": None,
        "operation_id": operation_id or event.evidence_id,
        "evidence_refs": [evidence_ref(event).wire()],
        "outstanding_obligation_refs": [],
    }


# --- ARCH-C15 recovery ---------------------------------------------------------------------


def recovery_missing(record: Record) -> list[str]:
    """What the rehearsal still lacks before any cutover: the candidate restore's evidence and
    the latest validation's reasons."""
    missing = list(MISSING_RESTORE)
    if not record.validations:
        return ["validation", *missing]
    check = record.validations[-1].check
    if check.mode != "selective":
        missing.append("selective_recovery")
    return [*missing, *(r for r in check.reasons if r not in missing)]


def recovery(record: Record, operation: dict[str, Any]) -> dict[str, Any]:
    """The E201 ``RecoveryInspection`` of one rehearsal."""
    return {
        "plan": record.head.rehearsal.body["plan"],
        "manifest": None,
        "readiness": None,
        "operation": operation,
        "negative_canary_readouts": [],
        "positive_canary_readouts": [],
        "missing_prerequisites": recovery_missing(record),
    }


def readmission_eligible(record: Record) -> bool:
    """RB7 may run: the latest validation, of the plan's current version, decided
    ``reset_only``, and no readmission completed (the controller then requires the fence that
    decision read to be still current)."""
    return (
        bool(record.validations)
        and record.validations[-1].check.mode == "reset_only"
        and record.validations[-1].rehearsal_ref == record.head.ref
        and not record.readmitted
    )


def _readmission_blocked(record: Record) -> str | None:
    if readmission_eligible(record):
        return None
    if record.readmitted:
        return "readmission_completed"
    if record.validations and record.validations[-1].check.mode == "reset_only":
        return "validation_stale"  # the decision is of an older plan version
    return "restore_readiness_unavailable"


def _named(verb: str, ids: tuple[str, ...]) -> str:
    return f"{verb} {', '.join(ids)}" if ids else f"{verb} nothing"


def readmission_action(state: str, outcome: ControlOutcome) -> str:
    """One RB7 run as a history action (≤ 256 characters): which old scopes it retired, which
    new scopes it readmitted, which kept scope it rebaselined and, once any scope is retired,
    that the old history and replay are lost (ADR-116, ADR-118). Scope names give way to counts
    when they do not fit."""
    head = f"reset and readmit: {state}"
    if not outcome.retired and not outcome.admitted:
        return head
    tail = "old history and replay lost" + (
        "" if outcome.admitted else "; the deployment stays denied"
    )
    named = f"{head}; {_named('retired', outcome.retired)};"
    named += f" {_named('readmitted', outcome.admitted)};"
    if outcome.kept:  # the controller's own scope: kept and rebaselined (ADR-118 §1)
        named += f" {_named('rebaselined', outcome.kept)};"
    named += f" {tail}"
    if len(named) <= 256:
        return named
    rebaselined = f" rebaselined {len(outcome.kept)} scopes;" if outcome.kept else ""
    return (f"{head}; retired {len(outcome.retired)} scopes; readmitted"
            f" {len(outcome.admitted)} scopes;{rebaselined} {tail}")[:256]  # fmt: skip


def recovery_lifecycle(record: Record) -> str:
    if record.readmissions:
        state = record.readmissions[-1].outcome.state
        return "readmitted" if state == "completed" else f"readmission_{state}"
    if not record.validations:
        return "proposed"
    mode = record.validations[-1].check.mode
    return "validation_blocked" if mode is None else f"validated_{mode}"


def recovery_state(
    record: Record, grant: GrantScope, catalog: Catalog, now: datetime
) -> dict[str, Any]:
    """The E201 ``ResourceState`` of one rehearsal."""
    return {
        "ref": record.head.ref.wire(),
        "etag": record.etag,
        "lifecycle": recovery_lifecycle(record),
        "observed_at": wire_time(now),
        "policy_epoch": grant.policy_epoch,
        "availability": "available",
        "omissions": ["restore_manifest_unavailable", "restore_readiness_unavailable"],
        "actions": [
            action(catalog, grant, "arch_c15_4", None),
            action(
                catalog, grant, "arch_c15_5", _readmission_blocked(record)
            ),  # RB7 under a reset-only decision; a selective cutover needs restore readiness
        ],
        "links": [
            {"rel": "history", "operation_id": "arch_c15_3", "resource_id": record.rehearsal_id}
        ],
    }


def recovery_history(record: Record, receipt: Any) -> list[dict[str, Any]]:
    """The rehearsal's proposals and validations as E201 ``HistoryEntry`` values, in order;
    ``receipt(command_id)`` names each one's receipt operation ID when it is retained."""
    entries: list[tuple[datetime, dict[str, Any]]] = []
    for version in record.versions:
        entries.append(
            (
                version.created_at,
                {
                    "action": f"propose version {version.ref.version}",
                    "actor_display": version.author_id,
                    "before_ref": None if version.previous is None else version.previous.wire(),
                    "after_ref": version.ref.wire(),
                    "operation_id": receipt(version.command_id) or version.command_id,
                    "evidence_refs": [],
                },
            )
        )
    for validation in record.validations:
        mode = validation.check.mode or "not decided"
        entries.append(
            (
                validation.at,
                {
                    "action": f"validate: {mode}"
                    + (
                        f" ({', '.join(validation.check.reasons)})"
                        if validation.check.reasons
                        else ""
                    ),
                    "actor_display": validation.actor_id,
                    "before_ref": validation.rehearsal_ref.wire(),
                    "after_ref": validation.ref.wire(),
                    "operation_id": receipt(validation.command_id) or validation.command_id,
                    "evidence_refs": [validation.ref.wire()],
                },
            )
        )
    for run in record.readmissions:
        state = run.outcome.state + (f" ({run.outcome.refusal})" if run.outcome.refusal else "")
        entries.append(
            (
                run.at,
                {
                    "action": readmission_action(state, run.outcome),
                    "actor_display": run.actor_id,
                    "before_ref": run.validation_ref.wire(),
                    "after_ref": run.ref.wire(),
                    "operation_id": receipt(run.command_id) or run.command_id,
                    "evidence_refs": [run.ref.wire()],
                },
            )
        )
    entries.sort(key=lambda pair: pair[0])
    return [
        {"sequence": index, "at": wire_time(at), **entry, "outstanding_obligation_refs": []}
        for index, (at, entry) in enumerate(entries)
    ]
