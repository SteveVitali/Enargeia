"""The closed E201 inputs of the generation and release commands (ADR-328 §§2-4).

What a caller sends is compared with what the owner finds and never used in its place. A member
that nobody can compare is refused by its name, so nothing that was sent is silently dropped.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Final

from engine.canonical_commits import conforms
from engine.generation_releases import MANIFEST, manifest_problem, manifest_ref
from engine.schemas import D201

from ..commands import (
    CommandRefusal,
    FieldError,
    FieldReader,
    Ref,
    decode_control_input,
    decode_review_input,
)
from ..resources import E201

GENERATION: Final = "GenerationManifest"
# The registered plan: every component that the row queries need is compared with the stored rows.
VALIDATION_PLAN: Final = ("ValidationPlan", "row-query/1")
HEAD_KIND: Final = "release_head"
# Both releases as they were published. E201 names no value of ``temporal_mode``.
AS_PUBLISHED: Final = "as_published"
ROWS_MAX: Final = 500
NO_DIGEST: Final = "0" * 64
Doc = Mapping[str, Any]


def require(holds: bool, member: str, code: str, status: int = 422) -> None:
    """Refuse the member of the input by its name."""
    if holds:
        return
    errors = [FieldError(f"/input/{member}", code)]
    problem = {422: "invalid_semantics", 503: "dependency_unavailable"}[status]
    raise CommandRefusal(problem, status, code, field_errors=errors)


def validation_target(plain: object, generation_id: str) -> Ref:
    """``arch_c04_4``: an E201 ``ControlInput`` of exactly this generation."""
    asked = decode_control_input(plain)
    target = asked.target_ref
    named = (target.schema_uri, target.kind, target.id)
    require(named == (D201.uri, GENERATION, generation_id), "target_ref", "target_ref_is_another")
    require(asked.checkpoint_ref is None, "checkpoint_ref", "checkpoint_ref_unused")
    require(not asked.basis_refs, "basis_refs", "basis_refs_unused")
    return target


@dataclass(frozen=True, slots=True)
class PublicationInput:
    """``review``: the E201 ``ReviewInput`` word for word."""

    manifest: dict[str, Any]
    review: dict[str, Any]


def publication_input(plain: object, generation_id: str) -> PublicationInput:
    """``arch_c04_5``: a review that approves exactly the manifest that is sent with it. What it
    names was resolved by nobody here, so only a digest that is none is refused."""
    reader = FieldReader()
    got = reader.members(plain, "/input", ("release_manifest", "review"))
    reader.done("publication_input_shape")
    review = decode_review_input(got["review"], "/input/review")
    manifest = got["release_manifest"]
    problem = manifest_problem(manifest)
    require(problem is None, "release_manifest", problem or "")
    require(manifest["generation_id"] == generation_id, "release_manifest/generation_id",
            "manifest_of_another_generation")  # fmt: skip
    own = manifest_ref(manifest)
    candidate = review.candidate_ref
    said = (candidate.schema_uri, candidate.kind, candidate.id, candidate.version,
            candidate.digest)  # fmt: skip
    exact = (D201.uri, MANIFEST, own.id, own.version, own.digest)
    require(said == exact, "review/candidate_ref", "review_of_another_candidate")
    require(review.decision == "approve", "review/decision", "review_does_not_approve")
    for member, refs in (
        ("rubric_ref", (review.rubric_ref,)), ("readout_refs", review.readout_refs),
        ("impact_ref", (review.impact_ref,)),
        ("remaining_obligation_refs", review.remaining_obligation_refs),
    ):  # fmt: skip
        require(all(ref.digest != NO_DIGEST for ref in refs), f"review/{member}",
                "digest_of_nothing")  # fmt: skip
    return PublicationInput(manifest, got["review"])


@dataclass(frozen=True, slots=True)
class CreationInput:
    """``head``: the version and the revision that the caller expects of the release head."""

    scope: dict[str, Any]
    components: tuple[dict[str, Any], ...]
    head: tuple[str | None, int]


def creation_input(plain: object, home: str) -> CreationInput:
    """``arch_c04_6``. The generation is always the one of every scope's last commit."""
    reader = FieldReader()
    names = ("scope", "component_refs", "expected_heads", "validation_plan_ref")
    got = reader.members(plain, "/input", names)
    plan = reader.ref(got.get("validation_plan_ref"), "/input/validation_plan_ref")
    components = reader.items(got.get("component_refs"), "/input/component_refs", 64)
    heads = reader.items(got.get("expected_heads"), "/input/expected_heads", 64)
    reader.done("generation_request_shape")
    require(conforms(got["scope"], D201, "ReleaseScope"), "scope", "scope_malformed")
    require(all(conforms(c, D201, "Component") for c in components), "component_refs",
            "component_malformed")  # fmt: skip
    require((plan.schema_uri, plan.kind, plan.id) == (E201, *VALIDATION_PLAN)
            and plan.version is None, "validation_plan_ref", "validation_plan_unknown")  # fmt: skip
    require(len(heads) == 1 and conforms(heads[0], D201, "ExpectedHead"), "expected_heads",
            "one_release_head_expected")  # fmt: skip
    head = heads[0]
    require((head["scope_id"], head["kind"], head["object_id"]) == (home, HEAD_KIND, home),
            "expected_heads", "one_release_head_expected")  # fmt: skip
    return CreationInput(got["scope"], tuple(components), (head["version"], head["revision"]))


@dataclass(frozen=True, slots=True)
class ComparisonInput:
    before: Ref
    after: Ref
    most: int


def comparison_input(plain: object) -> ComparisonInput:
    """``arch_c05_4``: two releases as they were published, and no question to answer from them."""
    reader = FieldReader()
    names = ("before_ref", "after_ref", "query_ref", "temporal_mode", "max_rows")
    got = reader.members(plain, "/input", names)
    before = reader.ref(got.get("before_ref"), "/input/before_ref")
    after = reader.ref(got.get("after_ref"), "/input/after_ref")
    if got.get("query_ref") is not None:
        reader.ref(got["query_ref"], "/input/query_ref")
    reader.text(got.get("temporal_mode"), "/input/temporal_mode")
    most = got.get("max_rows")
    if type(most) is not int or not 1 <= most <= ROWS_MAX:
        reader.fail("/input/max_rows", "range")
    reader.done("diff_input_shape")
    for name, ref in (("before_ref", before), ("after_ref", after)):
        require((ref.schema_uri, ref.kind) == (D201.uri, MANIFEST), name, "not_a_release")
    require(got["query_ref"] is None, "query_ref", "query_comparison_unavailable", 503)
    require(got["temporal_mode"] == AS_PUBLISHED, "temporal_mode", "temporal_mode_unknown")
    return ComparisonInput(before, after, int(got["max_rows"]))


__all__ = [
    "AS_PUBLISHED",
    "GENERATION",
    "HEAD_KIND",
    "VALIDATION_PLAN",
    "ComparisonInput",
    "CreationInput",
    "PublicationInput",
    "comparison_input",
    "creation_input",
    "publication_input",
    "require",
    "validation_target",
]
