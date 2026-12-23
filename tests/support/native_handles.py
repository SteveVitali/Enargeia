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

    def claim(self, job_id: str, *, attempt_id: str | None = None) -> Any:
        from engine.execution import claim

        from .execution import attempt

        scope = JOBS_BY_ID.get(job_id) or next(s for s, (j, _) in JOBS.items() if j == job_id)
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
        batch_id = body["id"]
        outbox = f"outbox-{batch_id}"
        self.x(
            "INSERT INTO g2_contract.outbox (outbox_id, scope_id, tenant_id, kind, effect_key,"
            " dependency_id, state, fence, max_attempts, deadline) VALUES (%s, %s, %s, 'publish',"
            " %s, %s, 'done', 0, 1, clock_timestamp() + interval '1 day')",
            outbox, scope, self.tenant, f"native-accept:{batch_id}", batch_id,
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
            f"native-accept:{batch_id}", "0" * 63 + "8",
        )  # fmt: skip
        for observation in body["observation_refs"]:
            self.x(
                "INSERT INTO engine_p2.native_batch_member VALUES (%s, %s)", batch_id, observation
            )

    def semantic_job(self, job_id: str, scope: str, parent: str, cancellation: str) -> None:
        """A kernel child of ``parent`` in its scope and cancellation scope under the root (the
        later semantic group's participant), claimed at fence 1."""
        job = plan(
            job_id, scope_id=scope, tenant_id=self.tenant, ledger_id=ROOT, parent=parent,
            cancellation=cancellation, lease_key=f"lease-{job_id}", approved=limits(),
        )  # fmt: skip
        job = replace(job, created_at=self.now(), not_before=self.now())
        job = replace(job, deadline_at=self.now().replace(year=self.now().year + 5))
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
    """``register_native_handles`` on the idle ``conn`` with the fixture witness and use gate."""
    return register_native_handles(
        conn, copy.deepcopy(dict(proposal or registration_proposal())), tenant_id=tenant,
        validator=validator(), gates=current or gates(use), retention_ref=RETENTION,
    )  # fmt: skip


def writer_database(cluster: PgCluster, factory: RowSecurityFactory) -> RowSecurityDb:
    """A row-security installation whose owner is a member of its validated-writer role, so the
    AM-02 writer-only tenantless path applies to the owner's handle rows (test-only grant)."""
    db = factory("native_handles")
    writer = db.binding.role("validated_writer")
    cluster.admin_execute(f'GRANT "{writer}" TO "{db.migrator}"')
    return db
