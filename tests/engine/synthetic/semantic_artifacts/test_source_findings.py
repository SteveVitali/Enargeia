"""What the committed bodies contradict or leave open is carried exactly: each finding is there,
a repaired one is a problem, and none of them hides another."""

from __future__ import annotations

from typing import Any

import pytest

from engine.synthetic.execution_journey import JourneyProblem
from engine.synthetic.semantic_artifacts import (
    SOURCE_CONFLICTS,
    UNRESOLVED_IN_SOURCE,
    SemanticArtifacts,
)
from tests.engine.synthetic.mutations import Mutation, Selection, at, combined, put
from tests.engine.synthetic.semantic_artifacts.support import (
    Judge,
    cite,
    place,
    ref_of,
    resealed,
)


def _schema_def(entry: int, kind: str) -> Mutation:
    return put(place("nyc-closure", f"/entries/{entry}/schema_def"), kind)


def _all_requirements(selection: Selection) -> None:
    """The four view entries name the packet and the receipt their bodies cite."""
    for entry in at(selection, place("nyc-closure", "/entries")):
        if entry["ref"]["kind"] == "SemanticEvidenceView":
            view = at(selection, place(entry["ref"]["id"]))
            entry["requires"] += [view["parent_packet_ref"], view["consumer_receipt_ref"]]


def _operator_requirements(selection: Selection) -> None:
    (entry,) = [e for e in at(selection, place("nyc-closure", "/entries"))
                if e["ref"]["id"] == "operators-1"]  # fmt: skip
    names = ("contract-read", "implementation-read", "IR-input", "ValueResult",
             "contract-preserve_native", "implementation-preserve_native", "contract-eq",
             "implementation-eq", "contract-emit_assertion", "implementation-emit_assertion",
             "contract-emit_native_relation", "implementation-emit_native_relation")  # fmt: skip
    entry["requires"] = [ref_of(selection, name) for name in names]


ALL_APPROVALS = cite("nyc-promotion", "/required_approval_refs", "nyc-profile-review",
                     "review-BIN", "review-BBL", "review-BUSINESS", many=True)  # fmt: skip


def test_the_build_carries_exactly_the_pinned_findings(
    semantic_artifacts: SemanticArtifacts,
) -> None:
    assert semantic_artifacts.source_conflicts == SOURCE_CONFLICTS + UNRESOLVED_IN_SOURCE
    assert (len(SOURCE_CONFLICTS), len(UNRESOLVED_IN_SOURCE)) == (17, 12)


@pytest.mark.parametrize(
    ("repair", "check", "count"),
    [
        pytest.param(cite("review-BBL", "/subject_ref", "profile-NYCFootprintRecord"),
                     "owner:joinability", 3, id="footprint-profile-reviewed"),
        pytest.param(combined(_schema_def(0, "BudgetProfile"),
                              _schema_def(6, "OperatorRegistryVersion"),
                              _schema_def(7, "SemanticRule")),
                     "owner:closure", 3, id="schema-defs"),
        pytest.param(_all_requirements, "owner:closure", 4, id="view-requirements"),
        pytest.param(_operator_requirements, "owner:closure", 1, id="operator-requirements"),
        pytest.param(ALL_APPROVALS, "chain:promotion", 1, id="approvals"),
        pytest.param(combined(put(place("nyc-activation", "/effect_key"), "own"),
                              put(place("nyc-activation", "/effect_fingerprint"), "0" * 64)),
                     "chain:effect", 2, id="effect"),
    ],
)  # fmt: skip
def test_a_repaired_conflict_no_longer_holds(
    judge: Judge, repair: Mutation, check: str, count: int
) -> None:
    """A conflict that is gone is a problem: the pinned list is never a permission."""
    found = judge(resealed(repair))
    gone = [p for p in found if "pinned source conflict no longer holds" in p.detail]
    assert [p.check for p in gone if p.check == check] == [check] * count
    raised = [p for p in found if p.check == check and p not in gone]
    assert raised == []


@pytest.mark.parametrize("finding", UNRESOLVED_IN_SOURCE, ids=lambda p: f"{p.check}{p.pointer}")
def test_an_open_name_stays_open(judge: Judge, finding: JourneyProblem) -> None:
    """Each name without a body is a finding of exactly that place: another one is a problem."""
    value: Any = "other"

    def change(selection: Selection) -> None:
        if finding.check == "unresolved:reference":
            node = at(selection, finding.pointer)
            node["id"] = "other"
        else:
            put(finding.pointer, value)(selection)

    found = judge(resealed(change))
    gone = f"pinned source conflict no longer holds: {finding.detail}"
    assert JourneyProblem(finding.check, finding.pointer, gone) in found


def test_a_second_missing_requirement_is_not_hidden(judge_owners: Judge) -> None:
    """An entry with a pinned refusal that leaves out one more reference is a new refusal: the
    finding names everything the entry omits."""

    def change(selection: Selection) -> None:
        entry = at(selection, place("nyc-closure", "/entries/34"))
        authority = ref_of(selection, "nyc-authority")
        entry["requires"] = [r for r in entry["requires"] if r != authority]

    details = [p.detail for p in judge_owners(change) if p.pointer.endswith("/34/requires")]
    assert details == [
        "manifest_requires_incomplete: view-NYCDOBPermitOccurrence without nyc-authority, "
        "D203-packet, D203-receipt"
    ]
