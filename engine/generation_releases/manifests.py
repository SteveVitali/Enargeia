"""The D201 ``EngineReleaseManifest`` of a generation, and what makes one false (ADR-324).

``release_manifest`` writes one. Its digest is ``release-manifest/2`` over what the release holds,
and its fingerprint ``release-effect/2`` over what publishing it does. Neither covers the attempt,
so another attempt at the same publication is the same effect.

``candidate_problem`` is the one judgement of a manifest against a generation as it is now: D201
rules 12 (every component that the capabilities need) and 13 (snapshot, schema, vector and digest
agree). It reads nothing. The stored validation and the fixed synthetic one (``fixed_generation``)
both ask it, so neither can be judged more kindly.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

from engine.canonical_commits import conforms
from engine.codec import CodecError, SubjectError, encode, owner_digest
from engine.schemas import D201

Doc = Mapping[str, Any]
Cuts = tuple[tuple[str, int], ...]
MANIFEST: Final = "EngineReleaseManifest"
COMPILER_KIND: Final = "QueryCompiler"


@dataclass(frozen=True, slots=True)
class GenerationFacts:
    """A generation as it is now. ``found``: the digest that its stored rows give for each kind of
    component. ``required``: the kinds that its capabilities need. ``proof``: the D201
    ``KnowledgeVectorValidation`` of its vector."""

    generation_id: str
    storage_mode: str
    vector: Cuts
    components: tuple[Doc, ...] = field(repr=False)
    found: Mapping[str, str]
    required: frozenset[str]
    proof: Doc = field(repr=False)


def release_manifest(
    facts: GenerationFacts, scopes: Sequence[Doc], compiler_ref: Doc, *, release_id: str,
    effect_key: str, prior: str | None, root_id: str, attempt: Doc,
) -> dict[str, Any]:  # fmt: skip
    body: dict[str, Any] = {
        "contract_type": MANIFEST,
        "release_id": release_id,
        "generation_id": facts.generation_id,
        "manifest_digest": "",
        "storage_mode": facts.storage_mode,
        "scope_vector": [dict(s) for s in scopes],
        "components": [dict(c) for c in facts.components],
        "compiler_ref": dict(compiler_ref),
        "expected_prior_release": prior,
        "effect_key": effect_key,
        "fingerprint": "",
        "root_budget_id": root_id,
        "vector_validation_ref": dict(facts.proof["artifact"]),
        "publish_attempt": dict(attempt),
    }
    body["manifest_digest"] = manifest_digest(body)
    body["fingerprint"] = effect_fingerprint(body)
    return body


def manifest_digest(body: Doc) -> str:
    """Of the members that the profile itself takes from the manifest."""
    return owner_digest("release-manifest/2", dict(body)).hex


def effect_fingerprint(body: Doc) -> str:
    """Refused by the codec while ``manifest_digest`` is not the manifest's own."""
    return owner_digest("release-effect/2", dict(body)).hex


def manifest_problem(body: Any) -> str | None:
    """Why ``body`` is no release manifest: its shape or order, or a digest that is not its own."""
    if not conforms(body, D201, MANIFEST):
        return "candidate_malformed"
    try:
        if manifest_digest(body) != body["manifest_digest"]:
            return "manifest_digest_differs"
        if effect_fingerprint(body) != body["fingerprint"]:
            return "fingerprint_differs"
    except (CodecError, SubjectError):  # a list out of its order, or with one member twice
        return "candidate_malformed"
    return None


def cuts_of(vector: Sequence[Doc]) -> Cuts:
    return tuple((str(c["scope_id"]), int(c["sequence"])) for c in vector)


def candidate_problem(facts: GenerationFacts, body: Any) -> str | None:
    """Why ``body`` is no release of the generation as it is now (module docstring)."""
    if (problem := manifest_problem(body)) is not None:
        return problem
    if (body["generation_id"], body["storage_mode"]) != (facts.generation_id, facts.storage_mode):
        return "candidate_generation_differs"
    cuts = tuple((s["scope_id"], s["knowledge_sequence"]) for s in body["scope_vector"])
    if cuts != facts.vector or len({scope for scope, _ in cuts}) != len(cuts):
        return "candidate_vector_differs"
    proof = facts.proof
    if (
        proof["result"] != "coherent"
        or proof["missing_or_future_requirements"]
        or cuts_of(proof["vector"]) != facts.vector
        or not same(body["vector_validation_ref"], proof["artifact"])
    ):
        return "vector_validation_differs"
    return _component_problem(facts, body["components"])


def _component_problem(facts: GenerationFacts, listed: Sequence[Doc]) -> str | None:
    kinds = [c["kind"] for c in listed if c["required"] is True]
    if set(kinds) != facts.required or len(listed) != len(facts.required):
        return "components_incomplete"
    if not same(list(listed), [dict(c) for c in facts.components]):
        return "candidate_components_differ"
    if any(facts.found.get(c["kind"]) != c["digest"] for c in listed):
        return "components_differ"
    return None


def same(left: Any, right: Any) -> bool:
    """Whether two documents are one value, by the codec: ``1`` is not ``True``."""
    try:
        return encode(left) == encode(right)
    except CodecError:
        return False


__all__ = [
    "COMPILER_KIND",
    "MANIFEST",
    "Cuts",
    "Doc",
    "GenerationFacts",
    "candidate_problem",
    "cuts_of",
    "effect_fingerprint",
    "manifest_digest",
    "manifest_problem",
    "release_manifest",
    "same",
]
