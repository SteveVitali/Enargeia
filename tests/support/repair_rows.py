"""Rows of repairs in memory: the writer, its readers and what open repairs hold, run without a
database (``tests/engine/repair_runs``, where the same cases also run on PostgreSQL).

Real here: every rule of ``engine.repair_runs``, the plans, their digests and schemas, and what is
compared when a row is read. ``RowsConnection`` answers exactly the statements that the package
sends, by their text, over dictionaries, and refuses any other. It keeps the primary and unique
keys, the CHECKs of a run's completion, the keys from a transition to its effect and artifact, and
savepoints; numbers come back as ``jsonb`` gives them.

**Not judged here**, so a case that passes says nothing of it: the SQL itself (joins, casts, order,
collation, NULLs); any other key, CHECK, domain, grant or row security; locks, isolation,
snapshots, races and COMMIT; the execution kernel's authority (a job here has a fence, a scope, a
tenant and a root, and no lease, fence of its own or clock; a command's own job is only there or
over, and its witness is asked once; what it costs the root is charged, and no other use is); the
acceptance of a change and the reading of its group (one made-up group of the right shape); the
installed schema revisions; and the insert of an artifact (its seal, schema row and size)."""

from __future__ import annotations

import contextlib
import copy
import json
import re
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import psycopg

from engine.causal_lineage import Node
from engine.codec import VersionRef, encode
from engine.execution import (
    AttemptOutcome,
    CancellationScope,
    EffectAuthority,
    ExecutionRefusal,
    JobState,
    JobView,
    JournalEntry,
    LeaseScope,
    LedgerView,
    Registration,
    RootLedger,
    Usage,
)
from engine.repair_runs import acting, plans, rows, seal, writer

from .canonical_commits import ROOT, TENANT
from .execution import limits
from .repair_runs import RepairWorld, the_change

Row = dict[str, Any]
Listed = list[tuple[Any, ...]]
_TABLES = ("repair_run", "repair_transition", "repair_action", "repair_outbox", "outbox",
           "operation_effect", "operation_effect_outcome", "artifact_version",
           "commit_group", "group_node")  # fmt: skip
_JSON = {"evidence_refs", "outcome_ref", "body", *rows._JSON}
_OVER = ("completed", "cancelled")
OWN: Node = ("AssertionVersion", "accepted-by-the-group", "1")
KERNEL = "the kernel's locks"  # in the log of statements, where the kernel would take them


def _json(text: str) -> Any:
    def number(raw: str) -> int | float:
        value = Decimal(raw)
        return int(value) if value == value.to_integral_value() else float(value)

    return json.loads(text, parse_float=number)


@dataclass
class _Answer:
    listed: Listed
    rowcount: int

    def fetchone(self) -> tuple[Any, ...] | None:
        return self.listed[0] if self.listed else None

    def fetchall(self) -> Listed:
        return self.listed


class RowsConnection:
    """The statements of ``engine.repair_runs`` over dictionaries."""

    def __init__(self, tenant: str = TENANT) -> None:
        self.tenant = tenant
        self.tables: dict[str, dict[Any, Row]] = {name: {} for name in _TABLES}
        self.jobs = {"job-A": (ROOT, tenant, "A"), "job-B": (ROOT, tenant, "B")}
        self.roots = {ROOT: "job-A"}
        self.ended: dict[str, JobState] = {}  # the state of each job that is over
        self.results: dict[str, AttemptOutcome] = {}  # what the attempt of each command recorded
        self.now = datetime(2026, 11, 12, 12, tzinfo=UTC)
        # The fixture root as the kernel would read it. A test ends or spends it here.
        self.deadline = self.now + timedelta(hours=1)
        approved = limits(expires_at=self.now + timedelta(hours=2), child_jobs=1000, attempts=1000)
        self.ledger = RootLedger(
            ROOT, "job-A", replace(approved, wall_seconds=7200), opened_at=self.now
        )
        self.cancelling = False  # the root's scope is cancelled, and its job not over yet
        self.superseded: set[str] = set()  # policy records that are not current any more
        self.plans: list[Any] = []  # what was registered for each command
        self.info = SimpleNamespace(transaction_status=psycopg.pq.TransactionStatus.INTRANS)
        self.epoch = 3
        self.closed = self.broken = False
        self.log: list[str] = []

    @contextlib.contextmanager
    def transaction(self) -> Iterator[None]:
        kept, jobs, ended = copy.deepcopy(self.tables), dict(self.jobs), dict(self.ended)
        results, ledger, plans_ = dict(self.results), self.ledger, self.plans
        try:
            yield
        except BaseException:
            self.tables, self.jobs, self.ended = kept, jobs, ended
            self.results, self.ledger, self.plans = results, ledger, plans_
            raise

    def execute(self, query: bytes | str, params: Any = ()) -> _Answer:
        text = " ".join((query.decode() if isinstance(query, bytes) else query).split())
        self.log.append(text)
        for start, answer in _STATEMENTS:
            if text.startswith(start):
                found = answer(self, text, list(params or ()))
                if isinstance(found, int):
                    return _Answer([], found)
                return _Answer(copy.deepcopy(found), len(found))
        raise AssertionError(f"no such statement here: {text[:200]}")

    # --- writing --------------------------------------------------------------------------------

    def insert(self, table: str, key: Any, row: Row) -> int:
        if key in self.tables[table]:
            raise psycopg.errors.UniqueViolation(table)
        self.tables[table][key] = row
        return 1

    def put_run(self, run_id: str, row: Row) -> None:
        others = (r for name, r in self.tables["repair_run"].items() if name != run_id)
        effect = (row["plan_scope"], row["effect_key"])
        if any((r["plan_scope"], r["effect_key"]) == effect for r in others):
            raise psycopg.errors.UniqueViolation("repair_run")
        kind, state = row["completion_kind"], row["state"]
        group = row["commit_group_id"] is not None and row["commit_vector"] is not None
        sound = (
            (state != "completed" or (kind and row["completion_receipt_ref"]))
            and ((state != "committed" and kind != "semantic_commit") or group)
            and (kind in (None, "semantic_commit") or row["commit_group_id"] is None)
            and (kind != "control_only" or (row["control_receipt_ref"] and row["barrier_ref"]))
        )
        if not sound:
            raise psycopg.errors.CheckViolation("repair_run")
        self.tables["repair_run"][run_id] = row

    # --- reading --------------------------------------------------------------------------------

    def mine(self, params: list[Any]) -> dict[str, Row]:
        """The runs of a tenant, of its scope: the first three parameters of ``rows._MINE``."""
        tenant, scope, plan_scope = params[:3]
        return {
            name: row for name, row in self.tables["repair_run"].items()
            if self.jobs[row["job_id"]] == (row["root_ledger_id"], tenant, scope)
            and row["plan_scope"] == plan_scope
        }  # fmt: skip

    def transitions(self, run_id: str) -> list[Row]:
        listed = [t for (run, _), t in self.tables["repair_transition"].items() if run == run_id]
        return sorted(listed, key=lambda t: int(t["revision"]))

    def artifact(self, scope: str, ref: Row) -> Row | None:
        key = (scope, ref.get("kind"), ref.get("id"), ref.get("version"))
        return self.tables["artifact_version"].get(key)


def _values(names: list[str], params: list[Any]) -> Row:
    return {n: _json(v) if n in _JSON and v is not None else v
            for n, v in zip(names, params, strict=False)}  # fmt: skip


def _names(text: str) -> list[str]:
    found = re.search(r"\(([a-z_, ]+)\) (?:VALUES|SELECT)", text)
    assert found is not None
    return found[1].split(", ")


def _clock(conn: RowsConnection, _text: str, _params: list[Any]) -> Listed:
    conn.now += timedelta(seconds=1)
    return [(conn.now,)]


def _insert_run(conn: RowsConnection, text: str, params: list[Any]) -> int:
    row = _values(_names(text), params)
    run_id = row.pop("run_id")
    if run_id in conn.tables["repair_run"]:
        raise psycopg.errors.UniqueViolation("repair_run")
    conn.put_run(run_id, row)
    return 1


def _update_run(conn: RowsConnection, text: str, params: list[Any]) -> int:
    *values, run_id, expected = params
    row = conn.tables["repair_run"].get(run_id)
    if row is None or row["state_revision"] != expected:
        return 0
    setting = text.partition(" SET ")[2].partition(" WHERE ")[0]
    if setting != "state_revision = state_revision":
        conn.put_run(run_id, _values([s.split(" = ")[0] for s in setting.split(", ")], values))
    return 1


def _keyed(table: str, *key: str) -> Callable[[RowsConnection, str, list[Any]], int]:
    def insert(conn: RowsConnection, text: str, params: list[Any]) -> int:
        row = _values(_names(text), params)
        if table != "operation_effect" and "effect_key" in row:
            effect = (row["root_ledger_id"], row["operation_kind"], row["effect_key"])
            held = conn.tables["operation_effect"][effect]
            assert row.get("fingerprint", held["fingerprint"]) == held["fingerprint"]
        if table == "repair_transition":
            named = {m: row[f"transition_{m}"] for m in ("kind", "id", "version")}
            assert conn.artifact(row["transition_scope"], named) is not None
        return conn.insert(table, tuple(row[k] for k in key), row)

    return insert


def _insert_action(conn: RowsConnection, text: str, params: list[Any]) -> int:
    row = _values(_names(text), params)
    conn.tables["repair_action"][row["run_id"], row["layer"], row["action_id"]] = row
    return 1


def _insert_outboxes(conn: RowsConnection, _text: str, params: list[Any]) -> int:
    run_id, names = params
    return sum(conn.insert("repair_outbox", (run_id, name), {}) for name in names)


def _runs(conn: RowsConnection, text: str, params: list[Any]) -> Listed:
    mine = conn.mine(params)
    if "r.run_id = %s" in text:
        names = [n for n in (params[3],) if n in mine]
    else:
        names = sorted(n for n in mine if params[3] is None or n > params[4])[: params[5]]
    return [(name, *(mine[name][c] for c in rows._COLUMNS)) for name in names]


def _transitions(conn: RowsConnection, text: str, params: list[Any]) -> Listed:
    listed = conn.transitions(params[0])
    if "t.revision = %s" in text:
        listed = [t for t in listed if t["revision"] == params[1]]
    elif "t.revision >= %s" in text:
        listed = [t for t in listed if t["revision"] >= params[1]][: params[2]]
    else:
        decided = ("ready", "propagating")
        listed = [t for t in listed if (t["from_state"], t["to_state"]) == decided][:1]
    found = []
    for t in listed:
        named = {m: t[f"transition_{m}"] for m in ("kind", "id", "version")}
        kept = conn.artifact(t["transition_scope"], named)
        assert kept is not None
        own = ("revision", "root_ledger_id", "effect_key", "fingerprint", "body", "from_state",
               "to_state", "fence", "evidence_refs", "recorded_at")  # fmt: skip
        found.append((*(t[c] for c in own), kept["body"], kept["digest"]))
    return found


def _effect_run(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    asked, found = tuple(params[3:]), dict[str, int]()
    for name in conn.mine(params):
        for t in conn.transitions(name):
            if (t["root_ledger_id"], t["operation_kind"], t["effect_key"]) == asked:
                found.setdefault(name, t["revision"])
    return list(found.items())


def _named(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    listed = [t for t in conn.transitions(params[0]) if t["to_state"] == "ready"]
    return [(t["evidence_refs"][0],) for t in reversed(listed)]


def _accepted_content(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    keys, prints, root, operation = params
    asked = {(root, operation, key, digest) for key, digest in zip(keys, prints, strict=True)}
    return [(any((*k, g["fingerprint"]) in asked for k, g in conn.tables["commit_group"].items()),)]


def _named_elsewhere(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    root, run_id, kind, name = params
    return [(any(
        (t["root_ledger_id"], t["to_state"]) == (root, "ready") and run != run_id
        and (t["evidence_refs"][0].get("kind"), t["evidence_refs"][0].get("id")) == (kind, name)
        for (run, _), t in conn.tables["repair_transition"].items()
    ),)]  # fmt: skip


def _recorded_elsewhere(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    group, run_id = params
    held = conn.tables["repair_run"].items()
    return [(any(r["commit_group_id"] == group and name != run_id for name, r in held),)]


def _group_content(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    group, root, operation = params
    return [(key, g["fingerprint"]) for (r, o, key), g in conn.tables["commit_group"].items()
            if (g["view"].group_id, r, o) == (group, root, operation)]  # fmt: skip


def _group(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    found = conn.tables["commit_group"].get(tuple(params))
    return [] if found is None else [(found["view"].group_id, found["fingerprint"])]


def _group_nodes(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    return [node for group, node in conn.tables["group_node"] if group == params[1]]


def _artifact(*columns: str) -> Callable[[RowsConnection, str, list[Any]], Listed]:
    def read(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
        found = conn.tables["artifact_version"].get(tuple(params))
        return [] if found is None else [tuple(found[c] for c in columns)]

    return read


def _actions(conn: RowsConnection, text: str, params: list[Any]) -> Listed:
    columns = text.partition("SELECT ")[2].partition(" FROM")[0].split(", ")
    held = sorted(conn.tables["repair_action"].items())
    most = params[1] if len(params) > 1 else None
    return [tuple(row[c] for c in columns) for key, row in held if key[0] == params[0]][:most]


def _outboxes(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    held = sorted(name for run, name in conn.tables["repair_outbox"] if run == params[0])
    return [(name, conn.tables["outbox"][name]["state"]) for name in held][: params[1]]


def _holds(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    found: Listed = []
    for r in conn.tables["repair_run"].values():
        stated = r["body"].get("state")
        if conn.jobs[r["job_id"]][1] != params[0] or (r["state"] in _OVER and stated == r["state"]):
            continue
        named = {"kind": r["plan_kind"], "id": r["plan_id"], "version": r["plan_version"]}
        plan = conn.artifact(r["plan_scope"], named) or {"body": None, "digest": None}
        scope = (plan["body"] or {}).get("affected_scope_ref") or {}
        record = conn.artifact(r["plan_scope"], scope) or {"body": None, "digest": None}
        found.append((r["state"], stated, r["body"].get("plan_ref"), *named.values(), plan["body"],
                      plan["digest"], record["body"], record["digest"]))  # fmt: skip
    return found[: params[1]]


def _effects(conn: RowsConnection, text: str, params: list[Any]) -> Listed:
    if text.startswith("SELECT fingerprint"):
        found = conn.tables["operation_effect"].get(tuple(params))
        return [] if found is None else [(found["fingerprint"],)]
    return [
        (key,) for _, operation, key in conn.tables["operation_effect"] if operation == "repair"
    ]


def _outcomes(conn: RowsConnection, _text: str, _params: list[Any]) -> Listed:
    listed = conn.tables["operation_effect_outcome"].items()
    return [(key[2], key[3], row["outcome_ref"]) for key, row in listed if key[1] == "repair"]


def _root_job(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    job = conn.roots.get(params[0])
    return [(job,)] if job is not None and conn.jobs[job][1] == params[1] else []


def _job_root(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    job = conn.jobs.get(params[0])
    return [(job[0],)] if job is not None and job[1:] == tuple(params[1:]) else []


def _run_names(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    *_, only, _again, most = params
    return [
        (name,) for name, r in sorted(conn.mine(params).items())
        if only is None or only in (name, r["state"], r["plan_id"], r["effect_key"])
    ][:most]  # fmt: skip


def _action_names(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    _tenant, _scope, _plan_scope, run_id, _, only, _, most = params
    mine, held = conn.mine(params), sorted(conn.tables["repair_action"].items())
    return [
        key for key, row in held
        if key[0] in mine and run_id in (None, key[0]) and only in (None, *key[:2], row["state"])
    ][:most]  # fmt: skip


def _named_actions(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    mine, found = conn.mine(params[3:]), conn.tables["repair_action"]
    asked = [key for key in zip(*params[:3], strict=True) if key in found and key[0] in mine]
    return [(*key, found[key]["state"], found[key]["body"]) for key in asked]


def _planned_containment(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    kind, name, version, digest = params[3:]
    record = conn.artifact(params[1], {"kind": kind, "id": name, "version": version})
    for run in conn.mine(params).values():
        named = {"kind": run["plan_kind"], "id": run["plan_id"], "version": run["plan_version"]}
        plan = conn.artifact(run["plan_scope"], named)
        scope = plan["body"]["affected_scope_ref"] if plan is not None else {}
        named_so = [scope.get(m) for m in ("kind", "id", "version")] == [kind, name, version]
        if named_so and record is not None and record["digest"] == digest:
            return [(record["body"],)]
    return []


def _open_triggers(conn: RowsConnection, _text: str, params: list[Any]) -> Listed:
    found: Listed = []
    for r in conn.tables["repair_run"].values():
        mine = conn.jobs[r["job_id"]][1] == params[0] and r["run_id"] != params[1]
        if mine and r["state"] not in _OVER:
            named = {"kind": r["plan_kind"], "id": r["plan_id"], "version": r["plan_version"]}
            plan = conn.artifact(r["plan_scope"], named)
            found.append((None if plan is None else plan["body"]["trigger_ref"],))
    return found[: params[2]]


_P2 = "engine_p2."
_EFFECT = ("root_ledger_id", "operation_kind", "effect_key")
_STATEMENTS: tuple[tuple[str, Callable[[RowsConnection, str, list[Any]], Listed | int]], ...] = (
    ("SELECT clock_timestamp()", _clock),
    (f"INSERT INTO {_P2}repair_run ", _insert_run),
    (f"UPDATE {_P2}repair_run SET", _update_run),
    (f"INSERT INTO {_P2}operation_effect_outcome ",
     _keyed("operation_effect_outcome", *_EFFECT, "outcome_id")),
    (f"INSERT INTO {_P2}operation_effect ", _keyed("operation_effect", *_EFFECT)),
    (f"INSERT INTO {_P2}repair_transition ", _keyed("repair_transition", "run_id", "revision")),
    (f"INSERT INTO {_P2}repair_action ", _insert_action),
    (f"INSERT INTO {_P2}repair_outbox ", _insert_outboxes),
    ("SELECT r.run_id, r.body", _runs),
    ("SELECT r.run_id FROM", _run_names),
    ("SELECT a.run_id, a.layer, a.action_id FROM", _action_names),
    ("SELECT a.run_id, a.layer, a.action_id, a.state", _named_actions),
    (f"SELECT c.body FROM {_P2}repair_run", _planned_containment),
    ("SELECT t.revision, t.root_ledger_id", _transitions),
    ("SELECT t.run_id, min(t.revision)", _effect_run),
    ("SELECT t.evidence_refs -> 0", _named),
    (f"SELECT EXISTS (SELECT FROM {_P2}commit_group g JOIN unnest", _accepted_content),
    (f"SELECT EXISTS (SELECT FROM {_P2}commit_group g WHERE",
     lambda conn, _text, params: [(tuple(params) in conn.tables["commit_group"],)]),
    (f"SELECT EXISTS (SELECT FROM {_P2}repair_transition t", _named_elsewhere),
    (f"SELECT EXISTS (SELECT FROM {_P2}repair_run r", _recorded_elsewhere),
    ("SELECT g.effect_key, g.fingerprint", _group_content),
    ("SELECT group_id, fingerprint", _group),
    (f"SELECT body, digest FROM {_P2}artifact_version", _artifact("body", "digest")),
    (f"SELECT digest FROM {_P2}artifact_version", _artifact("digest")),
    ("SELECT layer, ", _actions),
    ("SELECT o.outbox_id, o.state", _outboxes),
    ("SELECT r.state, r.body ->> 'state'", _holds),
    ("SELECT p.body -> 'trigger_ref'", _open_triggers),
    ("SELECT 1 FROM g2_contract.validated_record", lambda conn, _text, _params: [(1,)]),
    ("SELECT NOT EXISTS (SELECT 1 FROM g2_contract.validated_record l",
     lambda conn, _text, params: [(params[0] not in conn.superseded,)]),
    (f"SELECT fingerprint FROM {_P2}operation_effect", _effects),
    (f"SELECT effect_key FROM {_P2}operation_effect ", _effects),
    ("SELECT effect_key, outcome_id, outcome_ref", _outcomes),
    ("SELECT b.root_job_id", _root_job),
    ("SELECT root_ledger_id FROM j1_contract.job", _job_root),
    ("SELECT c.scope_id FROM g2_contract.control_scope", lambda conn, _text, _params: []),
    ("SELECT policy_epoch FROM g2_contract.control_scope",
     lambda conn, _text, _params: [(conn.epoch,)]),
    ("SELECT %s::text, v.assertion_id", _group_nodes),
)  # fmt: skip


@dataclass(frozen=True)
class _Claimed:
    fence: int


class RowsCommits:
    """What ``RepairWorld`` uses of ``CommitWorld``: jobs with fences, and changes by hand."""

    def __init__(self, tenant: str = TENANT) -> None:
        self.conn = RowsConnection(tenant)
        self.claims = {job: _Claimed(1) for job in self.conn.jobs}

    def root(self, job_id: str, scope: str, _cancellation: str, ledger: str = ROOT) -> None:
        self.conn.jobs[job_id] = (ledger, self.conn.tenant, scope)
        self.conn.roots.setdefault(ledger, job_id)

    def child(self, job_id: str) -> None:
        self.conn.jobs[job_id] = (ROOT, self.conn.tenant, "A")

    def claim(self, job_id: str, **_: Any) -> _Claimed:
        return self.claims.setdefault(job_id, _Claimed(1))

    def refence(self, job_id: str) -> _Claimed:
        self.claims[job_id] = _Claimed(self.claims[job_id].fence + 1)
        return self.claims[job_id]

    def count(self, table: str) -> int:
        name = table.partition(".")[2]
        return len(self.conn.tables["commit_group" if name == "commit_point" else name])

    def x(self, query: str) -> None:
        """``UPDATE <table> SET <column> = <literal> [WHERE <column> = '<text>']``, where the
        literal is a text, a JSON value or NULL, or is merged into a body; or ``DELETE FROM
        <table> WHERE <column> = '<text>'``."""
        gone = re.fullmatch(r"DELETE FROM \w+\.(\w+) WHERE (\w+) = '(.*)'", query)
        if gone is not None:
            name, by, only = gone.groups()
            held = self.conn.tables[name]
            self.conn.tables[name] = {k: r for k, r in held.items() if str(r.get(by)) != only}
            return
        found = re.fullmatch(
            r"UPDATE \w+\.(\w+) SET (\w+) = (body \|\| )?(NULL|'(.*?)')(?: WHERE (\w+) = '(.*)')?",
            query,
        )
        assert found is not None, query
        table, column, merged, literal, text, by, only = found.groups()
        value = None if literal == "NULL" else _json(text) if column in _JSON else text
        for key, row in self.conn.tables[table].items():
            if by is None or only in (row.get(by), key):
                row[column] = row[column] | value if merged else value


class RowsWorld(RepairWorld):
    """``RepairWorld`` over the rows in memory."""

    def accept(
        self,
        change: VersionRef | None = None,
        name: str = "group-1",
        nodes: Sequence[Node] = (OWN,),
    ) -> tuple[Any, Any]:
        """A made-up accepted group of two scopes for ``change``, with its outboxes pending, and
        the ``nodes`` that it is said to have accepted."""
        change = change or the_change()
        boxes = [f"{name}:outbox:{scope}" for scope in "AB"]
        members = [{"commit": {"scope_id": s, "sequence": 2}, "outbox_id": o}
                   for s, o in zip("AB", boxes, strict=True)]  # fmt: skip
        receipt = seal(
            {"contract_type": "CommitGroupReceipt", "group_id": name, "root_budget_id": ROOT,
             "effect_key": change.id, "effect_fingerprint": change.digest, "members": members},
            "CommitGroupReceipt", f"{name}:receipt",
        )  # fmt: skip
        view = SimpleNamespace(
            group_id=name, receipt=receipt, receipt_ref=VersionRef.from_json(receipt["artifact"]),
            members=[("A", 2), ("B", 2)], outboxes=[(o, "pending") for o in boxes],
        )  # fmt: skip
        self.conn.insert("commit_group", (ROOT, "canonical_change", change.id),
                         {"view": view, "fingerprint": change.digest})  # fmt: skip
        for node in nodes:
            self.conn.insert("group_node", (name, node), {})
        for box in boxes:
            self.conn.insert("outbox", box, {"state": "pending"})
        return change, view


def _command_jobs(monkeypatch: Any, commits: RowsCommits) -> None:
    """The acts of the kernel that a command's own job needs, in the kernel's own types: it is
    registered once, under a root that pays for it, and it is over when it is finished."""

    def read_job(conn: Any, job_id: str, scopes: Any, tenant: str) -> Any:
        if job_id not in conn.jobs or conn.jobs[job_id][1] != tenant:
            return None
        if conn.jobs[job_id][2] not in scopes:
            return None
        root, state = conn.ledger.root_job_id == job_id, conn.ended.get(job_id, "running")
        cancelled = state == "cancelled" or (root and conn.cancelling)
        return JobView(
            job_id=job_id, scope_id=conn.jobs[job_id][2], tenant_id=tenant,
            root_ledger_id=conn.jobs[job_id][0], cancellation_scope_id="cancel-A",
            lease_key=f"lease:{job_id}", parent_job_id=None, state=state,
            logical_fingerprint="f" * 64, spec={}, spec_document_id=f"{job_id}#spec",
            spec_sha256="f" * 64, attempts=1, max_attempts=5, deadline=conn.deadline,
            next_attempt_at=None, lease=LeaseScope(
                conn.jobs[job_id][2], f"lease:{job_id}", None, 1, None, "idle", "cancel-A", 0
            ),
            cancellation=CancellationScope("cancel-A", 1 if cancelled else 0, cancelled),
        )  # fmt: skip

    def read_ledger(conn: Any, ledger_id: str, scopes: Any, tenant: str) -> Any:
        job = conn.roots.get(ledger_id)
        if job is None or conn.jobs[job][1] != tenant or conn.jobs[job][2] not in scopes:
            return None
        held = replace(conn.ledger, ledger_id=ledger_id, root_job_id=job)
        return LedgerView(held, f"{ledger_id}#limits", conn.jobs[job][2], tenant, conn.now)

    def read_attempts(conn: Any, view: JobView) -> list[JournalEntry]:
        outcome = conn.results.get(view.job_id)
        claimed = JournalEntry(f"{view.job_id}#claim", "G4.Attempt", {}, "f" * 64, conn.now)
        if outcome is None:
            return [claimed]
        body = {"effect_state": outcome.effect_state, "result_ref": outcome.result_ref}
        ended = JournalEntry(f"{view.job_id}#outcome", "G4.Attempt", body, "f" * 64, conn.now)
        return [claimed, ended]

    def register_job(conn: Any, plan: Any, _authority: Any, context: Any) -> Registration:
        context.require(conn.now)  # the one thing of current control that is judged here
        created = plan.job_id not in conn.jobs
        if created:
            conn.jobs[plan.job_id] = (plan.budget_ledger_id, plan.tenant_id, plan.scope_id)
            used = Usage.of(child_jobs=1, attempts=1)
            conn.ledger = conn.ledger.charge(f"command:{plan.job_id}", used, conn.now)
            conn.plans = [*conn.plans, plan]
        # As the kernel says it: a job without dependencies is ready, one that is there as it is.
        state: JobState = "ready" if created else conn.ended.get(plan.job_id, "running")
        return Registration(plan.job_id, state, created)

    def finish(conn: Any, job_id: str, _fence: int, outcome: AttemptOutcome, _context: Any) -> str:
        assert outcome.effect_state == "committed" and outcome.result_ref
        conn.results[job_id] = outcome
        conn.ended[job_id] = "succeeded"
        return "succeeded"

    acts = {"read_job": read_job, "read_ledger": read_ledger, "register_job": register_job,
            "read_attempts": read_attempts, "finish": finish,
            "claim": lambda conn, job_id, *_: commits.claim(job_id)}  # fmt: skip
    for name, act in acts.items():
        monkeypatch.setattr(acting, name, act)


def rows_world(monkeypatch: Any, tenant: str = TENANT) -> RowsWorld:
    """A world of ``tenant`` whose kernel, group reading and artifact insert are stood in for (see
    above)."""
    commits = RowsCommits(tenant)
    _command_jobs(monkeypatch, commits)

    def authority(conn: Any, job_id: str, fence: int, context: Any) -> EffectAuthority:
        conn.log.append(KERNEL)
        if conn.jobs[job_id][1:] != (context.tenant_id, context.scope_id):
            raise ExecutionRefusal("job_missing", job_id)
        if commits.claims[job_id].fence != fence:
            raise ExecutionRefusal("stale_fence", job_id)
        return EffectAuthority(job_id, fence, "effect", "f" * 64, 3)

    def read_group(conn: Any, _tenant: str, group_id: str) -> Any:
        held = conn.tables["commit_group"].values()
        return next((g["view"] for g in held if g["view"].group_id == group_id), None)

    def store_artifact(conn: Any, scope_id: str, record: Any, **_: Any) -> VersionRef:
        ref = VersionRef.from_json(record["artifact"])
        row = {"body": _json(encode(record).decode()), "digest": ref.digest, "kind": ref.kind,
               "artifact_id": ref.id}  # fmt: skip
        conn.insert("artifact_version", (scope_id, ref.kind, ref.id, ref.version), row)
        return ref

    monkeypatch.setattr(writer, "require_effect_authority", authority)
    monkeypatch.setattr(writer, "require_schema_revision", lambda *_: None)
    monkeypatch.setattr(rows, "read_group", read_group)
    monkeypatch.setattr(plans, "store_artifact", store_artifact)
    return RowsWorld(commits, tenant=tenant)  # type: ignore[arg-type]


__all__ = ["KERNEL", "OWN", "RowsWorld", "rows_world"]
