"""What the committed bodies contradict or leave open is carried exactly: each finding is there,
a repaired one is a problem, and none of them hides another."""

from __future__ import annotations

from typing import Any

import pytest

from engine.synthetic.execution_journey import JourneyProblem
from engine.synthetic.semantic_artifacts import (
    ARTIFACT_ROWS,
    SOURCE_CONFLICTS,
    UNRESOLVED_IN_SOURCE,
    SemanticArtifacts,
)
from engine.synthetic.semantic_artifacts.other_producers import (
    ACCEPTED_ASSERTIONS,
    PROPOSED_EFFECTS,
)
from tests.engine.synthetic.mutations import Mutation, Selection, at, combined, put
from tests.engine.synthetic.semantic_artifacts.support import (
    Judge,
    cite,
    place,
    ref_of,
    resealed,
)

GONE = "pinned source conflict no longer holds"


def _schema_def(entry: int, kind: str) -> Mutation:
    return put(place("nyc-closure", f"/entries/{entry}/schema_def"), kind)


def _all_requirements(selection: Selection) -> None:
    """The four view entries name the packet and the receipt their bodies cite."""
    for entry in at(selection, place("nyc-closure", "/entries")):
        if entry["ref"]["kind"] == "SemanticEvidenceView":
            view = at(selection, place(entry["ref"]["id"]))
            entry["requires"] += [view["parent_packet_ref"], view["consumer_receipt_ref"]]


def _operator_requirements_once(selection: Selection) -> None:
    (entry,) = [e for e in at(selection, place("nyc-closure", "/entries"))
                if e["ref"]["id"] == "operators-1"]  # fmt: skip
    names = ("contract-read", "implementation-read", "IR-input", "ValueResult",
             "contract-preserve_native", "implementation-preserve_native", "contract-eq",
             "implementation-eq", "contract-emit_assertion", "implementation-emit_assertion",
             "contract-emit_native_relation", "implementation-emit_native_relation")  # fmt: skip
    entry["requires"] = [ref_of(selection, name) for name in names]


def _operator_requirements(selection: Selection) -> None:
    """One by one, as the C202 journey's own entry has them."""
    _operator_requirements_once(selection)
    (entry,) = [e for e in at(selection, place("nyc-closure", "/entries"))
                if e["ref"]["id"] == "operators-1"]  # fmt: skip
    pairs = entry["requires"]
    pair, results = [pairs[:2], *(pairs[i : i + 2] for i in range(4, 12, 2))], pairs[2:4]
    entry["requires"] = [ref for refs in pair for ref in (*refs, *results)]


def _own_places(selection: Selection) -> None:
    for name, kind in ARTIFACT_ROWS:
        if kind == "ArtifactDescriptor":
            put(place(name, "/schema_location"), f"design://{name}")(selection)


def _journey_places(selection: Selection) -> None:
    """The other true place: the descriptor's own row in the journey."""
    for name, kind in ARTIFACT_ROWS:
        if kind == "ArtifactDescriptor":
            row = f"D203-execution-journey.json#{place(name)}"
            put(place(name, "/schema_location"), row)(selection)


JOINS = ("join-BIN", "join-BBL", "join-BUSINESS")
# Each group of findings a change of the 59 bodies can settle: the change of every body it needs,
# and the finding it settles as ``(check, the end of its pointer)``. The two groups left need what
# no body here can say: an ontology version of the one registry, and three more reviews.
REPAIRS: dict[str, tuple[Mutation, tuple[tuple[str, str], ...]]] = {
    "schema-defs": (
        combined(_schema_def(0, "BudgetProfile"), _schema_def(6, "OperatorRegistryVersion"),
                 _schema_def(7, "SemanticRule"), _schema_def(33, "publisher_documentation")),
        (*(("owner:closure", f"/entries/{i}/schema_def") for i in (0, 6, 7)),
         ("closure:members", "/entries/33/schema_def")),
    ),
    "view-requirements": (
        _all_requirements,
        tuple(("owner:closure", f"/entries/{i}/requires") for i in (34, 36, 38, 40)),
    ),
    "operator-requirements": (_operator_requirements, (("owner:closure", "/entries/6/requires"),)),
    "operator-requirements-once": (
        _operator_requirements_once, (("owner:closure", "/entries/6/requires"),)
    ),
    "approvals": (
        cite("nyc-promotion", "/required_approval_refs", "nyc-profile-review", "review-BIN",
             "review-BBL", "review-BUSINESS", many=True),
        (("chain:promotion", "/required_approval_refs"),),
    ),
    "replay-dependencies": (
        cite("nyc-replay", "/affected_dependency_refs", "profile-NYCDOBPermitOccurrence", *JOINS,
             many=True),
        (("chain:replay", "/affected_dependency_refs"),),
    ),
    "replay-wider-dependencies": (
        cite("nyc-replay", "/affected_dependency_refs", "profile-NYCDOBPermitOccurrence", *JOINS,
             "profile-NYCFootprintRecord", "nyc-mapping", many=True),
        (("chain:replay", "/affected_dependency_refs"),),
    ),
    "replay-proposed-effects": (
        put(place("nyc-replay", "/affected_assertion_ids"), list(PROPOSED_EFFECTS)),
        (("chain:replay", "/affected_assertion_ids"),),
    ),
    "replay-accepted-assertions": (
        put(place("nyc-replay", "/affected_assertion_ids"), list(ACCEPTED_ASSERTIONS)),
        (("chain:replay", "/affected_assertion_ids"),),
    ),
    "unmapped-selectors": (
        put(place("nyc-mapping", "/unmapped_selectors"), []),
        (("producer:statements", "/unmapped_selectors"),),
    ),
    "extent-evidence": (
        put(place("nyc-mapping", "/meaning_applicability/evidence_refs"),
            ["D203-source-document"]),
        (("relation:join_rules", "/meaning_applicability/evidence_refs"),),
    ),
    "effect": (
        combined(put(place("nyc-activation", "/effect_key"), "fixture-activate:nyc-program"),
                 put(place("nyc-activation", "/effect_fingerprint"), "0" * 64)),
        (("chain:effect", "/effect_key"), ("chain:effect", "/effect_fingerprint")),
    ),
    "descriptor-places": (_own_places, (("unresolved:place", "/schema_location"),) * 16),
    "journey-places": (_journey_places, (("unresolved:place", "/schema_location"),) * 16),
}  # fmt: skip
ALTERNATIVES = (
    "operator-requirements-once", "replay-wider-dependencies", "replay-accepted-assertions",
    "journey-places",
)  # fmt: skip


def test_the_build_carries_exactly_the_pinned_findings(
    semantic_artifacts: SemanticArtifacts,
) -> None:
    assert semantic_artifacts.source_conflicts == SOURCE_CONFLICTS + UNRESOLVED_IN_SOURCE
    assert (len(SOURCE_CONFLICTS), len(UNRESOLVED_IN_SOURCE)) == (22, 25)


def _settled(found: list[JourneyProblem]) -> list[tuple[str, str]]:
    """The findings that no longer hold; anything else a check or an owner says fails here."""
    assert [p for p in found if GONE not in p.detail] == []
    return sorted((p.check, p.pointer.split("/instance", 1)[1]) for p in found)


@pytest.mark.parametrize("name", REPAIRS)
def test_nothing_objects_to_a_repaired_conflict(judge: Judge, name: str) -> None:
    """The right correction of the journey is refused by no check and no owner: all that is left
    to say is that the pinned finding is gone (the pinned list is never a permission)."""
    repair, settled = REPAIRS[name]
    assert _settled(judge(resealed(repair))) == sorted(settled)


def test_nothing_objects_when_every_conflict_is_repaired_at_once(judge: Judge) -> None:
    """Together: what is left pinned is what no change of these bodies can settle."""
    chosen = [REPAIRS[name] for name in REPAIRS if name not in ALTERNATIVES]
    found = judge(resealed(combined(*(repair for repair, _ in chosen))))
    assert _settled(found) == sorted(finding for _, settled in chosen for finding in settled)
    gone = {(p.check, p.pointer) for p in found}
    left = [p.check for p in SOURCE_CONFLICTS if (p.check, p.pointer) not in gone]
    assert left == ["owner:joinability"] * 5 + ["owner:mapping"]


def test_a_reviewed_profile_is_no_longer_reported(judge: Judge) -> None:
    """A review of the footprint profile settles its three places. It needs one more body than the
    journey has; here a join gives its own review up, so its own checks object."""
    found = judge(resealed(cite("review-BBL", "/subject_ref", "profile-NYCFootprintRecord")))
    gone = [p for p in found if p.check == "owner:joinability" and GONE in p.detail]
    assert len(gone) == 3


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
    gone = f"{GONE}: {finding.detail}"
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
