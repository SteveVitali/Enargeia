"""Durable policy-record store test support: row-security databases with the policy-registry
schema (ADR-219) whose validated writer holds test-only grants, and record stores that each act
in a control scope of their own.

A database is one deployment's record identity space (a record version is stored once per
database, whatever its scope), so independent registries need databases of their own:
``store_factory`` hands each registry of a test the next connection of its pool.

The grants exist only in this throwaway database (like the row-security behaviour world): the
build adds no runtime grant (DEFERRALS D-AMEND01-2, D-OPS02-1; F-018 is open). Never pass the
database to a verifier: it is deliberately not grant-free.
"""

from __future__ import annotations

import json
import secrets
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, fields, is_dataclass
from datetime import datetime
from typing import Any

import psycopg

from engine.database.policy_registry import install_policy_registry
from engine.use_policy import Delegation, PolicyRegistry, SourceHold, thaw
from engine.use_policy.durable_records import DatabaseRecordStore, PolicyWrite, StoreConflict
from engine.use_policy.registry_facts import RegistryFact

from . import use_policy as fixture
from .database.contract_rows import CoreContractRows
from .postgres import Connection, PgCluster, RowSecurityDb, RowSecurityFactory
from .use_policy import DAY, ENT, FP_ID, R1, R3, T0, World, scope_json

# A synthetic F6 disposition reference for the stored policy records (not a real disposition).
RETENTION_REF = "rd-synthetic-policy-records"
# Synthetic tenants every policy-store database holds (an evaluation row is its tenant's).
TENANTS = ("tenant-a", "tenant-b")
# The writer's test-only privileges: inserts of records, edges and commit points, the head
# compare-and-set (the one mutable index) and the scope's high-water advance (the commit-point
# allocation); INSERT on control_scope only so a test can create each registry's scope. USAGE on
# j1_contract: the J1 preference-body guard on every validated_record insert runs as the writer
# (core_base.sql:1150). The journal: read and append only (its row security has no other policy).
_GRANTS = (
    "GRANT USAGE ON SCHEMA g2_contract, j1_contract, policy_registry TO {writer}",
    "GRANT SELECT, INSERT ON policy_registry.registry_write TO {writer}",
    "GRANT SELECT, INSERT ON g2_contract.validated_record, g2_contract.record_edge,"
    " g2_contract.commit_point TO {writer}",
    "GRANT SELECT, INSERT, UPDATE ON g2_contract.semantic_head, g2_contract.control_scope"
    " TO {writer}",
)


@dataclass(frozen=True)
class PolicyStoreDb:
    """The database and the validated writer's role name."""

    db: RowSecurityDb
    writer: str

    @property
    def name(self) -> str:
        return self.db.name


def build_policy_store_database(cluster: PgCluster, factory: RowSecurityFactory) -> PolicyStoreDb:
    db = factory("policy_store")
    writer = db.binding.role("validated_writer")
    with cluster.role_conn(db.name, db.migrator) as owner:
        install_policy_registry(owner, db.binding)
    with psycopg.connect(cluster.dsn(db.name), autocommit=False) as admin:
        for grant in _GRANTS:
            admin.execute(grant.format(writer=f'"{writer}"').encode())
        for tenant in TENANTS:
            CoreContractRows(admin, integrated=True, seed=False).tenant(tenant)
        admin.commit()
    return PolicyStoreDb(db=db, writer=writer)


def new_scope(conn: Connection) -> str:
    """A fresh control scope for one registry (its commit points and heads are its own)."""
    scope = f"policy-registry-{secrets.token_hex(6)}"
    CoreContractRows(conn, integrated=True, seed=False).scope(scope)
    return scope


def store_in(conn: Connection, scope: str, *, nested: bool = True) -> DatabaseRecordStore:
    """A store in ``scope``; ``nested`` (the default here): each write is a savepoint of the
    test's open, rolled-back transaction."""
    return DatabaseRecordStore(
        conn, scope_id=scope, retention_disposition_ref=RETENTION_REF, nested=nested
    )


def mirror_problems(registry: PolicyRegistry, store: DatabaseRecordStore) -> list[str]:
    """Where the store's records differ from the registry's: every resource, field policy and
    decision version, its body, the version it supersedes and whether it is current. The registry
    is read as it stands (never refreshed: ``snapshot()`` would catch it up first); a registry
    that failed closed is skipped (ADR-223 §10)."""
    if registry._failed:  # failed closed: the store may hold a write of unknown outcome
        return []
    with registry._lock:
        snapshot = registry._snapshot()
    expected: dict[tuple[str, str, str], tuple[Any, str | None, bool]] = {}
    for ref, resource in snapshot.resources.items():
        expected["F1.SourceResource", ref.id, ref.version] = (thaw(resource.raw), None, False)
    for ref, policy in snapshot.field_policies.items():
        current = ref in snapshot.current_field_policies
        expected["F1.FieldPolicy", ref.id, ref.version] = (thaw(policy.raw), None, current)
    for ref, entry in snapshot.decisions.items():
        prior = entry.decision.supersedes
        expected["F1.AdmissionDecision", ref.id, ref.version] = (
            thaw(entry.decision.raw),
            None if prior is None else prior.version,
            ref not in snapshot.superseded,
        )
    stored = {
        (r.record_type, r.object_id, r.version_key): (r.body, r.supersedes, r.current)
        for r in store.records()
        if r.record_type != "F1.UseEvaluation"
    }
    keys = sorted(set(expected) | set(stored))
    return [f"{key}: {expected.get(key)} != {stored.get(key)}" for key in keys
            if expected.get(key) != stored.get(key)]  # fmt: skip


def rebuild_problems(registry: PolicyRegistry, store: DatabaseRecordStore) -> list[str]:
    """Where a registry rebuilt from the store's journal (``PolicyRegistry.load`` over a new
    store object in the same scope) differs from ``registry``: its epoch and every part of its
    state (records, heads, lifecycle, proposers, recorders, purpose classes, commit order,
    transitions, exceptions, holds, delegations, entitlements and source identities).

    Skipped only when the registry actually failed closed (``_failed``: the journal may hold a
    write of unknown outcome). The registry under comparison is never refreshed: its own state
    is compared with a fresh ``load`` (ADR-223 §10)."""
    if registry._failed:
        return []
    # Replay runs the live rules (ADR-222 §2), so it is judged with the registry's appointments.
    appointments = dict(registry._appointments)
    rebuilt = PolicyRegistry.load(
        appointments,
        store=store_in(store.connection, store.scope_id),
        appointment_history=registry._history,
    )
    with registry._lock:
        mine = dict(vars(registry._s))
    if rebuilt.epoch != mine["epoch"]:
        return [f"epoch {rebuilt.epoch} != {mine['epoch']}"]
    # The whole internal state, compared field by field (test support only).
    theirs = vars(rebuilt._s)
    return [f"{name}: {mine[name]!r} != {theirs[name]!r}" for name in mine
            if mine[name] != theirs[name]]  # fmt: skip


def store_factory(conns: Sequence[Connection]) -> Callable[[], DatabaseRecordStore]:
    """Each call: a store acting in a new control scope on the next of ``conns`` (one database
    per independent registry; a test making more registries than ``conns`` fails)."""
    pool = iter(conns)

    def make() -> DatabaseRecordStore:
        conn = next(pool, None)
        if conn is None:
            raise AssertionError("more independent registries than durable test databases")
        return store_in(conn, new_scope(conn))

    return make


def record_every_kind(world: World) -> None:
    """Make ``world``'s registry record one write of every fact kind (ADR-219): resources and
    field policies (the world's), a decision and its six activating transitions (one qualified
    with a reviewer), an exception opened then resolved by a later decision, a delegation and its
    revocation, an entitlement and its revocation, a hold and its release and a source
    identity."""
    r = world.registry
    r.record_exception(_exception("open"), actor="collector", now=T0)
    world.decide("D1")
    world.decide("D2", resources=(R1,), field_policies=(FP_ID,), activate=False)
    r.record_exception(
        {**_exception("resolved"), "resolution_decision_ref": fixture.ref("D2").to_json()},
        actor="operator", now=T0,
    )  # fmt: skip
    delegation = Delegation(
        ref=fixture.ref("DEL-1"), supersedes=None, delegator="researcher", delegate="svc-api",
        role="researcher", acts=frozenset({"serve"}), purposes=frozenset({"reference-sync"}),
        rationale="synthetic delegation", granted_at=T0, review_by=T0 + 2 * DAY,
    )  # fmt: skip
    r.record_delegation(delegation, now=T0)
    r.revoke_delegation(fixture.ref("DEL-1"), "2", actor="researcher", now=T0)
    world.entitle()
    r.revoke_entitlement(ENT, "2", actor="operator", now=T0)
    hold = SourceHold("H1", frozenset({R3}), frozenset({"serve"}), "synthetic", False, "agent", T0)
    r.install_hold(hold, now=T0)
    r.release_hold("H1", actor="operator", now=T0)
    r.record_source_identity("R1", "source-1", actor="agent", now=T0)


def journaled_world() -> tuple[World, MemoryJournal]:
    """A world whose registry kept every write of every kind in an offline ``MemoryJournal``."""
    journal = MemoryJournal()
    with fixture.durable_registries(lambda: journal):
        world = World()
    record_every_kind(world)
    return world, journal


def _exception(state: str) -> dict[str, Any]:
    return {
        "id": "X1", "scope": scope_json([R1], [FP_ID]), "state": state,
        "question": "synthetic disputed proposition", "evidence_refs": [],
        "blocked_operation": "serve", "narrower_route": "internal only", "owner": "assessor",
        "required_decider": "operator", "review_by": "2030-02-01T00:00:00Z",
        "resolution_decision_ref": None,
    }  # fmt: skip


def state_fingerprint(registry: PolicyRegistry) -> str:
    """A canonical text of the registry's epoch and whole internal state, equal across processes
    exactly when the states are equal (sets and mappings sorted; hash order never shows)."""
    return json.dumps([registry.epoch, _canonical(vars(registry._s))], sort_keys=True)


def _canonical(value: Any) -> Any:
    if isinstance(value, Mapping):
        items = [[_canonical(k), _canonical(v)] for k, v in value.items()]
        return ["map", sorted(items, key=json.dumps)]
    if isinstance(value, set | frozenset):
        return ["set", sorted((_canonical(v) for v in value), key=json.dumps)]
    if isinstance(value, list | tuple):
        return [_canonical(v) for v in value]
    if is_dataclass(value) and not isinstance(value, type):
        return [type(value).__name__, {f.name: _canonical(getattr(value, f.name))
                                       for f in fields(value)}]  # fmt: skip
    if isinstance(value, datetime):
        return ["time", value.isoformat()]
    if value is None or isinstance(value, bool | int | str):
        return value
    raise TypeError(f"no canonical form for {type(value).__name__}")


class MemoryJournal:
    """An offline record store that keeps each registry write's fact in epoch order (the journal
    half of ``DatabaseRecordStore``, without a database), for load and replay tests."""

    last_outcome_unknown = False

    def __init__(self, facts: Sequence[tuple[int, RegistryFact]] = ()) -> None:
        self.facts: list[tuple[int, RegistryFact]] = list(facts)

    def persist(self, write: PolicyWrite) -> None:
        assert write.fact is not None and write.epoch is not None
        if write.epoch != len(self.facts) + 1:
            raise StoreConflict(f"journal is at epoch {len(self.facts)}: refresh")
        self.facts.append((write.epoch, write.fact))

    def writes_after(self, epoch: int) -> tuple[tuple[int, RegistryFact], ...]:
        return tuple((e, f) for e, f in self.facts if e > epoch)

    def journal_head(self) -> int:
        return len(self.facts)
