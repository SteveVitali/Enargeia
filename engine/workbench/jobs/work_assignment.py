"""Work assignment (``c201_ui16_7``): one more immutable observation of a work item.

The command decodes an E201 ``WorkDisposition``, resolves the exact work item it names (404
missing, hidden or not displayable; 409 another head) and, in one READ COMMITTED transaction,
holds the item's actual origin and effect owners, re-resolves them, appends the next
``J1.WorkItem`` document and moves the row's head with a compare-and-set. It coordinates only: no
job, outbox, command, notice, record or budget row is written, and the original trigger, duty,
action, first detection, effects and scope are carried over unchanged.

Locks, in order: the control scope, cancellation scope, lease, job and worker lease rows of every
job named (the kernel's ``lock_jobs``), outbox, provider-command and service-notice rows, the item,
its children, then the owner's principal and membership. Current control and the trigger job's
original root are checked by the kernel inside the same transaction.

Readings where the contract is silent (the packet's ``WorkDisposition`` has no status, reason
code or next action), each the most restrictive:

* ``assigned`` → ``triaged`` (an owner is named; no work is claimed to have begun), ``waiting`` and
  ``escalated`` → ``waiting``, ``failed`` → ``reopened``; any of these reopens a resolved item;
* ``completed_with_evidence`` → ``resolved`` only when the fresh resolution allows closing, no
  remaining child is named and every receipt resolves and together they cover every effect;
  otherwise the item waits (a resolved one reopens) at its original age, the reason code says why
  and the receipt is ``partial``, never success. Every effect must be settled by its own owner,
  of optional work too: an effect that did not happen is not completed with evidence;
* a receipt is a recorded attempt outcome (``G4.Attempt``) of one of the item's job effects: no
  other receipt kind is contracted, so an item with another effect kind never completes here.
  It evidences the effect only as the job's own success: the finished document of its latest
  attempt, committed or observed complete, or unknown until the reconciliation that settled the
  job found the effect (the kernel settles only the latest attempt). An earlier attempt's failed
  or unknown outcome evidences nothing. Outside a completion a receipt is named as a recorded
  outcome only, and an unresolvable one is refused (422);
* ``next_action`` is carried over; a delegation is dropped when the owner changes; the reason text
  of the command stays in its receipt;
* the owner is an active principal with an active membership in the tenant (422 otherwise).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any, Final

from engine.codec import encode
from engine.execution import ExecutionRefusal, canonical_digest, lock_jobs, scoped_ref

from ..commands import CommandRefusal, FieldReader, Invocation, OwnerResult, Progress, Ref
from ..resources import wire_time
from .projection import COMPLETED, G4, J1
from .store import (
    JobStore,
    database_now,
    refused,
    require_control,
    require_current_records,
    require_root,
)
from .work_items import (
    INCONSISTENT,
    UNMAPPED,
    Inspection,
    Origin,
    RowMismatch,
    Withheld,
    WorkHead,
    inspect,
    moment,
    read_head,
)

Connection = Any
DISPOSITIONS: Final = ("assigned", "waiting", "escalated", "completed_with_evidence", "failed")
# Disposition -> the observation's status and reason code (a completion decides its own).
_STATUS: Final = {
    "assigned": ("triaged", "ASSIGNED"),
    "waiting": ("waiting", "WAITING"),
    "escalated": ("waiting", "ESCALATED"),
    "failed": ("reopened", "ATTEMPT_FAILED"),
}


@dataclass(frozen=True, slots=True)
class WorkDisposition:
    """An E201 ``WorkDisposition`` (closed decoding)."""

    obligation_ref: Ref
    owner_id: str
    next_due_at: datetime
    disposition: str
    effect_receipt_refs: tuple[Ref, ...]
    remaining_children: tuple[Ref, ...]


def decode_disposition(plain: object, pointer: str = "/input") -> WorkDisposition:
    """The E201 ``WorkDisposition`` at ``pointer`` (400 with every field error otherwise)."""
    reader = FieldReader()
    names = ("obligation_ref", "owner_id", "next_due_at", "disposition", "effect_receipt_refs",
             "remaining_children")  # fmt: skip
    got = reader.members(plain, pointer, names)
    obligation = reader.ref(got.get("obligation_ref"), f"{pointer}/obligation_ref")
    owner = reader.text(got.get("owner_id"), f"{pointer}/owner_id")
    due = moment(got.get("next_due_at"))
    if due is None:
        reader.fail(f"{pointer}/next_due_at", "format")
    disposition = got.get("disposition")
    if type(disposition) is not str or disposition not in DISPOSITIONS:
        reader.fail(f"{pointer}/disposition", "enum")
    receipts = reader.refs(got.get("effect_receipt_refs"), f"{pointer}/effect_receipt_refs")
    children = reader.refs(got.get("remaining_children"), f"{pointer}/remaining_children")
    reader.done("work_disposition_shape")
    if due is None or type(disposition) is not str:  # refused above
        raise CommandRefusal("invalid_request", 400, "work_disposition_shape")
    return WorkDisposition(obligation, owner, due, disposition, receipts, children)


@dataclass(frozen=True, slots=True)
class _Observation:
    """The next observation's status and reason; ``partial`` when a completion is not granted."""

    status: str
    reason: str
    partial: bool = False


def assign(store: JobStore, invocation: Invocation) -> OwnerResult:
    """Append one coordination observation to the work item the command names."""
    request = decode_disposition(invocation.input)
    try:
        return store.act(
            invocation.scope.tenant_id, lambda conn: _assign(conn, store, invocation, request)
        )
    except ExecutionRefusal as refusal:
        raise refused(refusal) from None


def _assign(
    conn: Connection, store: JobStore, invocation: Invocation, request: WorkDisposition
) -> OwnerResult:
    tenant = invocation.scope.tenant_id
    named = _resolve(conn, store, invocation, request)
    root = named.trigger.root_ledger_id  # the item's trigger is a job (anything else is withheld)
    if root is None or invocation.context.guard.budget_root_id != root:
        raise CommandRefusal("conflict", 409, "budget_root_differs")
    _hold(conn, store, tenant, root, named)
    conn.execute(
        b"SELECT 1 FROM j1_contract.work_item WHERE work_item_id=%s FOR UPDATE",
        (named.head.work_id,),
    )
    _hold_children(conn, tenant, named.head.work_id)
    item = _resolve(conn, store, invocation, request)
    if _owners(item) != _owners(named):  # an effect was registered meanwhile: not held
        raise CommandRefusal("conflict", 409, "work_head_differs")
    now = database_now(conn)
    if request.next_due_at <= now:
        raise CommandRefusal("invalid_semantics", 422, "next_due_at_past")
    _require_owner(conn, request.owner_id, tenant)
    head = item.head
    require_current_records(
        conn, (head.policy_binding_id, head.retention_disposition_id), "work_policy_superseded"
    )
    _require_children(conn, store, invocation, request, item.head)
    observation = _observe(conn, tenant, request, item)
    head = _append(conn, tenant, request, item.head, observation, now)
    settled = sum(1 for effect in item.effects if effect.settled)
    owed = (e for e in item.effects if not e.settled and e.kind == "job")
    return OwnerResult(
        target_ref=head.ref(),
        job_id=None,
        producer_state="partial" if observation.partial else "succeeded",
        progress=Progress(settled, len(item.effects), "settled effect", None),
        result_refs=(
            head.ref(),
            *request.effect_receipt_refs,
            *(Ref(G4, "G4.JobSpec", _key(effect)) for effect in owed),
        ),
        audit_ref=Ref(J1, "J1.WorkItem", head.document_id),
    )


def _resolve(
    conn: Connection, store: JobStore, invocation: Invocation, request: WorkDisposition
) -> Inspection:
    """The named item at exactly its named head: 404 missing or withheld, 409 another head."""
    tenant, visible = invocation.scope.tenant_id, store.visible(invocation.scope)
    head = read_head(conn, request.obligation_ref.id, tenant, visible)
    if head is None:
        raise CommandRefusal("absent", 404, "work_absent")
    found = inspect(conn, [head], tenant, visible, database_now(conn))[0]
    if isinstance(found, Withheld):
        if found.omission == INCONSISTENT:
            raise RowMismatch
        if found.omission == UNMAPPED:
            raise CommandRefusal("dependency_unavailable", 503, UNMAPPED)
        raise CommandRefusal("absent", 404, "work_absent")
    if head.ref() != request.obligation_ref:
        raise CommandRefusal("conflict", 409, "work_head_differs")
    return found


_KEYS: Final = {
    "job": "job_id",
    "outbox": "outbox_id",
    "provider_command": "command_id",
    "service_notice": "notice_id",
}


def _key(origin: Origin) -> str:
    return str(origin.ref[_KEYS.get(origin.kind, "id")])


def _owners(item: Inspection) -> tuple[tuple[str, str, str], ...]:
    """The owner rows the act holds: each origin's kind, scope and key."""
    origins = (item.trigger, *item.effects)
    return tuple(sorted({(o.kind, o.scope_id or "", _key(o)) for o in origins}))


def _hold(conn: Connection, store: JobStore, tenant_id: str, root: str, item: Inspection) -> None:
    """Hold the item's actual owners in the one order, each scope under current control."""
    owners = _owners(item)
    for scope_id in sorted({scope for _, scope, _ in owners if scope}):
        context = store.context(conn, scope_id, tenant_id)
        if scope_id == item.trigger.scope_id:
            require_root(conn, root, context)
        else:
            require_control(conn, root, context)
        jobs = [key for kind, scope, key in owners if (kind, scope) == ("job", scope_id)]
        lock_jobs(conn, jobs, context)
    for kind, query in (
        ("outbox", b"SELECT 1 FROM g2_contract.outbox WHERE outbox_id = ANY(%s)"
         b" ORDER BY outbox_id FOR SHARE"),
        ("provider_command", b"SELECT 1 FROM g2_contract.provider_command"
         b" WHERE command_id = ANY(%s) ORDER BY command_id FOR SHARE"),
        ("service_notice", b"SELECT 1 FROM g2_contract.service_notice"
         b" WHERE notice_id = ANY(%s) ORDER BY notice_id FOR SHARE"),
    ):  # fmt: skip
        conn.execute(query, ([key for found, _, key in owners if found == kind],))


def _hold_children(conn: Connection, tenant_id: str, work_id: str) -> None:
    conn.execute(
        b"SELECT 1 FROM j1_contract.work_item w JOIN j1_contract.document d"
        b" ON d.document_id = w.current_document_id WHERE d.tenant_id = %s"
        b" AND d.body->>'parent_ref' = %s ORDER BY w.work_item_id FOR SHARE OF w",
        (tenant_id, work_id),
    )


def _require_owner(conn: Connection, owner_id: str, tenant_id: str) -> None:
    """The named owner is an active principal with an active membership in the tenant, held
    until the commit; every other owner gets the one answer."""
    row = conn.execute(
        b"SELECT 1 FROM j1_contract.principal p JOIN j1_contract.membership m"
        b" ON m.principal_id = p.principal_id WHERE p.principal_id = %s AND p.state = 'active'"
        b" AND m.tenant_id = %s AND m.state = 'active' FOR SHARE OF p, m",
        (owner_id, tenant_id),
    ).fetchone()
    if row is None:
        raise CommandRefusal("invalid_semantics", 422, "work_owner_ineligible")


def _require_children(
    conn: Connection,
    store: JobStore,
    invocation: Invocation,
    request: WorkDisposition,
    head: WorkHead,
) -> None:
    """Each named remaining child is a visible item of this work, at its current head."""
    tenant, visible = invocation.scope.tenant_id, store.visible(invocation.scope)
    for ref in request.remaining_children:
        child = read_head(conn, ref.id, tenant, visible)
        if child is None or child.body.get("parent_ref") != head.work_id:
            raise CommandRefusal("invalid_semantics", 422, "remaining_child_unresolved")
        if child.ref() != ref:
            raise CommandRefusal("conflict", 409, "child_head_differs")


# The effect states of a successful latest attempt: its own success, or unknown until the
# reconciliation that settled its job (module docstring).
_EVIDENCE: Final = (*COMPLETED, "handoff_unknown")


def _receipted(conn: Connection, tenant_id: str, receipts: tuple[Ref, ...]) -> set[str] | None:
    """The jobs whose recorded attempt outcomes the receipts name (``None``: one names no
    recorded outcome of the tenant)."""
    jobs: set[str] = set()
    for ref in receipts:
        row = conn.execute(
            b"SELECT body->>'job_id' FROM j1_contract.document WHERE document_id = %s"
            b" AND record_type = 'G4.Attempt' AND tenant_id = %s AND body->>'finished_at' IS NOT"
            b" NULL",
            (ref.id, tenant_id),
        ).fetchone()
        if row is None or ref != Ref(G4, "G4.Attempt", ref.id):
            return None
        jobs.add(row[0])
    return jobs


def _evidenced(conn: Connection, tenant_id: str, receipts: tuple[Ref, ...]) -> set[str]:
    """The jobs whose success every named receipt of theirs evidences, once each has succeeded
    (``_observe`` requires that first): the finished document of the latest attempt."""
    rows = conn.execute(
        b"SELECT d.body->>'job_id', bool_and(d.body->>'effect_state' = ANY(%s) AND NOT EXISTS"
        b"  (SELECT 1 FROM j1_contract.document l WHERE l.record_type = 'G4.Attempt'"
        b"   AND l.tenant_id = d.tenant_id AND l.body->>'job_id' = d.body->>'job_id'"
        b"   AND (l.body->>'ordinal')::int > (d.body->>'ordinal')::int))"
        b" FROM j1_contract.document d WHERE d.document_id = ANY(%s)"
        b" AND d.record_type = 'G4.Attempt' AND d.tenant_id = %s GROUP BY 1",
        (list(_EVIDENCE), [ref.id for ref in receipts], tenant_id),
    ).fetchall()
    return {job for job, evidence in rows if evidence}


def _observe(
    conn: Connection, tenant_id: str, request: WorkDisposition, item: Inspection
) -> _Observation:
    """The next observation, from the fresh resolution the act holds."""
    jobs = _receipted(conn, tenant_id, request.effect_receipt_refs)
    effects = {(effect.kind, _key(effect)) for effect in item.effects}
    known = jobs is not None and all(("job", job) in effects for job in jobs)
    reopens = item.head.body["status"] == "resolved"
    if request.disposition != "completed_with_evidence":
        if not known:
            raise CommandRefusal("invalid_semantics", 422, "effect_receipt_unresolved")
        status, reason = _STATUS[request.disposition]
        return _Observation("reopened" if reopens else status, reason)
    proved = set() if jobs is None else _evidenced(conn, tenant_id, request.effect_receipt_refs)
    covered = known and bool(effects) and {("job", job) for job in proved} == effects
    if not all(effect.settled for effect in item.effects):
        withheld = "EFFECT_UNRESOLVED"
    elif item.children_open or request.remaining_children:
        withheld = "CHILD_UNRESOLVED"
    elif not covered:
        withheld = "RECEIPT_UNRESOLVED"
    elif not item.close_allowed:
        withheld = "CLOSE_NOT_ALLOWED"
    else:
        return _Observation("resolved", "EFFECTS_EVIDENCED")
    return _Observation("reopened" if reopens else "waiting", withheld, partial=True)


def _append(
    conn: Connection,
    tenant_id: str,
    request: WorkDisposition,
    head: WorkHead,
    observation: _Observation,
    now: datetime,
) -> WorkHead:
    """Append the observation document and move the row's head from exactly ``head``."""
    revision = head.revision + 1
    moved = request.owner_id != head.owner_id
    body = {
        **head.body,
        "owner_id": request.owner_id,
        "owner_missing_reason": None,
        "delegation_ref": None if moved else head.body["delegation_ref"],
        "status": observation.status,
        "reason_code": observation.reason,
        "next_readout_at": wire_time(request.next_due_at),
        "observation_revision": revision,
    }
    document_id = f"{scoped_ref('work', head.work_id)}:{revision}"
    digest = canonical_digest(body)
    conn.execute(
        b"INSERT INTO j1_contract.document (document_id, record_type, schema_uri, body,"
        b" body_sha256, tenant_id, policy_binding_id, retention_disposition_id, created_at)"
        b" SELECT %s, record_type, schema_uri, %s::jsonb, %s, %s, %s, %s, %s"
        b" FROM j1_contract.schema_catalog WHERE record_type = 'J1.WorkItem'",
        (document_id, encode(body).decode(), digest, tenant_id, head.policy_binding_id,
         head.retention_disposition_id, now),
    )  # fmt: skip
    moved_rows = conn.execute(
        b"UPDATE j1_contract.work_item SET current_document_id = %s, observation_revision = %s,"
        b" owner_id = %s, owner_missing_reason = NULL WHERE work_item_id = %s"
        b" AND current_document_id = %s AND observation_revision = %s",
        (document_id, revision, request.owner_id, head.work_id, head.document_id, head.revision),
    ).rowcount
    if moved_rows != 1:
        raise CommandRefusal("conflict", 409, "work_head_differs")
    return replace(
        head,
        document_id=document_id,
        revision=revision,
        owner_id=request.owner_id,
        owner_missing_reason=None,
        body=body,
        body_sha256=digest,
    )
