"""Only the exact object the factory sealed from the pinned bytes passes."""

from __future__ import annotations

import copy
import dataclasses
from types import MappingProxyType
from typing import Any

import pytest

from engine.schemas import SchemaValidator, schema_registry
from engine.synthetic.execution_journey import D203_JOURNEY_PATH, JourneySourceError
from engine.synthetic.review_journey import PopulatedFixture
from engine.synthetic.semantic_artifacts import (
    OWNED_SELECTORS,
    SEMANTIC_ARTIFACTS_QUALIFICATION,
    SemanticArtifacts,
    build_semantic_artifacts,
)
from tests.support.paths import REPO_ROOT


def _bytes() -> bytes:
    return (REPO_ROOT / D203_JOURNEY_PATH).read_bytes()


def test_a_copy_never_passes(semantic_artifacts: SemanticArtifacts) -> None:
    rebuilt = SemanticArtifacts(
        semantic_artifacts.selectors,
        semantic_artifacts.problems,
        semantic_artifacts.schema_outcomes,
        MappingProxyType({s: semantic_artifacts.selection(s) for s in OWNED_SELECTORS}),
        semantic_artifacts.schema_validated,
        semantic_artifacts.source_conflicts,
    )
    assert semantic_artifacts.passed is True
    assert rebuilt.passed is False
    assert dataclasses.replace(semantic_artifacts).passed is False
    assert copy.copy(semantic_artifacts).passed is False


def test_a_read_body_is_a_fresh_copy(semantic_artifacts: SemanticArtifacts) -> None:
    body = semantic_artifacts.selection("/artifacts")
    body[0]["id"] = "changed"
    assert semantic_artifacts.selection("/artifacts")[0]["id"] == "nyc-frame"
    assert semantic_artifacts.passed is True


def test_a_sealed_build_changed_afterwards_stops_passing(journey_fixture: PopulatedFixture) -> None:
    built = build_semantic_artifacts(journey_fixture)
    inner: Any = built._bodies["/artifacts"]
    inner[58]["instance"]["policy_epoch"] = 4
    assert built.passed is False


@pytest.mark.parametrize("member", ["source_conflicts", "problems", "qualification"])
def test_a_rewritten_member_stops_passing(journey_fixture: PopulatedFixture, member: str) -> None:
    built = build_semantic_artifacts(journey_fixture)
    value: Any = "vouched for" if member == "qualification" else ()
    if member == "problems":
        value = built.source_conflicts[:1]
    object.__setattr__(built, member, value)
    assert built.passed is False


def test_a_callers_validator_is_recorded_and_never_passes(
    journey_fixture: PopulatedFixture,
) -> None:
    built = build_semantic_artifacts(journey_fixture, validator=SchemaValidator(schema_registry()))
    assert built.problems == ()
    assert built.schema_validated is False
    assert built.passed is False


def test_other_bytes_are_refused(journey_fixture: PopulatedFixture) -> None:
    with pytest.raises(JourneySourceError) as refused:
        build_semantic_artifacts(journey_fixture, data=_bytes() + b" ")
    assert refused.value.code == "source-hash"


def test_a_checkout_without_the_sources_does_not_pass(
    journey_fixture: PopulatedFixture, tmp_path: Any
) -> None:
    """The journey itself is given; the imports have no committed bytes, the workload no files."""
    built = build_semantic_artifacts(journey_fixture, data=_bytes(), root=tmp_path)
    assert {"import:source", "import:rows", "file:workload_binding"} <= {
        p.check for p in built.problems
    }
    assert built.passed is False


def test_a_build_without_the_review_journey_does_not_pass() -> None:
    built = build_semantic_artifacts(None)
    assert {p.check for p in built.problems} >= {"import:source", "import:rows"}
    assert built.passed is False


def test_the_result_says_what_it_does_not_vouch_for(semantic_artifacts: SemanticArtifacts) -> None:
    assert semantic_artifacts.qualification == SEMANTIC_ARTIFACTS_QUALIFICATION
    assert "never current approval" in semantic_artifacts.qualification
