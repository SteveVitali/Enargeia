"""Source-profile codebook intervals move forward only and never remap prior meaning.

A binding ties a source field's exact codebook to a coded predicate of an active module version
for an interval per resource, epoch and field. The same literal under two codebooks answers
differently with its provenance; every interval starts no earlier than it is recorded and after
every earlier one, so an observation interpreted before keeps its meaning (or its absence of one);
an unknown code is unmapped, never forced. REQ-P2-ONT-0002 (AC4); B201 §4.1 row 2; ADR-122 §6.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from engine.ontology import (
    CodeMeaning,
    ContractRef,
    OntologyRegistry,
    ProfileBinding,
    ProfileBindings,
    ProfileRefusal,
)
from tests.engine.ontology.support import REALM, T0, activated, registered
from tests.support.ontology import permits

PRODUCER = "urn:enargeia:design:phase2:C202:contracts:1"


def _bindings(registry):
    def lookup(module_ref, predicate_id):
        version = registry.resolve(REALM, module_ref)
        if version is None:
            return False, None
        return registry.is_active(REALM, module_ref), version.predicate(predicate_id)

    return ProfileBindings(lookup)


def _binding(module_ref, codebook, meanings, valid_from, predicate="work_status", **changes):
    values = {
        "profile_ref": ContractRef(
            PRODUCER, "SemanticMappingProfile", "permit-profile", codebook, "1" * 64
        ),
        "resource_id": "permits-resource",
        "epoch": "2026",
        "field_name": "status",
        "module_ref": module_ref,
        "predicate_id": predicate,
        "codebook_ref": ContractRef(PRODUCER, "Codebook", "permit-status", codebook, "2" * 64),
        "meanings": meanings,
        "valid_from": valid_from,
    }
    values.update(changes)
    return ProfileBinding(**values)


ISSUED = CodeMeaning("exact", ("status/issued", "1"))
OPEN_WORK = CodeMeaning("broader", ("status/work_open", "1"))


@pytest.fixture
def bound():
    registry = OntologyRegistry()
    module = activated(registry, permits()).ref
    bindings = _bindings(registry)
    bindings.bind(_binding(module, "1", {"P": ISSUED}, T0), T0)
    return registry, module, bindings


def test_the_same_literal_under_two_codebooks_answers_by_its_interval(bound):
    _, module, bindings = bound
    change = T0 + timedelta(days=1)
    bindings.bind(_binding(module, "2", {"P": OPEN_WORK}, change), T0)
    before = bindings.interpret(
        "permits-resource", "2026", "status", "P", change - timedelta(seconds=1)
    )
    after = bindings.interpret("permits-resource", "2026", "status", "P", change)
    assert before is not None and after is not None
    assert (before.meaning, before.binding.codebook_ref.version) == (ISSUED, "1")
    assert (after.meaning, after.binding.codebook_ref.version) == (OPEN_WORK, "2")


def test_a_codebook_change_cannot_start_in_the_past(bound):
    """A later interval may not start before the moment it is recorded or before an earlier
    interval: no retroactive remap of observations already interpreted."""
    _, module, bindings = bound
    with pytest.raises(ProfileRefusal) as refused:
        bindings.bind(_binding(module, "2", {"P": OPEN_WORK}, T0 - timedelta(days=1)), T0)
    assert refused.value.code == "retroactive_remap"
    with pytest.raises(ProfileRefusal):
        bindings.bind(_binding(module, "2", {"P": OPEN_WORK}, T0), T0 + timedelta(days=1))
    observed = T0 + timedelta(hours=2)
    assert bindings.interpret("permits-resource", "2026", "status", "P", observed).meaning == ISSUED
    assert len(bindings.intervals("permits-resource", "2026", "status")) == 1


def test_an_unknown_code_is_unmapped_and_no_interval_means_no_answer(bound):
    _, _, bindings = bound
    unknown = bindings.interpret("permits-resource", "2026", "status", "Z", T0)
    assert unknown.meaning == CodeMeaning("unmapped", None)
    assert (
        bindings.interpret("permits-resource", "2026", "status", "P", T0 - timedelta(days=1))
        is None
    )
    assert bindings.interpret("permits-resource", "2027", "status", "P", T0) is None
    assert bindings.interpret("other-resource", "2026", "status", "P", T0) is None


@pytest.mark.parametrize(
    ("change", "code"),
    [
        pytest.param(
            {"codebook_ref": ContractRef(PRODUCER, "Codebook", "c")},
            "codebook_not_exact",
            id="codebook",
        ),
        pytest.param(
            {"profile_ref": ContractRef(PRODUCER, "SemanticMappingProfile", "p")},
            "profile_not_exact",
            id="profile",
        ),
        pytest.param({"predicate_id": "estimated_cost"}, "predicate_not_coded", id="not-coded"),
        pytest.param({"predicate_id": "zoning_use"}, "predicate_unregistered", id="unknown"),
        pytest.param(
            {"meanings": {"P": CodeMeaning("equivalent", ("s", "1"))}},
            "mapping_relation",
            id="relation",
        ),
        pytest.param(
            {"meanings": {"P": CodeMeaning("unmapped", ("s", "1"))}},
            "mapping_concept",
            id="unmapped-concept",
        ),
    ],
)
def test_a_binding_is_exact_and_bound_to_a_coded_predicate(bound, change, code):
    _, module, bindings = bound
    binding = replace(_binding(module, "2", {"P": OPEN_WORK}, T0 + timedelta(days=1)), **change)
    with pytest.raises(ProfileRefusal) as refused:
        bindings.bind(binding, T0)
    assert refused.value.code == code


def test_a_binding_needs_an_active_module_version():
    registry = OntologyRegistry()
    module = registered(registry, permits()).ref
    with pytest.raises(ProfileRefusal) as refused:
        _bindings(registry).bind(_binding(module, "1", {"P": ISSUED}, T0), T0)
    assert refused.value.code == "module_not_active"


def test_a_first_interval_cannot_assign_meaning_to_the_past():
    """No interval of a new field may start before it is recorded: observations interpreted before
    (with no profile in force) keep that answer."""
    registry = OntologyRegistry()
    module = activated(registry, permits()).ref
    with pytest.raises(ProfileRefusal) as refused:
        _bindings(registry).bind(_binding(module, "1", {"P": ISSUED}, T0 - timedelta(days=1)), T0)
    assert refused.value.code == "retroactive_remap"
