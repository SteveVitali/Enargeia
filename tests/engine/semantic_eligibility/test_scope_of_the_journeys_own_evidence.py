"""AC2: where the pinned journey's own evidence falls (ADR-268 §3).

Its evidence views name four source resources and two representations. Every scope its activation
was approved under leaves both lists empty, and an approval that names no source approves none that
an assertion names (ADR-267 §1). So the exact journey is refused under an honest ``placed`` answer,
and accepted once its approval names what its evidence came from (a hypothetical resealed chain).
What the pinned approval should have named is the operator's to say (D-SEM04E-5 (18))."""

from __future__ import annotations

from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from tests.support.semantic_eligibility import (
    ACTIVATION,
    RELATION,
    STATUS,
    AssertionWorld,
    Doc,
    FakeConnection,
    JourneyChain,
    approved_for,
    content_context,
    evidence_scope,
    item,
    journey_chain,
)

NAMED = ("source_refs", "representation_versions")


def judged(world: AssertionWorld, connection: Any, body: Doc) -> Any:
    items = (item(world.assertion(body)),)
    return world.handler().judge(connection, content_context(), items)


def honest(chain: JourneyChain) -> AssertionWorld:
    return AssertionWorld(chain, placement=evidence_scope())


def test_the_approval_and_the_evidence_differ_only_in_what_the_approval_leaves_empty(
    chain: JourneyChain,
) -> None:
    approved, observed = chain.records[ACTIVATION]["scope"], evidence_scope()
    assert {k: v for k, v in approved.items() if k not in NAMED} == {
        k: v for k, v in observed.items() if k not in NAMED
    }
    assert [approved[name] for name in NAMED] == [[], []]
    assert len(observed["source_refs"]) == 4
    assert observed["representation_versions"] == ["native-json-1", "codebook-json-1"]


@pytest.mark.parametrize("body", [STATUS, RELATION], ids=["status", "relation"])
def test_the_exact_journey_is_refused_where_its_own_evidence_falls(
    chain: JourneyChain, connection: FakeConnection, body: Doc
) -> None:
    with pytest.raises(CommitRefusal) as caught:
        judged(honest(chain), connection, body)
    assert (caught.value.disposition, caught.value.code) == ("forbidden", "scope_beyond")


@pytest.mark.parametrize("body", [STATUS, RELATION], ids=["status", "relation"])
def test_an_approval_that_names_its_evidence_accepts_it(
    offline: None, connection: FakeConnection, body: Doc
) -> None:
    named = {name: evidence_scope()[name] for name in NAMED}
    assert judged(honest(approved_for(journey_chain(), **named)), connection, body).owners
