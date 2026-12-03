"""Assertion proposals are checked against their registered predicate signature, exactly.

A C202 AssertionProposalV2 (parsed by the sole codec from original bytes) conforms only with an
active module version's predicate: endpoint types (or declared descendants), each at the type's
grain, a value of the declared literal type (exact decimal strings, never a cast number), the
predicate's temporal mode and exact typed refs (native and logical stay distinct). A source-record
subject or an inherited native value stays permitted native evidence, never canonical. An extra
member is unvalidated extension JSON and is refused. Under a ``one`` predicate one extraction never
asserts two values for one subject. REQ-P2-ONT-0002 (AC2, AC3); ADR-122 §5.
"""

from __future__ import annotations

import copy

import pytest

from engine.codec import JsonNumber, encode, load_pinned_json, parse
from engine.ontology import (
    CANONICAL,
    NATIVE_EVIDENCE,
    REFUSED,
    OntologyRegistry,
    check_batch,
    check_proposal,
)
from engine.schemas import C202, json_instance, schema_validator
from tests.engine.ontology.support import REALM, activated, registered
from tests.support.ontology import c202_structure, organizations, permits
from tests.support.paths import REPO_ROOT

JOURNEY_PROPOSAL = "/x_review_journey/expected_emission/proposals/0"


def _journey_proposal():
    document = load_pinned_json((REPO_ROOT / C202.path).read_bytes(), C202.sha256, C202.path)
    return document["x_review_journey"]["expected_emission"]["proposals"][0]


def _entity(identifier, type_id, grain, version="1"):
    return {
        "kind": "entity",
        "id": identifier,
        "type": {"id": type_id, "version": version},
        "identity_scope": grain,
    }


def _status(**changes):
    """A permit work-status proposal (concept literal, state interval) over the journey base."""
    proposal = copy.deepcopy(_journey_proposal())
    proposal |= {
        "subject": _entity("permit-0007", "permits/permit", "permit"),
        "predicate": {"id": "permits/work_status", "version": "1"},
        "value": {
            "kind": "literal",
            "literal": {"kind": "concept", "id": "status/issued", "version": "1"},
        },
        "object": None,
        "valid_extent": {
            "shape": "state_interval",
            "lower": {
                "domain": "date",
                "literal": "2026-01-02",
                "precision": "day",
                "timezone_basis": None,
            },
            "upper": None,
            "lower_state": "known",
            "upper_state": "unbounded",
            "bounds": "[)",
            "uncertainty_reason": None,
        },
        "output_grain": "permit",
    }
    proposal.update(changes)
    return proposal


def _cost(value, **changes):
    literal = {
        "kind": "decimal",
        "value": value,
        "unit": None,
        "currency": "USD",
        "quantity_scope": None,
    }
    return _status(
        subject=_entity("revision-1", "permits/permit_revision", "permit_revision"),
        predicate={"id": "permits/estimated_cost", "version": "1"},
        value={"kind": "literal", "literal": literal},
        valid_extent={
            "shape": "point",
            "lower": {
                "domain": "date",
                "literal": "2026-01-02",
                "precision": "day",
                "timezone_basis": None,
            },
            "upper": None,
            "lower_state": "known",
            "upper_state": "unknown",
            "bounds": "closed_point",
            "uncertainty_reason": None,
        },
        output_grain="permit_revision",
        **changes,
    )


@pytest.fixture
def world():
    registry = OntologyRegistry()
    activated(registry, permits())

    def check(proposal):
        return check_proposal(
            proposal,
            lambda i, v: registry.resolve_predicate(REALM, i, v),
            lambda i, v: registry.resolve_type(REALM, i, v),
            c202_structure,
        )

    return registry, check


def _schema_valid(proposal):
    entry = "urn:enargeia:design:phase2:C202:contracts:1"
    return (
        schema_validator()
        .validate(
            json_instance(proposal),
            entry,
            "/$defs/AssertionProposalV2",
            version="1",
            digest=C202.sha256,
        )
        .valid
    )


def test_a_conforming_proposal_is_canonical_and_left_exactly_as_received(world):
    _, check = world
    proposal = _status()
    before = encode(proposal)
    result = check(proposal)
    assert (result.outcome, result.problems) == (CANONICAL, ())
    assert result.module_ref is not None and result.module_ref.id == "permits"
    assert encode(proposal) == before
    assert _schema_valid(proposal)
    epoch = proposal["current_policy_binding"]["f1_evaluation"]["policy_epoch"]
    assert isinstance(epoch, JsonNumber)  # exact number kept, never a float


def _problems(result):
    return {(p.pointer, p.code) for p in result.problems}


@pytest.mark.parametrize(
    ("proposal", "expected"),
    [
        pytest.param(
            _status(subject=_entity("r1", "permits/permit_revision", "permit_revision")),
            ("/subject/type", "subject_type_mismatch"),
            id="endpoint-type",
        ),
        pytest.param(
            _status(subject=_entity("p1", "permits/permit", "permit_revision")),
            ("/subject/identity_scope", "grain_mismatch"),
            id="subject-grain",
        ),
        pytest.param(
            _status(output_grain="permit_revision"),
            ("/output_grain", "grain_mismatch"),
            id="output-grain-upgrade",
        ),
        pytest.param(
            _status(value={"kind": "literal", "literal": {"kind": "text", "value": "issued"}}),
            ("/value/literal/kind", "literal_type_mismatch"),
            id="value-type",
        ),
        pytest.param(
            _status(valid_extent=_cost("1")["valid_extent"]),
            ("/valid_extent/shape", "temporal_mode_mismatch"),
            id="clock",
        ),
        pytest.param(
            _status(object=_entity("p2", "permits/permit", "permit")),
            ("/object", "object_on_literal"),
            id="object-on-literal",
        ),
        pytest.param(
            _status(predicate={"id": "permits/zoning_use", "version": "1"}),
            ("/predicate", "predicate_unregistered"),
            id="unknown-predicate",
        ),
        pytest.param(
            _status(predicate={"id": "permits/work_status", "version": "9"}),
            ("/predicate", "predicate_unregistered"),
            id="unknown-version",
        ),
        pytest.param(
            {**_status(), "canonical_extension": {"anything": True}},
            ("/canonical_extension", "unvalidated_extension"),
            id="extension-json",
        ),
        pytest.param(
            _status(replaces=[{"kind": "F2.NativeObservation", "id": "x", "version": "1"}]),
            ("/replaces/0", "ref_form"),
            id="native-ref-as-version",
        ),
        pytest.param(
            _status(extraction_ref={"kind": "extraction_run", "id": "e"}),
            ("/extraction_ref", "ref_form"),
            id="version-ref-as-native",
        ),
    ],
)
def test_a_signature_violation_is_refused_at_its_pointer(world, proposal, expected):
    _, check = world
    result = check(proposal)
    assert result.outcome == REFUSED
    assert expected in _problems(result)


def test_a_decimal_stays_an_exact_decimal_string_and_a_number_is_never_cast(world):
    _, check = world
    assert check(_cost("1.20")).outcome == CANONICAL
    assert check(_cost("1.20")).identity != check(_cost("1.2")).identity
    number = parse(b"1.20")
    refused = check(_cost(number))
    assert refused.outcome == REFUSED
    assert ("/value/literal/value", "inexact_number") in _problems(refused)
    assert check(_cost("1e3")).outcome == REFUSED


def test_unknown_native_evidence_is_retained_without_a_canonical_upgrade(world):
    """The journey's own proposal (a source-record subject, an inherited native value) and an
    inherited native value for a typed predicate both stay native evidence."""
    _, check = world
    native_value = _journey_proposal()["value"]
    retained = check(_status(value=native_value))
    assert (retained.outcome, retained.problems) == (NATIVE_EVIDENCE, ())
    source_subject = check(_status(subject={"kind": "source_record", "id": "rec-7"}))
    assert (source_subject.outcome, source_subject.problems) == (NATIVE_EVIDENCE, ())


def test_a_native_occurrence_subject_is_canonical_only_for_a_native_grain_predicate():
    registry = OntologyRegistry()
    activated(registry, organizations())
    proposal = _status(
        subject={"kind": "source_record", "id": "rec-7"},
        predicate={"id": "organizations/native_describes", "version": "1"},
        value=None,
        object=_entity("party-1", "organizations/party", "source_party"),
        valid_extent=_cost("1")["valid_extent"],
        output_grain="native_record_occurrence",
    )
    result = check_proposal(
        proposal,
        lambda i, v: registry.resolve_predicate(REALM, i, v),
        lambda i, v: registry.resolve_type(REALM, i, v),
        c202_structure,
    )
    assert (result.outcome, result.problems) == (CANONICAL, ())


def test_an_inactive_module_version_never_yields_a_canonical_assertion():
    registry = OntologyRegistry()
    registered(registry, permits())
    result = check_proposal(
        _status(),
        lambda i, v: registry.resolve_predicate(REALM, i, v),
        lambda i, v: registry.resolve_type(REALM, i, v),
        c202_structure,
    )
    assert result.outcome == REFUSED
    assert ("/predicate/version", "module_not_active") in _problems(result)


def test_one_extraction_never_asserts_two_values_under_a_one_predicate(world):
    registry, _ = world
    issued, closed = (
        _status(),
        _status(
            value={
                "kind": "literal",
                "literal": {"kind": "concept", "id": "status/closed", "version": "1"},
            }
        ),
    )
    other_source = _status(
        value=closed["value"],
        extraction_ref={
            "kind": "extraction_run",
            "id": "other-extraction",
            "version": "1",
            "digest": "a" * 64,
        },
    )
    checks = check_batch(
        [issued, closed, other_source],
        lambda i, v: registry.resolve_predicate(REALM, i, v),
        lambda i, v: registry.resolve_type(REALM, i, v),
        c202_structure,
    )
    assert [c.outcome for c in checks] == [CANONICAL, REFUSED, CANONICAL]
    assert ("", "cardinality_exceeded") in _problems(checks[1])


def _with(proposal, pointer, member, value):
    node = proposal
    for part in pointer.strip("/").split("/"):
        node = node[int(part)] if isinstance(node, list) else node[part]
    node[member] = value
    return proposal


@pytest.mark.parametrize(
    ("pointer", "member"),
    [
        pytest.param("/value", "extension", id="value-payload"),
        pytest.param("/value/literal", "extension", id="literal"),
        pytest.param("/valid_extent/lower", "extension", id="extent-bound"),
        pytest.param("/subject", "extension", id="subject"),
        pytest.param("/support/0", "extension", id="evidence-locator"),
    ],
)
def test_nested_extension_json_is_refused_at_any_depth(world, pointer, member):
    """No member outside the closed C202/D201 shapes reaches a canonical assertion, however
    deep (the structural check is the one schema validator)."""
    _, check = world
    result = check(_with(_status(), pointer, member, {"anything": True}))
    assert result.outcome == REFUSED
    assert any(p.pointer.startswith(pointer) for p in result.problems), result.problems


def test_a_ref_that_is_neither_native_nor_logical_is_refused(world):
    """An evidence locator's refs are exactly a native ref or an exact version ref: a native kind
    carrying a version (a half-converted ref) matches neither and is refused."""
    _, check = world
    proposal = _status()
    proposal["support"][0]["observation_ref"] = {
        "kind": "C201.NativeObservationV2",
        "id": "native-v2-1",
        "version": "1",
    }
    assert check(proposal).outcome == REFUSED


def test_a_subject_typed_by_an_inactive_version_is_not_canonical(world):
    """Only active versions type anything: a subject naming the draft v2 of its type is refused."""
    registry, check = world
    from tests.engine.ontology.support import registered as register
    from tests.support.ontology import ref

    head = registry.module(REALM, "permits").head
    register(registry, permits("2", parent=head.ref.to_json(), plan=ref("CompatibleAddition", "c")))
    result = check(_status(subject=_entity("p", "permits/permit", "permit", version="2")))
    assert ("/subject/type", "subject_type_mismatch") in _problems(result)


def test_the_library_closes_value_payloads_even_under_a_lax_structural_check():
    """Defence in depth: with a caller's structural check that finds nothing, a member outside the
    value payload is still refused (never canonical extension JSON)."""
    registry = OntologyRegistry()
    activated(registry, permits())
    proposal = _status()
    proposal["value"]["extension"] = {"anything": True}
    result = check_proposal(
        proposal,
        lambda i, v: registry.resolve_predicate(REALM, i, v),
        lambda i, v: registry.resolve_type(REALM, i, v),
        lambda _: [],
    )
    assert (result.outcome, _problems(result)) == (
        REFUSED,
        {("/value/extension", "unvalidated_extension")},
    )


def test_a_subtype_declared_only_by_an_inactive_module_types_nothing(world):
    """A draft module's subtype of an active type is not a canonical subject type: only active
    versions type anything."""
    from tests.engine.ontology.support import registered as register
    from tests.support.ontology import module_document, ref, type_ref, type_row

    registry, check = world
    active = registry.module(REALM, "permits").active
    parent = type_ref("permits", "permit", ("1", active.digest))
    register(
        registry,
        module_document(
            "extras",
            "1",
            ("H3",),
            [type_row("special_permit", "permit", (parent,))],
            [],
            dependencies=(ref("OntologyVersion", "permits", "1", active.digest),),
        ),
    )
    result = check(_status(subject=_entity("p", "extras/special_permit", "permit")))
    assert ("/subject/type", "subject_type_mismatch") in _problems(result)


# --- grain of a subtype subject, the cardinality slot and relation payloads (ADR-124 §§4, 7) ---


def _with_subtype(grain):
    """Permits plus ``sub_permit``, a declared subtype of ``permit`` at ``grain``."""
    from tests.support.ontology import type_ref, type_row

    document = permits()
    document["type_signatures"].append(
        type_row("sub_permit", grain, parents=(type_ref("permits", "permit"),))
    )
    return document


def _checker(registry):
    def check(proposal):
        return check_proposal(
            proposal,
            lambda i, v: registry.resolve_predicate(REALM, i, v),
            lambda i, v: registry.resolve_type(REALM, i, v),
            c202_structure,
        )

    return check


def test_a_subtype_of_another_grain_is_never_canonical_at_either_grain():
    """Audit P04 / review p4: a subject typed by a descendant whose grain differs from the
    endpoint's was canonical when it claimed the ancestor's grain. Its own grain is what it is
    identified at, and a different grain under the ancestor's predicate is a grain change: both
    claims are refused (AC2: no silent grain change)."""
    registry = OntologyRegistry()
    activated(registry, _with_subtype("permit_revision"))
    check = _checker(registry)
    assert check(_status()).outcome == CANONICAL  # the baseline still conforms
    for claimed in ("permit", "permit_revision"):
        result = check(_status(subject=_entity("permit-0007", "permits/sub_permit", claimed)))
        assert result.outcome == REFUSED, claimed
        assert ("/subject/identity_scope", "grain_mismatch") in _problems(result)


def test_a_same_grain_subtype_is_canonical_only_at_its_own_grain():
    registry = OntologyRegistry()
    activated(registry, _with_subtype("permit"))
    check = _checker(registry)
    proposal = _status(subject=_entity("permit-0007", "permits/sub_permit", "permit"))
    assert check(proposal).outcome == CANONICAL
    wrong = _status(subject=_entity("permit-0007", "permits/sub_permit", "permit_revision"))
    assert ("/subject/identity_scope", "grain_mismatch") in _problems(check(wrong))


@pytest.mark.parametrize("grain", ["permit_revision", "permit"])
def test_one_subject_named_by_two_type_refs_keeps_one_value(grain):
    """Audit P05: varying the subject's type ref (same subject id, same extraction, same ``one``
    predicate) carried two values. The cardinality slot is the subject's identity, whatever type
    it names: the second value is refused (by its grain too when the subtype's grain differs)."""
    registry = OntologyRegistry()
    activated(registry, _with_subtype(grain))
    first = _status()
    second = _status(subject=_entity("permit-0007", "permits/sub_permit", "permit"))
    second["value"] = {
        "kind": "literal",
        "literal": {"kind": "concept", "id": "status/closed", "version": "1"},
    }
    checks = check_batch(
        [first, second],
        lambda i, v: registry.resolve_predicate(REALM, i, v),
        lambda i, v: registry.resolve_type(REALM, i, v),
        c202_structure,
    )
    assert first["subject"]["id"] == second["subject"]["id"]
    assert first["extraction_ref"] == second["extraction_ref"]
    assert [c.outcome for c in checks] == [CANONICAL, REFUSED]
    if grain == "permit":
        assert ("", "cardinality_exceeded") in _problems(checks[1])


def test_the_probe_subtype_proposals_are_schema_valid():
    """Audit P09: the subtype proposals above pass the one schema validator, so their refusals
    are the registry's signature checks, not schema artefacts."""
    proposal = _status(subject=_entity("permit-0007", "permits/sub_permit", "permit"))
    result = schema_validator().validate(
        json_instance(copy.deepcopy(proposal)),
        C202.uri,
        "/$defs/AssertionProposalV2",
        version=C202.version,
        digest=C202.sha256,
    )
    assert result.valid


def _relation(**changes):
    fields = {
        "subject": _entity("revision-1", "permits/permit_revision", "permit_revision"),
        "predicate": {"id": "permits/revision_of", "version": "1"},
        "value": None,
        "object": _entity("permit-0007", "permits/permit", "permit"),
        "valid_extent": _cost("1.00")["valid_extent"],
        "output_grain": "permit_revision",
    }
    return _status(**(fields | changes))


def test_a_relation_carries_an_object_and_no_value(world):
    _, check = world
    assert check(_relation()).outcome == CANONICAL
    literal = {"kind": "literal", "literal": {"kind": "text", "value": "x"}}
    with_value = check(_relation(value=literal))
    assert with_value.outcome == REFUSED
    assert ("/value", "value_on_relation") in _problems(with_value)
    without_object = check(_relation(object=None))
    assert without_object.outcome == REFUSED
    assert ("/object", "object_required") in _problems(without_object)
