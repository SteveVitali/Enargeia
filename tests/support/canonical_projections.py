"""Accepted assertions with their index rows in memory, as one reading of PostgreSQL gives them, for
the tests of ``engine.canonical_projections``. The rows are written by the real writer on a scripted
registry. Synthetic fixture state only: nothing here was ever accepted."""

from __future__ import annotations

import copy
import json
from collections.abc import Iterable, Mapping, Sequence
from contextlib import AbstractContextManager, nullcontext
from datetime import UTC, datetime, timedelta
from functools import cache
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_projections import (
    Builder,
    Generation,
    Operation,
    accounts,
    generations,
    record_store,
)
from engine.canonical_projections.stored import Row, _row
from engine.causal_lineage import Edge
from engine.codec import VersionRef
from engine.schemas import D201
from engine.semantic_acceptance import ASSERTION, AssertionIdentity, RegistryEntry
from engine.semantic_acceptance.accepted_rows import Provenance, write_assertion

from .accepted_group import written_row
from .canonical_commits import CommitWorld
from .change_cases import decimal, link, literal, proposal
from .paths import REPO_ROOT
from .scripted_registry import ScriptedRegistry
from .semantic_acceptance import standing_world

Doc = dict[str, Any]
AT = datetime(2026, 1, 1, tzinfo=UTC)
TENANT = "t1"
HEAD_DIGEST = "d" * 64
BUILDER = Builder("A", VersionRef("CanonicalProjector", "projector", "1", "a" * 64), "keep")


def head_ref(release: str, digest: str = HEAD_DIGEST) -> VersionRef:
    """The release of a head of ``ProjectionRecords``."""
    return VersionRef("EngineReleaseManifest", release, "1", digest)


def fresh_root(conn: Any) -> str:
    """A budget root of scope A of this moment, committed, and its ledger's ID. A root pays for the
    wall time since it was opened: one in the shared state is as old as the session, so whether it
    still pays is a matter of what ran before (ADR-321 §10)."""
    CommitWorld(conn).root("job-index", "A", "cancel-index", ledger="ledger-index")
    conn.commit()
    return "ledger-index"


def like_job(world: CommitWorld, job_id: str, **changes: str) -> None:
    """A job ``job_id`` with the rows of ``job-A`` but for ``changes``: a member of another scope or
    tenant, where only whose it is matters."""
    for table in ("g2_contract.worker_lease", "j1_contract.job"):
        own = {"job_id": job_id} | {k: v for k, v in changes.items() if table.endswith("job")}
        world.x(f"INSERT INTO {table} SELECT (jsonb_populate_record(r, %s::jsonb)).*"
                f" FROM {table} r WHERE r.job_id = 'job-A'", json.dumps(own))  # fmt: skip


@cache
def inspection_schema() -> Doc:
    """E201's ``IndexInspection``; the registry has no selection of it."""
    path = REPO_ROOT / "docs/design/engine-phase2/E201-contracts.json"
    return dict(json.loads(path.read_text())["$defs"]["IndexInspection"]["properties"])


def body(kind: str = "text", value: Any = None, **changes: Any) -> Doc:
    """A proposal of ``kind`` under the scripted predicate of that kind."""
    given = value if value is not None else {
        "text": literal("text", value="Issued"), "decimal": decimal("7"), "source_link": link(),
    }[kind]  # fmt: skip
    return proposal(standing_world(), kind, given, **changes)


def read_row(
    name: str, found: Doc, *, sequence: int = 1, absent: Iterable[RegistryEntry] = (),
    **changes: Any,
) -> Row:  # fmt: skip
    """What a reading at the cut gives of ``found``, accepted as ``name`` while the units and
    concepts ``absent`` were not registered, after ``changes`` to the stored row."""
    registry, identity = ScriptedRegistry(), AssertionIdentity(name, "1")
    for entry in absent:
        registry.units.pop(entry.entry_id, None)
        registry.concepts.discard((entry.entry_id, entry.version))
    connection: Any = registry
    write_assertion(connection, identity, found, ("A", sequence), Provenance("a" * 64, "keep", "l"))
    own = {"assertion_id": name, "version": "1", "scope_id": "A", "known_from": sequence,
           "semantic_digest": registry.inserted["assertion_version"]["semantic_digest"],
           "proposal_body": copy.deepcopy(found), "group_id": f"group-{name}", "known_to": None,
           "cause": None, "lineage_id": "l",
           "index_lineage": registry.inserted["assertion_index"]["lineage_ref"],
           "registered_kind": registry.predicates[found["predicate"]["id"]][0]}  # fmt: skip
    return _row(written_row(registry.inserted, found) | own | changes)


def edge_of(row: Row, parent: str = "observation-1") -> Edge:
    one = row.accepted.identity
    return Edge((ASSERTION, one.assertion_id, one.version), ("Observation", parent, "1"),
                "value", "observed", "/value")  # fmt: skip


class ProjectionRecords:
    """A connection that keeps what builds and operations record, and answers the questions of
    ``generations``, ``accounts`` and ``operations`` with it, for a tenant whose last commits are
    ``vector``. ``artifacts``: each sealed body by its kind and ID; ``keep`` stands for
    ``store_artifact``. What PostgreSQL makes of the statements is shown only by the database
    tests."""

    def __init__(self) -> None:
        self.artifacts: dict[tuple[str, str], Doc] = {}
        self.digests: dict[tuple[str, str], str] = {}  # of each, as it was stored
        self.generations: dict[str, tuple[Any, ...]] = {}
        self.components: dict[str, list[tuple[Any, ...]]] = {}
        self.states: dict[str, str] = {}
        self.operations: dict[str, Doc] = {}
        self.vector: list[tuple[str, int]] = [("A", 1)]
        self.heads: dict[str, str] = {}  # the generation of each published head, by its release
        self.epochs: dict[str, int] = {}  # the policy epoch of a scope that has another than 3

    def keep(self, conn: Any, scope_id: str, sealed: Mapping[str, Any], **_: Any) -> VersionRef:
        ref = VersionRef.from_json(sealed["artifact"])
        assert (ref.kind, ref.id) not in self.artifacts
        self.artifacts[ref.kind, ref.id] = copy.deepcopy(dict(sealed))
        self.digests[ref.kind, ref.id] = ref.digest
        return ref

    def transaction(self) -> AbstractContextManager[None]:
        return nullcontext()

    def commit(self) -> None:
        """Everything is kept at once, and nothing is ever undone."""

    rollback = close = commit

    def execute(self, query: bytes, params: Sequence[Any] = ()) -> Any:
        rows = self.answer(query, params)
        return SimpleNamespace(fetchone=lambda: next(iter(rows), None), fetchall=lambda: rows)

    def answer(self, query: bytes, params: Sequence[Any]) -> list[tuple[Any, ...]]:
        if query.startswith(b"INSERT INTO engine_p2.generation ("):
            self.generations[params[0]], self.states[params[0]] = tuple(params), "building"
            return []
        if query.startswith(b"INSERT INTO engine_p2.generation_component"):
            self.components.setdefault(params[0], []).append(tuple(params[1:]))
            return []
        if b"kind = 'GenerationAccount'" in query:
            name = ("GenerationAccount", params[0])
            return [(self.digests[name], self.artifacts[name])] if name in self.artifacts else []
        if query.startswith(b"SELECT count(*) FROM engine_p2.generation "):
            return [(len(set(params[0]) & set(self.generations)),)]
        if query.startswith(b"SELECT g.generation_id"):
            if b"g.generation_id = %s" in query:
                names = [params[1]] if params[1] in self.generations else []
            else:
                live = [n for n in self.generations if self.states[n] in params[1]]
                names = sorted(live, key=lambda n: self.generations[n][-1], reverse=True)
            return [found for n in names if (found := self._read(n, params[0])) is not None]
        if query.startswith(b"INSERT INTO engine_p2.maintenance_operation"):
            name, job_id, kind, expected, digest = params
            self.operations[name] = {
                "job_id": job_id, "kind": kind, "expected": expected, "plan": digest,
                "state": "planned", "result": None,
            }  # fmt: skip
            return []
        if query.startswith(b"UPDATE engine_p2.maintenance_operation"):
            self.operations[params[3]] |= {"state": params[0], "result": params[1]}
            return []
        if query.startswith(b"SELECT EXISTS (SELECT 1 FROM engine_p2.maintenance_operation"):
            return [(any(o["state"] == "planned" for o in self.operations.values()),)]
        if query.startswith(b"SELECT * FROM (SELECT row_number()"):
            tenant_id, only, _, most = params
            rows = [self._operation(place, name, tenant_id)
                    for place, name in enumerate(self.operations, 1)]  # fmt: skip
            kept = [row for row in rows if row is not None and only in (None, row[1])]
            return list(reversed(kept))[:most]
        if query.startswith(b"WITH last AS"):
            return [*self.vector]
        if query.startswith(b"SELECT r.release_id, r.generation_id"):
            return [(*head, HEAD_DIGEST) for head in self.heads.items()]
        if b"policy_epoch" in query:
            return [(scope, self.epochs.get(scope, 3)) for scope in params[0]]
        if b"clock_timestamp" in query:
            return [(AT,)]
        return [(True,)]

    def _operation(self, place: int, name: str, tenant_id: str) -> tuple[Any, ...] | None:
        row, plan = self.operations[name], self.artifacts["IndexOperationPlan", name]
        outcome = self.artifacts.get(("IndexOperationOutcome", name))
        if plan["tenant_id"] != tenant_id:
            return None
        return (
            place, name, row["job_id"], "ready" if outcome is None else "succeeded", row["state"],
            row["result"], row["plan"], row["kind"], row["expected"], AT,
            self.digests["IndexOperationPlan", name], plan, outcome,
            self.digests.get(("IndexOperationOutcome", name)), None if outcome is None else AT, AT,
        )  # fmt: skip

    def _read(self, name: str, tenant_id: str) -> tuple[Any, ...] | None:
        _, storage, digest, compiler, vector, created = self.generations[name]
        body = self.artifacts["GenerationManifest", name]
        if body["tenant_id"] != tenant_id:
            return None
        parts = []
        for row in self.components[name]:
            receipt = self.artifacts.get(("ValidationReceipt", row[-1]))
            sealed = None if receipt is None else self.digests["ValidationReceipt", row[-1]]
            parts.append([*row, sealed, receipt])
        return (name, digest, self.states[name], created, body, storage, compiler, vector, parts)


class ScriptedProjections:
    """The library over ``ProjectionRecords`` and accepted rows in memory: change ``rows``,
    ``edges`` or what the registry has (``missing``, ``digests``) before asking. The kernel, the
    knowledge frontier and the registry are scripted; every record is the real one."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, rows: Sequence[Row]) -> None:
        self.conn: Any = ProjectionRecords()
        self.rows, self.edges = list(rows), [edge_of(row) for row in rows]
        self.projected: list[str] = []
        self.refuses: str | None = None
        self.missing: set[RegistryEntry] = set()
        self.digests: dict[RegistryEntry, str] = {}
        scripted: dict[Any, Doc] = {
            generations: {
                "lock_tenant": lambda *_: None, "require_vector": lambda *_: None,
                "require_schema_revision": lambda *_: None,
                "read_rows": lambda *_: tuple(self.rows), "_edges": lambda *_: tuple(self.edges),
                "project_again": self._project,
            },
            accounts: {"registered": self._registered},
            record_store: {"store_artifact": self.conn.keep},
        }  # fmt: skip
        for module, answers in scripted.items():
            for name, answer in answers.items():
                monkeypatch.setattr(module, name, answer)

    def _project(
        self, conn: Any, at: Any, found: Any, absent: Iterable[RegistryEntry]
    ) -> str | None:
        name = at.identity.assertion_id
        if self.refuses is None:
            self.projected.append(name)
            again = read_row(name, found, absent=absent)
            self.rows = [again if one.accepted == at else one for one in self.rows]
        return self.refuses

    def _registered(self, conn: Any, entries: Iterable[Any]) -> dict[RegistryEntry, str]:
        return {e: self.digests.get(e, "1" * 64) for e in entries if e not in self.missing}


def generation(
    kinds: Mapping[str, str], vector: Sequence[tuple[str, int]] = (("A", 1),), *,
    name: str = "generation-1", at: datetime = AT, version: str = "assertion-index/2",
) -> Generation:  # fmt: skip
    """A recorded generation whose components have these digests."""
    schema = {"kind": "Schema", "id": D201.uri, "version": D201.version, "digest": D201.sha256}
    components = [
        {"component_id": k, "kind": k, "required": True, "snapshot_id": "s", "digest": d,
         "schema_ref": schema, "safe_locator_ref": f"engine_p2:{k}",
         "validation_receipt": {"kind": "ComponentReceipt", "id": f"{name}:{k}", "version": "1",
                                "digest": "c" * 64}}
        for k, d in sorted(kinds.items())
    ]  # fmt: skip
    cuts = [{"scope_id": s, "sequence": n} for s, n in vector]
    found = {"vector": cuts, "components": components, "projection_version": version}
    return Generation(name, "d" * 64, "building", at, found)


def operation(
    action: str = "rebuild", state: str = "completed", *, job: str = "succeeded",
    after: int = 1, code: str | None = None, name: str = "index-operation-1",
    held: Generation | None = None, place: int = 1, index: str = "key", actor: str = "someone",
) -> Operation:  # fmt: skip
    """An operation that ended ``after`` minutes after ``AT``, or is ``planned``."""
    at = AT + timedelta(minutes=after)
    ended, expected = state in ("completed", "failed"), None if held is None else held.ref
    result = expected.to_json() if ended and expected is not None else None
    outcome = {"state": state, "code": code, "generation_ref": result} if ended else None
    plan = {"action": action, "index": index, "actor_ref": actor,
            "expected_ref": None if expected is None else expected.to_json()}  # fmt: skip
    ref = VersionRef("IndexOperationPlan", name, "1", "e" * 64)
    told = VersionRef("IndexOperationOutcome", name, "1", "f" * 64) if ended else None
    return Operation(place, name, name, job, state, at, plan, ref, None, outcome, told,
                     at if ended else None)  # fmt: skip
