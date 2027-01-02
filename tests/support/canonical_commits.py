"""Canonical-transaction test support: the D201 two-scope starting state over a committed storage
installation, the pinned D201/D202 fixture cases, a trusted-handler subtype validator and a
fixture current-use gate.

``CommitWorld.seed(conn)`` builds, inside the caller's open transaction (the tests roll back),
exactly the starting state the D201 two-scope trace declares: tenant ``t1``; control scopes
``A`` and ``B`` available, unbarriered, at policy epoch 3; their native registration commits
``A:1``/``B:1`` with their retained frontiers (each requires itself) and ``scope_manifest``
heads at ``native-registration-1`` revision 1; the original root ``fixture-root`` whose root job
``job-A`` (scope ``A``, cancellation ``cancel-A``) and ``job-B`` (scope ``B``, cancellation
``cancel-B``) are running at fence 1 with cancellation generation 3; and the staged artifacts the
effect references (content manifest, allocation, impact, lineage and validator bodies from the
pinned fixtures) with the registered D201/D202 schema revisions.

Two rows are written as the installation owner, not through a producer, and say so:

* the kernel admits no child outside its parent's scope or cancellation scope, so ``job-B`` is
  registered through the kernel as a root of scope ``B`` and then rebound to ``fixture-root``
  (DEFERRALS D-DATA02A-1: cross-scope participants under one root);
* both cancellation scopes start at generation 3, the fixture's declared starting state.

Everything here is synthetic fixture state: no source, runtime, human or production evidence.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from functools import cache
from typing import Any

from engine.canonical_commits import (
    Allocation,
    ChangeProposal,
    CommitRefusal,
    CurrentGates,
    HeadChange,
    PendingChange,
    SubtypeValidators,
    ValidatedChange,
    ValidatorIdentity,
)
from engine.codec import (
    D201_CONTRACTS_SHA256,
    D201_SCHEMA_ID,
    VersionRef,
    load_pinned_views,
    owner_digest,
)
from engine.execution import (
    AttemptOutcome,
    Claim,
    CurrentContext,
    Limits,
    claim,
    finish,
    register_job,
)

from .database.contract_rows import CoreContractRows
from .execution import AUTHORITY, AvailableWitness, attempt, limits, plan
from .paths import REPO_ROOT
from .postgres import Connection

D201_FIXTURES = "docs/design/engine-phase2/D201-fixtures.json"
D201_FIXTURES_SHA256 = "9b7791cd6f1c7b0578692509e2c7238af73389bf275950419ae63c1772f57523"
D201_CONTRACTS = "docs/design/engine-phase2/D201-contracts.json"
D202_FIXTURES = "docs/design/engine-phase2/D202-fixtures.json"
# The installed file's SHA-256 (DATA00F1 pins the same bytes); the companion's effective hash
# 97f273ef... is the effective-index overlay identity, and every selected scenario is byte-equal.
D202_FIXTURES_SHA256 = "203b05c6928054f90b6d7e7e65bd1c247de151dada400f58125dfbde131668bf"
E201_STATE = "docs/design/engine-phase2/E201-backend-fixture-state.json"
E201_STATE_SHA256 = "863bd74c083ee425ef24abfbf9760d95eb54773a0e19d110e724a247e30739fe"
D202_SCHEMA_ID = "urn:enargeia:engine-phase2:D202:contracts:1"
D202_CONTRACTS_SHA256 = "7e60c48cc66ecfe18a5ccaf0a30c236ba280156b685a6c730c50bd725738c0ae"
TENANT = "t1"
ROOT = "fixture-root"
EPOCH = 3
GENERATION = 3
RETENTION = "rd-synthetic-canonical-commits"
BASE_HEAD = "native-registration-1"
ACCEPTED_HEAD = "dcore-two-scope-content-1"


def _pinned(path: str, sha256: str) -> Any:
    """The stdlib view of a pinned fixture document, read after the strict parse."""
    return load_pinned_views((REPO_ROOT / path).read_bytes(), sha256, path).plain


@cache
def _d201() -> Any:
    return _pinned(D201_FIXTURES, D201_FIXTURES_SHA256)


@cache
def _d202() -> Any:
    return _pinned(D202_FIXTURES, D202_FIXTURES_SHA256)


@cache
def _e201() -> Any:
    return _pinned(E201_STATE, E201_STATE_SHA256)


def d201_example(index: int) -> dict[str, Any]:
    """A deep copy of ``D201-fixtures.json#/schema_examples/<index>``."""
    return copy.deepcopy(_d201()["schema_examples"][index])


def d201_registry(index: int) -> dict[str, Any]:
    return copy.deepcopy(_d201()["correction_registry"][index])


def d201_designed_fixture(index: int) -> dict[str, Any]:
    contracts = _pinned(D201_CONTRACTS, D201_CONTRACTS_SHA256)
    return copy.deepcopy(contracts["x-designed-fixtures"][index])


def d202_scenario(index: int) -> dict[str, Any]:
    return copy.deepcopy(_d202()["scenarios"][index])


def two_scope_trace() -> dict[str, Any]:
    return copy.deepcopy(_d201()["two_scope_trace"])


def without_artifact(record: Mapping[str, Any]) -> dict[str, Any]:
    return {k: copy.deepcopy(v) for k, v in record.items() if k != "artifact"}


def accepted_proposal() -> dict[str, Any]:
    """The accepted two-scope proposal: the registry's effect ``effect-AB`` and attempt
    ``attempt-AB`` (participants ``A``/``job-A`` and ``B``/``job-B`` at fence 1) with the effect's
    ``canonical-change/2`` fingerprint (that of schema examples 21 and 23)."""
    return {
        "contract_type": "CanonicalChangeProposal",
        "contract_version": "2",
        "effect": without_artifact(d201_registry(9)),
        "fingerprint": d201_example(23)["instance"]["fingerprint"],
        "attempt": without_artifact(d201_registry(5)),
    }


def refingerprint(proposal: dict[str, Any]) -> dict[str, Any]:
    """``proposal`` with its fingerprint recomputed over its (changed) effect."""
    proposal["fingerprint"] = owner_digest("canonical-change/2", proposal).hex
    return proposal


# The staged artifacts the effect names: role -> (body, scope, schema id).
def _staged() -> dict[str, tuple[dict[str, Any], str]]:
    content = copy.deepcopy(_e201()["records"][148]["body"])
    return {
        "proposed_content_manifest": (content, D202_SCHEMA_ID),
        "allocation_manifest_ref": (d201_registry(2), D201_SCHEMA_ID),
        "impact_manifest": (d201_registry(3), D201_SCHEMA_ID),
        "lineage_manifest": (d201_registry(8), D201_SCHEMA_ID),
        "validator_version": (d201_registry(4), D201_SCHEMA_ID),
    }


@dataclass
class FixtureUse:
    """A fixture current-use gate: permits every binding unless its F1 evaluation id is denied
    or unknown (a stand-in for the use-policy owner's judgement at the act)."""

    denied: set[str] = field(default_factory=set)
    unknown: set[str] = field(default_factory=set)
    judged: list[tuple[str, str | None]] = field(default_factory=list)
    # evaluation id -> the exception the gate raises when it judges that binding
    raising: dict[str, BaseException] = field(default_factory=dict)
    # (evaluation id, scope) pairs denied only in that scope
    denied_in: set[tuple[str, str]] = field(default_factory=set)

    def judge(
        self, binding: Mapping[str, Any], scope_id: str | None, tenant_id: str, now: datetime
    ) -> bool | None:
        evaluation = str(binding["f1_evaluation"]["id"])
        self.judged.append((evaluation, scope_id))
        if evaluation in self.raising:
            raise self.raising[evaluation]
        if evaluation in self.unknown:
            return None
        if scope_id is not None and (evaluation, scope_id) in self.denied_in:
            return False
        return evaluation not in self.denied


Shape = Callable[[PendingChange, ValidatedChange], ValidatedChange]


@dataclass
class TrustedHandler:
    """The explicit trusted-handler subtype validator of the generic tests (the semantic and
    native validators are their own owners'): it returns the stored inline allocation and moves
    each expected head of an owning scope to ``ACCEPTED_HEAD``. ``shape`` lets a test change
    the result; ``refusal`` makes it refuse."""

    identity: ValidatorIdentity
    shape: Shape | None = None
    refusal: CommitRefusal | None = None
    calls: int = 0

    def validate(self, conn: Connection, change: PendingChange) -> ValidatedChange:
        self.calls += 1
        if self.refusal is not None:
            raise self.refusal
        body = change.references["allocation_manifest_ref"].body or {}
        listed = body.get("allocations")  # an inline manifest's (a shape may give any other)
        allocations = tuple(
            Allocation(a["effect_key"], a["owning_scope_id"])
            for a in (listed if isinstance(listed, list) else [])
        )
        owning = set(change.proposal.owning_scopes)
        heads = tuple(
            HeadChange(h.scope_id, h.kind, h.object_id, ACCEPTED_HEAD)
            for h in change.heads
            if h.scope_id in owning
        )
        result = ValidatedChange(allocations, heads)
        return self.shape(change, result) if self.shape else result


def validator_ref() -> VersionRef:
    return VersionRef.from_json(d201_registry(4)["artifact"])


def trusted_handler(**changes: Any) -> TrustedHandler:
    identity = ValidatorIdentity(
        validator_ref(),
        frozenset({"ContentManifest"}),
        frozenset({"initial_accept", "correction"}),
        frozenset({"derive", "store"}),
    )
    return TrustedHandler(identity=identity, **changes)


def available_witness(conn: object, scope_id: str) -> AvailableWitness:
    return AvailableWitness()


def gates(use: FixtureUse | None = None) -> CurrentGates:
    return CurrentGates(available_witness, use if use is not None else FixtureUse())


def validators(handler: TrustedHandler | None = None) -> SubtypeValidators:
    return SubtypeValidators().with_validator(handler or trusted_handler())


def context(scope: str, tenant: str = TENANT) -> CurrentContext:
    return CurrentContext(AvailableWitness(), scope, EPOCH, tenant)


@dataclass
class CommitWorld:
    """The seeded two-scope starting state of one rolled-back transaction."""

    conn: Connection
    tenant: str = TENANT
    claims: dict[str, Claim] = field(default_factory=dict)
    approved: Limits | None = None  # of each root; by default what ``limits`` gives

    def x(self, query: str, *params: object) -> None:
        self.conn.execute(query.encode(), params or None)

    def value(self, query: str, *params: object) -> Any:
        row = self.conn.execute(query.encode(), params or None).fetchone()
        return None if row is None else (row[0] if len(row) == 1 else tuple(row))

    def count(self, table: str) -> int:
        return int(self.value(f"SELECT count(*) FROM {table}"))

    def seed(self, *, scopes: tuple[str, ...] = ("A", "B")) -> CommitWorld:
        rows = CoreContractRows(self.conn, integrated=True, seed=False)
        rows.tenant_context(self.tenant)
        self.x("INSERT INTO g2_contract.tenant VALUES (%s, 0, 0, 'active')", self.tenant)
        rows.scope("authority-scope")
        rows.commit_point("authority-scope", 1)
        for storage_id, record_type in (
            (AUTHORITY.policy_binding_id, "F1.UseEvaluation"),
            (AUTHORITY.retention_disposition_id, "F6.RetentionDisposition"),
        ):
            rows.validated_record(
                storage_id, record_type, body={"id": storage_id}, tenant_id=self.tenant,
                scope_id="authority-scope",
            )  # fmt: skip
        for uri, sha in (
            (D201_SCHEMA_ID, D201_CONTRACTS_SHA256),
            (D202_SCHEMA_ID, D202_CONTRACTS_SHA256),
        ):
            self.x(
                "INSERT INTO engine_p2.schema_revision VALUES (%s, '1', %s, %s, 'id_version')",
                uri, sha, sha,
            )  # fmt: skip
        for scope in scopes:
            rows.scope(scope)
            self.x(
                "UPDATE g2_contract.control_scope SET control_available = true,"
                " barrier_installed = false, policy_epoch = %s WHERE scope_id = %s",
                EPOCH,
                scope,
            )
            self.base_commit(scope, 1)
            self.x(
                "INSERT INTO engine_p2.canonical_head VALUES (%s, 'scope_manifest', %s, %s, 1, 1)",
                scope, scope, BASE_HEAD,
            )  # fmt: skip
        self.root("job-A", "A", "cancel-A")
        if "B" in scopes:
            self.rebound_job("job-B", "B", "cancel-B")
        for body, uri in _staged().values():
            self.stage(body, "A", uri)
        for job in ("job-A", "job-B") if "B" in scopes else ("job-A",):
            self.claim(job)
        return self

    def scope(self, scope: str, *, available: bool = True, epoch: int = EPOCH) -> None:
        """Another control scope with its first retained commit (``<scope>:1``): available and
        unbarriered at ``epoch``, or left at the installation default (unavailable, barrier
        installed) when ``available`` is false."""
        CoreContractRows(self.conn, integrated=True, seed=False).scope(scope)
        if available:
            self.x(
                "UPDATE g2_contract.control_scope SET control_available = true,"
                " barrier_installed = false, policy_epoch = %s WHERE scope_id = %s",
                epoch,
                scope,
            )
        self.base_commit(scope, 1)

    def base_commit(self, scope: str, sequence: int) -> None:
        """A retained commit with its frontier (it requires itself), as an earlier accepted
        group would have left it, advancing the scope's high-water mark."""
        self.x(
            "UPDATE g2_contract.control_scope SET knowledge_high_water = %s WHERE scope_id = %s",
            sequence,
            scope,
        )
        CoreContractRows(self.conn, integrated=True, seed=False).commit_point(scope, sequence)
        self.x(
            "INSERT INTO engine_p2.commit_requirement VALUES (%s, %s, %s, %s)",
            scope, sequence, scope, sequence,
        )  # fmt: skip

    def root(self, job_id: str, scope: str, cancellation: str, ledger: str = ROOT) -> None:
        job = plan(
            job_id, scope_id=scope, tenant_id=self.tenant, ledger_id=ledger,
            cancellation=cancellation, lease_key=f"lease-{job_id}",
            approved=self.approved or limits(),
        )  # fmt: skip
        job = replace(job, created_at=self.now(), not_before=self.now())
        job = replace(job, deadline_at=self.now().replace(year=self.now().year + 5))
        register_job(self.conn, job, AUTHORITY, context(scope, self.tenant))
        self.x(
            "UPDATE j1_contract.cancellation_scope SET generation = %s"
            " WHERE cancellation_scope_id = %s",
            GENERATION,
            cancellation,
        )

    def child(self, job_id: str) -> None:
        """A kernel-registered child of ``job-A`` in scope ``A`` (it shares A's cancellation)."""
        job = plan(
            job_id, scope_id="A", tenant_id=self.tenant, ledger_id=ROOT, parent="job-A",
            cancellation="cancel-A", lease_key=f"lease-{job_id}",
            approved=self.approved or limits(),
        )  # fmt: skip
        job = replace(job, created_at=self.now(), not_before=self.now())
        job = replace(job, deadline_at=self.now().replace(year=self.now().year + 5))
        register_job(self.conn, job, AUTHORITY, context("A", self.tenant))

    def rebound_job(self, job_id: str, scope: str, cancellation: str) -> None:
        """``job_id`` registered as a root of ``scope`` through the kernel, then rebound to the
        common root (installation owner; D-DATA02A-1)."""
        own = f"ledger-{job_id}"
        job = plan(
            job_id, scope_id=scope, tenant_id=self.tenant, ledger_id=own, cancellation=cancellation,
            lease_key=f"lease-{job_id}", approved=limits(),
        )  # fmt: skip
        job = replace(job, created_at=self.now(), not_before=self.now())
        job = replace(job, deadline_at=self.now().replace(year=self.now().year + 5))
        register_job(self.conn, job, AUTHORITY, context(scope, self.tenant))
        self.x(
            "UPDATE j1_contract.job SET root_ledger_id = %s, parent_job_id = 'job-A'"
            " WHERE job_id = %s",
            ROOT,
            job_id,
        )
        self.x(
            "UPDATE j1_contract.cancellation_scope SET generation = %s"
            " WHERE cancellation_scope_id = %s",
            GENERATION,
            cancellation,
        )

    def now(self) -> datetime:
        value: datetime = self.value("SELECT clock_timestamp()")
        return value

    def stage(self, body: Mapping[str, Any], scope: str, uri: str) -> VersionRef:
        """A staged artifact as its owner registered it (exact body and digest)."""
        ref = VersionRef.from_json(body["artifact"])
        from engine.codec import encode

        self.x(
            "INSERT INTO engine_p2.artifact_version VALUES (%s, %s, %s, %s, %s, '1',"
            " %s::jsonb, NULL, %s, 'logical-artifact/1', 'engine-cjson/1', '{}'::jsonb, %s,"
            " clock_timestamp(), 'fixture staging')",
            scope, ref.kind, ref.id, ref.version, uri, encode(dict(body)).decode(), ref.digest,
            RETENTION,
        )  # fmt: skip
        return ref

    def stage_sealed(
        self, kind: str, artifact_id: str, body: Mapping[str, Any], scope: str = "A"
    ) -> dict[str, Any]:
        """Stage a new logical artifact in ``scope`` (its digest by the one codec); its ref."""
        record = copy.deepcopy(dict(body))
        record["artifact"] = {"kind": kind, "id": artifact_id, "version": "1", "digest": "0" * 64}
        record["artifact"]["digest"] = owner_digest("logical-artifact/1", record).hex
        self.stage(record, scope, D201_SCHEMA_ID)
        return dict(record["artifact"])

    def stage_in_object(self, kind: str, artifact_id: str, object_id: str) -> dict[str, Any]:
        """A registered artifact of ``kind`` in scope ``A`` whose body is held in an (erased)
        object representation, not inline; its ref."""
        digest = "ab" * 32
        self.x(
            "INSERT INTO engine_p2.object_representation VALUES (%s, 'A', %s, 'manifest', 10,"
            " 'application/json', %s, clock_timestamp(), 'erased')",
            object_id, digest, RETENTION,
        )  # fmt: skip
        self.x(
            "INSERT INTO engine_p2.artifact_version VALUES ('A', %s, %s, '1', %s, '1', NULL, %s,"
            " %s, 'logical-artifact/1', 'engine-cjson/1', '{}'::jsonb, %s, clock_timestamp(),"
            " 'fixture staging')",
            kind, artifact_id, D201_SCHEMA_ID, object_id, digest, RETENTION,
        )  # fmt: skip
        return {"kind": kind, "id": artifact_id, "version": "1", "digest": digest}

    def move_artifact(self, kind: str, scope: str) -> None:
        """Re-place every staged artifact of ``kind`` in ``scope`` (as if its owner staged it
        there)."""
        self.x("UPDATE engine_p2.artifact_version SET scope_id = %s WHERE kind = %s", scope, kind)

    def claim(
        self, job_id: str, *, attempt_id: str | None = None, scope: str | None = None
    ) -> Claim:
        scope = scope or ("A" if job_id == "job-A" else "B")
        made = claim(
            self.conn, job_id, attempt_id or f"{job_id}-attempt-{len(self.claims)}",
            attempt(), context(scope, self.tenant), lease_seconds=3600,
        )  # fmt: skip
        self.claims[job_id] = made
        return made

    def refence(self, job_id: str) -> Claim:
        """A lost acknowledgement: the holder records a transient failure, then the job is
        claimed again at the next fence."""
        scope = "A" if job_id == "job-A" else "B"
        held = self.claims[job_id]
        outcome = AttemptOutcome(held.attempt_id, "known_no_effect", "transient", attempt())
        scoped = context(scope, self.tenant)
        finish(self.conn, job_id, held.fence, outcome, scoped, uniform=lambda a, b: 0.0)
        self.x(
            "UPDATE g2_contract.worker_lease SET next_attempt_at = NULL WHERE job_id = %s", job_id
        )
        return self.claim(job_id, attempt_id=f"{job_id}-refenced")

    def written(self) -> dict[str, int]:
        """Row counts of every table the transaction writes."""
        return {
            t: self.count(t)
            for t in (
                "g2_contract.commit_point",
                "g2_contract.outbox",
                "engine_p2.commit_group",
                "engine_p2.commit_group_member",
                "engine_p2.change_set",
                "engine_p2.commit_requirement",
                "engine_p2.operation_effect",
                "engine_p2.operation_effect_outcome",
                "engine_p2.accepted_artifact",
                "engine_p2.artifact_version",
            )
        }

    def head(self, scope: str) -> tuple[str, int]:
        found = self.value(
            "SELECT version, revision FROM engine_p2.canonical_head WHERE scope_id = %s"
            " AND kind = 'scope_manifest' AND object_id = %s",
            scope,
            scope,
        )
        return found  # type: ignore[no-any-return]


STATUS_KEY = '["assertion_effects","expected-status"]'


def single_owner_proposal(world: CommitWorld, read_scopes: list[str]) -> dict[str, Any]:
    """The accepted proposal narrowed to one owner, ``A`` (job-A, a kernel-registered job), that
    reads ``read_scopes``: its own group, effect key, allocation (staged now) and A's head."""
    body = accepted_proposal()
    effect = body["effect"]
    effect["group_id"], effect["effect_key"] = "G-A", "accept-A"
    effect["owning_scope_ids"], effect["read_scope_ids"] = ["A"], list(read_scopes)
    effect["input_vector"] = [{"scope_id": s, "sequence": 1} for s in sorted({"A", *read_scopes})]
    effect["expected_heads"] = effect["expected_heads"][:1]
    body["attempt"]["participants"] = body["attempt"]["participants"][:1]
    allocation = {
        "form": "inline",
        "complete": True,
        "allocations": [{"effect_key": STATUS_KEY, "owning_scope_id": "A"}],
    }
    staged = world.value(
        "SELECT body->'artifact' FROM engine_p2.artifact_version WHERE kind ="
        " 'EffectAllocationManifest' AND artifact_id = 'allocation-A'"
    )
    effect["allocation_manifest_ref"] = staged or world.stage_sealed(
        "EffectAllocationManifest", "allocation-A", allocation
    )
    return refingerprint(body)


def with_vector(body: dict[str, Any], cuts: list[tuple[str, int]]) -> dict[str, Any]:
    """``body`` with exactly the input vector ``cuts`` (ascending), refingerprinted."""
    body["effect"]["input_vector"] = [{"scope_id": s, "sequence": n} for s, n in sorted(cuts)]
    return refingerprint(body)


def only_a(change: PendingChange, result: ValidatedChange) -> ValidatedChange:
    """A trusted-handler shape: the single owner A's one allocation."""
    return ValidatedChange((Allocation(STATUS_KEY, "A"),), result.head_changes)


def decoded(body: Mapping[str, Any]) -> ChangeProposal:
    from engine.canonical_commits import decode_proposal

    return decode_proposal(copy.deepcopy(dict(body)))


def kernel_writes_unguarded(monkeypatch: Any) -> None:
    """Let a test's validator or phase write the kernel's rows as a stand-in (ADR-193 §4).

    The phase guard counts only this transaction's writes, so a real concurrent writer (another
    transaction) or a commit-time failure is never counted; tests that simulate one by writing
    from inside a phase switch the guard off for that test only and keep their original intent.
    """
    from engine.canonical_commits import phase_guard

    monkeypatch.setattr(phase_guard, "_require_unwritten", lambda conn, guard: None)
