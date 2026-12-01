"""RB7 reset and readmission: retired scopes, new scope definitions and the explicit loss record.

G5 §3: when adequate ceilings, dedup or current-intent evidence cannot survive, "do not reuse the
old order scope: retire it, readmit a new scope/baseline"; the RB7 row adds "do not restore old data
for service. Retire old scope/credentials; establish new source/use and account ownership/provider
entitlement decisions from current authorized evidence and a new baseline, with explicit
history/replay loss" (ADR-116).

* A **retired** scope has immutable retirement evidence: a ``G5.WitnessEnvelope`` document of the
  blocked head RB7 fences it to (``retirement_document_id``: deployment, scope and fence nonce).
  ``retired_sql`` / ``scope_retired`` are the one spelling of "retired". A retired scope is never
  released, never mutated again, and excluded from the inventory, the coverage manifest and the
  intent frontier; its ID is never readmitted.
* ``ScopeDefinition`` is one new scope's definition: its policy epoch, control basis, review time,
  semantic barrier and the current F1/F6/G3 decisions it cites. At the fixture layer these are
  operator request inputs (ADR-116 §2): the controller infers none of them. ``citation_problems``
  accepts a cited decision only when it is a genuine decision record of its family and *current*
  by the installed records' own currency fields and edges (``CITED_TYPES``; ADR-117 §4):
  - an F1/F6 ``g2_contract.validated_record`` of type ``F1.AdmissionDecision``,
    ``F1.UseEvaluation`` or ``F6.RetentionDisposition`` that is the ``semantic_head`` of its
    object in its scope, that no ``supersedes``/``corrects`` ``record_edge`` names as the parent,
    that no ``knowledge_closure`` closed, and whose own body permits now (an effective, unexpired
    admission; a ``permit`` use evaluation still valid; a ``retain``/``restrict_retained``
    disposition not past its hard expiry);
  - a G3 ``j1_contract.document`` of type ``G3.Principal`` or ``G3.Membership`` that is the
    current pointer of an ``active`` principal (or of an ``active`` membership of an ``active``
    principal).
  Anything else, including a superseded, corrected, closed, revoked, denied, expired or foreign
  record, is ``citation_invalid``. A cited record is this deployment's: tenantless or of the
  caller's tenant context (``app.tenant_id``), stated explicitly rather than left to row security
  (ADR-119 §7). A cited decision is also *new* (G5 RB7: "establish new ...
  decisions from current authorized evidence"): recorded (an F1/F6 record's ``validated_at``, a
  G3 document's ``created_at``) strictly after the recovery fence the RB7 runs under, plus the
  controller's clock uncertainty; a decision recorded before the loss is ``citation_invalid``
  (ADR-119 §4).
* A policy epoch keeps headroom in its ``bigint`` column (ADR-119 §3): a definition's epoch is at
  most ``POLICY_EPOCH_LIMIT`` and a kept scope's baseline advances its epoch by at most
  ``POLICY_EPOCH_STEP`` (``policy_epoch_no_headroom``): a kept epoch reaches the limit only after
  more than ``2**30`` maximal RB7 steps from zero (or from an epoch seeded near it), and then RB7
  refuses, typed, rather than overflowing the column (ADR-120 §6 corrects ADR-119 §3).
* The controller's own budget scope is never retired (its G4 root budget runs every recovery; G5
  forbids a fresh budget): RB7 **keeps** it and gives it a fresh baseline in the same run (its
  ``kept`` scopes: T1 resets its control row from a ``ScopeDefinition`` citing current decisions,
  then pending → T2 → ready → T3 on the new incarnation), so no scope of a readmitted incarnation
  carries pre-loss control state (ADR-118 §1). The rebaseline never lowers an installed semantic
  barrier (ADR-119 §1). A kept scope must be **control-only**: RB7 restores no old data for
  service, so it refuses (``kept_scope_holds_data``) while the kept scope holds any servable row
  or a non-initial high-water mark (``kept_scope_data``; ADR-119 §2). The G4 kernel's rows in it
  are control-plane only when they are the controller's own root job (the root job of the
  ledger every RB7 step's ``require_root_claim`` proves is the controller's claim) or that root
  job's own worker lease, lease scope and effect-witness bindings; any other job, lease or
  binding in the kept scope, a child of that root job included, is pre-loss work, hence data
  (ADR-121 §1). A previous controller root left in the scope is data too: no durable record
  names it as the controller's, so RB7 refuses rather than guess (ADR-121 §2, D-OPS01-7).
* ``readmission_manifest`` is an RB7 deployment's coverage manifest: the new incarnation's complete
  scope inventory (admitted and kept) plus the retired incarnation and scopes, the kept scopes, the
  definitions and the explicit loss of the old history and replay (``HISTORY_LOSS``). It is the
  deployment head's snapshot, so its digest is fingerprinted into the deployment mutation and
  named by every new head. Its bytes live only in the live request (G5 keeps the intended snapshot
  out of the database); the durable record is its digest plus the rows ``readmission_record``
  reads: the finalize records each admitted and kept scope's ready head (``ADMITTED_KIND`` /
  ``KEPT_KIND`` documents), so the record never drifts when a later mutation rewrites a mirror
  (ADR-117 §6, ADR-118 §6).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

import psycopg
from psycopg import sql

from engine.codec import JsonValue, encode
from engine.execution import scoped_ref

from .refusals import ControlRefusal
from .values import aware as _aware
from .values import count as _count
from .values import text as _text
from .witness import DEPLOYMENT_SCOPE, format_time

Connection = psycopg.Connection[Any]

RETIRED_KIND: Final = "retired-scope"
READMISSION_KIND: Final = "readmission"
# The ready head of a scope an RB7 admitted (a new ID) or kept and rebaselined, recorded by its
# finalize (``readmission_record``): document ``scoped_ref(kind, deployment, incarnation, scope)``.
ADMITTED_KIND: Final = "readmitted-scope"
KEPT_KIND: Final = "rebaselined-scope"
HISTORY_LOSS: Final = ("history", "replay")  # what an RB7 reset never carries over
# Policy-epoch headroom (module docstring; ADR-119 §3): the column is a ``bigint``.
POLICY_EPOCH_LIMIT: Final = 2**62
POLICY_EPOCH_STEP: Final = 2**32
# The scope-keyed columns whose rows are all control-plane state, not tenant-servable data: the
# control row itself (its high-water marks are checked separately), the G5 mirror and intents,
# and the controller-owned recovery floor (one row per scope and incarnation; D-OPS01-6). Every
# other column named ``scope_id`` or referencing ``g2_contract.control_scope`` in any installed
# schema is servable data (``kept_scope_data``; ADR-119 §2), except the rows ``LEDGER_ROWS``
# names.
CONTROL_PLANE_COLUMNS: Final = frozenset(
    {
        ("g2_contract", "control_scope", "scope_id"),
        ("j1_contract", "control_intent", "scope_id"),
        ("j1_contract", "control_mirror", "scope_id"),
        ("j1_contract", "recovery_floor", "scope_id"),
    }
)
# The G4 kernel's scope-keyed columns: a row of these is control-plane state only when it is the
# controller's own root job of its root budget ledger ``%(ledger)s`` or one of that root job's own
# rows; every other row, including every other job of that ledger (a child the kernel admits
# under the root), is pre-loss work, hence data (ADR-121 §1, correcting ADR-120 §1). The root job
# is the ledger's ``root_budget.root_job_id``, the job ``require_root_claim`` proves is the
# controller's claim, read in the same transaction and, like it, only in the row's own scope
# (``_ROOT_JOB``). Each value is a predicate over the row ``t``, never NULL:
# * a ``job`` that is that root job;
# * a ``worker_lease`` of that root job (``job_id``);
# * a ``lease_scope`` whose lease key is the root job's, and whose current job, if any, is it;
# * an ``effect_witness_binding`` the root job executes (``executor_job_id``; its
#   ``FOREIGN KEY (executor_job_id, root_ledger_id)`` to ``job`` then makes its ledger ``L``).
_ROOT_JOB: Final = (
    "SELECT 1 FROM j1_contract.root_budget b JOIN j1_contract.job j ON j.job_id = b.root_job_id"
    " WHERE b.ledger_id = %(ledger)s AND j.scope_id = t.scope_id"
)
LEDGER_ROWS: Final = {
    ("j1_contract", "job", "scope_id"): f"EXISTS ({_ROOT_JOB} AND j.job_id = t.job_id)",
    ("g2_contract", "worker_lease", "scope_id"): f"EXISTS ({_ROOT_JOB} AND j.job_id = t.job_id)",
    ("j1_contract", "lease_scope", "scope_id"): (
        f"EXISTS ({_ROOT_JOB} AND j.lease_key = t.lease_key)"
        f" AND (t.current_job_id IS NULL OR EXISTS ({_ROOT_JOB}"
        " AND j.job_id = t.current_job_id))"
    ),
    ("j1_contract", "effect_witness_binding", "scope_id"): (
        f"EXISTS ({_ROOT_JOB} AND j.job_id = t.executor_job_id)"
    ),
}
# Every other column the ``LEDGER_ROWS`` predicates read (each table's own ``scope_id`` is a
# scope-keyed column with its own verdict), and the tables they read through a subquery: unless
# the caller may read every one of these columns and sees every row of those tables (row security
# as in ``_SCOPE_COLUMNS``), the four G4 columns are unverifiable (fail closed; ADR-121 §3).
LEDGER_COLUMNS: Final = (
    ("g2_contract", "worker_lease", "job_id"),
    ("j1_contract", "effect_witness_binding", "executor_job_id"),
    ("j1_contract", "job", "job_id"),
    ("j1_contract", "job", "lease_key"),
    ("j1_contract", "job", "scope_id"),
    ("j1_contract", "lease_scope", "current_job_id"),
    ("j1_contract", "lease_scope", "lease_key"),
    ("j1_contract", "root_budget", "ledger_id"),
    ("j1_contract", "root_budget", "root_job_id"),
)
LEDGER_TABLES: Final = (("j1_contract", "job"), ("j1_contract", "root_budget"))
_LEDGER_READABLE: Final = (
    "SELECT has_schema_privilege('g2_contract', 'USAGE')"
    " AND has_schema_privilege('j1_contract', 'USAGE')"
    " AND (SELECT count(*) = %(columns)s AND bool_and(has_column_privilege(c.oid, a.attnum,"
    "  'SELECT')) FROM unnest(%(schemas)s::text[], %(tables)s::text[], %(names)s::text[])"
    "  v(s, t, col) JOIN pg_catalog.pg_namespace n ON n.nspname = v.s"
    "  JOIN pg_catalog.pg_class c ON c.relnamespace = n.oid AND c.relname = v.t"
    "  JOIN pg_catalog.pg_attribute a ON a.attrelid = c.oid AND a.attname = v.col"
    "  AND NOT a.attisdropped) IS TRUE"
    " AND (SELECT count(*) = %(table_count)s AND bool_and(NOT c.relrowsecurity"
    "  OR (SELECT r.rolsuper OR r.rolbypassrls FROM pg_catalog.pg_roles r"
    "      WHERE r.rolname = current_user) IS TRUE"
    "  OR (pg_has_role(current_user, c.relowner, 'USAGE') AND NOT c.relforcerowsecurity))"
    "  FROM unnest(%(table_schemas)s::text[], %(table_names)s::text[]) v(s, t)"
    "  JOIN pg_catalog.pg_namespace n ON n.nspname = v.s"
    "  JOIN pg_catalog.pg_class c ON c.relnamespace = n.oid AND c.relname = v.t) IS TRUE"
)
_LEDGER_READABLE_PARAMS: Final = {
    "columns": len(LEDGER_COLUMNS),
    "schemas": [s for s, _, _ in LEDGER_COLUMNS],
    "tables": [t for _, t, _ in LEDGER_COLUMNS],
    "names": [c for _, _, c in LEDGER_COLUMNS],
    "table_count": len(LEDGER_TABLES),
    "table_schemas": [s for s, _ in LEDGER_TABLES],
    "table_names": [t for _, t in LEDGER_TABLES],
}
# Every scope-keyed column of every installed (non-system) schema: named ``scope_id`` or a
# foreign key to ``g2_contract.control_scope``; with whether the caller may read it *and* sees
# every row of its table *and* can compare it to a scope ID. PostgreSQL applies row security to
# a query unless the table has it disabled (``relrowsecurity`` false), the current role bypasses
# it (superuser or BYPASSRLS), or the current role has the privileges of the table's owner and
# the table does not force it (``relforcerowsecurity`` false); otherwise rows the policies hide
# read as absent, which proves nothing (ADR-119 §7). A column whose type is not ``text`` or
# ``varchar`` (through any domains) holds no scope ID the catalog can match, so its absence is
# unproven too (ADR-120 §7).
_SCOPE_COLUMNS: Final = (
    "SELECT n.nspname, c.relname, a.attname,"
    " has_schema_privilege(n.oid, 'USAGE') AND has_column_privilege(c.oid, a.attnum, 'SELECT')"
    " AND (NOT c.relrowsecurity"
    "  OR (SELECT r.rolsuper OR r.rolbypassrls FROM pg_catalog.pg_roles r"
    "      WHERE r.rolname = current_user) IS TRUE"
    "  OR (pg_has_role(current_user, c.relowner, 'USAGE') AND NOT c.relforcerowsecurity))"
    " AND (WITH RECURSIVE base(oid, under) AS ("
    "   SELECT y.oid, y.typbasetype FROM pg_catalog.pg_type y WHERE y.oid = a.atttypid"
    "   UNION ALL SELECT y.oid, y.typbasetype FROM pg_catalog.pg_type y"
    "   JOIN base ON y.oid = base.under)"
    "  SELECT bool_or(base.oid IN ('pg_catalog.text'::regtype, 'pg_catalog.varchar'::regtype))"
    "  FROM base) IS TRUE"
    " FROM pg_catalog.pg_attribute a JOIN pg_catalog.pg_class c ON c.oid = a.attrelid"
    " JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace"
    " WHERE c.relkind IN ('r', 'p') AND a.attnum > 0 AND NOT a.attisdropped"
    " AND n.nspname <> 'information_schema' AND n.nspname NOT LIKE 'pg\\_%'"
    " AND (a.attname = 'scope_id' OR EXISTS (SELECT 1 FROM pg_catalog.pg_constraint k"
    "  JOIN pg_catalog.pg_class r ON r.oid = k.confrelid"
    "  JOIN pg_catalog.pg_namespace rn ON rn.oid = r.relnamespace"
    "  WHERE k.conrelid = c.oid AND k.contype = 'f' AND a.attnum = ANY(k.conkey)"
    "  AND rn.nspname = 'g2_contract' AND r.relname = 'control_scope'))"
    ' ORDER BY n.nspname COLLATE "C", c.relname COLLATE "C", a.attname COLLATE "C"'
)
# The mirror of a head that does not exist yet (an admitted scope before its first write): no
# snapshot. Its digest is that of no bytes; its nonce is ``witness.ABSENT_HEAD``.
ABSENT_SNAPSHOT: Final = hashlib.sha256(b"").hexdigest()
# The decision record types a new scope's definition may cite, per family (module docstring).
CITED_TYPES: Final = {
    "F1": ("F1.AdmissionDecision", "F1.UseEvaluation"),
    "F6": ("F6.RetentionDisposition",),
    "G3": ("G3.Membership", "G3.Principal"),
}
# A row is this deployment's: tenantless (shared) or of the caller's tenant context. Explicit,
# so the citation rule never depends on whether row security filters the caller (a BYPASSRLS
# controller sees every tenant's rows; ADR-119 §7).
_OWN_TENANT: Final = "({} IS NULL OR {} = nullif(current_setting('app.tenant_id', true), ''))"
# One cited reference is current and new (module docstring): parameters (ref, after, now, now,
# now, ref, after).
_CITED: Final = (
    "SELECT 1 FROM g2_contract.validated_record v WHERE v.storage_id = %s"
    f" AND {_OWN_TENANT.format('v.tenant_id', 'v.tenant_id')}"
    " AND v.record_type IN ('F1.AdmissionDecision', 'F1.UseEvaluation',"
    "  'F6.RetentionDisposition') AND v.validated_at > %s"
    " AND EXISTS (SELECT 1 FROM g2_contract.semantic_head h WHERE h.scope_id = v.scope_id"
    "  AND h.record_type = v.record_type AND h.object_id = v.object_id"
    "  AND h.storage_id = v.storage_id)"
    " AND NOT EXISTS (SELECT 1 FROM g2_contract.record_edge e"
    "  WHERE e.parent_storage_id = v.storage_id AND e.role IN ('supersedes', 'corrects'))"
    " AND NOT EXISTS (SELECT 1 FROM g2_contract.knowledge_closure k"
    "  WHERE k.prior_storage_id = v.storage_id)"
    " AND CASE v.record_type"
    "  WHEN 'F1.UseEvaluation' THEN v.body->>'result' = 'permit'"
    "   AND (v.body->>'valid_until')::timestamptz > %s"
    "  WHEN 'F1.AdmissionDecision' THEN v.body->>'record_state' = 'effective'"
    "   AND (jsonb_typeof(v.body->'hard_expires_at') = 'null'"
    "    OR (v.body->>'hard_expires_at')::timestamptz > %s)"
    "  WHEN 'F6.RetentionDisposition' THEN v.body->>'decision' IN ('retain', 'restrict_retained')"
    "   AND (jsonb_typeof(v.body->'hard_expiry') = 'null'"
    "    OR (v.body->>'hard_expiry')::timestamptz > %s)"
    " END"
    " UNION ALL SELECT 1 FROM j1_contract.document d WHERE d.document_id = %s"
    f" AND d.created_at > %s AND {_OWN_TENANT.format('d.tenant_id', 'd.tenant_id')} AND CASE"
    "  d.record_type"
    "  WHEN 'G3.Principal' THEN EXISTS (SELECT 1 FROM j1_contract.principal p"
    "   WHERE p.document_id = d.document_id AND p.state = 'active')"
    "  WHEN 'G3.Membership' THEN EXISTS (SELECT 1 FROM j1_contract.membership m"
    "   JOIN j1_contract.principal p USING (principal_id) WHERE m.document_id = d.document_id"
    "   AND m.state = 'active' AND p.state = 'active'"
    f"   AND {_OWN_TENANT.format('m.tenant_id', 'm.tenant_id')})"
    " END"
)


def retirement_document_id(deployment_id: str, scope_id: str, nonce: str) -> str:
    """The retirement evidence of ``scope_id``: its blocked head with ``nonce``."""
    return scoped_ref(RETIRED_KIND, deployment_id, scope_id, nonce)


def retired_sql(scope: str = "%s") -> str:
    """The one spelling of "this scope is retired" as an SQL predicate over one fixed SQL
    expression (a placeholder or a column reference; never caller text). G5 evidence is
    tenantless: a tenant's look-alike document never counts (ADR-120 §5)."""
    return (
        "EXISTS (SELECT 1 FROM j1_contract.document r"
        " WHERE r.record_type = 'G5.WitnessEnvelope' AND r.tenant_id IS NULL"
        f" AND starts_with(r.document_id, '{RETIRED_KIND}:')"
        f" AND r.body->>'phase' = 'blocked' AND r.body->>'scope_id' = {scope})"
    )


def scope_retired(conn: Connection, scope_id: str) -> bool:
    row = conn.execute(f"SELECT {retired_sql()}".encode(), (scope_id,)).fetchone()
    return row is None or row[0] is not False  # unreadable: treated as retired (fail closed)


@dataclass(frozen=True, slots=True)
class ScopeDefinition:
    """One readmitted scope's new baseline (module docstring; never inferred)."""

    scope_id: str
    policy_epoch: int
    control_basis_ref: str
    review_at: datetime
    barrier_installed: bool
    decision_refs: tuple[str, ...]

    def __post_init__(self) -> None:
        _text("scope_id", self.scope_id)
        if self.scope_id.startswith("@"):
            raise ControlRefusal("invalid_scope", "scope identifiers never start with @")
        _count("policy_epoch", self.policy_epoch)
        if self.policy_epoch > POLICY_EPOCH_LIMIT:
            raise ControlRefusal(
                "policy_epoch_no_headroom", "a baseline epoch leaves room for later baselines"
            )
        _text("control_basis_ref", self.control_basis_ref)
        _aware("review_at", self.review_at)
        if type(self.barrier_installed) is not bool:
            raise ControlRefusal("invalid_witness", "barrier_installed must be a boolean")
        refs = self.decision_refs
        if type(refs) is not tuple or not refs or list(refs) != sorted(set(refs)):
            raise ControlRefusal(
                "invalid_witness", "decision_refs are sorted, unique and not empty"
            )
        for ref in refs:
            _text("decision_ref", ref)

    def to_json(self) -> dict[str, Any]:
        return {
            "scope_id": self.scope_id,
            "policy_epoch": self.policy_epoch,
            "control_basis_ref": self.control_basis_ref,
            "review_at": format_time(self.review_at),
            "barrier_installed": self.barrier_installed,
            "decision_refs": [*self.decision_refs],
        }


def citation_problems(
    conn: Connection, definition: ScopeDefinition, now: datetime, *, recorded_after: datetime
) -> list[str]:
    """The decisions ``definition`` cites that are not current decisions at ``now`` recorded
    strictly after ``recorded_after`` (module docstring; empty: every one is)."""
    _aware("now", now)
    _aware("recorded_after", recorded_after)
    return [
        ref
        for ref in definition.decision_refs
        if conn.execute(
            _CITED.encode(), (ref, recorded_after, now, now, now, ref, recorded_after)
        ).fetchone()
        is None
    ]


def kept_scope_data(
    conn: Connection, scope_id: str, *, ledger_id: str
) -> tuple[list[str], list[str]]:
    """What makes ``scope_id`` more than control-only (module docstring): ``(held, unreadable)``.
    ``held`` names each non-initial high-water mark (``knowledge_high_water``,
    ``publication_high_water``) and each ``schema.table.column`` with a row for the scope that is
    not control-plane state (``CONTROL_PLANE_COLUMNS``, or a ``LEDGER_ROWS`` row of the root job
    of the controller's own root budget ledger ``ledger_id``); ``unreadable`` each such column
    the caller may not read, whose table's row security applies to the caller (some rows may be
    hidden) or whose type holds no scope ID, and the four G4 columns when the caller may not read
    every ``LEDGER_COLUMNS`` column or row security applies to a ``LEDGER_TABLES`` table:
    absence unproven, fail closed. A missing control row is unreadable (ADR-119 §§2, 7;
    ADR-120 §§1, 7; ADR-121 §§1, 3)."""
    _text("ledger_id", ledger_id)
    marks = conn.execute(
        b"SELECT knowledge_high_water, publication_high_water FROM g2_contract.control_scope"
        b" WHERE scope_id=%s",
        (scope_id,),
    ).fetchone()
    if marks is None:
        return [], ["g2_contract.control_scope.scope_id"]
    marks_named = zip(("knowledge_high_water", "publication_high_water"), marks, strict=True)
    held = [name for name, value in marks_named if value != 0]
    unreadable: list[str] = []
    ledger_readable = conn.execute(_LEDGER_READABLE.encode(), _LEDGER_READABLE_PARAMS).fetchone()
    for schema, table, column, readable in conn.execute(_SCOPE_COLUMNS.encode()).fetchall():
        key = (schema, table, column)
        if key in CONTROL_PLANE_COLUMNS:
            continue
        name = f"{schema}.{table}.{column}"
        own = LEDGER_ROWS.get(key)
        if readable is not True or (
            own is not None and (ledger_readable is None or ledger_readable[0] is not True)
        ):
            unreadable.append(name)
            continue
        query = sql.SQL("SELECT EXISTS (SELECT 1 FROM {}.{} t WHERE t.{} = %(scope)s").format(
            sql.Identifier(schema), sql.Identifier(table), sql.Identifier(column)
        )
        if own is not None:  # the controller's own root job's rows are not data
            query += sql.SQL(" AND NOT coalesce((" + own + "), false)")
        found = conn.execute(
            query + sql.SQL(")"), {"scope": scope_id, "ledger": ledger_id}
        ).fetchone()
        if found is None or found[0] is not False:
            held.append(name)
    return held, unreadable


def require_control_only(conn: Connection, scope_id: str, *, ledger_id: str) -> None:
    """Refuse unless the kept ``scope_id`` is control-only (``kept_scope_data``, with the
    controller's own root budget ledger ``ledger_id``): ``kept_scope_unverifiable`` when a
    scope-keyed column cannot be read, else ``kept_scope_holds_data`` when it holds data."""
    held, unreadable = kept_scope_data(conn, scope_id, ledger_id=ledger_id)
    if unreadable:
        raise ControlRefusal(
            "kept_scope_unverifiable",
            f"scope {scope_id}: cannot prove control-only: {', '.join(unreadable)}",
        )
    if held:
        raise ControlRefusal(
            "kept_scope_holds_data", f"scope {scope_id} holds data: {', '.join(held)}"
        )


def readmission_manifest(
    deployment_id: str,
    incarnation: str,
    scope_ids: tuple[str, ...],
    *,
    old_incarnation: str,
    retired: tuple[str, ...],
    definitions: tuple[ScopeDefinition, ...],
    kept: tuple[str, ...] = (),
) -> bytes:
    """An RB7 deployment's coverage manifest (module docstring; engine codec bytes)."""
    body: JsonValue = {
        "deployment_id": deployment_id,
        "incarnation": incarnation,
        "scope_ids": [*scope_ids],
        "readmission": {
            "old_incarnation": old_incarnation,
            "retired_scope_ids": [*retired],
            "kept_scope_ids": [*kept],
            "lost": [*HISTORY_LOSS],
            "definitions": [d.to_json() for d in definitions],
        },
    }
    return encode(body)


@dataclass(frozen=True, slots=True)
class Readmission:
    """What a completed RB7 recorded: the retired incarnation and the scopes *this* RB7 retired
    (its own retirement records), the scopes it admitted and kept (rebaselined), each from the
    ready head its finalize recorded, the manifest digest every new head names and the loss the
    manifest states (``HISTORY_LOSS``: the constant every RB7 manifest carries; the manifest
    bytes themselves are not stored, ADR-117 §6)."""

    deployment_id: str
    old_incarnation: str
    new_incarnation: str
    retired: tuple[str, ...]
    admitted: tuple[str, ...]
    manifest_digest: str
    evidence_id: str
    kept: tuple[str, ...] = ()
    lost: tuple[str, ...] = HISTORY_LOSS


def readmitted_scope_id(kind: str, deployment_id: str, incarnation: str, scope_id: str) -> str:
    """The document of the ready head with which an RB7 admitted or kept ``scope_id``."""
    return scoped_ref(kind, deployment_id, incarnation, scope_id)


def readmission_record(conn: Connection, deployment_id: str) -> Readmission | None:
    """The RB7 that readmitted the deployment's active incarnation, or ``None``. ``retired`` are
    the scopes whose retirement records carry that RB7's own request fingerprint (an earlier,
    aborted RB7's retirements are its own records, never this one's); ``admitted`` and ``kept``
    are the scopes whose ready heads its finalize recorded on the new incarnation under its
    manifest (immutable documents: a later mutation that rewrites a mirror changes neither).
    Only tenantless G5 evidence is read (ADR-120 §5)."""
    row = conn.execute(
        b"SELECT i.active_incarnation, d.document_id, d.body->>'snapshot_digest',"
        b" d.body->>'request_fingerprint',"
        b" (SELECT c.body->>'old_incarnation' FROM j1_contract.document c"
        b"  WHERE c.record_type = 'G5.ControlMutation' AND c.tenant_id IS NULL"
        b"  AND c.body->>'scope_id' = %s"
        b"  AND c.body->>'operation' = 'recover_incarnation'"
        b"  AND c.body->>'fingerprint' = d.body->>'request_fingerprint')"
        b" FROM j1_contract.recovery_incarnation i JOIN j1_contract.document d"
        b" ON d.record_type = 'G5.WitnessEnvelope' AND d.tenant_id IS NULL"
        b" AND d.body->>'scope_id' = %s"
        b" AND d.body->>'deployment_id' = i.deployment_id"
        b" AND d.body->>'incarnation' = i.active_incarnation AND d.body->>'phase' = 'ready'"
        b" AND starts_with(d.document_id, 'readmission:')"
        b" WHERE i.deployment_id = %s",
        (DEPLOYMENT_SCOPE, DEPLOYMENT_SCOPE, deployment_id),
    ).fetchone()
    if row is None or row[4] is None:
        return None
    new, evidence, digest, fingerprint, old = row
    retired = conn.execute(
        (
            "SELECT s FROM (SELECT DISTINCT r.body->>'scope_id' AS s FROM j1_contract.document r"
            " WHERE r.record_type = 'G5.WitnessEnvelope' AND r.tenant_id IS NULL"
            f" AND starts_with(r.document_id, '{RETIRED_KIND}:') AND r.body->>'phase' = 'blocked'"
            " AND r.body->>'deployment_id' = %s AND r.body->>'request_fingerprint' = %s) x"
            ' ORDER BY s COLLATE "C"'
        ).encode(),
        (deployment_id, fingerprint),
    ).fetchall()

    def recorded(kind: str) -> tuple[str, ...]:
        rows = conn.execute(
            (
                "SELECT r.body->>'scope_id' FROM j1_contract.document r"
                " WHERE r.record_type = 'G5.WitnessEnvelope' AND r.tenant_id IS NULL"
                f" AND starts_with(r.document_id, '{kind}:') AND r.body->>'phase' = 'ready'"
                " AND r.body->>'deployment_id' = %s AND r.body->>'incarnation' = %s"
                " AND r.body->>'coverage_manifest_digest' = %s"
                " ORDER BY r.body->>'scope_id' COLLATE \"C\""
            ).encode(),
            (deployment_id, new, digest),
        ).fetchall()
        return tuple(r[0] for r in rows)

    return Readmission(
        deployment_id, old, new, tuple(r[0] for r in retired), recorded(ADMITTED_KIND), digest,
        evidence, recorded(KEPT_KIND),
    )  # fmt: skip


__all__ = [
    "ABSENT_SNAPSHOT",
    "ADMITTED_KIND",
    "CITED_TYPES",
    "CONTROL_PLANE_COLUMNS",
    "HISTORY_LOSS",
    "KEPT_KIND",
    "LEDGER_ROWS",
    "POLICY_EPOCH_LIMIT",
    "POLICY_EPOCH_STEP",
    "READMISSION_KIND",
    "RETIRED_KIND",
    "Readmission",
    "ScopeDefinition",
    "citation_problems",
    "kept_scope_data",
    "readmission_manifest",
    "readmission_record",
    "readmitted_scope_id",
    "require_control_only",
    "retired_sql",
    "retirement_document_id",
    "scope_retired",
]
