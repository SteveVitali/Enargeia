"""The stored activation's equality and the accepted rows, member by member, on PostgreSQL. Each
test is one rolled-back transaction over synthetic fixture rows."""

from __future__ import annotations

import copy
import secrets
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.codec import encode
from engine.schemas import D201
from engine.semantic_acceptance import AssertionIdentity
from engine.semantic_acceptance.accepted_rows import Provenance, write_assertion
from engine.semantic_acceptance.activation_row import require_stored_activation
from engine.semantic_acceptance.index_rows import (
    IndexedAssertion,
    project_again,
    receipt_of,
    receipt_ref,
    resolve_body,
    semantic_digest,
)
from engine.semantic_acceptance.projection import IDENTIFIER_OCTETS
from engine.semantic_acceptance.registry_entries import UNIT, RegistryEntry, registered
from tests.support.canonical_commits import TENANT, CommitWorld
from tests.support.change_cases import (
    VALUES,
    decimal,
    identifier,
    link,
    literal,
    pointed,
    proposal,
)
from tests.support.semantic_acceptance import UNTIL, activate, stage_c202
from tests.support.semantic_eligibility import (
    ACTIVATION,
    MANIFEST,
    PROGRAM,
    RELATION,
    STATUS,
    AssertionWorld,
)

pytestmark = pytest.mark.pg
PROVENANCE = Provenance("a" * 64, "scenario-retention", "lineage-1")
ONE = AssertionIdentity("assertion-1", "1")


def binding_of(assertions: AssertionWorld) -> dict[str, Any]:
    return copy.deepcopy(dict(assertions.chain.held(ACTIVATION).body))


def code_of(world: CommitWorld, binding: dict[str, Any], tenant: str = TENANT,
            scopes: tuple[str, ...] = ("A", "B")) -> str:  # fmt: skip
    with pytest.raises(CommitRefusal) as caught:
        require_stored_activation(world.conn, binding, scopes, tenant)
    return f"{caught.value.code} {caught.value.detail}"


def test_the_stored_activation_is_the_eligible_one(
    acceptance_world: CommitWorld, assertions: AssertionWorld
) -> None:
    binding = binding_of(assertions)
    require_stored_activation(acceptance_world.conn, binding, ("A", "B"), TENANT)
    absent = code_of(acceptance_world, binding | {"artifact": binding["artifact"] | {"id": "no"}})
    assert absent.startswith("activation_unregistered")
    # another tenant's and another scope's are answered as one that does not exist
    assert code_of(acceptance_world, binding, "t2").startswith("activation_unregistered")
    elsewhere = code_of(acceptance_world, binding, scopes=("B",))
    assert elsewhere.startswith("activation_unregistered")


@pytest.mark.parametrize(
    ("statement", "expected"),
    [
        ("UPDATE engine_p2.activation_binding SET effect_key = 'x'", "/effect_key"),
        (f"UPDATE engine_p2.activation_binding SET fingerprint = '{'0' * 64}'",
         "/effect_fingerprint"),
        ("UPDATE engine_p2.activation_binding SET effective_at = effective_at"
         " + interval '1 microsecond'", "/effective_at"),
        ("UPDATE engine_p2.activation_binding SET expires_at = expires_at"
         " - interval '1 microsecond'", "/expires_at"),
        ("UPDATE engine_p2.activation_binding SET outbox_id = 'other-outbox'", "/outbox_ref"),
        ("UPDATE g2_contract.outbox SET scope_id = 'B' WHERE outbox_id ="
         " 'fixture-semantic-outbox'", "/outbox_ref"),
        ("UPDATE engine_p2.activation_binding SET program_id = 'other'", "/program_ref"),
        ("UPDATE engine_p2.activation_binding SET dependency_id = 'other'",
         "/dependency_manifest_ref"),
        (f"UPDATE engine_p2.artifact_version SET digest = '{'0' * 64}'"
         " WHERE artifact_id = 'program-1'", "/program_ref"),
        (f"UPDATE engine_p2.artifact_version SET digest = '{'0' * 64}'"
         " WHERE artifact_id = 'dependency-closure-1'", "/dependency_manifest_ref"),
        (f"UPDATE engine_p2.artifact_version SET digest = '{'0' * 64}'"
         " WHERE artifact_id = 'activation-1'", "activation_reference_differs"),
        ("UPDATE engine_p2.artifact_version SET body = body || '{\"policy_epoch\": 4}'"
         " WHERE artifact_id = 'activation-1'", "activation_body_differs"),
        (f"UPDATE engine_p2.artifact_version SET schema_uri = '{D201.uri}'"
         " WHERE artifact_id = 'activation-1'", "activation_schema_differs"),
        ("DELETE FROM engine_p2.activation_head", "activation_not_head"),
    ],
)  # fmt: skip
def test_one_differing_member_refuses(
    acceptance_world: CommitWorld, assertions: AssertionWorld, statement: str, expected: str
) -> None:
    chain = assertions.chain
    for name in (PROGRAM, MANIFEST):
        body = copy.deepcopy(dict(chain.held(name).body))
        body["artifact"] = body["artifact"] | {"id": "other"}
        stage_c202(acceptance_world, body)
    acceptance_world.x(
        "INSERT INTO g2_contract.outbox VALUES ('other-outbox', 'A', %s, 'publish', 'k', 'd',"
        " 'pending', 0, NULL, 0, 5, %s, NULL)", TENANT, UNTIL,
    )  # fmt: skip
    acceptance_world.x(statement)
    assert expected in code_of(acceptance_world, binding_of(assertions))


def test_a_program_in_a_scope_the_change_does_not_read_refuses(
    acceptance_world: CommitWorld, assertions: AssertionWorld
) -> None:
    body = copy.deepcopy(dict(assertions.chain.held(PROGRAM).body))
    body["artifact"] = body["artifact"] | {"id": "elsewhere"}
    stage_c202(acceptance_world, body, "B")
    acceptance_world.x("UPDATE engine_p2.activation_binding SET program_id = 'elsewhere',"
                       " program_scope = 'B'")  # fmt: skip
    binding = binding_of(assertions)
    binding["program_ref"] = binding["program_ref"] | {"id": "elsewhere"}
    acceptance_world.x("UPDATE engine_p2.artifact_version SET body = %s::jsonb"
                       " WHERE artifact_id = 'activation-1'", encode(binding).decode())  # fmt: skip
    assert "/scope" in code_of(acceptance_world, binding, scopes=("A",))
    require_stored_activation(acceptance_world.conn, binding, ("A", "B"), TENANT)


def written(world: CommitWorld, body: dict[str, Any], *columns: str) -> Any:
    write_assertion(world.conn, ONE, body, ("A", 1), PROVENANCE)
    return world.value(
        f"SELECT {', '.join(columns)} FROM engine_p2.assertion_index WHERE assertion_id = %s",
        ONE.assertion_id,
    )


@pytest.mark.parametrize(("kind", "value", "column", "expected"), VALUES)
def test_the_index_holds_a_value_exactly_or_says_it_does_not(
    acceptance_world: CommitWorld, assertions: AssertionWorld, kind: str, value: Any, column: str,
    expected: tuple[Any, ...],
) -> None:  # fmt: skip
    body = proposal(assertions, kind, value)
    row = written(acceptance_world, body, "projection_status", "value_state", column,
                  "unknown_reason")  # fmt: skip
    assert (*row[:2], pointed(row[2])) == expected
    assert (row[3] is None) == (expected[0] == "lossless")
    stored = acceptance_world.value("SELECT proposal_body FROM engine_p2.assertion_version"
                                    " WHERE assertion_id = %s", ONE.assertion_id)  # fmt: skip
    assert encode(stored) == encode(body)


@pytest.mark.parametrize(
    ("state", "status"),
    [("explicit_null", "native_only"), ("source_omitted", "native_only"),
     ("policy_omitted", "native_only"), ("xml_nil", "native_only"),
     ("unavailable", "unavailable"), ("empty_string", "native_only")],
)  # fmt: skip
def test_the_state_of_a_native_cell_is_kept(
    acceptance_world: CommitWorld, assertions: AssertionWorld, state: str, status: str
) -> None:
    value = copy.deepcopy(STATUS["value"])
    value["value"]["cell"].update(state=state, native_value=None, representation_value=None)
    row = written(acceptance_world, proposal(assertions, "native", value), "value_state",
                  "projection_status", "text_value")  # fmt: skip
    assert row == (state, status, None)


def test_a_known_extent_the_index_does_not_read_is_said_to_be_missing(
    acceptance_world: CommitWorld, assertions: AssertionWorld
) -> None:
    point = {"domain": "date", "literal": "2026-11-01", "precision": "day", "timezone_basis": None}
    extent = {"shape": "state_interval", "lower": point, "upper": None, "lower_state": "known",
              "upper_state": "unknown", "bounds": "[)", "uncertainty_reason": None}  # fmt: skip
    body = proposal(assertions, "text", literal("text", value="Issued"), valid_extent=extent)
    row = written(acceptance_world, body, "projection_status", "text_value", "valid_extent_id",
                  "unknown_reason")  # fmt: skip
    assert row == ("native_only", None, None, "a known valid extent is not read into the index")


def test_every_index_row_names_the_receipt_of_what_it_says(
    acceptance_world: CommitWorld, assertions: AssertionWorld
) -> None:
    body = proposal(assertions, "text", literal("text", value="Issued"))
    row = written(acceptance_world, body, "projection_receipt_ref", "projection_version")
    found = resolve_body(acceptance_world.conn, body)
    receipt = receipt_of(semantic_digest(ONE, body), "text", found.found, found.extent)
    assert row == (receipt_ref(receipt), "assertion-index/2")


def test_contrary_evidence_leaves_the_support_unresolved(
    acceptance_world: CommitWorld, assertions: AssertionWorld
) -> None:
    body = proposal(assertions, "text", literal("text", value="Issued"))
    body["contrary"] = copy.deepcopy(body["support"])
    assert written(acceptance_world, body, "support_state") == "unresolved"


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"predicate": {"id": "predicate.none", "version": "1"}}, "predicate_unregistered"),
        ({"subject": {"kind": "source_record", "id": "nobody"}}, "subject_unregistered"),
        ({"subject": {"kind": "entity", "id": "e", "identity_scope": "s",
                      "type": {"id": "Permit", "version": "1"}}}, "subject_unregistered"),
        ({"value": None, "object": {"kind": "entity", "id": "e", "identity_scope": "s",
                                    "type": {"id": "Permit", "version": "1"}}},
         "object_unregistered"),
        ({"value": literal("boolean", value=True)}, "value_kind_differs"),
        ({"value": {"kind": "geometry", "geometry": {}}}, "value_kind_differs"),
        ({"activation_ref": {"id": "none", "version": "1"}}, "accepted_row_refused"),
        ({"polarity": 0.5}, "assertion_not_exact"),
    ],
)  # fmt: skip
def test_a_row_its_registry_does_not_know_is_refused(
    acceptance_world: CommitWorld, assertions: AssertionWorld, changes: Any, code: str
) -> None:
    body = proposal(assertions, "text", literal("text", value="Issued")) | changes
    with pytest.raises(CommitRefusal) as caught:
        write_assertion(acceptance_world.conn, ONE, body, ("A", 1), PROVENANCE)
    assert caught.value.code == code


def test_a_predicate_takes_only_its_registered_subject_type(
    acceptance_world: CommitWorld, assertions: AssertionWorld
) -> None:
    acceptance_world.x("DELETE FROM engine_p2.predicate_domain")
    body = proposal(assertions, "text", literal("text", value="Issued"))
    with pytest.raises(CommitRefusal, match="predicate_endpoint_differs"):
        write_assertion(acceptance_world.conn, ONE, body, ("A", 1), PROVENANCE)


def test_the_digest_beside_the_body_is_its_own(
    acceptance_world: CommitWorld, assertions: AssertionWorld
) -> None:
    body = proposal(assertions, "text", literal("text", value="Issued"))
    assert written(acceptance_world, body, "semantic_digest") == semantic_digest(ONE, body)


def test_a_second_activation_does_not_stand_for_the_first(
    acceptance_world: CommitWorld, assertions: AssertionWorld
) -> None:
    second = binding_of(assertions)
    second["artifact"] = second["artifact"] | {"version": "2", "digest": "9" * 64}
    second |= {"effect_key": "second", "outbox_ref": "second-outbox"}
    stage_c202(acceptance_world, second)
    acceptance_world.x("DELETE FROM engine_p2.activation_head")
    activate(acceptance_world, second)
    require_stored_activation(acceptance_world.conn, second, ("A", "B"), TENANT)
    assert "activation_not_head" in code_of(acceptance_world, binding_of(assertions))


# --- the second projection version (ADR-316) ------------------------------------------------
def rows_of(world: CommitWorld, table: str) -> Any:
    found = world.conn.execute(f"SELECT to_jsonb(r) FROM engine_p2.{table} r").fetchall()
    return sorted((row for (row,) in found), key=str)


def linked(assertions: AssertionWorld, **changes: Any) -> dict[str, Any]:
    return proposal(assertions, "text", link(), predicate=RELATION["predicate"], **changes)


def test_a_link_is_one_row_of_its_own_to_a_registered_record(
    acceptance_world: CommitWorld, assertions: AssertionWorld
) -> None:
    write_assertion(acceptance_world.conn, ONE, linked(assertions), ("A", 1), PROVENANCE)
    found = acceptance_world.conn.execute(
        "SELECT l.target_record_id, l.target_type = s.registered_type, i.projection_status,"
        " i.value_kind, l.projection_receipt_ref = i.projection_receipt_ref"
        " FROM engine_p2.source_link_index l JOIN engine_p2.assertion_index i"
        " USING (assertion_id, version) JOIN engine_p2.source_subject s"
        " ON s.source_record_id = l.target_record_id"
    ).fetchall()
    target = RELATION["value"]["value"]["target"]["id"]
    assert found == [(target, True, "native_only", "source_link", True)]
    assert acceptance_world.count("engine_p2.entity_anchor") == 0


@pytest.mark.parametrize("target", ["nobody", None])
def test_a_link_to_an_unregistered_record_or_type_is_refused(
    acceptance_world: CommitWorld, assertions: AssertionWorld, target: str | None
) -> None:
    body = linked(assertions)
    if target is None:
        acceptance_world.x("DELETE FROM engine_p2.predicate_range")
    else:
        body["value"]["value"]["target"]["id"] = target
    expected = "predicate_endpoint_differs" if target is None else "source_link_target_unregistered"
    with pytest.raises(CommitRefusal, match=expected):
        write_assertion(acceptance_world.conn, ONE, body, ("A", 1), PROVENANCE)
    assert acceptance_world.count("engine_p2.assertion_version") == 0


def test_a_later_registration_changes_no_row_that_is_written_as_it_was(
    acceptance_world: CommitWorld, assertions: AssertionWorld
) -> None:
    """The unit is registered after the assertion was accepted (ADR-321 §2)."""
    world = acceptance_world
    body = proposal(assertions, "decimal", decimal("7", unit="km"))
    write_assertion(world.conn, ONE, body, ("A", 1), PROVENANCE)
    first, unit = rows_of(world, "assertion_index"), RegistryEntry(UNIT, "km")
    assert (first[0]["projection_status"], first[0]["unknown_reason"]) == (
        "native_only", "the unit is not registered",
    )  # fmt: skip
    assert registered(world.conn, [unit]) == {}
    world.x("INSERT INTO engine_p2.unit_definition VALUES ('km', 'length', repeat('7', 64))")
    assert registered(world.conn, [unit]) == {unit: "7" * 64}
    at = IndexedAssertion(ONE, "A", 1, PROVENANCE.lineage_id)
    assert project_again(world.conn, at, body, frozenset({unit})) is None
    assert rows_of(world, "assertion_index") == first
    assert project_again(world.conn, at, body) is None
    held = rows_of(world, "assertion_index")[0]
    assert (held["projection_status"], held["unit_id"]) == ("lossless", "km")


def test_the_longest_identifier_the_index_holds_fits_its_btree(
    acceptance_world: CommitWorld, assertions: AssertionWorld
) -> None:
    """Text that does not compress: PostgreSQL refuses an entry above 2,704 octets."""
    names = {m: secrets.token_hex(200) for m in ("issuer", "namespace", "program", "epoch")}
    body = proposal(assertions, "identifier",
                    identifier(literal=secrets.token_hex(200), **names))  # fmt: skip
    row = written(acceptance_world, body, "projection_status")
    assert row == "lossless" and IDENTIFIER_OCTETS == 2000
    stored = acceptance_world.conn.execute(
        "SELECT literal, issuer, namespace, program, epoch FROM engine_p2.identifier_value"
    ).fetchall()
    stated = body["value"]["literal"]
    members = ("literal", "issuer", "namespace", "program", "epoch")
    assert stored == [tuple(stated[m] for m in members)]


DERIVED = ("assertion_index", "source_link_index", "temporal_extent", "identifier_value")


@pytest.mark.parametrize("value", ["link", "identifier", "temporal"])
def test_index_rows_are_written_again_from_the_exact_body(
    acceptance_world: CommitWorld, assertions: AssertionWorld, value: str
) -> None:
    world = acceptance_world
    bodies = {
        "link": linked(assertions),
        "identifier": proposal(assertions, "identifier", identifier(issuer="city")),
        "temporal": proposal(
            assertions, "temporal", literal("temporal", value=dict(STATUS["valid_extent"]))
        ),
    }
    body = bodies[value]
    write_assertion(world.conn, ONE, body, ("A", 1), PROVENANCE)
    first = {table: rows_of(world, table) for table in DERIVED}
    accepted = rows_of(world, "assertion_version")
    at = IndexedAssertion(ONE, "A", 1, PROVENANCE.lineage_id)
    world.x("UPDATE engine_p2.assertion_index SET projection_version = 'assertion-index/1'")
    assert project_again(world.conn, at, body) is None
    assert {table: rows_of(world, table) for table in DERIVED} == first
    # no such commit: PostgreSQL refuses the row once the old ones are erased
    nowhere = IndexedAssertion(ONE, "A", 9, PROVENANCE.lineage_id)
    assert project_again(world.conn, nowhere, body) == "index_row_refused"
    assert {table: rows_of(world, table) for table in DERIVED} == first
    assert rows_of(world, "assertion_version") == accepted
