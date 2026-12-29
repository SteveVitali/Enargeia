"""The PLUTO LandUse candidate codebook keeps native codes and unknown states, reads a listed code
only as its source concept, and has no mapping to building, tenant or unit use (D203 §4;
REQ-P2-NYC-0004, REQ-NYCPERMIT-0007)."""

from __future__ import annotations

import pytest

from engine.workload_profiles import WorkloadShapeError, decode_land_use
from engine.workload_profiles.source import LAND_USE_SELECTOR


def test_listed_codes_read_as_their_source_concept(workload):
    book = workload.land_use
    assert sorted(book.entries) == [f"{n:02d}" for n in range(1, 12)]
    reading = book.read_code("05")
    assert (reading.native, reading.state, reading.concept, reading.relation) == (
        "05", "present", "NYC.PLUTO.LandUse.05", "equivalent_in_scope"
    )  # fmt: skip


def test_every_reading_says_it_is_a_candidate_of_its_namespace_and_version(workload, members):
    book = workload.land_use
    lookup = members[LAND_USE_SELECTOR]["lookup_template"]
    for reading in (book.read_code("05"), book.read_code("R4"), book.read_code(None, "null")):
        assert reading.status == "candidate_requires_source_verification"
        assert reading.source_namespace == lookup["config"]["source_namespace"]
        assert reading.dictionary_version == members[LAND_USE_SELECTOR][
            "candidate_dictionary_version"
        ]  # fmt: skip
    contract = lookup["operator_contract_ref"]
    assert book.operator_contract_ref == tuple(
        contract[n] for n in ("id", "version", "kind", "schema_version", "digest")
    )  # fmt: skip


@pytest.mark.parametrize("code", ["5", "12", "00", "05 ", " 01", "R4"])
def test_an_unlisted_code_is_unrecognized_and_unmapped(workload, code):
    reading = workload.land_use.read_code(code)
    assert (reading.native, reading.state, reading.concept) == (code, "unrecognized_code", None)


@pytest.mark.parametrize("state", ["null", "empty", "not_in_schema", "unavailable"])
def test_native_unknown_states_are_kept(workload, state):
    reading = workload.land_use.read_code(None, state)
    assert (reading.native, reading.state, reading.concept) == (None, state, None)


@pytest.mark.parametrize("state", ["missing", "unrecognized_code"])
def test_undeclared_states_are_refused(workload, state):
    with pytest.raises(ValueError):
        workload.land_use.read_code(None, state)


def test_there_is_no_broader_use_mapping(workload):
    with pytest.raises(ValueError, match="no_supported_mapping"):
        workload.land_use.broader_use()


@pytest.mark.parametrize(
    ("change", "code"),
    [
        (lambda b: b["lookup_template"]["config"]["entries"][0].update(target_code="X"),
         "lookup_disagrees_with_codebook"),
        (lambda b: b["lookup_template"]["config"]["entries"].pop(),
         "lookup_disagrees_with_codebook"),
        (lambda b: b["lookup_template"]["config"].update(unknown_behavior="nearest"),
         "unknown_behavior"),
        (lambda b: b.update(broader_use_mapping="building_use"), "broader_use_mapping"),
        (lambda b: b["native_unknowns"].pop(), "native_unknowns"),
        (lambda b: b["entries"].append(dict(b["entries"][0])), "duplicate_code"),
        (lambda b: b["lookup_template"].update(operator="nearest_code"), "operator"),
        # ADR-235 §9: every member is text (never stringified) and the relation word is pinned.
        (lambda b: b["lookup_template"]["config"].update(source_namespace=None), "string"),
        (lambda b: b["lookup_template"]["artifact"].update(digest=7), "string"),
        (lambda b: b["lookup_template"]["operator_contract_ref"].update(version=None), "string"),
        (lambda b: [e.update(relation="exact")
                    for e in b["lookup_template"]["config"]["entries"]], "enum"),
    ],
    ids=["target", "missing-entry", "unknown-behavior", "broader-use", "unknowns", "duplicate",
         "operator", "namespace-null", "digest-number", "contract-version-null", "relation-word"],
)  # fmt: skip
def test_codebook_refusals(members, change, code):
    book = members[LAND_USE_SELECTOR]
    change(book)
    with pytest.raises(WorkloadShapeError) as refused:
        decode_land_use(book)
    assert code in {p.code for p in refused.value.problems}
