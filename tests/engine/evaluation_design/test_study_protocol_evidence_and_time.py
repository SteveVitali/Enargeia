"""A study protocol's cited references, design evidence, cutoffs and instants (ADR-231 §2, §4).

Every exact reference the ``StudyProtocolV1`` schema carries is classified once
(``REF_FIELDS``), and each evidence location is checked on save (422, or 503 when access is
unknown); a probability sample's undecided seed and a stratified cluster design's missing
joint-inclusion manifest keep the protocol a draft; the declared cutoffs agree with the freeze;
instants compare at their full written precision; a number the codec cannot keep is refused.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from decimal import Decimal
from typing import Any

import pytest

from engine.evaluation_design.study_documents import parse_instant
from engine.evaluation_design.study_methods import REF_FIELDS
from tests.engine.evaluation_design.support import refusal
from tests.support import evaluation_design as s
from tests.support.evaluation_design import DesignWorld
from tests.support.paths import REPO_ROOT

Doc = dict[str, Any]
DEV, U1, U2 = 0, 2, 3
_REFS = {"#/$defs/Ref", "#/$defs/StudyProtocolRef"}


def _a(refs: Doc, change: Callable[[Doc], None] | None = None) -> Doc:
    body = s.fixture_protocol("A", refs)
    if change is not None:
        change(body)
    return body


def _invalid(world: DesignWorld, body: Doc) -> tuple[str, str | None]:
    found = refusal(lambda: world.protocol(body))
    assert found.kind == "invalid", (found.kind, found.code, found.pointer)
    return found.code, found.pointer


def _blocked(world: DesignWorld, body: Doc) -> tuple[str, str]:
    state = world.protocol(body)
    assert state.lifecycle == "draft"
    found = refusal(
        lambda: world.designs.runnable_protocol(
            s.REALM, state.head.ref, tenant_id=world.tenant, now=world.clock
        )
    )
    assert found.kind == "conflict"
    return found.code, str(found.pointer)


# --- every reference the schema carries (M6) ---------------------------------------------------


def _ref_locations(defs: Doc, node: Any, path: str) -> Iterator[str]:
    if not isinstance(node, dict):
        return
    target = node.get("$ref")
    if isinstance(target, str):
        fragment = "#" + target.split("#", 1)[1]
        if fragment in _REFS:
            yield path
        else:
            yield from _ref_locations(defs, defs[fragment.rsplit("/", 1)[1]], path)
        return
    for branch in node.get("anyOf", []) + node.get("oneOf", []):
        yield from _ref_locations(defs, branch, path)
    if "items" in node:
        yield from _ref_locations(defs, node["items"], f"{path}/*")
    for name, member in node.get("properties", {}).items():
        yield from _ref_locations(defs, member, f"{path}/{name}")


def test_every_schema_reference_is_classified_once() -> None:
    contracts = json.loads(
        (REPO_ROOT / "docs/design/engine-phase2/E201-contracts.json").read_bytes()
    )
    defs = contracts["$defs"]
    found = set(_ref_locations(defs, defs["StudyProtocolV1"], ""))
    assert found == set(REF_FIELDS)
    assert set(REF_FIELDS.values()) == {
        "compare_and_set", "frozen_frame", "cited_for_run", "evidence",
    }  # fmt: skip


def _cite_everything(body: Doc) -> None:
    body["opportunities"][DEV]["evidence_refs"] = [s.ext_ref("Evidence", "row-evidence")]
    body["opportunities"][DEV]["exposure"]["provenance_refs"] = [
        s.ext_ref("ExposureEvidence", "dev-exposure")
    ]
    body["sampling_designs"][1]["joint_inclusion_manifest_ref"] = s.ext_ref(
        "JointInclusionManifest", "joint-manifest"
    )
    body["power"][0]["development_basis_refs"] = [s.ext_ref("DevelopmentReadout", "pilot")]
    body["power"][0]["independence_evidence_refs"] = [
        s.ext_ref("IndependenceEvidence", "power-independence")
    ]


EVIDENCE = [
    ("row-evidence", f"/opportunities/{DEV}/evidence_refs/0"),
    ("dev-exposure", f"/opportunities/{DEV}/exposure/provenance_refs/0"),
    ("joint-manifest", "/sampling_designs/1/joint_inclusion_manifest_ref"),
    ("independent-units", "/interval_plans/0/independence_evidence_refs/0"),
    ("pilot", "/power/0/development_basis_refs/0"),
    ("power-independence", "/power/0/independence_evidence_refs/0"),
]


def test_the_evidence_locations_are_exactly_the_cited_ones() -> None:
    patterns = {p for p, kind in REF_FIELDS.items() if kind == "evidence"}
    assert len(patterns) == len(EVIDENCE)


@pytest.mark.parametrize(("identifier", "pointer"), EVIDENCE)
def test_each_cited_evidence_item_is_readable_on_save(
    world: DesignWorld, study_refs: Doc, identifier: str, pointer: str
) -> None:
    body = s.binomial_protocol(_a(study_refs))
    _cite_everything(body)
    world.evidence.inaccessible.add(identifier)
    assert _invalid(world, body) == ("evidence_inaccessible", pointer)
    world.evidence.inaccessible.clear()
    assert world.protocol(body).lifecycle == "proposed"


def test_unknown_evidence_access_is_unavailable(world: DesignWorld, study_refs: Doc) -> None:
    body = _a(study_refs)
    body["sampling_designs"][1]["joint_inclusion_manifest_ref"] = s.ext_ref(
        "JointInclusionManifest", "joint-manifest"
    )
    world.evidence.unknown = True
    found = refusal(lambda: world.protocol(body))
    assert (found.kind, found.code, found.pointer) == (
        "unavailable",
        "evidence_access_unknown",
        "/sampling_designs/1/joint_inclusion_manifest_ref",
    )


# --- design evidence and undecided draws (M6) --------------------------------------------------


def _clustered(body: Doc) -> None:
    body["sampling_designs"][1]["selection_method"] = "stratified_cluster_probability"


def test_a_clustered_inference_without_its_joint_inclusion_manifest_blocks(
    world: DesignWorld, study_refs: Doc
) -> None:
    assert _blocked(world, _a(study_refs, _clustered)) == (
        "protocol_blocked:design_variance_evidence_missing",
        "/sampling_designs/1/joint_inclusion_manifest_ref",
    )

    def with_manifest(body: Doc) -> None:
        _clustered(body)
        body["sampling_designs"][1]["joint_inclusion_manifest_ref"] = s.ext_ref(
            "JointInclusionManifest", "joint-manifest"
        )

    assert world.protocol(_a(study_refs, with_manifest)).lifecycle == "proposed"


def test_a_clustered_descriptive_estimate_needs_no_joint_inclusion_manifest(
    world: DesignWorld, study_refs: Doc
) -> None:
    def descriptive(body: Doc) -> None:
        _clustered(body)
        body["interval_plans"][0].update(
            method="none_descriptive", confidence_level=None, alpha=None, tail="none",
            variance_basis="not_applicable",
        )  # fmt: skip
        body["multiplicity"].update(method="no_inferential_claim", family_alpha=None,
                                    allocations=[])  # fmt: skip

    assert world.protocol(_a(study_refs, descriptive)).lifecycle == "proposed"


def test_a_probability_sample_without_its_seed_blocks(world: DesignWorld, study_refs: Doc) -> None:
    body = _a(study_refs, lambda b: b["sampling_designs"][1].update(random_seed=None))
    assert _blocked(world, body) == (
        "protocol_blocked:undefined",
        "/sampling_designs/1/random_seed",
    )
    # the census and the purposive challenge draw nothing: their null seeds are no blocker
    assert world.protocol(_a(study_refs)).lifecycle == "proposed"


# --- cutoffs (L1) ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda b: b.update(evidence_cutoff="2030-01-01T00:00:00Z"),
         ("evidence_cutoff_after_freeze", "/evidence_cutoff")),
        (lambda b: b.update(feature_cutoff="2026-01-02T00:00:00.000001Z"),
         ("feature_cutoff_after_freeze", "/feature_cutoff")),
        (lambda b: b.update(label_cutoff="2000-01-01T00:00:00Z"),
         ("label_cutoff_before_freeze", "/label_cutoff")),
        (lambda b: b["opportunities"][DEV]["exposure"].update(
            first_exposed_at="2026-01-02T00:00:01Z"),
         ("exposure_after_cutoff", f"/opportunities/{DEV}/exposure/first_exposed_at")),
    ],
)  # fmt: skip
def test_the_declared_cutoffs_agree_with_the_freeze(
    world: DesignWorld, study_refs: Doc, change: Callable[[Doc], Any], expected: tuple[str, str]
) -> None:
    assert _invalid(world, _a(study_refs, change)) == expected


def test_the_cutoffs_at_the_freeze_are_kept(world: DesignWorld, study_refs: Doc) -> None:
    def at_freeze(body: Doc) -> None:
        for member in ("evidence_cutoff", "feature_cutoff", "label_cutoff"):
            body[member] = body["frozen_at"]

    assert world.protocol(_a(study_refs, at_freeze)).lifecycle == "proposed"


def test_a_retrospective_protocol_may_cut_its_labels_before_its_freeze(
    world: DesignWorld, study_refs: Doc
) -> None:
    def retrospective(body: Doc) -> None:
        body["temporal_claim"] = "retrospective_descriptive"
        body["label_cutoff"] = "2025-06-01T00:00:00Z"
        body["interval_plans"][0].update(
            method="none_descriptive", confidence_level=None, alpha=None, tail="none",
            variance_basis="not_applicable",
        )  # fmt: skip
        body["multiplicity"].update(method="no_inferential_claim", family_alpha=None,
                                    allocations=[])  # fmt: skip

    assert world.protocol(_a(study_refs, retrospective)).lifecycle == "proposed"


def test_untouched_exposure_established_only_before_the_freeze_blocks(
    world: DesignWorld, study_refs: Doc
) -> None:
    body = _a(
        study_refs,
        lambda b: b["opportunities"][U1]["exposure"].update(exposure_cutoff="2020-01-01T00:00:00Z"),
    )
    assert _blocked(world, body) == (
        "protocol_blocked:untouched_exposure_not_established",
        f"/opportunities/{U1}/exposure/exposure_cutoff",
    )


def test_exposure_provenance_alone_blocks_an_untouched_row(
    world: DesignWorld, study_refs: Doc
) -> None:
    def evidenced(body: Doc) -> None:
        body["opportunities"][U2]["exposure"]["provenance_refs"] = [
            s.ext_ref("ExposureEvidence", "u2-was-seen")
        ]

    state = world.protocol(_a(study_refs, evidenced))
    exposure = state.head.body()["opportunities"][U2]["exposure"]
    assert (exposure["state"], exposure["exposure_kind"], exposure["first_exposed_at"]) == (
        "unexposed",
        "none",
        None,
    )
    assert _blocked(world, _a(study_refs, evidenced)) == (
        "protocol_blocked:untouched_exposed",
        f"/opportunities/{U2}/exposure",
    )


# --- instants at full precision and numbers the codec keeps (L4) -------------------------------


def test_instants_compare_at_full_precision() -> None:
    assert parse_instant("2026-01-02T00:00:00.0000009Z") > parse_instant("2026-01-02T00:00:00Z")
    assert parse_instant("2026-01-02T02:00:00+02:00") == parse_instant("2026-01-02T00:00:00z")
    assert parse_instant("2026-01-02T00:00:00.10Z") == parse_instant("2026-01-02T00:00:00.1Z")


def test_a_sub_microsecond_selection_after_the_freeze_is_refused(
    world: DesignWorld, study_refs: Doc
) -> None:
    late = _a(study_refs, lambda b: b.update(candidate_selection_at="2026-01-02T00:00:00.0000009Z"))
    assert _invalid(world, late) == ("candidate_selection_after_freeze", "/candidate_selection_at")
    first = _a(
        study_refs, lambda b: b.update(first_outcome_exposure_at="2026-01-02T00:00:00.0000001Z")
    )
    assert world.protocol(first).lifecycle == "proposed"  # strictly after the freeze


def test_a_number_the_codec_cannot_keep_is_refused(world: DesignWorld, study_refs: Doc) -> None:
    # 5002 characters: beyond the codec's 4096-character numeric token (an integer always has a
    # short canonical form, so only a decimal can exceed it)
    long = Decimal("0." + "1" * 5000)
    body = _a(study_refs, lambda b: b["opportunities"][U2].update(inclusion_probability=long))
    assert _invalid(world, body) == (
        "number_not_kept",
        f"/opportunities/{U2}/inclusion_probability",
    )
