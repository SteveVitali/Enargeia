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


# Interpretations happen after every observation they answer (an observation not strictly before
# the moment of interpretation is refused, ADR-124 §5).
LATER = T0 + timedelta(days=30)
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
        "permits-resource", "2026", "status", "P", change - timedelta(seconds=1), LATER
    )
    after = bindings.interpret("permits-resource", "2026", "status", "P", change, LATER)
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
    answer = bindings.interpret("permits-resource", "2026", "status", "P", observed, LATER)
    assert answer is not None and answer.meaning == ISSUED
    assert len(bindings.intervals("permits-resource", "2026", "status")) == 1


def test_an_unknown_code_is_unmapped_and_no_interval_means_no_answer(bound):
    _, _, bindings = bound
    unknown = bindings.interpret("permits-resource", "2026", "status", "Z", T0, LATER)
    assert unknown is not None and unknown.meaning == CodeMeaning("unmapped", None)
    assert (
        bindings.interpret("permits-resource", "2026", "status", "P", T0 - timedelta(days=1), LATER)
        is None
    )
    assert bindings.interpret("permits-resource", "2027", "status", "P", T0, LATER) is None
    assert bindings.interpret("other-resource", "2026", "status", "P", T0, LATER) is None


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


def _p06_binding(module, code_book, concept, start):
    profile = ContractRef("urn:x", "SourceProfile", "p", "1", "a" * 64)
    return ProfileBinding(
        profile, "res", "e1", "status", module.ref, "work_status",
        ContractRef("urn:x", "Codebook", "cb", code_book, "b" * 64),
        {"X": CodeMeaning("exact", (concept, "1"))}, start,
    )  # fmt: skip


def test_P06_a_future_observation_is_refused_so_a_later_binding_never_remaps_an_answer():
    """Audit P06: an observation dated after ``now`` was answered, then a binding recorded one
    second later started before that observation and remapped it. An observation must be strictly
    before the moment of interpretation; once answered, no later interval can start at or before
    it."""
    registry = OntologyRegistry()
    module = activated(registry, permits())
    bindings = _bindings(registry)
    bindings.bind(_p06_binding(module, "1", "status/issued", T0), T0)
    observed = T0 + timedelta(days=10)  # an observation dated in the future of 'now'
    with pytest.raises(ProfileRefusal) as refused:
        bindings.interpret("res", "e1", "status", "X", observed, T0)
    assert refused.value.code == "observation_not_past"
    with pytest.raises(ProfileRefusal):
        bindings.interpret("res", "e1", "status", "X", T0, T0)  # not strictly before now
    # Answered once it is past ...
    answered_at = observed + timedelta(seconds=1)
    before = bindings.interpret("res", "e1", "status", "X", observed, answered_at)
    assert before is not None and before.meaning.concept == ("status/issued", "1")
    # ... a later interval cannot start before the answer: a binding at an earlier ``now`` is a
    # clock that ran backwards, and one at the current clock cannot start in the past.
    with pytest.raises(ProfileRefusal) as regressed:
        bindings.bind(
            _p06_binding(module, "2", "status/closed", T0 + timedelta(days=5)),
            T0 + timedelta(seconds=1),
        )
    assert regressed.value.code == "clock_regressed"
    with pytest.raises(ProfileRefusal) as past:
        bindings.bind(_p06_binding(module, "2", "status/closed", T0 + timedelta(days=5)),
                      answered_at)  # fmt: skip
    assert past.value.code == "retroactive_remap"
    after = bindings.interpret("res", "e1", "status", "X", observed, answered_at)
    assert after == before  # never remapped
    assert len(bindings.intervals("res", "e1", "status")) == 1


def test_P06b_a_naive_time_is_a_profile_refusal_not_a_type_error():
    registry = OntologyRegistry()
    module = activated(registry, permits())
    bindings = _bindings(registry)
    naive = T0.replace(tzinfo=None)
    for valid_from, now in ((naive, T0), (T0, naive)):
        with pytest.raises(ProfileRefusal) as refused:
            bindings.bind(_p06_binding(module, "1", "status/issued", valid_from), now)
        assert refused.value.code == "naive_time"
    bindings.bind(_p06_binding(module, "1", "status/issued", T0), T0)
    for observed, now in ((naive, LATER), (T0, LATER.replace(tzinfo=None))):
        with pytest.raises(ProfileRefusal) as refused:
            bindings.interpret("res", "e1", "status", "X", observed, now)
        assert refused.value.code == "naive_time"


def test_the_store_clock_is_the_callers_and_never_runs_backwards(bound):
    """``now`` is supplied by the store's owner (ADR-124 §5); the store refuses any ``now``
    earlier than one it has already used, for a binding or an interpretation."""
    _, module, bindings = bound
    bindings.interpret("permits-resource", "2026", "status", "P", T0, LATER)
    earlier = LATER - timedelta(days=1)
    for call in (
        lambda: bindings.bind(_binding(module, "2", {"P": OPEN_WORK}, LATER), earlier),
        lambda: bindings.interpret("permits-resource", "2026", "status", "P", T0, earlier),
    ):
        with pytest.raises(ProfileRefusal) as refused:
            call()
        assert refused.value.code == "clock_regressed"
    assert bindings.bind(_binding(module, "2", {"P": OPEN_WORK}, LATER), LATER).valid_from == LATER
