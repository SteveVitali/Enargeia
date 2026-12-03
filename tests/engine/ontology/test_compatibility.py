"""Compatibility is classified, never silent; consumers get typed incompatibility; counts are
pinned to exact versions and one grain (B201 §4.1).

* a new type or predicate is a compatible addition; a removed or changed signature (grain,
  endpoint, literal type, cardinality, clock, definition) is breaking and needs a declaration;
* a consumer built against an exact version is served by it or a compatible bridge, else gets a
  typed incompatibility (unknown, inactive, suspended, retired, unsupported predicate, breaking);
* module addition does not change an earlier frame's count (B2014.1 count invariance), and a
  grain change cannot be counted under the old frame.
REQ-P2-ONT-0002 (AC2, AC4); closes the D-FUND02-1 registry-level cases; ADR-122 §4.
"""

from __future__ import annotations

import pytest

from engine.ontology import (
    REVIEW_RUBRIC,
    ConsumerFit,
    ConsumerRequirement,
    CountedAssertion,
    Frame,
    Incompatibility,
    OntologyRegistry,
    classify,
    decode_module_version,
    frame_count,
    impact,
    resolve_frame,
)
from tests.engine.ontology.support import (
    OPERATOR,
    REALM,
    activate,
    activated,
    approve,
    at,
    registered,
    state,
)
from tests.support.ontology import (
    organizations,
    permits,
    predicate_row,
    ref,
    type_ref,
    type_row,
)


def _changed(mutate):
    document = permits("2")
    mutate(document)
    return classify(decode_module_version(permits()), decode_module_version(document))


@pytest.mark.parametrize(
    ("mutate", "classification", "change"),
    [
        pytest.param(
            lambda d: d["predicate_signatures"].append(
                predicate_row("issued", type_ref("permits", "permit"), literal="temporal")
            ),
            "compatible",
            ("predicate issued", "added"),
            id="new-predicate",
        ),
        pytest.param(
            lambda d: d["type_signatures"].append(type_row("inspection", "visit")),
            "compatible",
            ("type inspection", "added"),
            id="new-type",
        ),
        pytest.param(
            lambda d: d.update(horizon_ids=["H3", "H2"]),
            "compatible",
            ("family H2", "added"),
            id="new-family",
        ),
        pytest.param(
            lambda d: d["type_signatures"].__setitem__(0, type_row("permit", "permit_revision")),
            "breaking",
            ("type permit", "grain_changed"),
            id="grain",
        ),
        pytest.param(
            lambda d: d["predicate_signatures"][2].update(literal_type="text"),
            "breaking",
            ("predicate estimated_cost", "signature_changed"),
            id="literal-cast",
        ),
        pytest.param(
            lambda d: d["predicate_signatures"][1].update(cardinality="many"),
            "breaking",
            ("predicate work_status", "signature_changed"),
            id="cardinality",
        ),
        pytest.param(
            lambda d: d["predicate_signatures"][0].update(
                temporal_policy_ref=ref("TemporalPolicy", "state_interval")
            ),
            "breaking",
            ("predicate revision_of", "signature_changed"),
            id="clock",
        ),
        pytest.param(
            lambda d: d["predicate_signatures"][0].update(
                object_type_ref=type_ref("permits", "permit_revision")
            ),
            "breaking",
            ("predicate revision_of", "signature_changed"),
            id="endpoint",
        ),
        pytest.param(
            lambda d: d["type_signatures"][1].update(definition="A changed meaning."),
            "breaking",
            ("type permit_revision", "meaning_changed"),
            id="definition",
        ),
        pytest.param(
            lambda d: d["predicate_signatures"].pop(),
            "breaking",
            ("predicate estimated_cost", "removed"),
            id="removed-predicate",
        ),
    ],
)
def test_each_change_is_classified(mutate, classification, change):
    result = _changed(mutate)
    assert result.classification == classification
    assert [(c.subject, c.change) for c in result.changes] == [change]


def test_an_unchanged_revision_is_compatible_and_a_first_version_initial():
    assert classify(None, decode_module_version(permits())).classification == "initial"
    same = classify(decode_module_version(permits()), decode_module_version(permits("2")))
    assert (same.classification, same.changes) == ("compatible", ())


def _requirement(record, *predicates):
    return ConsumerRequirement(
        "permits", record.version.version, record.digest, frozenset(predicates)
    )


def _revise(registry, version, plan, mutate):
    document = permits(version, parent=state(registry, "permits").head.ref.to_json(), plan=plan)
    mutate(document)
    record = registered(registry, document)
    approve(registry, "permits")
    activate(registry, "permits")
    return record


def test_a_consumer_is_served_exactly_or_through_a_compatible_bridge():
    registry = OntologyRegistry()
    first = activated(registry, permits())
    fit = registry.consumer(REALM, _requirement(first, "work_status"))
    assert fit == ConsumerFit(first.ref, False)
    second = _revise(
        registry,
        "2",
        ref("CompatibleAddition", "c"),
        lambda d: d["predicate_signatures"].append(
            predicate_row("issued", type_ref("permits", "permit"), literal="temporal")
        ),
    )
    assert registry.consumer(REALM, _requirement(first, "work_status")) == ConsumerFit(
        second.ref, True
    )


def test_an_unsupported_consumer_receives_a_typed_incompatibility():
    registry = OntologyRegistry()
    assert (
        registry.consumer(REALM, ConsumerRequirement("permits", "1", "0" * 64, frozenset())).code
        == "module_unknown"
    )
    first = registered(registry, permits())
    cases = {"module_not_active": _requirement(first, "work_status")}
    assert registry.consumer(REALM, cases["module_not_active"]).code == "module_not_active"
    approve(registry, "permits")
    activate(registry, "permits")
    unsupported = registry.consumer(REALM, _requirement(first, "zoning_use"))
    assert unsupported == Incompatibility("predicate_unsupported", "permits", "zoning_use")
    wrong_digest = ConsumerRequirement("permits", "1", "0" * 64, frozenset({"work_status"}))
    assert registry.consumer(REALM, wrong_digest).code == "module_unknown"
    _revise(
        registry,
        "2",
        ref("BreakingMigration", "grain", "1"),
        lambda d: d["type_signatures"].__setitem__(0, type_row("permit", "permit_revision")),
    )
    breaking = registry.consumer(REALM, _requirement(first, "work_status"))
    assert isinstance(breaking, Incompatibility) and breaking.code == "breaking_change"
    assert "type permit grain_changed" in breaking.detail
    current = state(registry, "permits")
    registry.suspend(
        REALM,
        "permits",
        current.active.ref,
        OPERATOR,
        (REVIEW_RUBRIC, impact(current, current.active, "suspend")[0]),
        "s",
        at(60),
    )
    assert registry.consumer(REALM, _requirement(first, "work_status")).code == "module_suspended"
    current = state(registry, "permits")
    registry.retire(
        REALM,
        "permits",
        current.head.ref,
        OPERATOR,
        (REVIEW_RUBRIC, impact(current, current.head, "retire")[0]),
        "r",
        at(61),
    )
    assert registry.consumer(REALM, _requirement(first, "work_status")).code == "module_retired"


def _counted(record, predicate, subject, grain):
    return CountedAssertion(record.ref, predicate, subject, ref_grain(grain))


def ref_grain(grain):
    from engine.ontology import ContractRef

    return ContractRef(ref("x", "x")["schema_uri"], "IdentityPolicy", grain)


def test_module_addition_does_not_change_an_earlier_count():
    """B2014.1 count invariance: registering and activating another module, and asserting under
    it, leaves the earlier frame's resolution and count unchanged."""
    registry = OntologyRegistry()
    permits_v1 = activated(registry, permits())
    frame = Frame(frozenset({permits_v1.ref}), frozenset({"work_status"}), ref_grain("permit"))
    assertions = [_counted(permits_v1, "work_status", f"permit-{i}", "permit") for i in range(3)]
    before = (resolve_frame(frame, [permits_v1.ref]), frame_count(frame, assertions))
    orgs = activated(registry, organizations())
    assertions += [
        _counted(orgs, "native_describes", f"rec-{i}", "native_record_occurrence") for i in range(5)
    ]
    registered_refs = [v.ref for s in registry.modules(REALM) for v in s.versions]
    assert (resolve_frame(frame, registered_refs), frame_count(frame, assertions)) == before
    assert before[1] == {"permit": 3}


def test_a_grain_change_is_counted_only_under_its_own_frame():
    """Permit row -> revision grain: the old frame still counts permits; the revision-grain count
    needs the new version's own frame (never the old entity count under a new grain)."""
    registry = OntologyRegistry()
    v1 = activated(registry, permits())
    v2 = _revise(
        registry,
        "2",
        ref("BreakingMigration", "grain", "1"),
        lambda d: d["type_signatures"].__setitem__(0, type_row("permit", "permit_revision")),
    )
    assertions = [
        _counted(v1, "work_status", "permit-1", "permit"),
        _counted(v2, "work_status", "rev-1a", "permit_revision"),
        _counted(v2, "work_status", "rev-1b", "permit_revision"),
    ]
    old = Frame(frozenset({v1.ref}), frozenset({"work_status"}), ref_grain("permit"))
    new = Frame(frozenset({v2.ref}), frozenset({"work_status"}), ref_grain("permit_revision"))
    mixed = Frame(frozenset({v2.ref}), frozenset({"work_status"}), ref_grain("permit"))
    assert frame_count(old, assertions) == {"permit": 1}
    assert frame_count(new, assertions) == {"permit_revision": 2}
    assert frame_count(mixed, assertions) == {}
