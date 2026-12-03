"""A module version is exactly the closed E201 OntologyVersion and its signatures mean one thing.

The decoder accepts exactly the pinned definition (every member, no other, the Ref one-of with an
exact digest); the meaning checks refuse unresolvable, ambiguous or mis-kinded signatures; the
version identity is the sole codec's logical-artifact/1 digest of the exact submitted document.
REQ-P2-ONT-0002 (AC2, AC3); ADR-122 §2.
"""

from __future__ import annotations

import copy

import pytest

from engine.codec import conformance, digest, load_pinned_json, owner_digest
from engine.ontology import (
    ContractRef,
    ShapeError,
    decode_module_version,
    signature_problems,
    version_digest,
    version_record,
)
from tests.engine.ontology.support import pinned
from tests.support.ontology import (
    module_document,
    organizations,
    permits,
    predicate_row,
    ref,
    type_ref,
    type_row,
)
from tests.support.paths import REPO_ROOT

E201 = "docs/design/engine-phase2/E201-contracts.json"


def _definition(name):
    return pinned(E201)["$defs"][name]


def _codes(document):
    with pytest.raises(ShapeError) as refused:
        decode_module_version(document)
    return {(p.pointer, p.code) for p in refused.value.problems}


def _meaning(document, resolve=lambda ref: None):
    return {
        (p.pointer, p.code) for p in signature_problems(decode_module_version(document), resolve)
    }


def test_a_valid_version_decodes_to_its_typed_signatures():
    version = decode_module_version(permits())
    assert (version.module_id, version.version, version.horizon_ids) == ("permits", "1", ("H3",))
    assert [t.grain.id for t in version.type_signatures] == ["permit", "permit_revision"]
    status = version.predicate("work_status")
    assert status is not None
    assert (status.literal_type, status.cardinality, status.temporal_mode) == (
        "concept",
        "one",
        "state_interval",
    )
    assert version.document() == permits()
    assert _meaning(permits()) == set()


@pytest.mark.parametrize("member", list(_definition("OntologyVersion")["required"]))
def test_every_pinned_required_member_is_required(member):
    document = permits()
    del document[member]
    assert (f"/{member}", "required") in _codes(document)


def test_the_member_set_is_closed_as_pinned():
    pinned_members = set(_definition("OntologyVersion")["properties"])
    assert pinned_members == set(permits())
    assert ("/extension", "additional_property") in _codes({**permits(), "extension": {}})
    row = permits()
    row["type_signatures"][0]["payload_schema"] = {"type": "object"}
    assert ("/type_signatures/0/payload_schema", "additional_property") in _codes(row)


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        pytest.param(
            {"version": "1"},
            ("/compatibility_plan_ref/digest", "required"),
            id="version-without-digest",
        ),
        pytest.param(
            {"version": "1", "digest": "A" * 64},
            ("/compatibility_plan_ref/digest", "pattern"),
            id="uppercase-digest",
        ),
        pytest.param({"kind": ""}, ("/compatibility_plan_ref/kind", "string"), id="empty-kind"),
        pytest.param({"id": "x" * 257}, ("/compatibility_plan_ref/id", "string"), id="long-id"),
    ],
)
def test_a_ref_is_exactly_a_versioned_or_unversioned_ref(change, expected):
    document = permits()
    document["compatibility_plan_ref"] = {**document["compatibility_plan_ref"], **change}
    assert expected in _codes(document)


def test_cardinality_definition_and_horizon_bounds_follow_the_pin():
    pinned_cardinality = _definition("OntologyVersion")["properties"]["predicate_signatures"][
        "items"
    ]["properties"]["cardinality"]["enum"]
    assert pinned_cardinality == ["one", "many"]
    document = permits()
    document["predicate_signatures"][0]["cardinality"] = "several"
    document["type_signatures"][0]["definition"] = "x" * 4097
    document["horizon_ids"] = []
    assert {
        ("/predicate_signatures/0/cardinality", "enum"),
        ("/type_signatures/0/definition", "string"),
        ("/horizon_ids", "min_items"),
    } <= _codes(document)


@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        pytest.param(
            lambda d: d["type_signatures"].append(type_row("permit", "permit")),
            ("/type_signatures/2/type_id", "duplicate_type"),
            id="duplicate-type",
        ),
        pytest.param(
            lambda d: d["predicate_signatures"][0].update(
                subject_type_ref=type_ref("permits", "inspection")
            ),
            ("/predicate_signatures/0/subject_type_ref", "type_unresolved"),
            id="unknown-type",
        ),
        pytest.param(
            lambda d: d["predicate_signatures"][0].update(
                subject_type_ref=ref("OntologyType", "permits/permit", "1")
            ),
            ("/predicate_signatures/0/subject_type_ref", "own_type_ref_versioned"),
            id="own-type-pinned",
        ),
        pytest.param(
            lambda d: d["predicate_signatures"][0].update(
                subject_type_ref=type_ref("organizations", "party", ("1", "a" * 64))
            ),
            ("/predicate_signatures/0/subject_type_ref", "type_dependency_undeclared"),
            id="undeclared-dependency",
        ),
        pytest.param(
            lambda d: d["predicate_signatures"][0].update(literal_type="text"),
            ("/predicate_signatures/0", "value_kind"),
            id="object-and-literal",
        ),
        pytest.param(
            lambda d: d["predicate_signatures"][1].update(literal_type=None),
            ("/predicate_signatures/1", "value_kind"),
            id="neither-object-nor-literal",
        ),
        pytest.param(
            lambda d: d["predicate_signatures"][2].update(literal_type="float"),
            ("/predicate_signatures/2/literal_type", "unsupported_literal_type"),
            id="unsupported-literal",
        ),
        pytest.param(
            lambda d: d["predicate_signatures"][0].update(
                temporal_policy_ref=ref("TemporalPolicy", "eventually")
            ),
            ("/predicate_signatures/0/temporal_policy_ref", "temporal_mode"),
            id="clock",
        ),
        pytest.param(
            lambda d: d["type_signatures"][0].update(identity_policy_ref=ref("NameHash", "permit")),
            ("/type_signatures/0/identity_policy_ref", "policy_ref_kind"),
            id="grain-kind",
        ),
        pytest.param(
            lambda d: (
                d["type_signatures"][0]["parent_type_refs"].append(
                    type_ref("permits", "permit_revision")
                ),
                d["type_signatures"][1]["parent_type_refs"].append(type_ref("permits", "permit")),
            ),
            ("/type_signatures", "type_cycle"),
            id="type-cycle",
        ),
        pytest.param(
            lambda d: d.update(compatibility_plan_ref=ref("BreakingMigration", "m")),
            ("/compatibility_plan_ref", "breaking_migration_not_exact"),
            id="inexact-migration",
        ),
        pytest.param(
            lambda d: d.update(compatibility_plan_ref=ref("SilentUpgrade", "m")),
            ("/compatibility_plan_ref/kind", "compatibility_plan_kind"),
            id="plan-kind",
        ),
        pytest.param(
            lambda d: d.update(horizon_ids=["H3", "H3"]),
            ("/horizon_ids", "duplicate_horizon"),
            id="duplicate-family",
        ),
        pytest.param(
            lambda d: d.update(dependency_refs=[ref("OntologyVersion", "permits", "1")]),
            ("/dependency_refs/0", "dependency_repeated"),
            id="self-dependency",
        ),
        pytest.param(
            lambda d: d.update(dependency_refs=[ref("OntologyVersion", "zoning", "1")]),
            ("/dependency_refs/0", "dependency_unregistered"),
            id="unknown-dependency",
        ),
    ],
)
def test_a_signature_problem_is_refused_at_its_pointer(mutate, expected):
    document = permits()
    mutate(document)
    assert expected in _meaning(document)


def test_a_dependency_type_resolves_only_through_its_exact_declared_version():
    orgs = decode_module_version(organizations())
    digest_hex = version_digest(orgs)
    exact = ContractRef(
        ref("x", "x")["schema_uri"], "OntologyVersion", "organizations", "1", digest_hex
    )
    party = type_ref("organizations", "party", ("1", digest_hex))
    document = permits(dependencies=(exact.to_json(),))
    document["predicate_signatures"].append(
        predicate_row("applicant", type_ref("permits", "permit"), object_type=party)
    )
    known = {exact: orgs}
    assert _meaning(document, known.get) == set()
    document["predicate_signatures"][-1]["object_type_ref"] = type_ref(
        "organizations", "party", ("1", "0" * 64)
    )
    assert ("/predicate_signatures/3/object_type_ref", "type_dependency_undeclared") in _meaning(
        document, known.get
    )


def test_the_identity_is_the_codec_logical_artifact_digest_of_the_exact_document():
    """Identity is the sole codec's logical-artifact/1 over {artifact, schema_uri, document}:
    order-independent, but any changed value (one character of a definition) changes it."""
    version = decode_module_version(permits())
    expected = digest("logical-artifact/1", version_record(version)).hex
    assert version_digest(version) == expected
    assert owner_digest("logical-artifact/1", version_record(version)).hex == expected
    reordered = dict(reversed(list(permits().items())))
    assert version_digest(decode_module_version(reordered)) == expected
    edited = copy.deepcopy(permits())
    edited["type_signatures"][0]["definition"] += "."
    assert version_digest(decode_module_version(edited)) != expected


def test_the_codec_reproduces_the_pinned_d201_vectors_the_identity_relies_on():
    """The identity's codec is the one that passes D201's pinned codec and digest vectors."""

    def load(path, sha256):
        return load_pinned_json((REPO_ROOT / path).read_bytes(), sha256, path)

    fixtures = load(conformance.D201_FIXTURES_PATH, conformance.D201_FIXTURES_SHA256)
    assert fixtures["digest_vectors"]
    assert conformance.digest_vector_problems(fixtures["digest_vectors"]) == []
    contracts = load(conformance.D201_CONTRACTS_PATH, conformance.D201_CONTRACTS_SHA256)
    assert conformance.codec_vector_problems(contracts["x-codec-vectors"]) == []


def test_unused_module_document_builder_is_exact():
    """The test builder emits exactly the pinned member set (a guard on the fixtures)."""
    assert set(module_document("m", "1", ("H1",), [], [])) == set(
        _definition("OntologyVersion")["properties"]
    )


@pytest.mark.parametrize("bad", [["H1"], {"H": 1}, ["H3"], 7, None])
def test_P03_every_malformed_horizon_is_a_shape_error(bad):
    """Audit P03 / review p1: a list or object horizon id escaped the decoder as a TypeError (a
    503 ``outcome_unknown`` and a burnt idempotency key over HTTP). Every malformed shape is a
    ``ShapeError`` at its pointer, like a hashable wrong value."""
    document = permits()
    document["horizon_ids"] = [bad]
    with pytest.raises(ShapeError) as refused:
        decode_module_version(document)
    assert ("/horizon_ids/0", "enum") in {(p.pointer, p.code) for p in refused.value.problems}
