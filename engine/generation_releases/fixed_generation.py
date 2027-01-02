"""The fixed synthetic generation of the approved A3 binding, for ``arch_c04_4`` only
(D-DATA00F1-4; ADR-070 §1, ADR-071 §1, ADR-327).

The one production module that may import from ``engine.synthetic``: exactly the five names of the
exception, which the dependency-rules test and the module map list. It loads no fixture. Its caller
hands it the sealed corpus and the generation as it is now (``CurrentGeneration``), and can choose
no record, field, scope or phase: what is consumed is fixed by the binding.

``validate_fixed_generation`` maps the four current fields into the same judgement that a stored
generation gets (``candidate_problem``). ``state_after_validate`` and
``required_components_complete`` of the wrapper are words of the fixture and prove nothing: they
are not read. It records nothing and returns no token; publishing asks every gate again. The old
scope vector is never current input, and its own history cannot be had
(``require_fixed_history``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from engine.canonical_commits import CommitRefusal
from engine.synthetic.corpus import (
    GenerationInputs,
    GenerationInputsError,
    HistoricalScopeUnavailable,
    prepare_generation_inputs,
    resolve_historical_scope_vector,
)

from .manifests import Doc, GenerationFacts, candidate_problem, cuts_of, same


class CurrentGeneration(Protocol):
    """The generation as its owners state it now."""

    def facts(self, generation_id: str) -> GenerationFacts | None: ...

    def require_authority(self, candidate: Doc) -> None:
        """Refuse (``CommitRefusal``) unless the candidate may be validated now."""
        ...


@dataclass(frozen=True, slots=True)
class FixedCandidate:
    """Which current candidate the fixed generation has. It is no approval."""

    wrapper_digest: str
    candidate: Doc = field(repr=False)


def _refused(error: GenerationInputsError) -> CommitRefusal:
    return CommitRefusal(
        f"generation_inputs_{error.code.replace('-', '_')}", "unavailable", error.detail
    )


def validate_fixed_generation(corpus: Any, current: CurrentGeneration) -> FixedCandidate:
    """The exact current candidate of the fixed generation, once all of it holds now."""
    try:
        inputs: GenerationInputs = prepare_generation_inputs(corpus)
    except GenerationInputsError as error:
        raise _refused(error) from None
    name = inputs.current("generation_identity")
    candidate = inputs.current("current_candidate")
    facts = current.facts(name)
    if type(facts) is not GenerationFacts:
        raise CommitRefusal("generation_absent", "absent", str(name))
    problem = candidate_problem(facts, candidate)
    if problem is None and facts.generation_id != name:
        problem = "candidate_generation_differs"
    if problem is None and cuts_of(inputs.current("required_accepted_vector")) != facts.vector:
        problem = "candidate_vector_differs"
    receipts = inputs.current("complete_required_validation_receipts")
    if problem is None and not same(
        receipts, [dict(c["validation_receipt"]) for c in facts.components]
    ):
        problem = "component_receipts_differ"
    if problem is not None:
        raise CommitRefusal(problem, "conflict")
    current.require_authority(candidate)
    return FixedCandidate(inputs.wrapper_digest, candidate)


def require_fixed_history(corpus: Any) -> None:
    """What the fixed generation held before: always refused, for its body is missing and nothing
    of the current one stands in for it."""
    try:
        resolve_historical_scope_vector(corpus)
    except GenerationInputsError as error:
        raise _refused(error) from None
    except HistoricalScopeUnavailable as missing:
        raise CommitRefusal("historical_scope_unavailable", "unavailable", str(missing)) from None


__all__ = [
    "CurrentGeneration",
    "FixedCandidate",
    "require_fixed_history",
    "validate_fixed_generation",
]
