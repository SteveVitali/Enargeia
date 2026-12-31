"""Native-handle registration test support: the D201 ``native_trace`` starting state over a storage
installation, the pinned fixture bodies and the registration helpers.

``NativeWorld.seed()`` builds, inside the caller's open transaction, exactly the starting state the
D201 native trace declares before registration: tenant ``t1``; control scopes ``A`` and ``B``
available, unbarriered, at policy epoch 3 and high-water mark 0 (no commit, no head: the
expected ``scope_manifest`` heads are absent at revision 0); the original root ``fixture-root``
whose root job ``native-job-A`` (scope ``A``, cancellation ``cancel-A``) and ``native-job-B``
(scope ``B``, cancellation ``cancel-B``) run at fence 1 with cancellation generation 3; the two
accepted C201 V2 batches with their observations as the native acceptance owner leaves them (the
permit batch in ``A``, the licence batch in ``B``; C202 review-journey bodies); the source-record
types ``Permit`` and ``License`` revision 1; and the staged artifacts the effect names (plan,
allocation, impact, lineage, validator) with the D201 schema revision.

Rows written as the installation owner, not through a producer, and say so:

* ``native-job-B`` is a kernel root of scope ``B`` rebound to ``fixture-root`` (the kernel admits
  no child outside its parent's scope, D-DATA02A-1), the D201 fixture's two-owner participants;
* the native batches, members and observations: their writer is the native acceptance owner
  (DISC03C, D-DISC03A-5); no producer exists yet;
* the source-record type rows: no durable type-registry writer exists (D-FUND05-1).

Everything here is synthetic fixture state: no source, runtime, human or production evidence.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, replace
from functools import cache
from typing import Any

import psycopg

from engine.canonical_commits import CurrentGates
from engine.codec import D201_CONTRACTS_SHA256, D201_SCHEMA_ID, VersionRef, encode, owner_digest
from engine.execution import register_job
from engine.native_handles import (
    NativeRegistrationValidator,
    accept_registration,
    register_native_handles,
)
from engine.native_handles.registration import Registration
from engine.schemas import C202, SchemaValidator, Selection, schema_registry
from engine.schemas import D201 as D201_DOCUMENT

from .canonical_commits import (
    D202_CONTRACTS_SHA256,
    D202_SCHEMA_ID,
    GENERATION,
    ROOT,
    TENANT,
    CommitWorld,
    FixtureUse,
    _e201,
    _pinned,
    context,
    d201_example,
    d201_registry,
    gates,
)
from .database.contract_rows import CoreContractRows
from .execution import AUTHORITY, limits, plan
from .postgres import Connection, PgCluster, RowSecurityDb, RowSecurityFactory

RETENTION = "rd-synthetic-native-handles"
JOBS = {"A": ("native-job-A", "cancel-A"), "B": ("native-job-B", "cancel-B")}
JOBS_BY_ID: dict[str, str] = {}
TYPES = ("Permit", "License")
BATCHES = {
    # batch -> (scope, C202 journey batch, C202 journey observation)
    "native-batch-v2-1": ("A", "primary_native_batch", "primary_native_observation"),
    "native-licence-batch-v2-1": (
        "B", "complementary_native_batch", "complementary_native_observation"
    ),
}  # fmt: skip
# The staged registry artifacts the native registration effect names, by role.
STAGED = {"proposed_content_manifest": 1, "allocation_manifest_ref": 18, "impact_manifest": 19,
          "lineage_manifest": 20, "validator_version": 4}  # fmt: skip
NOT_REGISTERED = ("NativeHandlePlan", "NativeHandleSeed", "NativeHandleAttachment")


@cache
def _c202() -> Any:
    # The installed C202 file (the one registry's pin); the companion's effective hash is the
    # overlay identity, and every selected journey body is byte-equal.
    return _pinned(C202.path, C202.sha256)


def journey(name: str) -> dict[str, Any]:
    """A deep copy of ``C202-contracts.json#/x_review_journey/<name>``."""
    return copy.deepcopy(_c202()["x_review_journey"][name])


def native_trace() -> dict[str, Any]:
    return copy.deepcopy(_pinned_d201()["native_trace"])


def current_use_binding(act: str) -> dict[str, Any]:
    """A deep copy of ``D201-fixtures.json#/current_use_bindings/<act>``."""
    return copy.deepcopy(_pinned_d201()["current_use_bindings"][act])


def _pinned_d201() -> Any:
    from .canonical_commits import _d201

    return _d201()


def registration_proposal() -> dict[str, Any]:
    """The D201 native registration command (schema example 3): effect ``native-effect-AB``,
    attempt with ``native-job-A``/``native-job-B`` at fence 1."""
    instance: dict[str, Any] = d201_example(3)["instance"]
    return instance


def refingerprint(proposal: dict[str, Any]) -> dict[str, Any]:
    proposal["fingerprint"] = owner_digest("canonical-change/2", proposal).hex
    return proposal


def validator() -> NativeRegistrationValidator:
    return NativeRegistrationValidator(VersionRef.from_json(d201_registry(4)["artifact"]))


def sealed(kind: str, artifact_id: str, body: Mapping[str, Any]) -> dict[str, Any]:
    record = copy.deepcopy(dict(body))
    record["artifact"] = {"kind": kind, "id": artifact_id, "version": "1", "digest": "0" * 64}
    record["artifact"]["digest"] = owner_digest("logical-artifact/1", record).hex
    return record


@cache
def oracle() -> SchemaValidator:
    """The one validator over the one registry extended with the D201 native-handle definitions it
    does not hold: an independent check, never a second production validator."""
    selections = [Selection(D201_DOCUMENT, f"/$defs/{name}") for name in NOT_REGISTERED]
    return SchemaValidator(schema_registry().extend("NATIVE-HANDLE-TEST-ORACLE", selections))


def oracle_valid(instance: Any, definition: str) -> bool:
    return (
        oracle()
        .validate(
            instance,
            D201_SCHEMA_ID,
            f"/$defs/{definition}",
            version="1",
            digest=D201_CONTRACTS_SHA256,
        )
        .valid
    )


@dataclass
class NativeWorld(CommitWorld):
    """The seeded native-trace starting state of one transaction."""

    def seed(self, *, scopes: tuple[str, ...] = ("A", "B")) -> NativeWorld:
        # ``accept_registration`` runs only in a SERIALIZABLE transaction (ADR-171): the world's
        # one transaction is opened at that level, as a production caller opens its own.
        # A test that chooses another level sets it first.
        if (
            self.conn.isolation_level is None
            and self.conn.info.transaction_status == psycopg.pq.TransactionStatus.IDLE
        ):
            self.conn.isolation_level = psycopg.IsolationLevel.SERIALIZABLE
        rows = CoreContractRows(self.conn, integrated=True, seed=False)
        rows.tenant_context(self.tenant)
        self.x("INSERT INTO g2_contract.tenant VALUES (%s, 0, 0, 'active')", self.tenant)
        rows.scope("authority-scope")
        rows.commit_point("authority-scope", 1)
        for storage, record_type in (
            (AUTHORITY.policy_binding_id, "F1.UseEvaluation"),
            (AUTHORITY.retention_disposition_id, "F6.RetentionDisposition"),
        ):
            rows.validated_record(
                storage, record_type, body={"id": storage}, tenant_id=self.tenant,
                scope_id="authority-scope",
            )  # fmt: skip
        self.x(
            "INSERT INTO engine_p2.schema_revision VALUES (%s, '1', %s, %s, 'id_version')",
            D201_SCHEMA_ID, D201_CONTRACTS_SHA256, D201_CONTRACTS_SHA256,
        )  # fmt: skip
        for scope in scopes:
            rows.scope(scope)
            self.x(
                "UPDATE g2_contract.control_scope SET control_available = true,"
                " barrier_installed = false, policy_epoch = 3 WHERE scope_id = %s",
                scope,
            )
        self.root(*JOBS["A"][:1], "A", JOBS["A"][1])
        if "B" in scopes:
            self.rebound_native("B")
        self.types()
        for batch, (scope, _, _) in BATCHES.items():
            if scope in scopes:
                self.batch(batch)
        for index in STAGED.values():
            self.stage(d201_registry(index), "A", D201_SCHEMA_ID)
        for scope in scopes:
            self.claim(JOBS[scope][0])
        return self

    def rebound_native(self, scope: str) -> None:
        job_id, cancellation = JOBS[scope]
        own = f"ledger-{job_id}"
        job = plan(
            job_id, scope_id=scope, tenant_id=self.tenant, ledger_id=own, cancellation=cancellation,
            lease_key=f"lease-{job_id}", approved=limits(),
        )  # fmt: skip
        job = replace(job, created_at=self.now(), not_before=self.now())
        job = replace(job, deadline_at=self.now().replace(year=self.now().year + 5))
        register_job(self.conn, job, AUTHORITY, context(scope, self.tenant))
        self.x(
            "UPDATE j1_contract.job SET root_ledger_id = %s, parent_job_id = %s WHERE job_id = %s",
            ROOT, JOBS["A"][0], job_id,
        )  # fmt: skip
        self.x(
            "UPDATE j1_contract.cancellation_scope SET generation = %s"
            " WHERE cancellation_scope_id = %s",
            GENERATION,
            cancellation,
        )

    def claim(self, job_id: str, *, attempt_id: str | None = None, scope: str | None = None) -> Any:
        from engine.execution import claim

        from .execution import attempt

        scope = (
            scope or JOBS_BY_ID.get(job_id) or next(s for s, (j, _) in JOBS.items() if j == job_id)
        )
        made = claim(
            self.conn, job_id, attempt_id or f"{job_id}-attempt-{len(self.claims)}",
            attempt(), context(scope, self.tenant), lease_seconds=3600,
        )  # fmt: skip
        self.claims[job_id] = made
        return made

    def types(self) -> None:
        self.x(
            "INSERT INTO engine_p2.module_revision VALUES ('native-fixture-module', '1', 'kernel',"
            " %s, '1', %s)",
            D201_SCHEMA_ID, "0" * 63 + "1",
        )  # fmt: skip
        for type_id in TYPES:
            self.x(
                "INSERT INTO engine_p2.entity_type VALUES (%s, 'native-fixture-module',"
                " 'source_record', 'source_occurrence')",
                type_id,
            )
            self.x(
                "INSERT INTO engine_p2.type_revision VALUES (%s, '1', 'native-fixture-module',"
                " '1', %s)",
                type_id, "0" * 63 + "2",
            )  # fmt: skip

    def batch(self, batch_id: str, *, observation: dict[str, Any] | None = None) -> None:
        """One accepted V2 batch with its one member observation, as the native acceptance owner
        leaves them (installation-owner rows; DISC03C is their writer)."""
        scope, batch_name, observation_name = BATCHES.get(batch_id, ("A", "", ""))
        body = journey(batch_name) if batch_name else {}
        obs = observation or journey(observation_name)
        self.observation(obs, scope)
        self.native_batch(body, scope)

    def observation(self, obs: Mapping[str, Any], scope: str) -> None:
        object_id = f"object-{obs['id']}"
        self.x(
            "INSERT INTO engine_p2.object_representation VALUES (%s, %s, %s, 'original_bytes', 1,"
            " 'application/json', %s, clock_timestamp(), 'verified')",
            object_id, scope, "0" * 63 + "3", RETENTION,
        )  # fmt: skip
        self.x(
            "INSERT INTO engine_p2.native_observation VALUES (%s, %s, %s::jsonb, %s, %s, %s, %s,"
            " NULL, %s::jsonb, %s::jsonb, %s::jsonb, %s)",
            obs["id"], scope, encode(dict(obs)).decode(), "0" * 63 + "4", "0" * 63 + "5",
            object_id, obs["origin_observation_id"],
            encode(obs["native_preservation_profile_ref"]).decode(),
            encode(obs["extraction_ref"]).decode(), encode(obs["observation_clock"]).decode(),
            obs["interpretation_created_at"],
        )  # fmt: skip

    def native_batch(self, body: Mapping[str, Any], scope: str) -> None:
        """The accepted batch as the acceptance owner stores a comparable one (its reader says
        ``complete_in_frame``)."""
        batch_id = body["id"]
        effect = f"native-accepted:comparable:{batch_id}"
        outbox = f"outbox-{batch_id}"
        self.x(
            "INSERT INTO g2_contract.outbox (outbox_id, scope_id, tenant_id, kind, effect_key,"
            " dependency_id, state, fence, max_attempts, deadline) VALUES (%s, %s, %s, 'publish',"
            " %s, %s, 'done', 0, 1, clock_timestamp() + interval '1 day')",
            outbox, scope, self.tenant, effect, batch_id,
        )  # fmt: skip
        policy = {
            "batch_id": batch_id,
            "acceptance_decision_ref": body["acceptance_decision_ref"],
            "policy_binding": current_use_binding("store"),
        }
        self.x(
            "INSERT INTO engine_p2.native_batch VALUES (%s, %s, %s::jsonb, %s::jsonb, %s, %s, %s,"
            " %s, %s, NULL, %s, %s)",
            batch_id, scope, encode(dict(body)).decode(), encode(policy).decode(), "0" * 63 + "6",
            "0" * 63 + "7", body["manifest_hash"], body["accepted_at"], outbox,
            effect, "0" * 63 + "8",
        )  # fmt: skip
        for observation in body["observation_refs"]:
            self.x(
                "INSERT INTO engine_p2.native_batch_member VALUES (%s, %s)", batch_id, observation
            )

    def semantic_job(
        self,
        job_id: str,
        scope: str,
        parent: str,
        cancellation: str,
        effect_key: str | None = None,
        **changes: Any,
    ) -> None:
        """A kernel child of ``parent`` in its scope and cancellation scope under the root (the
        later semantic group's participant), claimed at fence 1; ``changes`` replace members of
        its plan."""
        job = plan(
            job_id, scope_id=scope, tenant_id=self.tenant, ledger_id=ROOT, parent=parent,
            cancellation=cancellation, lease_key=f"lease-{job_id}", approved=limits(),
            effect_key=effect_key,
        )  # fmt: skip
        job = replace(job, created_at=self.now(), not_before=self.now())
        job = replace(job, deadline_at=self.now().replace(year=self.now().year + 5), **changes)
        register_job(self.conn, job, AUTHORITY, context(scope, self.tenant))
        JOBS_BY_ID[job_id] = scope
        self.claim(job_id)

    def stage_content(self) -> None:
        """The D202 content manifest of the later semantic group, with its schema revision."""
        self.x(
            "INSERT INTO engine_p2.schema_revision VALUES (%s, '1', %s, %s, 'id_version')"
            " ON CONFLICT DO NOTHING",
            D202_SCHEMA_ID, D202_CONTRACTS_SHA256, D202_CONTRACTS_SHA256,
        )  # fmt: skip
        self.stage(copy.deepcopy(_e201()["records"][148]["body"]), "A", D202_SCHEMA_ID)

    def refence(self, job_id: str) -> Any:
        """A lost acknowledgement: the holder records a transient failure, then the job is
        claimed again at the next fence."""
        from engine.execution import AttemptOutcome, finish

        from .execution import attempt

        scope = JOBS_BY_ID.get(job_id) or next(s for s, (j, _) in JOBS.items() if j == job_id)
        held = self.claims[job_id]
        outcome = AttemptOutcome(held.attempt_id, "known_no_effect", "transient", attempt())
        finish(self.conn, job_id, held.fence, outcome, context(scope, self.tenant),
               uniform=lambda a, b: 0.0)  # fmt: skip
        self.x("UPDATE g2_contract.worker_lease SET next_attempt_at = NULL WHERE job_id = %s",
               job_id)  # fmt: skip
        return self.claim(job_id, attempt_id=f"{job_id}-refenced")

    def claim_of(self, job_id: str) -> Any:
        """The seed's claim of ``job_id`` read back in a later connection (the seed claims the
        scopes' jobs in order, attempt ``<job>-attempt-<index>``)."""
        from engine.execution import Claim

        fence, until = self.value(
            "SELECT fence, lease_until FROM g2_contract.worker_lease WHERE job_id = %s", job_id
        )
        index = [j for j, _ in JOBS.values()].index(job_id)
        return Claim(job_id, f"{job_id}-attempt-{index}", int(fence), until, 1)

    def batch_scope(self, batch_id: str) -> str:
        return str(self.value("SELECT scope_id FROM engine_p2.native_batch WHERE batch_id = %s",
                              batch_id))  # fmt: skip

    def native_counts(self) -> dict[str, int]:
        return {
            t: self.count(t)
            for t in (
                "g2_contract.validated_record",
                "g2_contract.native_occurrence",
                "engine_p2.native_handle_v2",
                "engine_p2.native_handle_attachment",
                "engine_p2.source_subject",
                "engine_p2.observation_subject",
                "g2_contract.commit_point",
                "g2_contract.outbox",
                "engine_p2.commit_group",
                "engine_p2.artifact_version",
            )
        }


def accept(
    world: CommitWorld,
    proposal: Mapping[str, Any] | None = None,
    *,
    use: FixtureUse | None = None,
    current: CurrentGates | None = None,
    tenant: str = TENANT,
) -> Registration:
    """``accept_registration`` inside the world's open (rolled-back) transaction."""
    return accept_registration(
        world.conn, copy.deepcopy(dict(proposal or registration_proposal())), tenant_id=tenant,
        validator=validator(), gates=current or gates(use), retention_ref=RETENTION,
    )  # fmt: skip


def register(
    conn: Connection,
    proposal: Mapping[str, Any] | None = None,
    *,
    use: FixtureUse | None = None,
    current: CurrentGates | None = None,
    tenant: str = TENANT,
) -> Registration:
    """``register_native_handles`` on the idle ``conn`` (acting for ``tenant``, as a caller sets
    ``app.tenant_id``) with the fixture witness and use gate."""
    conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (tenant,))
    conn.commit()
    return register_native_handles(
        conn, copy.deepcopy(dict(proposal or registration_proposal())), tenant_id=tenant,
        validator=validator(), gates=current or gates(use), retention_ref=RETENTION,
    )  # fmt: skip


def writer_database(
    cluster: PgCluster, factory: RowSecurityFactory, prefix: str = "native_handles"
) -> RowSecurityDb:
    """A row-security installation whose owner is a member of its validated-writer role, so the
    AM-02 writer-only tenantless path applies to the owner's handle rows (test-only grant)."""
    db = factory(prefix)
    writer = db.binding.role("validated_writer")
    cluster.admin_execute(f'GRANT "{writer}" TO "{db.migrator}"')
    return db


def seeds() -> list[dict[str, Any]]:
    """Deep copies of the registry plan's two seeds (permit, licence)."""
    return copy.deepcopy(d201_registry(1)["seeds"])


def native_proposal(
    world: NativeWorld,
    plan_seeds: list[dict[str, Any]],
    *,
    name: str,
    owning: list[str],
    read: list[str] | None = None,
    vector: list[tuple[str, int]] | None = None,
    heads: list[dict[str, Any]] | None = None,
    new_handles: list[str] | None = None,
    impact: dict[str, Any] | None = None,
    lineage: dict[str, Any] | None = None,
    batches: list[dict[str, Any]] | None = None,
    observation_ids: list[str] | None = None,
    stage_scope: str = "A",
) -> dict[str, Any]:
    """A registration command over freshly staged plan, allocation, impact and lineage artifacts
    named after ``name`` (refingerprinted; the attempt keeps the trace's participants of
    ``owning``; ``observation_ids`` replaces only the lineage's observation list; the artifacts
    are staged in ``stage_scope``)."""
    plan_body = sealed("NativeHandlePlan", f"plan-{name}", {"seeds": plan_seeds})
    plan_ref = plan_body["artifact"]
    batch_refs = batches if batches is not None else [
        {"contract_owner": "C201.NativeAcceptedBatchV2", "id": b["id"],
         "evidence_locator": b["evidence_locator"]}
        for s in plan_seeds for b in s["accepted_batch_refs"]
    ]  # fmt: skip
    scope_of = {"A": "A", "B": "B"}
    allocations = sorted(
        (
            {"effect_key": encode(["native_handles", s["id"]]).decode(),
             "owning_scope_id": scope_of[world.batch_scope(s["accepted_batch_refs"][0]["id"])]}
            for s in plan_seeds
        ),
        key=lambda a: a["effect_key"].encode(),
    )  # fmt: skip
    staged = {
        "proposed_content_manifest": plan_body,
        "allocation_manifest_ref": sealed(
            "EffectAllocationManifest", f"allocation-{name}",
            {"form": "inline", "allocations": allocations, "complete": True},
        ),
        "impact_manifest": sealed("NativeHandleImpact", f"impact-{name}", impact or {
            "complete": True,
            "new_handles": (
                new_handles if new_handles is not None else [s["id"] for s in plan_seeds]
            ),
            "tuple_collisions": [],
        }),
        "lineage_manifest": sealed("NativeHandleDependencies", f"lineage-{name}", lineage or {
            "seeds": plan_ref, "native_batches": batch_refs, "complete": True,
            "observation_ids": (
                observation_ids if observation_ids is not None
                else [o["id"] for s in plan_seeds for o in s["observation_refs"]]
            ),
        }),
    }  # fmt: skip
    body = registration_proposal()
    effect = body["effect"]
    for role, record in staged.items():
        world.stage(record, stage_scope, D201_SCHEMA_ID)
        effect[role] = record["artifact"]
    effect["group_id"], effect["effect_key"] = f"G-{name}", f"native-register-{name}"
    effect["owning_scope_ids"], effect["read_scope_ids"] = list(owning), list(read or owning)
    effect["input_vector"] = [
        {"scope_id": s, "sequence": n}
        for s, n in (vector or [(s, 0) for s in sorted({*owning, *(read or [])})])
    ]
    effect["expected_heads"] = heads if heads is not None else [
        {"scope_id": s, "kind": "scope_manifest", "object_id": s, "version": None, "revision": 0}
        for s in owning
    ]  # fmt: skip
    effect["native_batches"] = batch_refs
    body["attempt"]["participants"] = [
        p for p in body["attempt"]["participants"] if p["scope_id"] in owning
    ]
    return refingerprint(body)


def legacy_handle(
    world: NativeWorld, handle_id: str, seed: Mapping[str, Any], *, scope: str = "A"
) -> str:
    """A genuine legacy F3 handle holding ``seed``'s tuple, at an earlier commit of ``scope``
    (installation-owner rows: the legacy F3 writer's)."""
    storage = f"legacy-{handle_id}"
    world.base_commit(scope, 1)
    body: dict[str, object] = {"id": handle_id, "legacy": "F3 body kept unchanged"}
    CoreContractRows(world.conn, integrated=True, seed=False).validated_record(
        storage, "F3.SourceRecordHandle", body=body, object_id=handle_id, tenant_id=None,
        scope_id=scope,
    )  # fmt: skip
    world.x(
        "INSERT INTO g2_contract.native_occurrence VALUES (%s, %s, %s, %s, %s, %s, %s::text[],"
        " %s::text[], %s, %s)",
        handle_id, storage, seed["resource_ref"]["id"], seed["resource_epoch"], seed["namespace"],
        seed["record_kind"], seed["native_key_fields"], seed["native_key_values"],
        seed["occurrence_discriminator"], seed["continuity"],
    )  # fmt: skip
    return storage


def permit_observation(
    world: NativeWorld, observation_id: str, batch_id: str, key_value: str, *, scope: str = "A"
) -> dict[str, Any]:
    """Another accepted permit observation in its own batch of ``scope`` (key ``key_value``), as
    the native acceptance owner leaves it, and a permit seed citing it (handle id still the
    trace's: callers rename it)."""
    obs = journey("primary_native_observation")
    obs.update(id=observation_id, native_key_values=[key_value])
    obs["fields"]["record_id"]["native_value"] = key_value
    batch = journey("primary_native_batch")
    batch.update(id=batch_id, observation_refs=[observation_id],
                 publication_idempotency_key=f"native-intake:{batch_id}")  # fmt: skip
    world.observation(obs, scope)
    world.native_batch(batch, scope)
    seed = seeds()[0]
    seed["native_key_values"] = [key_value]
    seed["observation_refs"] = [{"kind": "C201.NativeObservationV2", "id": observation_id}]
    seed["accepted_batch_refs"] = [
        {"contract_owner": "C201.NativeAcceptedBatchV2", "id": batch_id,
         "evidence_locator": f"synthetic://{batch_id}"}
    ]  # fmt: skip
    return seed


SECOND_TENANT = "t2"


@dataclass
class SecondTenant:
    """A second tenant ``t2`` in the same transaction: its own control scope ``C`` (first retained
    commit ``C:1``), root ``t2-root`` with its job ``t2-job-C`` claimed at fence 1, its own staged
    validator artifact and one accepted permit observation ``native-v2-t2`` in batch ``t2-batch``
    whose native tuple equals the trace's permit row (installation-owner rows, as the seed's)."""

    world: NativeWorld
    validator_artifact: dict[str, Any]

    @classmethod
    def seed(cls, first: NativeWorld) -> SecondTenant:
        from engine.execution import RecordAuthority

        world = NativeWorld(first.conn, tenant=SECOND_TENANT)
        world.x("SELECT set_config('app.tenant_id', %s, true)", SECOND_TENANT)
        world.x("INSERT INTO g2_contract.tenant VALUES (%s, 0, 0, 'active')", SECOND_TENANT)
        world.scope("C")
        authority = RecordAuthority("vr-policy-t2", "vr-retention-t2")
        rows = CoreContractRows(world.conn, integrated=True, seed=False)
        for storage, record_type in (
            ("vr-policy-t2", "F1.UseEvaluation"),
            ("vr-retention-t2", "F6.RetentionDisposition"),
        ):
            rows.validated_record(
                storage, record_type, body={"id": storage}, tenant_id=SECOND_TENANT,
                scope_id="authority-scope",
            )  # fmt: skip
        job = plan(
            "t2-job-C", scope_id="C", tenant_id=SECOND_TENANT, ledger_id="t2-root",
            cancellation="cancel-C", lease_key="lease-t2-job-C", approved=limits(),
        )  # fmt: skip
        job = replace(job, created_at=world.now(), not_before=world.now())
        job = replace(job, deadline_at=world.now().replace(year=world.now().year + 5))
        register_job(world.conn, job, authority, context("C", SECOND_TENANT))
        world.x(
            "UPDATE j1_contract.cancellation_scope SET generation = %s"
            " WHERE cancellation_scope_id = 'cancel-C'",
            GENERATION,
        )
        obs = journey("primary_native_observation")
        obs["id"] = "native-v2-t2"
        batch = journey("primary_native_batch")
        batch.update(id="t2-batch", observation_refs=["native-v2-t2"],
                     publication_idempotency_key="native-intake:t2")  # fmt: skip
        world.observation(obs, "C")
        world.native_batch(batch, "C")
        record = {k: v for k, v in d201_registry(4).items() if k != "artifact"}
        artifact = sealed("Validator", "validator-t2", record)
        world.stage(artifact, "C", D201_SCHEMA_ID)
        world.claim("t2-job-C", scope="C")
        return cls(world, artifact)

    @staticmethod
    def permit_seed(handle_id: str) -> dict[str, Any]:
        seed = seeds()[0]
        seed["id"] = handle_id
        seed["observation_refs"] = [{"kind": "C201.NativeObservationV2", "id": "native-v2-t2"}]
        seed["accepted_batch_refs"] = [
            {"contract_owner": "C201.NativeAcceptedBatchV2", "id": "t2-batch",
             "evidence_locator": "synthetic://t2"}
        ]  # fmt: skip
        return seed

    def proposal(self, seed: dict[str, Any], name: str, *, new: bool) -> dict[str, Any]:
        """A registration of ``seed`` owning ``C`` alone (``new``: the impact names it new)."""
        plan_body = sealed("NativeHandlePlan", f"plan-{name}", {"seeds": [seed]})
        batch_refs = [
            {"contract_owner": "C201.NativeAcceptedBatchV2", "id": b["id"],
             "evidence_locator": b["evidence_locator"]}
            for b in seed["accepted_batch_refs"]
        ]  # fmt: skip
        allocations = [
            {"effect_key": encode(["native_handles", seed["id"]]).decode(), "owning_scope_id": "C"}
        ]
        staged = {
            "proposed_content_manifest": plan_body,
            "allocation_manifest_ref": sealed(
                "EffectAllocationManifest", f"allocation-{name}",
                {"form": "inline", "allocations": allocations, "complete": True},
            ),
            "impact_manifest": sealed("NativeHandleImpact", f"impact-{name}", {
                "complete": True, "new_handles": [seed["id"]] if new else [],
                "tuple_collisions": [],
            }),
            "lineage_manifest": sealed("NativeHandleDependencies", f"lineage-{name}", {
                "seeds": plan_body["artifact"], "native_batches": batch_refs, "complete": True,
                "observation_ids": [o["id"] for o in seed["observation_refs"]],
            }),
        }  # fmt: skip
        body = registration_proposal()
        effect = body["effect"]
        for role, record in staged.items():
            self.world.stage(record, "C", D201_SCHEMA_ID)
            effect[role] = record["artifact"]
        effect.update(
            group_id=f"G-{name}", effect_key=f"native-register-{name}", root_budget_id="t2-root",
            owning_scope_ids=["C"], read_scope_ids=["C"],
            input_vector=[{"scope_id": "C", "sequence": 1}],
            expected_heads=[{"scope_id": "C", "kind": "scope_manifest", "object_id": "C",
                             "version": None, "revision": 0}],
            native_batches=batch_refs, validator_version=self.validator_artifact["artifact"],
        )  # fmt: skip
        participant = copy.deepcopy(body["attempt"]["participants"][0])
        participant.update(
            scope_id="C", job_id="t2-job-C", fence=self.world.claims["t2-job-C"].fence,
            cancellation_scope_id="cancel-C", cancellation_generation=GENERATION,
        )  # fmt: skip
        body["attempt"]["participants"] = [participant]
        return refingerprint(body)

    def accept(self, body: Mapping[str, Any]) -> Registration:
        """``accept_registration`` for ``t2`` with its own validator, in the open transaction."""
        own = NativeRegistrationValidator(VersionRef.from_json(self.validator_artifact["artifact"]))
        return accept_registration(
            self.world.conn, copy.deepcopy(dict(body)), tenant_id=SECOND_TENANT, validator=own,
            gates=gates(), retention_ref=RETENTION,
        )  # fmt: skip
