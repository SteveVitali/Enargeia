"""The fixed synthetic generation of ``arch_c04_4`` and every negative of its approved binding
(D-DATA00F1-4, ADR-327). The current state is a fixture that the test states: the real one is the
composed run's (DATA08)."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field, replace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.generation_releases import GenerationFacts
from engine.generation_releases.fixed_generation import (
    require_fixed_history,
    validate_fixed_generation,
)
from engine.synthetic import REALM
from engine.synthetic.corpus import build_corpus, prepare_generation_inputs
from engine.synthetic.review_journey import load_journey
from tests.support.generation_releases import example, facts, resealed

WRAPPER = "5d66c8be9602078f44a3b1eb8806a12c572293856f160c4cf292399c85c5392c"


@pytest.fixture(scope="module")
def corpus() -> Any:
    return build_corpus(load_journey(realm=REALM))


@dataclass
class Current:
    """``CurrentGeneration`` as a test states it; ``asked``: what was asked of it."""

    found: Any = field(default_factory=facts)
    refuses: str | None = None
    asked: list[str] = field(default_factory=list)

    def facts(self, generation_id: str) -> GenerationFacts | None:
        self.asked.append(generation_id)
        return self.found  # type: ignore[no-any-return]

    def require_authority(self, candidate: Any) -> None:
        self.asked.append("authority")
        if self.refuses is not None:
            raise CommitRefusal(self.refuses, "forbidden")


def refused(corpus: Any, current: Current) -> str:
    with pytest.raises(CommitRefusal) as caught:
        validate_fixed_generation(corpus, current)
    return caught.value.code


def test_the_exact_current_candidate_is_found_and_approves_nothing(corpus: Any) -> None:
    current = Current()
    found = validate_fixed_generation(corpus, current)
    assert found.candidate == example() and found.wrapper_digest == WRAPPER
    assert current.asked == ["fixture-generation-1", "authority"]
    assert not hasattr(found, "approved") and not hasattr(found, "release_id")


@pytest.mark.parametrize("act", ["validate", "history"])
def test_a_corpus_that_is_not_the_sealed_one_gives_nothing(corpus: Any, act: str) -> None:
    current = Current()
    for other in (None, object(), copy.copy(corpus)):
        with pytest.raises(CommitRefusal) as caught:
            if act == "validate":
                validate_fixed_generation(other, current)
            else:
                require_fixed_history(other)
        assert caught.value.disposition == "unavailable"
    assert not current.asked


def test_the_old_scope_cannot_be_had_and_is_never_the_current_one(corpus: Any) -> None:
    with pytest.raises(CommitRefusal) as caught:
        require_fixed_history(corpus)
    assert caught.value.code == "historical_scope_unavailable"
    wrapper = prepare_generation_inputs(corpus).wrapper()
    old = facts(example() | {"scope_vector": example()["scope_vector"][:1]})
    assert wrapper["body"]["scope_vector"] != example()["scope_vector"]
    assert refused(corpus, Current(old)) == "candidate_vector_differs"


@pytest.mark.parametrize(
    ("changes", "code"),
    [({"generation_id": "another"}, "candidate_generation_differs"),
     ({"vector": (("A", 2), ("B", 3))}, "candidate_vector_differs"),
     ({"vector": (("A", 2),)}, "candidate_vector_differs"),
     ({"found": {}}, "components_differ"),
     ({"required": frozenset({"key_index"})}, "components_incomplete")],
)  # fmt: skip
def test_a_generation_that_is_another_one_now_is_refused(
    corpus: Any, changes: dict[str, Any], code: str
) -> None:
    current = Current(replace(facts(), **changes))
    assert refused(corpus, current) == code
    assert "authority" not in current.asked


def test_a_changed_receipt_or_candidate_is_refused(corpus: Any) -> None:
    drifted = example()["components"]
    drifted[0]["validation_receipt"]["digest"] = "0" * 64
    assert refused(corpus, Current(facts(resealed(example(), components=drifted)))) == (
        "candidate_components_differ"
    )
    assert refused(corpus, Current(None)) == "generation_absent"
    assert refused(corpus, Current({"approved": True})) == "generation_absent"


def test_whoever_may_not_act_now_gets_no_candidate(corpus: Any) -> None:
    assert refused(corpus, Current(refuses="use_denied")) == "use_denied"
