"""The work projection: each J1 work item of one caller with its actual origin and effects.

A work item is coordination over work owed (J1 ``operator_origin_protocol``): a stable row
(``j1_contract.work_item``) pointing at its latest immutable ``J1.WorkItem`` observation. It
never holds the state of what it coordinates: on every read the actual trigger and effect owners
are re-resolved through ``j1_contract.origin_reference`` (a key registry, not a copy), so a
closed or reassigned item never settles a job, command, notice or record.

What is shown. The frame is the caller's tenant (the observation document's) and visible control
scopes (its ``scope_ref``), filtered explicitly: these rows carry no row security. A row any of
whose origins is another tenant's or a hidden scope's is withheld (``work_items_restricted``), as
is one whose trigger kind has no contracted handler operation (``work_handler_unmapped``; only a
job's is contracted: ``arch_c11_10``). A row that disagrees with its documents is never shown:
nothing of it, only the page's omission (``work_items_inconsistent``), so one broken row never
hides the caller's other work; a command that names it is refused (503).

Readings where the contract is silent, each the most restrictive:

* an effect is settled only when its own owner row says it succeeded (job ``succeeded``, outbox
  ``done``, provider command ``confirmed``, service notice ``transport_completed``); a cancelled
  or failed effect waives nothing, and a record has no settlement state, so it never settles;
* an origin is ``available`` only under an available, unbarriered control scope, else
  ``unknown``; a missing one is ``unavailable``, never resolved;
* work can be closed only when it has a recorded effect and every effect is settled, required or
  not (nothing else evidences it; the unresolved *required* effects are a narrower list);
* with no recorded ``J1.WaitOutcome`` the outcome shown is the schema's own ``unknown`` at the
  original first detection (``wait_outcome_unrecorded``); no installed row links cash to work, so
  no cash is shown (``cash_entries_unlinked``);
* the evidence references are the current observation (its exact versioned reference, which an
  assignment names), the activity documents and the recorded wait outcome.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final, Literal

from engine.execution import canonical_digest

from ..commands import CommandRefusal, FieldReader, Ref
from ..resources import wire_time
from .projection import J1

Connection = Any
HANDLERS: Final[Mapping[str, str]] = MappingProxyType({"job": "arch_c11_10"})
RESTRICTED: Final = "work_items_restricted"
UNMAPPED: Final = "work_handler_unmapped"
INCONSISTENT: Final = "work_items_inconsistent"
WAIT_UNRECORDED: Final = "wait_outcome_unrecorded"
CASH_UNLINKED: Final = "cash_entries_unlinked"
ENTRIES_TRUNCATED: Final = "work_entries_truncated"
REFS_MAX: Final = 1000
# The activity entries shown with one item: its evidence also names the item and the outcome.
ENTRIES_MAX: Final = REFS_MAX - 2
STATUSES: Final = (
    "open", "triaged", "waiting", "in_progress", "resolved", "reopened", "deferred",
)  # fmt: skip
PHASES: Final = ("research", "build", "setup", "delivery", "acquisition", "admin", "OSS")
OUTCOMES: Final = ("open", "censored", "resolved", "failed", "unknown")
USEFULNESS: Final = ("unknown", "reported", "observed")
_SETTLED: Final[Mapping[str, str]] = MappingProxyType(
    {
        "job": "succeeded",
        "outbox": "done",
        "provider_command": "confirmed",
        "service_notice": "transport_completed",
    }
)
OriginState = Literal["available", "unavailable", "unknown"]


class RowMismatch(CommandRefusal):
    """A stored row that disagrees with its documents: unknown, never shown."""

    def __init__(self, guard: str = "work_row_mismatch") -> None:
        super().__init__("current_authority_unknown", 503, guard)


@dataclass(frozen=True, slots=True)
class Origin:
    """One registered origin, resolved at its actual owner row now."""

    origin_id: str
    kind: str
    ref: Mapping[str, Any]
    scope_id: str | None
    tenant_id: str | None
    state: OriginState
    settled: bool
    root_ledger_id: str | None

    def permitted(self, tenant_id: str, visible: Collection[str]) -> bool:
        return self.tenant_id == tenant_id and (self.scope_id is None or self.scope_id in visible)


@dataclass(frozen=True, slots=True)
class WorkHead:
    """A work item's row and its current observation document."""

    work_id: str
    document_id: str
    revision: int
    trigger_origin_id: str
    manual_duty_id: str
    action: str
    first_detected_at: datetime
    owner_id: str | None
    owner_missing_reason: str | None
    body: Mapping[str, Any]
    body_sha256: str
    policy_binding_id: str
    retention_disposition_id: str

    def ref(self) -> Ref:
        """The exact versioned reference an assignment names as its obligation."""
        return Ref(J1, "J1.WorkItem", self.work_id, str(self.revision), self.body_sha256)


@dataclass(frozen=True, slots=True)
class Inspection:
    """One displayable work item: its wire body and what an assignment decides from."""

    head: WorkHead
    trigger: Origin
    effects: tuple[Origin, ...]
    unresolved: tuple[Origin, ...]
    close_allowed: bool
    children_open: bool
    omissions: frozenset[str]
    wire: dict[str, Any]


@dataclass(frozen=True, slots=True)
class Withheld:
    """A work item that may not be shown, and the page omission that says so."""

    omission: str


# --- closed document shapes ----------------------------------------------------------------------


def moment(value: object) -> datetime | None:
    """A zoned date-time, or ``None`` for any other value."""
    try:
        found = datetime.fromisoformat(value) if type(value) is str else None
    except ValueError:
        return None
    return None if found is None or found.tzinfo is None else found


class _Body:
    """Closed decoding of one stored J1 body; any departure is a mismatch (503)."""

    def __init__(self, body: object, names: Sequence[str]) -> None:
        self.reader = FieldReader()
        self.got = self.reader.members(body, "", names)

    def _each(self, check: Callable[[object], bool], names: Sequence[str]) -> None:
        for name in names:
            if not check(self.got.get(name)):
                self.reader.fail(f"/{name}", "value")

    def texts(self, *names: str) -> None:
        self._each(lambda v: type(v) is str and 1 <= len(v) <= 256, names)

    def nullable_texts(self, *names: str) -> None:
        self._each(lambda v: v is None or (type(v) is str and 1 <= len(v) <= 256), names)

    def moments(self, *names: str) -> None:
        self._each(lambda v: moment(v) is not None, names)

    def nullable_moments(self, *names: str) -> None:
        self._each(lambda v: v is None or moment(v) is not None, names)

    def booleans(self, *names: str) -> None:
        self._each(lambda v: type(v) is bool, names)

    def one_of(self, name: str, values: Sequence[str]) -> None:
        self._each(lambda v: type(v) is str and v in values, (name,))

    def rows(self, name: str, names: Sequence[str]) -> list[Mapping[str, Any]]:
        items = self.reader.items(self.got.get(name), f"/{name}", REFS_MAX)
        return [self.reader.members(i, f"/{name}/{n}", names) for n, i in enumerate(items)]

    def require(self, held: bool) -> None:
        if not held:
            self.reader.fail("", "value")

    def done(self) -> None:
        if self.reader.errors:
            raise RowMismatch("work_document_shape")


_WORK_ITEM: Final = (
    "work_id", "manual_duty_id", "trigger_ref", "action", "first_detected_at", "scope_ref",
    "incident_ref", "parent_ref", "required", "owner_id", "owner_missing_reason",
    "delegation_ref", "effect_refs", "status", "reason_code", "next_action", "next_readout_at",
    "retention_ref", "observation_revision",
)  # fmt: skip
_WORK_ENTRY: Final = (
    "work_id", "actor_id", "role", "task_class", "start", "end", "active_seconds",
    "missing_reason", "phase", "source_ref", "product_ref", "budget_ref", "incident_ref", "paid",
    "assisted", "failed", "rework", "allocation",
)  # fmt: skip
_WAIT_OUTCOME: Final = (
    "work_id", "first_detection", "acknowledged_at", "containment_at", "commit_ref",
    "publication_ref", "transport_ref", "recovery_ref", "closed_at", "outcome", "usefulness",
    "wait_intervals",
)  # fmt: skip


def check_work_item(body: object) -> None:
    """Refuse a stored ``J1.WorkItem`` body outside its closed shape (its origin references are
    compared with the registered origins, never trusted on their own)."""
    read = _Body(body, _WORK_ITEM)
    read.texts("work_id", "manual_duty_id", "action", "scope_ref", "reason_code", "next_action",
               "retention_ref")  # fmt: skip
    read.nullable_texts("incident_ref", "parent_ref", "owner_id", "owner_missing_reason",
                        "delegation_ref")  # fmt: skip
    read.moments("first_detected_at")
    read.nullable_moments("next_readout_at")
    read.booleans("required")
    read.one_of("status", STATUSES)
    effects = read.reader.items(read.got.get("effect_refs"), "/effect_refs", REFS_MAX)
    read.require(all(type(ref) is dict for ref in (*effects, read.got.get("trigger_ref"))))
    revision = read.got.get("observation_revision")
    read.require(type(revision) is int and revision >= 0)
    read.done()


def check_work_entry(body: object) -> None:
    read = _Body(body, _WORK_ENTRY)
    read.texts("work_id", "actor_id", "role", "task_class")
    read.nullable_texts("missing_reason", "source_ref", "product_ref", "budget_ref",
                        "incident_ref")  # fmt: skip
    read.nullable_moments("start", "end")
    read.booleans("paid", "assisted", "failed", "rework")
    read.one_of("phase", PHASES)
    active = read.got.get("active_seconds")
    read.require(active is None or (type(active) is int and active >= 0))
    for row in read.rows("allocation", ("view", "target", "weight")):
        texts = (row.get("view"), row.get("target"))
        weight = row.get("weight")
        read.require(all(type(t) is str and 1 <= len(t) <= 256 for t in texts))
        read.require(type(weight) in (int, float) and 0 <= weight <= 1)  # type: ignore[operator]
    read.done()


def check_wait_outcome(body: object) -> None:
    read = _Body(body, _WAIT_OUTCOME)
    read.texts("work_id")
    read.moments("first_detection")
    read.nullable_moments("acknowledged_at", "containment_at", "closed_at")
    read.nullable_texts("commit_ref", "transport_ref", "recovery_ref")
    read.one_of("outcome", OUTCOMES)
    read.one_of("usefulness", USEFULNESS)
    publication = read.got.get("publication_ref")
    if publication is not None:
        got = read.reader.members(publication, "/publication_ref", ("id", "version"))
        for name in got:
            read.reader.text(got[name], f"/publication_ref/{name}")
    for row in read.rows("wait_intervals", ("start", "end", "reason", "evidence_ref")):
        read.require(moment(row.get("start")) is not None)
        read.require(row.get("end") is None or moment(row["end"]) is not None)
        texts = (row.get("reason"), row.get("evidence_ref"))
        read.require(all(type(t) is str and 1 <= len(t) <= 256 for t in texts))
    read.done()


# --- rows ------------------------------------------------------------------------------------


_HEAD_FROM: Final = (
    " FROM j1_contract.work_item w JOIN j1_contract.document d"
    " ON d.document_id = w.current_document_id AND d.record_type = 'J1.WorkItem'"
    " WHERE d.tenant_id = %s AND d.body->>'scope_ref' = ANY(%s)"
)
_HEAD: Final = (
    "SELECT w.work_item_id, w.current_document_id, w.observation_revision, w.trigger_origin_id,"
    " w.manual_duty_id, w.action, w.first_detected_at, w.owner_id, w.owner_missing_reason,"
    " d.body, d.body_sha256, d.policy_binding_id, d.retention_disposition_id" + _HEAD_FROM
)


def _rows(conn: Connection, query: str, *params: object) -> list[tuple[Any, ...]]:
    rows: list[tuple[Any, ...]] = conn.execute(query.encode(), params or None).fetchall()
    return rows


def list_ids(
    conn: Connection, tenant_id: str, visible: Collection[str], *, only: str | None = None
) -> list[str]:
    """Every identifier ``list_heads`` pages through for the same selection, in its order."""
    rows = _rows(
        conn,
        "SELECT w.work_item_id" + _HEAD_FROM + " AND (%s::text IS NULL OR w.work_item_id = %s)"
        ' ORDER BY w.work_item_id COLLATE "C"',
        tenant_id,
        sorted(visible),
        only,
        only,
    )
    return [row[0] for row in rows]


def list_heads(
    conn: Connection,
    tenant_id: str,
    visible: Collection[str],
    *,
    after: str | None = None,
    only: str | None = None,
    limit: int,
) -> list[WorkHead]:
    """The caller's work items ordered by identifier (``"C"``), at most ``limit`` after
    ``after``, optionally only the exact item ``only``."""
    rows = _rows(
        conn,
        _HEAD + ' AND (%s::text IS NULL OR w.work_item_id COLLATE "C" > %s)'
        " AND (%s::text IS NULL OR w.work_item_id = %s)"
        ' ORDER BY w.work_item_id COLLATE "C" LIMIT %s',
        tenant_id,
        sorted(visible),
        after,
        after,
        only,
        only,
        limit,
    )
    return [WorkHead(*row) for row in rows]


def duty_heads(
    conn: Connection,
    tenant_id: str,
    visible: Collection[str],
    duty_ids: Collection[str],
    per_duty: int,
) -> tuple[list[WorkHead], dict[str, int]]:
    """The caller's work items of each of ``duty_ids``: at most ``per_duty`` per duty, by duty
    then identifier (``"C"``), with every duty's total count (for the truncation it names)."""
    duties = sorted(duty_ids)
    counts = {
        row[0]: int(row[1])
        for row in _rows(
            conn,
            "SELECT w.manual_duty_id, count(*)" + _HEAD_FROM + " AND w.manual_duty_id = ANY(%s)"
            " GROUP BY w.manual_duty_id",
            tenant_id,
            sorted(visible),
            duties,
        )
    }
    rows = _rows(
        conn,
        "SELECT * FROM ("
        + _HEAD.replace(
            "SELECT ",
            "SELECT row_number() OVER (PARTITION BY w.manual_duty_id ORDER BY"
            ' w.work_item_id COLLATE "C") AS rank, ',
            1,
        )
        + " AND w.manual_duty_id = ANY(%s)) h WHERE h.rank <= %s"
        ' ORDER BY h.manual_duty_id COLLATE "C", h.work_item_id COLLATE "C"',
        tenant_id,
        sorted(visible),
        duties,
        per_duty,
    )
    return [WorkHead(*row[1:]) for row in rows], counts


def read_heads(
    conn: Connection, work_ids: Collection[str], tenant_id: str, visible: Collection[str]
) -> list[WorkHead]:
    """The caller's work items among ``work_ids``, by identifier (``"C"``), in one statement."""
    rows = _rows(
        conn,
        _HEAD + ' AND w.work_item_id = ANY(%s) ORDER BY w.work_item_id COLLATE "C"',
        tenant_id,
        sorted(visible),
        sorted(work_ids),
    )
    return [WorkHead(*row) for row in rows]


def read_head(
    conn: Connection, work_id: str, tenant_id: str, visible: Collection[str]
) -> WorkHead | None:
    """The caller's work item, or ``None`` (missing, hidden or another tenant's)."""
    found = list_heads(conn, tenant_id, visible, only=work_id, limit=1)
    return found[0] if found else None


_ORIGINS: Final = (
    "SELECT o.origin_id, o.kind, o.record_type, o.scope_id, o.tenant_id, o.object_id,"
    " o.version_key, o.command_id, o.notice_id, o.job_id, o.outbox_id, j.tenant_id, j.state,"
    " j.root_ledger_id, x.state, p.state, n.state,"
    " EXISTS (SELECT 1 FROM g2_contract.validated_record v WHERE v.record_type = o.record_type"
    "  AND v.scope_id = o.scope_id AND v.tenant_id IS NOT DISTINCT FROM o.tenant_id"
    "  AND v.object_id = o.object_id AND v.version_key = COALESCE(o.version_key, '')),"
    " c.control_available, c.barrier_installed"
    " FROM j1_contract.origin_reference o"
    " LEFT JOIN j1_contract.job j ON j.job_id = o.job_id AND j.scope_id = o.scope_id"
    " LEFT JOIN g2_contract.outbox x ON x.outbox_id = o.outbox_id"
    "  AND x.tenant_id IS NOT DISTINCT FROM o.tenant_id"
    " LEFT JOIN g2_contract.provider_command p ON p.command_id = o.command_id"
    "  AND p.tenant_id = o.tenant_id"
    " LEFT JOIN g2_contract.service_notice n ON n.notice_id = o.notice_id"
    "  AND n.tenant_id = o.tenant_id"
    " LEFT JOIN g2_contract.control_scope c ON c.scope_id = o.scope_id"
    " WHERE o.origin_id = ANY(%s)"
)


def _origin(row: Sequence[Any]) -> Origin:
    origin_id, kind, record_type, scope_id, tenant_id, object_id, version = row[:7]
    command_id, notice_id, job_id, outbox_id = row[7:11]
    job_tenant, job_state, root, outbox_state, command_state, notice_state, recorded = row[11:18]
    ref: dict[str, Any]
    if kind == "job":
        ref = {"kind": kind, "job_id": job_id, "scope_id": scope_id}
        owner, tenant_id = job_state, job_tenant  # a job origin names no tenant of its own
    elif kind == "outbox":
        ref = {"kind": kind, "outbox_id": outbox_id, "scope_id": scope_id, "tenant_id": tenant_id}
        owner = outbox_state
    elif kind == "provider_command":
        ref = {"kind": kind, "tenant_id": tenant_id, "command_id": command_id}
        owner = command_state
    elif kind == "service_notice":
        ref = {"kind": kind, "tenant_id": tenant_id, "notice_id": notice_id}
        owner = notice_state
    else:
        ref = {"kind": kind, "record_type": record_type, "scope_id": scope_id,
               "tenant_id": tenant_id, "id": object_id}  # fmt: skip
        if kind == "versioned_record":
            ref["version"] = version
        owner = "recorded" if recorded else None
    state: OriginState = "available"
    if owner is None:
        state = "unavailable"
    elif scope_id is not None and (row[18] is not True or row[19] is not False):
        state = "unknown"
    settled = state == "available" and kind in _SETTLED and owner == _SETTLED[kind]
    return Origin(origin_id, kind, MappingProxyType(ref), scope_id, tenant_id, state, settled, root)


@dataclass(frozen=True, slots=True)
class Activity:
    """One recorded activity row with its ``J1.WorkEntry`` body (``None``: not the tenant's)."""

    work_id: str
    origin_id: str
    document_id: str
    started_at: datetime
    ended_at: datetime | None
    active_seconds: int | None
    body: Mapping[str, Any] | None


def inspect(
    conn: Connection,
    heads: Sequence[WorkHead],
    tenant_id: str,
    visible: Collection[str],
    checked_at: datetime,
) -> list[Inspection | Withheld]:
    """Each head as its E201 ``WorkInspection``, re-resolved now, or withheld (hidden, unmapped or
    in disagreement with its documents)."""
    ids = [head.work_id for head in heads]
    effects: dict[str, list[str]] = {work_id: [] for work_id in ids}
    for work_id, origin_id in _rows(
        conn,
        "SELECT work_item_id, effect_origin_id FROM j1_contract.work_effect"
        ' WHERE work_item_id = ANY(%s) ORDER BY work_item_id, effect_origin_id COLLATE "C"',
        ids,
    ):
        effects[work_id].append(origin_id)
    activities: dict[str, list[Activity]] = {work_id: [] for work_id in ids}
    for row in _rows(
        conn,
        "SELECT a.work_item_id, a.authoritative_effect_ref, a.evidence_id, a.started_at,"
        " a.ended_at, a.active_seconds, d.body FROM j1_contract.work_activity a"
        " LEFT JOIN j1_contract.document d ON d.document_id = a.evidence_id"
        "  AND d.record_type = 'J1.WorkEntry' AND d.tenant_id = %s"
        " WHERE a.work_item_id = ANY(%s)"
        ' ORDER BY a.started_at, a.activity_id COLLATE "C"',
        tenant_id,
        ids,
    ):
        activities[row[0]].append(Activity(*row))
    waits: dict[str, tuple[str, Mapping[str, Any]]] = {
        row[0]: (row[1], row[2])  # the latest written observation wins
        for row in _rows(
            conn,
            "SELECT body->>'work_id', document_id, body FROM j1_contract.document"
            " WHERE record_type = 'J1.WaitOutcome' AND tenant_id = %s"
            " AND body->>'work_id' = ANY(%s)"
            ' ORDER BY created_at, document_id COLLATE "C"',
            tenant_id,
            ids,
        )
    }
    open_parents = {
        row[0]
        for row in _rows(
            conn,
            "SELECT DISTINCT d.body->>'parent_ref' FROM j1_contract.work_item w"
            " JOIN j1_contract.document d ON d.document_id = w.current_document_id"
            " WHERE d.tenant_id = %s AND d.body->>'parent_ref' = ANY(%s)"
            " AND d.body->>'status' <> 'resolved'",
            tenant_id,
            ids,
        )
    }
    wanted = {head.trigger_origin_id for head in heads}
    wanted |= {origin_id for found in effects.values() for origin_id in found}
    wanted |= {a.origin_id for found in activities.values() for a in found}
    origins = {row[0]: _origin(row) for row in _rows(conn, _ORIGINS, sorted(wanted))}
    found: list[Inspection | Withheld] = []
    for head in heads:
        try:
            item = _inspect(
                head,
                origins,
                [origins[o] for o in effects[head.work_id]],
                activities[head.work_id],
                waits.get(head.work_id),
                head.work_id in open_parents,
                tenant_id,
                visible,
                checked_at,
            )
        except RowMismatch:
            item = Withheld(INCONSISTENT)
        found.append(item)
    return found


def _inspect(
    head: WorkHead,
    origins: Mapping[str, Origin],
    effects: list[Origin],
    activities: list[Activity],
    wait: tuple[str, Mapping[str, Any]] | None,
    children_open: bool,
    tenant_id: str,
    visible: Collection[str],
    checked_at: datetime,
) -> Inspection | Withheld:
    trigger = origins[head.trigger_origin_id]
    every = (trigger, *effects, *(origins[a.origin_id] for a in activities))
    if not all(origin.permitted(tenant_id, visible) for origin in every):
        return Withheld(RESTRICTED)
    if any(activity.body is None for activity in activities):  # another tenant's entry
        return Withheld(RESTRICTED)
    handler = HANDLERS.get(trigger.kind)
    if handler is None:
        return Withheld(UNMAPPED)
    _require_row(head, trigger, effects)
    entries = [entry(activity) for activity in activities]
    omissions = {CASH_UNLINKED}
    if len(entries) > ENTRIES_MAX:
        omissions.add(ENTRIES_TRUNCATED)
    shown = entries[:ENTRIES_MAX]
    evidence = [head.ref(), *(Ref(J1, "J1.WorkEntry", a.document_id) for a in activities)]
    evidence = evidence[: ENTRIES_MAX + 1]
    if wait is None:
        omissions.add(WAIT_UNRECORDED)
        outcome = _unrecorded_wait(head)
    else:
        outcome = dict(wait[1])
        check_wait_outcome(outcome)
        if moment(outcome["first_detection"]) != head.first_detected_at:
            raise RowMismatch
        evidence.append(Ref(J1, "J1.WaitOutcome", wait[0]))
    required = head.body["required"] is True
    unresolved = tuple(e for e in effects if not e.settled) if required else ()
    close_allowed = (
        trigger.state == "available"
        and bool(effects)
        and all(e.settled for e in effects)
        and not children_open
    )
    wire = {
        "work": dict(head.body),
        "origin_current_state": trigger.state,
        "origin_checked_at": wire_time(checked_at),
        "current_effect_refs": [dict(e.ref) for e in effects],
        "handler_operation_id": handler,
        "work_entries": shown,
        "wait_outcome": outcome,
        "cash_entries": [],
        "evidence_refs": [ref.wire() for ref in evidence],
        "close_allowed": close_allowed,
        "unresolved_required_effects": [dict(e.ref) for e in unresolved],
    }
    return Inspection(
        head,
        trigger,
        tuple(effects),
        unresolved,
        close_allowed,
        children_open,
        frozenset(omissions),
        wire,
    )


def _require_row(head: WorkHead, trigger: Origin, effects: Sequence[Origin]) -> None:
    """The row, its observation and its registered origins say the same thing, or 503."""
    body = head.body
    check_work_item(body)
    current = [dict(effect.ref) for effect in effects]
    if (
        len(effects) > REFS_MAX
        or body["work_id"] != head.work_id
        or body["observation_revision"] != head.revision
        or body["manual_duty_id"] != head.manual_duty_id
        or body["action"] != head.action
        or body["owner_id"] != head.owner_id
        or body["owner_missing_reason"] != head.owner_missing_reason
        or (body["owner_id"] is None and body["owner_missing_reason"] is None)
        or moment(body["first_detected_at"]) != head.first_detected_at
        or body["trigger_ref"] != dict(trigger.ref)
        or (trigger.scope_id is not None and body["scope_ref"] != trigger.scope_id)
        or any(ref not in current for ref in body["effect_refs"])
        or canonical_digest(dict(body)) != head.body_sha256
    ):
        raise RowMismatch


def entry(activity: Activity) -> dict[str, Any]:
    """An activity's ``J1.WorkEntry``: unknown active time stays null and waiting is never
    active time; ``RowMismatch`` when the row and its document disagree."""
    body = activity.body
    check_work_entry(body)
    if body is None:  # refused above
        raise RowMismatch
    start, end = moment(body["start"]), moment(body["end"])
    if (
        body["work_id"] != activity.work_id
        or body["active_seconds"] != activity.active_seconds
        or (start is not None and start != activity.started_at)
        or (end is not None and end != activity.ended_at)
    ):
        raise RowMismatch
    return dict(body)


def _unrecorded_wait(head: WorkHead) -> dict[str, Any]:
    """No outcome is recorded: the schema's own unknown at the original first detection."""
    unknown: dict[str, Any] = dict.fromkeys(_WAIT_OUTCOME)
    return unknown | {
        "work_id": head.work_id,
        "first_detection": head.body["first_detected_at"],
        "outcome": "unknown",
        "usefulness": "unknown",
        "wait_intervals": [],
    }
