"""The rows of the four repair tables: every statement that reads or writes them (ADR-301).

A run has no tenant column and these tables have no row security. Whose a run is, its job says: each
statement joins ``j1_contract.job`` by the run's job and root and asks for the tenant and the
scope. A run of anybody else is ``absent``, like one that never was.

What is read is compared before it is believed: each column with the stored body, the body with its
schema, and the last transition with its own sealed artifact. Rows that disagree are refused
(``repair_rows_differ``), never repaired and never answered in part.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from types import MappingProxyType
from typing import Any, Final

import psycopg

from engine.canonical_commits import CommitRefusal, GroupView, read_group
from engine.causal_lineage import ASSERTION, Node
from engine.codec import VersionRef, encode
from engine.execution import CurrentContext

from .containment import CONTAINMENT_KIND
from .obligations import Key, key_of, require_action
from .plans import PLAN_KIND, TRANSITION_KIND, NewPlan, Plan, checked_plan, digest_of
from .records import (
    ACTIONS_MAX,
    OUTBOXES_MAX,
    Completion,
    Connection,
    Doc,
    RunView,
    Transition,
    conforming,
    reference,
    refuse,
    require,
)
from .transitions import NORMAL

Action = tuple[str, str, str]  # the run, layer and ID of a declared action
OPERATION: Final = "repair"
CHANGE_OPERATION: Final = "canonical_change"
# The one kind of receipt that each way without an accepted group rests on.
RECEIPT_KINDS: Final[Mapping[str, Completion]] = MappingProxyType(
    {"ControlReceipt": "control_only", "ComparisonReceipt": "no_change"}
)
_COLUMNS: Final = (
    "body", "state_revision", "last_transition_revision", "job_id", "root_ledger_id", "plan_scope",
    "plan_kind", "plan_id", "plan_version", "effect_key", "fingerprint", "state", "containment",
    "frontier_ref", "processed_count", "remaining_count", "commit_scope", "commit_sequence",
    "commit_group_id", "commit_vector", "completion_kind", "completion_receipt_ref",
    "control_receipt_ref", "barrier_ref", "owner_ref", "next_action",
)  # fmt: skip
_JSON: Final = frozenset({"body", "frontier_ref", "commit_vector", "completion_receipt_ref",
                          "control_receipt_ref", "barrier_ref"})  # fmt: skip
_MINE: Final = (
    " JOIN j1_contract.job j ON j.job_id = r.job_id AND j.root_ledger_id = r.root_ledger_id"
    " WHERE j.tenant_id = %s AND j.scope_id = %s AND r.plan_scope = %s"
)
_RUN: Final = (
    "SELECT r.run_id, " + ", ".join(f"r.{c}" for c in _COLUMNS) + " FROM engine_p2.repair_run r"
    + _MINE
)  # fmt: skip


def jsonb(value: Any) -> str:
    return encode(value).decode("utf-8")


def _rows(conn: Connection, query: str, *params: object) -> list[tuple[Any, ...]]:
    return conn.execute(query.encode(), params).fetchall()


def _one(conn: Connection, query: str, *params: object) -> tuple[Any, ...] | None:
    return conn.execute(query.encode(), params).fetchone()


def clock(conn: Connection) -> datetime:
    row = _one(conn, "SELECT clock_timestamp()")
    if row is None:
        raise refuse("clock_unavailable", "unavailable")
    now: datetime = row[0]
    return now


def _differ(what: str) -> Exception:
    return refuse("repair_rows_differ", "unavailable", what)


def _stored[T](what: str, read: Callable[..., T], *given: Any) -> T:
    """What ``read`` makes of stored content. What the schema or a rule of ours refuses there was
    damaged, because nothing of the kind was ever written: it is nothing that the caller said."""
    try:
        return read(*given)
    except CommitRefusal as refusal:
        if refusal.disposition != "invalid":
            raise
        raise _differ(what) from None


# --- a run and its transitions ----------------------------------------------------------------


def columns_of(
    body: Doc, *, job_id: str, scope_id: str, group_id: str | None, control: Doc | None
) -> dict[str, Any]:
    """The columns of a run whose D202 body is ``body``: used to write them and to compare them."""
    plan, commit = body["plan_ref"], body["commit"]
    return {
        "body": body, "state_revision": body["state_revision"],
        "last_transition_revision": body["state_revision"], "job_id": job_id,
        "root_ledger_id": body["root_budget_id"], "plan_scope": scope_id,
        "plan_kind": plan["kind"], "plan_id": plan["id"], "plan_version": plan["version"],
        "effect_key": body["effect_key"], "fingerprint": body["request_fingerprint"],
        "state": body["state"], "containment": body["containment"],
        "frontier_ref": body["frontier_ref"], "processed_count": body["processed_effect_count"],
        "remaining_count": body["remaining_effect_count"],
        "commit_scope": None if commit is None else commit["scope_id"],
        "commit_sequence": None if commit is None else commit["sequence"],
        "commit_group_id": group_id, "commit_vector": body["commit_vector"],
        "completion_kind": body["completion_kind"],
        "completion_receipt_ref": body["completion_receipt_ref"], "control_receipt_ref": control,
        "barrier_ref": body["barrier_ref"], "owner_ref": body["owner"],
        "next_action": body["next_action"],
    }  # fmt: skip


def _values(columns: Mapping[str, Any]) -> list[Any]:
    return [jsonb(v) if name in _JSON and v is not None else v for name, v in columns.items()]


def _slots(columns: Mapping[str, Any]) -> list[str]:
    return ["%s::jsonb" if name in _JSON else "%s" for name in columns]


def insert_run(conn: Connection, run_id: str, columns: Mapping[str, Any]) -> None:
    names, slots = ", ".join(columns), ", ".join(_slots(columns))
    conn.execute(
        f"INSERT INTO engine_p2.repair_run (run_id, {names}) VALUES (%s, {slots})".encode(),
        [run_id, *_values(columns)],
    )


def update_run(
    conn: Connection, run_id: str, expected: int, columns: Mapping[str, Any]
) -> None:  # fmt: skip
    """Compare and set: only the run at exactly ``expected`` moves on."""
    setting = ", ".join(f"{n} = {s}" for n, s in zip(columns, _slots(columns), strict=True))
    moved = conn.execute(
        f"UPDATE engine_p2.repair_run SET {setting} WHERE run_id = %s"
        " AND state_revision = %s".encode(),
        [*_values(columns), run_id, expected],
    ).rowcount
    require(moved == 1, "repair_revision_stale", "stale", run_id)


def touch_run(conn: Connection, run_id: str, expected: int) -> None:
    """Write the run's row as it is: an action changed, so a transaction that read the run and its
    actions before this one commits cannot write the run any more."""
    touched = conn.execute(
        b"UPDATE engine_p2.repair_run SET state_revision = state_revision WHERE run_id = %s"
        b" AND state_revision = %s",
        (run_id, expected),
    ).rowcount
    require(touched == 1, "repair_revision_stale", "stale", run_id)


def reserve_effect(
    conn: Connection, scope_id: str, body: Doc, now: datetime
) -> None:  # fmt: skip
    """The permanent reservation of the run's effect under its root, its subject the plan."""
    plan = body["plan_ref"]
    conn.execute(
        b"INSERT INTO engine_p2.operation_effect (root_ledger_id, operation_kind, effect_key,"
        b" fingerprint, subject_scope, subject_kind, subject_id, subject_version, recorded_at)"
        b" VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
        (body["root_budget_id"], OPERATION, body["effect_key"], body["request_fingerprint"],
         scope_id, plan["kind"], plan["id"], plan["version"], now),
    )  # fmt: skip


def reserved_effect(conn: Connection, root_id: str, effect_key: str) -> str | None:
    """The fingerprint that the key is reserved for as a repair, if it is."""
    row = _one(
        conn,
        "SELECT fingerprint FROM engine_p2.operation_effect WHERE root_ledger_id = %s"
        " AND operation_kind = %s AND effect_key = %s",
        root_id, OPERATION, effect_key,
    )  # fmt: skip
    return None if row is None else str(row[0])


def end_effect(
    conn: Connection, root_id: str, effect_key: str, outcome: str, ref: Doc, now: datetime
) -> None:
    """What became of a repair's effect, once and for ever, with the exact record that shows it."""
    conn.execute(
        b"INSERT INTO engine_p2.operation_effect_outcome (root_ledger_id, operation_kind,"
        b" effect_key, outcome_id, outcome_ref, recorded_at)"
        b" VALUES (%s, %s, %s, %s, %s::jsonb, %s)",
        (root_id, OPERATION, effect_key, outcome, jsonb(ref), now),
    )


def append_transition(
    conn: Connection, scope_id: str, body: Doc, now: datetime
) -> None:  # fmt: skip
    ref = reference(body["artifact"])
    conn.execute(
        b"INSERT INTO engine_p2.repair_transition (run_id, revision, transition_scope,"
        b" transition_kind, transition_id, transition_version, root_ledger_id, operation_kind,"
        b" effect_key, fingerprint, body, from_state, to_state, fence, evidence_refs, recorded_at)"
        b" VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb, %s, %s, %s, %s::jsonb, %s)",
        (body["run_id"], body["revision"], scope_id, ref.kind, ref.id, ref.version,
         body["root_budget_id"], OPERATION, body["effect_key"], body["request_fingerprint"],
         jsonb(body), body["from_state"], body["to_state"], body["fence"],
         jsonb(body["evidence_refs"]), now),
    )  # fmt: skip


_TRANSITION: Final = (
    "SELECT t.revision, t.root_ledger_id, t.effect_key, t.fingerprint, t.body, t.from_state,"
    " t.to_state, t.fence, t.evidence_refs, t.recorded_at, v.body, v.digest"
    " FROM engine_p2.repair_transition t JOIN engine_p2.artifact_version v"
    " ON v.scope_id = t.transition_scope AND v.kind = t.transition_kind"
    " AND v.artifact_id = t.transition_id AND v.version = t.transition_version"
    " WHERE t.run_id = %s"
)


def _transition(run_id: str, row: tuple[Any, ...]) -> Transition:
    revision, root, key, fingerprint, body, before, after, fence, evidence, at, kept, digest = row
    try:
        sound = (
            body == kept and body["artifact"]["digest"] == digest == digest_of(body)
            and body["artifact"]["kind"] == TRANSITION_KIND and evidence == body["evidence_refs"]
            and (run_id, revision, root, key, fingerprint, before, after, fence) == tuple(
                body[m] for m in ("run_id", "revision", "root_budget_id", "effect_key",
                                  "request_fingerprint", "from_state", "to_state", "fence"))
        )  # fmt: skip
    except (KeyError, TypeError):
        sound = False
    if not sound:
        raise _differ(f"transition {revision}")
    kept_as = _stored("transition", conforming, body, TRANSITION_KIND, "repair_rows_differ")
    return Transition(kept_as, at)


# The writer puts the receipt of a control-only or unchanged repair first in this one transition.
_DECIDING: Final = " AND t.from_state = 'ready' AND t.to_state = 'propagating' LIMIT 1"


def _view(conn: Connection, row: tuple[Any, ...]) -> RunView:
    run_id, *values = row
    held = dict(zip(_COLUMNS, values, strict=True))
    body = _stored("run", conforming, held["body"], "RepairRun", "repair_rows_differ")
    stated = columns_of(
        body,
        job_id=held["job_id"],
        scope_id=held["plan_scope"],
        group_id=held["commit_group_id"],
        control=held["control_receipt_ref"],
    )
    paired = (held["commit_group_id"] is None) == (body["commit_group_receipt_ref"] is None)
    if stated != held or body["run_id"] != run_id or not paired:
        raise _differ("run")
    found = _one(conn, _TRANSITION + " AND t.revision = %s", run_id, body["state_revision"])
    if found is None:
        raise _differ("no last transition")
    last = _transition(run_id, found)
    pairs = {"artifact": "last_transition_ref", "to_state": "state", "plan_ref": "plan_ref",
             "effect_key": "effect_key", "request_fingerprint": "request_fingerprint",
             "supersedes_effect_key": "supersedes_effect_key",
             "actual_at": "last_transition_at"}  # fmt: skip
    same = all(last.body[theirs] == body[ours] for theirs, ours in pairs.items())
    if not same:
        raise _differ("last transition")
    view = RunView(body, held["plan_scope"], held["job_id"], held["commit_group_id"], last)
    stated = held["control_receipt_ref"]
    first = None
    if body["commit_group_receipt_ref"] is not None:
        view = replace(view, decided="semantic_commit", receipt=body["commit_group_receipt_ref"])
    elif body["state"] not in NORMAL or body["state"] in ("propagating", "completed"):
        first = _one(conn, _TRANSITION + _DECIDING, run_id)
    if first is None:  # accepted, or not decided: there is no such receipt
        if stated is not None:
            raise _differ("receipt")
        return view
    receipt = _transition(run_id, first).evidence[0]
    decided = RECEIPT_KINDS.get(str(receipt.get("kind")))
    if decided is None or stated != (receipt if decided == "control_only" else None):
        raise _differ("receipt")
    if body["completion_kind"] not in (None, decided):
        raise _differ("completion")
    return replace(view, decided=decided, receipt=receipt)


def read_run(
    conn: Connection, context: CurrentContext, run_id: str, *, lock: str = ""
) -> RunView | None:
    """The caller's run, or ``None``. ``lock``: the row lock to hold it under."""
    scope = context.scope_id
    row = _one(conn, f"{_RUN} AND r.run_id = %s{lock}", context.tenant_id, scope, scope, run_id)
    return None if row is None else _view(conn, row)


LOCKED: Final = " FOR UPDATE OF r"
SHARED: Final = " FOR SHARE OF r"


def find_run(
    conn: Connection, context: CurrentContext, root_id: str, effect_key: str
) -> tuple[str, int] | None:
    """The caller's run that reserved ``effect_key`` as a repair under ``root_id``, and the first
    revision that has it. A key that was superseded since is still its run's."""
    scope = context.scope_id
    row = _one(
        conn,
        "SELECT t.run_id, min(t.revision) FROM engine_p2.repair_transition t"
        " JOIN engine_p2.repair_run r ON r.run_id = t.run_id" + _MINE
        + " AND t.root_ledger_id = %s AND t.operation_kind = %s AND t.effect_key = %s"
        " GROUP BY t.run_id",
        context.tenant_id, scope, scope, root_id, OPERATION, effect_key,
    )  # fmt: skip
    return None if row is None else (str(row[0]), int(row[1]))


def list_runs(
    conn: Connection, context: CurrentContext, after: str | None, limit: int
) -> tuple[list[RunView], bool]:
    """The caller's runs by ID, after the run ``after``; and whether more follow."""
    scope = context.scope_id
    rows = _rows(
        conn,
        _RUN + ' AND (%s::text IS NULL OR r.run_id COLLATE "C" > %s) ORDER BY r.run_id COLLATE "C"'
        " LIMIT %s",
        context.tenant_id, scope, scope, after, after, limit + 1,
    )  # fmt: skip
    return [_view(conn, row) for row in rows[:limit]], len(rows) > limit


def run_names(conn: Connection, context: CurrentContext, only: str | None, most: int) -> list[str]:
    scope = context.scope_id
    rows = _rows(
        conn,
        "SELECT r.run_id FROM engine_p2.repair_run r" + _MINE + " AND (%s::text IS NULL OR %s IN"
        ' (r.run_id, r.state, r.plan_id, r.effect_key)) ORDER BY r.run_id COLLATE "C" LIMIT %s',
        context.tenant_id, scope, scope, only, only, most,
    )  # fmt: skip
    return [str(row[0]) for row in rows]


def read_transitions(
    conn: Connection, run: RunView, after: int, limit: int
) -> tuple[tuple[Transition, ...], bool]:
    """The transitions of a run that follow revision ``after`` (-1: from its first), without a
    gap, and whether more follow."""
    rows = _rows(conn, _TRANSITION + " AND t.revision >= %s ORDER BY t.revision LIMIT %s",
                 run.run_id, max(after, 0), limit + (after >= 0))  # fmt: skip
    found = [_transition(run.run_id, row) for row in rows]
    before = None if after < 0 else found[0] if found else None
    listed = found if after < 0 else found[1:]
    for n, one in enumerate(listed, after + 1):
        prior = (None, None) if before is None else (before.revision, before.to_state)
        stated = (one.body["expected_prior_revision"], one.body["from_state"])
        if one.revision != n or stated != prior:
            raise _differ(f"transition {n}")
        before = one
    end = after + len(listed)
    if len(listed) != min(limit, run.revision - after):
        raise _differ("history")
    return tuple(listed), end < run.revision


def named_changes(conn: Connection, run_id: str) -> list[dict[str, Any]]:
    """What each step to ``ready`` of the run put first in its evidence, latest first."""
    rows = _rows(
        conn,
        "SELECT t.evidence_refs -> 0 FROM engine_p2.repair_transition t WHERE t.run_id = %s"
        " AND t.to_state = 'ready' ORDER BY t.revision DESC",
        run_id,
    )  # fmt: skip
    return [row[0] for row in rows]


def _exists(conn: Connection, query: str, *params: object) -> bool:
    row = _one(conn, f"SELECT EXISTS ({query})", *params)
    return row is None or row[0] is not False


def accepted_changes(conn: Connection, root_id: str, changes: Sequence[Doc]) -> bool:
    """Whether any of these changes, its effect key with its fingerprint, was accepted under the
    root."""
    return _exists(
        conn,
        "SELECT FROM engine_p2.commit_group g JOIN unnest(%s::text[], %s::text[])"
        " AS n(effect_key, fingerprint) ON g.effect_key = n.effect_key"
        " AND g.fingerprint = n.fingerprint WHERE g.root_ledger_id = %s AND g.operation_kind = %s",
        [str(c["id"]) for c in changes], [str(c["digest"]) for c in changes], root_id,
        CHANGE_OPERATION,
    )  # fmt: skip


def key_accepted(conn: Connection, root_id: str, effect_key: str) -> bool:
    """Whether a canonical change of this key, whatever its content, was accepted under the root."""
    return _exists(
        conn,
        "SELECT FROM engine_p2.commit_group g WHERE g.root_ledger_id = %s"
        " AND g.operation_kind = %s AND g.effect_key = %s",
        root_id, CHANGE_OPERATION, effect_key,
    )  # fmt: skip


def named_elsewhere(conn: Connection, root_id: str, run_id: str, change: VersionRef) -> bool:
    """Whether another run under the root was ever ready with a change of this key."""
    return _exists(
        conn,
        "SELECT FROM engine_p2.repair_transition t WHERE t.root_ledger_id = %s AND t.run_id <> %s"
        " AND t.to_state = 'ready' AND t.evidence_refs -> 0 ->> 'kind' = %s"
        " AND t.evidence_refs -> 0 ->> 'id' = %s",
        root_id, run_id, change.kind, change.id,
    )  # fmt: skip


def recorded_elsewhere(conn: Connection, run_id: str, group_id: str) -> bool:
    """Whether another run has recorded the accepted group as its own."""
    return _exists(
        conn,
        "SELECT FROM engine_p2.repair_run r WHERE r.commit_group_id = %s AND r.run_id <> %s",
        group_id, run_id,
    )  # fmt: skip


def group_content(conn: Connection, root_id: str, group_id: str) -> tuple[str, str] | None:
    """The effect key and fingerprint that the group accepted under the root."""
    row = _one(
        conn,
        "SELECT g.effect_key, g.fingerprint FROM engine_p2.commit_group g WHERE g.group_id = %s"
        " AND g.root_ledger_id = %s AND g.operation_kind = %s",
        group_id, root_id, CHANGE_OPERATION,
    )  # fmt: skip
    return None if row is None else (str(row[0]), str(row[1]))


def group_nodes(conn: Connection, group_id: str) -> frozenset[Node]:
    """What exactly this group accepted: its assertions and its artifacts, as the dependency graph
    names them."""
    rows = _rows(
        conn,
        "SELECT %s::text, v.assertion_id, v.version FROM engine_p2.commit_group_member m"
        " JOIN engine_p2.assertion_version v ON v.scope_id = m.scope_id"
        " AND v.known_from = m.knowledge_sequence WHERE m.group_id = %s"
        " UNION ALL SELECT t.kind, t.artifact_id, t.version FROM engine_p2.commit_group_member m"
        " JOIN engine_p2.accepted_artifact t ON t.scope_id = m.scope_id"
        " AND t.knowledge_sequence = m.knowledge_sequence WHERE m.group_id = %s",
        ASSERTION, group_id, group_id,
    )  # fmt: skip
    return frozenset((str(kind), str(name), str(version)) for kind, name, version in rows)


def accepted_by(conn: Connection, group_id: str) -> frozenset[Node]:
    """As ``group_nodes``, with the native identities and observations that the group registered."""
    rows = _rows(
        conn,
        "SELECT 'D201.SourceRecordHandleV2'::text, h.source_record_id"
        " FROM engine_p2.commit_group_member m JOIN engine_p2.native_handle_v2 h"
        " ON h.scope_id = m.scope_id AND h.created_sequence = m.knowledge_sequence"
        " WHERE m.group_id = %s"
        " UNION ALL SELECT 'C201.NativeObservationV2', a.observation_id"
        " FROM engine_p2.commit_group_member m JOIN engine_p2.native_handle_attachment a"
        " ON a.scope_id = m.scope_id AND a.accepted_sequence = m.knowledge_sequence"
        " WHERE m.group_id = %s",
        group_id, group_id,
    )  # fmt: skip
    return group_nodes(conn, group_id) | {(str(kind), str(name), "") for kind, name in rows}


def hold_scopes(conn: Connection, context: CurrentContext) -> None:
    """Keep the acting scope, and every scope in which the tenant has an accepted group, as they
    are until the caller's transaction ends: an acceptance moves its scopes' rows. In the one
    ascending order in which every owner takes them."""
    conn.execute(
        b"SELECT c.scope_id FROM g2_contract.control_scope c WHERE c.scope_id = %s"
        b" OR c.scope_id IN (SELECT m.scope_id FROM engine_p2.commit_group_member m"
        b" JOIN j1_contract.job j ON j.job_id = m.job_id WHERE j.tenant_id = %s)"
        b' ORDER BY c.scope_id COLLATE "C" FOR SHARE OF c',
        (context.scope_id, context.tenant_id),
    ).fetchall()


def take_scopes(conn: Connection, scopes: Collection[str]) -> None:
    """Take the scopes that an acceptance is about to move, in the same order."""
    conn.execute(
        b"SELECT c.scope_id FROM g2_contract.control_scope c WHERE c.scope_id = ANY(%s)"
        b' ORDER BY c.scope_id COLLATE "C" FOR UPDATE OF c',
        (sorted(scopes),),
    ).fetchall()


# --- plans, actions, outboxes, groups ---------------------------------------------------------


def read_plan(conn: Connection, scope_id: str, ref: VersionRef) -> Plan:
    """The run's plan and its containment, read whole and judged again."""
    return _stored("plan", _plan, conn, scope_id, ref)


def _plan(conn: Connection, scope_id: str, ref: VersionRef) -> Plan:

    def body(kind: str, name: str, version: str) -> Doc:
        row = _one(
            conn,
            "SELECT body, digest FROM engine_p2.artifact_version WHERE scope_id = %s AND kind = %s"
            " AND artifact_id = %s AND version = %s",
            scope_id, kind, name, version,
        )  # fmt: skip
        if row is None or not isinstance(row[0], dict):
            raise _differ(f"no {kind}")
        if reference(row[0].get("artifact"), "repair_rows_differ").digest != row[1]:
            raise _differ(kind)
        return row[0]

    plan = body(PLAN_KIND, ref.id, ref.version)
    named = reference(plan.get("affected_scope_ref"), "repair_rows_differ")
    found = checked_plan(NewPlan(plan, body(named.kind, named.id, named.version)))
    if found.ref != ref:
        raise _differ("plan")
    return found


def read_actions(conn: Connection, run_id: str) -> dict[Key, dict[str, Any]]:
    rows = _rows(
        conn,
        "SELECT layer, action_id, state, body FROM engine_p2.repair_action WHERE run_id = %s"
        ' ORDER BY layer, action_id COLLATE "C" LIMIT %s',
        run_id, ACTIONS_MAX + 1,
    )  # fmt: skip
    if len(rows) > ACTIONS_MAX:
        raise _differ("too many actions")
    found = {}
    for layer, action_id, state, body in rows:
        action = _stored(f"action {layer} {action_id}", require_action, body)
        if (*key_of(action), action["state"]) != (layer, action_id, state):
            raise _differ(f"action {layer} {action_id}")
        found[layer, action_id] = action
    return found


def action_names(
    conn: Connection, context: CurrentContext, only: str | None, run_id: str | None, most: int
) -> list[Action]:
    scope = context.scope_id
    rows = _rows(
        conn,
        "SELECT a.run_id, a.layer, a.action_id FROM engine_p2.repair_action a"
        " JOIN engine_p2.repair_run r ON r.run_id = a.run_id" + _MINE
        + " AND (%s::text IS NULL OR r.run_id = %s)"
        " AND (%s::text IS NULL OR %s IN (a.run_id, a.layer, a.state))"
        ' ORDER BY a.run_id COLLATE "C", a.layer COLLATE "C", a.action_id COLLATE "C" LIMIT %s',
        context.tenant_id, scope, scope, run_id, run_id, only, only, most,
    )  # fmt: skip
    return [(str(run), str(layer), str(name)) for run, layer, name in rows]


def read_named_actions(
    conn: Connection, context: CurrentContext, names: Sequence[Action]
) -> dict[Action, Doc | None]:
    """The rows that are there, each judged alone: one that contradicts itself is ``None``."""
    scope = context.scope_id
    rows = _rows(
        conn,
        "SELECT a.run_id, a.layer, a.action_id, a.state, a.body FROM engine_p2.repair_action a"
        " JOIN unnest(%s::text[], %s::text[], %s::text[]) AS n (run_id, layer, action_id)"
        " ON n.run_id = a.run_id AND n.layer = a.layer AND n.action_id = a.action_id"
        " JOIN engine_p2.repair_run r ON r.run_id = a.run_id" + _MINE,
        *([name[n] for name in names] for n in range(3)), context.tenant_id, scope, scope,
    )  # fmt: skip
    found: dict[Action, Doc | None] = {}
    for run_id, layer, action_id, state, body in rows:
        try:
            action = require_action(body)
            sound = (*key_of(action), action["state"]) == (layer, action_id, state)
        except CommitRefusal:
            sound = False
        found[str(run_id), str(layer), str(action_id)] = action if sound else None
    return found


def open_triggers(conn: Connection, tenant_id: str, but: str, most: int) -> list[Any]:
    """What each open run of the tenant but the run ``but`` repairs, in all its scopes
    (``holds``), ``most`` at the most."""
    rows = _rows(
        conn,
        "SELECT p.body -> 'trigger_ref' FROM engine_p2.repair_run r JOIN j1_contract.job j"
        " ON j.job_id = r.job_id AND j.root_ledger_id = r.root_ledger_id"
        " LEFT JOIN engine_p2.artifact_version p ON p.scope_id = r.plan_scope"
        " AND p.kind = r.plan_kind AND p.artifact_id = r.plan_id AND p.version = r.plan_version"
        " WHERE j.tenant_id = %s AND r.run_id <> %s"
        " AND r.state NOT IN ('completed', 'cancelled') LIMIT %s",
        tenant_id, but, most,
    )  # fmt: skip
    return [row[0] for row in rows]


def planned_containment(conn: Connection, context: CurrentContext, ref: VersionRef) -> Doc | None:
    """The containment record ``ref``, if a run of the caller's is planned with it now."""
    scope = context.scope_id
    row = _one(
        conn,
        "SELECT c.body FROM engine_p2.repair_run r JOIN engine_p2.artifact_version p"
        " ON p.scope_id = r.plan_scope AND p.kind = r.plan_kind AND p.artifact_id = r.plan_id"
        " AND p.version = r.plan_version JOIN engine_p2.artifact_version c"
        " ON c.scope_id = r.plan_scope AND c.kind = p.body -> 'affected_scope_ref' ->> 'kind'"
        " AND c.artifact_id = p.body -> 'affected_scope_ref' ->> 'id'"
        " AND c.version = p.body -> 'affected_scope_ref' ->> 'version'" + _MINE
        + " AND c.kind = %s AND c.artifact_id = %s AND c.version = %s AND c.digest = %s LIMIT 1",
        context.tenant_id, scope, scope, CONTAINMENT_KIND, ref.id, ref.version, ref.digest,
    )  # fmt: skip
    return None if row is None or not isinstance(row[0], dict) else row[0]


def write_action(conn: Connection, run_id: str, action: Doc) -> None:
    layer, action_id = key_of(action)
    conn.execute(
        b"INSERT INTO engine_p2.repair_action (run_id, layer, action_id, body, state)"
        b" VALUES (%s, %s, %s, %s::jsonb, %s) ON CONFLICT (run_id, layer, action_id)"
        b" DO UPDATE SET body = EXCLUDED.body, state = EXCLUDED.state",
        (run_id, layer, action_id, jsonb(action), action["state"]),
    )


def write_outboxes(conn: Connection, run_id: str, outbox_ids: Sequence[str]) -> None:
    conn.execute(
        b"INSERT INTO engine_p2.repair_outbox (run_id, outbox_id)"
        b" SELECT %s, o FROM unnest(%s::text[]) AS o",
        (run_id, list(outbox_ids)),
    )


def read_outboxes(conn: Connection, run_id: str) -> dict[str, str]:
    """Each outbox that the run owes, and the state it is in."""
    rows = _rows(
        conn,
        "SELECT o.outbox_id, o.state FROM engine_p2.repair_outbox x"
        " JOIN g2_contract.outbox o ON o.outbox_id = x.outbox_id WHERE x.run_id = %s"
        ' ORDER BY o.outbox_id COLLATE "C" LIMIT %s',
        run_id, OUTBOXES_MAX + 1,
    )  # fmt: skip
    if len(rows) > OUTBOXES_MAX:
        raise _differ("too many outboxes")
    return {str(name): str(state) for name, state in rows}


def root_job(conn: Connection, root_id: str, tenant_id: str) -> str:
    row = _one(
        conn,
        "SELECT b.root_job_id FROM j1_contract.root_budget b"
        " JOIN j1_contract.job j ON j.job_id = b.root_job_id"
        " WHERE b.ledger_id = %s AND j.tenant_id = %s",
        root_id, tenant_id,
    )  # fmt: skip
    if row is None:
        raise refuse("budget_root_absent", "absent", "no such root of the tenant")
    return str(row[0])


def job_root(conn: Connection, job_id: str, context: CurrentContext) -> str:
    """The root ledger of the caller's own job."""
    row = _one(
        conn,
        "SELECT root_ledger_id FROM j1_contract.job WHERE job_id = %s AND tenant_id = %s"
        " AND scope_id = %s",
        job_id, context.tenant_id, context.scope_id,
    )  # fmt: skip
    if row is None:
        raise refuse("repair_job_absent", "absent")
    return str(row[0])


def accepted_group(
    conn: Connection, tenant_id: str, root_id: str, change: VersionRef
) -> GroupView | None:
    """The group that accepted exactly ``change`` (its effect key and fingerprint) under the root,
    whole: its receipt equal to its members and to their outboxes. ``None``: there is none."""
    row = _one(
        conn,
        "SELECT group_id, fingerprint FROM engine_p2.commit_group WHERE root_ledger_id = %s"
        " AND operation_kind = %s AND effect_key = %s",
        root_id, CHANGE_OPERATION, change.id,
    )  # fmt: skip
    if row is None:
        return None
    require(row[1] == change.digest, "change_is_another", "conflict", change.id)
    group = read_group(conn, tenant_id, str(row[0]))
    if group is None:  # its members are not all the tenant's
        raise refuse("group_unreadable", "unavailable", change.id)
    body = group.receipt
    try:
        members = [((m["commit"]["scope_id"], m["commit"]["sequence"]), m["outbox_id"])
                   for m in body["members"]]  # fmt: skip
        sound = (
            digest_of(body) == group.receipt_ref.digest and body["group_id"] == group.group_id
            and (body["root_budget_id"], body["effect_key"], body["effect_fingerprint"])
            == (root_id, change.id, change.digest)
            and sorted(members) == sorted(
                zip(group.members, (o for o, _ in group.outboxes), strict=True))
        )  # fmt: skip
    except (KeyError, TypeError, ValueError):
        sound = False
    require(sound, "group_unreadable", "unavailable", "its receipt and its rows differ")
    return group


def unique(error: psycopg.errors.UniqueViolation) -> Exception:
    """A name that somebody else already uses: whose it is, nobody is told."""
    return refuse("identifier_conflict", "conflict", "a name of this repair is in use")


__all__ = [
    "LOCKED",
    "RECEIPT_KINDS",
    "SHARED",
    "accepted_changes",
    "accepted_group",
    "append_transition",
    "clock",
    "columns_of",
    "end_effect",
    "find_run",
    "group_content",
    "group_nodes",
    "hold_scopes",
    "insert_run",
    "job_root",
    "key_accepted",
    "list_runs",
    "named_changes",
    "named_elsewhere",
    "open_triggers",
    "read_actions",
    "read_outboxes",
    "read_plan",
    "read_run",
    "read_transitions",
    "recorded_elsewhere",
    "reserve_effect",
    "reserved_effect",
    "root_job",
    "take_scopes",
    "touch_run",
    "unique",
    "update_run",
    "write_action",
    "write_outboxes",
]
