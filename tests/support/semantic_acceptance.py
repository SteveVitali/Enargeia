"""A two-scope world in which the semantic acceptance act can run: the D201 starting state plus the
rows other owners will write (the ontology registry's predicates, the native owner's subjects, the
activation owner's sidecar, a retention policy). Synthetic fixture state only."""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Final

import psycopg

from engine.canonical_commits import ChangeProposal
from engine.canonical_content import ContentHandlers
from engine.codec import encode
from engine.schemas import C202
from engine.semantic_acceptance import (
    AcceptedChange,
    AssertionIdentity,
    SemanticAcceptance,
    key_of,
    stated_digests,
)

from .canonical_commits import (
    D202_SCHEMA_ID,
    RETENTION,
    TENANT,
    CommitWorld,
    _staged,
    decoded,
    gates,
    refingerprint,
)
from .canonical_content import (
    content_validator,
    sealed,
    staged_manifest,
    with_manifest,
)
from .database.contract_rows import CoreContractRows
from .postgres import PgCluster
from .semantic_eligibility import (
    ACTIVATION,
    MANIFEST,
    PROGRAM,
    RELATION,
    STATUS,
    AssertionWorld,
    standing_chain,
)

Doc = dict[str, Any]
UNTIL: Final = "2099-01-01T00:00:00Z"
PERMIT, LICENCE = "source-record-permit-0007", "source-record-licence-L001"
STATUS_ID, RELATION_ID = (
    AssertionIdentity("fixture-assertion-1", "1"),
    AssertionIdentity("fixture-assertion-2", "1"),
)
IDENTITIES: Final = {"expected-status": STATUS_ID, "expected-scoped-relation": RELATION_ID}
ROLE: Final = "source_effective"
MODULE, TYPE = "fixture-module", "Permit"
# The journey's link states the type of its target, so the licence is registered as what it is.
TYPES: Final = {PERMIT: TYPE, LICENCE: "License"}
KINDS: Final = (
    "text",
    "decimal",
    "boolean",
    "concept",
    "temporal",
    "identifier",
    "geometry",
    "native",
)


def standing_world() -> AssertionWorld:
    """The journey's assertions under an activation that is current at the database's clock."""
    chain = standing_chain(UNTIL)
    chain.tenant = TENANT
    return AssertionWorld(chain)


def acceptance(assertions: AssertionWorld, use: Any = None, **handler: Any) -> SemanticAcceptance:
    handlers = ContentHandlers().with_handler(assertions.handler(**handler))
    return SemanticAcceptance(content_validator(handlers), gates(use))


def connections(
    cluster: PgCluster, database: str, role: str
) -> Iterator[Callable[[], psycopg.Connection]]:
    """A factory of connections to ``database`` as ``role`` for the fixture tenant, all closed at
    the end."""
    opened = []

    def connect() -> psycopg.Connection:
        conn = cluster.connect(database, role=role)
        opened.append(conn)
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        conn.commit()
        return conn

    yield connect
    for conn in opened:
        conn.close()


@dataclass(frozen=True, slots=True)
class AcceptedCopy:
    """A database in which one change was accepted, and what the act answered."""

    database: str
    change: AcceptedChange


def accept(cluster: PgCluster, database: str, role: str) -> AcceptedChange:
    """The journey's change, accepted in ``database``."""
    assertions = standing_world()
    with cluster.role_conn(database, role) as conn:
        conn.execute("SELECT set_config('app.tenant_id', %s, false)", (TENANT,))
        proposal = change(CommitWorld(conn), assertions)
        conn.commit()
        return acceptance(assertions).commit(conn, proposal, IDENTITIES, tenant_id=TENANT)


def register(world: CommitWorld, assertions: AssertionWorld) -> None:
    """Every row the act needs and does not write."""
    x = world.x
    x(
        "INSERT INTO engine_p2.schema_revision VALUES (%s, '1', %s, %s, 'id_version')",
        C202.uri, C202.sha256, C202.sha256,
    )  # fmt: skip
    x("INSERT INTO engine_p2.module_revision VALUES (%s, '1', 'kernel', %s, '1', %s)",
      MODULE, C202.uri, "1" * 64)  # fmt: skip
    for kind in TYPES.values():
        x("INSERT INTO engine_p2.entity_type VALUES (%s, %s, 'source_record', 'source_occurrence')",
          kind, MODULE)  # fmt: skip
        x("INSERT INTO engine_p2.type_revision VALUES (%s, '1', %s, '1', %s)",
          kind, MODULE, "2" * 64)  # fmt: skip
    x("INSERT INTO engine_p2.concept_revision VALUES ('active', '1', %s, '1', 'status', %s)",
      MODULE, "3" * 64)  # fmt: skip
    x("INSERT INTO engine_p2.unit_definition VALUES ('m2', 'area', %s)", "4" * 64)
    x("INSERT INTO engine_p2.unit_definition VALUES ('kg', 'mass', %s)", "5" * 64)
    predicate(world, STATUS["predicate"]["id"], "text")
    predicate(world, RELATION["predicate"]["id"], "source_link", "native_relation")
    for kind in KINDS:
        predicate(world, f"predicate.{kind}", kind)
    predicate(world, "predicate.area", "decimal", unit_rule="explicit_unit", dimension="area")
    predicate(world, "predicate.price", "decimal", unit_rule="explicit_currency")
    rows = CoreContractRows(world.conn, integrated=True, seed=False)
    for record, kind in TYPES.items():
        rows.validated_record(f"storage-{record}", "F3.SourceRecordHandle", body={"id": record},
                              object_id=record, tenant_id=None, scope_id="A")  # fmt: skip
        x(
            "INSERT INTO g2_contract.native_occurrence VALUES (%s, %s, 'r', '1', 'n', %s,"
            " '{id}', ARRAY[%s], 'row', 'source_scoped')",
            record, f"storage-{record}", kind, record,
        )  # fmt: skip
        x("INSERT INTO engine_p2.source_subject VALUES (%s, %s, '1', 'fixture')", record, kind)
    world.stage_sealed("retention_policy", "scenario-retention", {"keep": "fixture"})
    for name in (PROGRAM, MANIFEST, ACTIVATION):
        stage_c202(world, assertions.chain.held(name).body)
    activate(world, assertions.chain.held(ACTIVATION).body)


def predicate(
    world: CommitWorld, name: str, kind: str, semantics: str = "literal", *,
    unit_rule: str = "none", dimension: str | None = None,
) -> None:  # fmt: skip
    world.x(
        "INSERT INTO engine_p2.predicate_revision VALUES (%s, '1', %s, '1', %s, %s, 'many', %s,"
        " %s, %s, %s)",
        name, MODULE, kind, semantics, unit_rule, dimension, ROLE, "6" * 64,
    )  # fmt: skip
    for record_type in TYPES.values():
        world.x("INSERT INTO engine_p2.predicate_domain VALUES (%s, '1', %s, '1')",
                name, record_type)  # fmt: skip
        if kind == "source_link":
            world.x("INSERT INTO engine_p2.predicate_range VALUES (%s, '1', %s, '1')",
                    name, record_type)  # fmt: skip


def stage_c202(world: CommitWorld, body: Mapping[str, Any], scope: str = "A") -> None:
    ref = body["artifact"]
    world.x(
        "INSERT INTO engine_p2.artifact_version VALUES (%s, %s, %s, %s, %s, '1', %s::jsonb, NULL,"
        " %s, 'fixture', 'engine-cjson/1', '{}'::jsonb, %s, clock_timestamp(), 'fixture')",
        scope, ref["kind"], ref["id"], ref["version"], C202.uri, encode(dict(body)).decode(),
        ref["digest"], RETENTION,
    )  # fmt: skip


def activate(world: CommitWorld, binding: Mapping[str, Any], scope: str = "A") -> None:
    """The rows the activation owner leaves for ``binding``."""
    ref, program = binding["artifact"], binding["program_ref"]
    manifest = binding["dependency_manifest_ref"]
    world.x(
        "INSERT INTO g2_contract.outbox VALUES (%s, %s, %s, 'publish', %s, 'activation', 'pending',"
        " 0, NULL, 0, 5, %s, NULL)",
        binding["outbox_ref"], scope, world.tenant, binding["effect_key"], UNTIL,
    )  # fmt: skip
    world.x(
        "INSERT INTO engine_p2.activation_binding VALUES (%s, %s, %s, 'ActivationBinding',"
        " 'SemanticProgram', %s, %s, %s, 'DependencyManifest', %s, %s, %s, %s, %s, %s, %s, %s)",
        ref["id"], ref["version"], scope, scope, program["id"], program["version"], scope,
        manifest["id"], manifest["version"], binding["effect_key"], binding["effect_fingerprint"],
        binding["effective_at"], binding["expires_at"], binding["outbox_ref"],
    )  # fmt: skip
    world.x("INSERT INTO engine_p2.activation_head VALUES (%s, 'fixture', %s, %s, 1)",
            scope, ref["id"], ref["version"])  # fmt: skip


def at_epoch(world: CommitWorld, assertions: AssertionWorld, epoch: int) -> None:
    """Both scopes, the activation and what is proposed under it, at another policy epoch."""
    chain, old = assertions.chain, assertions.chain.ref(ACTIVATION)
    chain.reseal(ACTIVATION, lambda b: b.update(policy_epoch=epoch))
    body = chain.held(ACTIVATION).body
    world.x("UPDATE g2_contract.control_scope SET policy_epoch = %s", epoch)
    world.x(
        "UPDATE engine_p2.artifact_version SET digest = %s, body = %s::jsonb"
        " WHERE artifact_id = %s AND digest = %s",
        body["artifact"]["digest"], encode(dict(body)).decode(), old["id"], old["digest"],
    )  # fmt: skip
    standing = assertions.standing_assertion

    def rebound(body: Doc, until: str) -> Doc:
        found = standing(body, until)
        binding = found["current_policy_binding"]
        binding["current_policy_epoch_at_gate"] = epoch
        binding["f1_evaluation"]["policy_epoch"] = epoch
        return found

    assertions.standing_assertion = rebound  # type: ignore[method-assign]
    world.conn.commit()


def change(
    world: CommitWorld,
    assertions: AssertionWorld,
    *,
    contents: Callable[[list[Doc]], None] = lambda _: None,
    edit: Callable[[Doc], None] = lambda _: None,
    name: str = "acceptance-content",
    base: int = 1,
) -> ChangeProposal:
    """The two-scope proposal over the journey's assertions, staged in the open transaction.
    ``contents`` changes the assertions and ``edit`` the whole proposal; ``base`` is the
    sequence of each scope it was computed at."""
    body = {k: v for k, v in staged_manifest(world).items() if k != "artifact"}
    effects = [assertions.standing_assertion(b, UNTIL) for b in (STATUS, RELATION)]
    contents(effects)
    body["assertion_effects"] = effects
    for cut in body["base_snapshot"]:
        cut["sequence"] = base
    lineage = agreeing_lineage(effects, f"lineage-{name}")
    world.stage(lineage, "A", D202_SCHEMA_ID)
    body["dependency_manifest_ref"] = lineage["artifact"]
    record = sealed("ContentManifest", name, copy.deepcopy(body))
    world.stage(record, "A", D202_SCHEMA_ID)
    proposal = with_manifest(record["artifact"])
    proposal["effect"]["lineage_manifest"] = lineage["artifact"]
    proposal["effect"]["activation_refs"] = [assertions.chain.ref(ACTIVATION)]
    edit(proposal)
    return decoded(refingerprint(proposal))


def agreeing_lineage(bodies: Sequence[Doc], name: str) -> Doc:
    """D201's manifest ``lineage-AB``, which its schema examples 10 and 11 agree with, where it
    names each parent by the digest that ``bodies`` name it by."""
    body = {k: v for k, v in _staged()["lineage_manifest"][0].items() if k != "artifact"}
    body = copy.deepcopy(body)
    named = stated_digests(bodies)
    for edge in body["edges"]:
        found = named.get(key_of(edge["parent"]), set())
        if len(found) == 1 and "digest" in edge["parent"]:
            (edge["parent"]["digest"],) = found
    return sealed("DependencyManifest", name, body)


def rows_written(conn: psycopg.Connection[Any]) -> dict[str, int]:
    """The count of every row the act writes, the kernel's included."""
    world = CommitWorld(conn)
    own = ("assertion_version", "assertion_index", "temporal_extent", "assertion_dependency")
    found = world.written() | {t: world.count(f"engine_p2.{t}") for t in own}
    conn.rollback()
    return found
