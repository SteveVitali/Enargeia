"""The emission ABI of a program-level emission rule (``MappingProposals.program_emission``,
ADR-206 §2, ADR-207 §2): a rule no edge cites is judged as a rule of an edge with no supported
target (broad), against the recorded proposal's edges and ``unmapped_selectors``."""

from __future__ import annotations

import copy
from typing import Any

import pytest

from tests.support.semantic_knowledge import REALM
from tests.support.semantic_proposals import EMISSION_INDEXES, ProposalsWorld, _rewrite
from tests.support.semantic_rules import journey_instance, read

from .support import emission, native_status, refused, target_emission

AT = "/dependency_manifest_ref"


def _judge(world: ProposalsWorld, ref: Any, body: dict[str, Any] | None = None) -> None:
    proposal = world.mapping_body() if body is None else body
    world.mappings.program_emission(REALM, world.tenant, ref, proposal, AT)


def test_the_journeys_program_level_relation_and_an_abstention_pass(
    proposals: ProposalsWorld,
) -> None:
    scoped = _rewrite(journey_instance(EMISSION_INDEXES[1]), proposals.table)["artifact"]
    _judge(proposals, scoped)  # ``emit-scoped-relation``, which no edge cites
    _judge(proposals, emission(proposals, "abstain-program", {"op": "abstain", "reason": "x"}))


def test_a_program_level_rule_failing_the_edge_abi_is_refused(proposals: ProposalsWorld) -> None:
    target = copy.deepcopy(proposals.mapping_body()["edges"][0]["target_predicate_ref"])
    proposals.references.add_native(target)  # only the narrowing refuses it
    derived = native_status(proposals)
    derived["value_expression"] = copy.deepcopy(derived["value_expression"]["input"])
    cases = {
        "narrower_target_emitted": target_emission(proposals),
        "native_value_required": emission(proposals, "derived-program", derived),
    }
    for code, ref in cases.items():
        found = refused(lambda ref=ref: _judge(proposals, ref))
        assert (found.kind, found.code, found.pointer) == ("invalid", code, AT)


@pytest.mark.parametrize(
    "unmapped", ["physical_operating_state", "permit:/fields/physical_operating_state", "/fields"]
)
def test_a_program_level_rule_reading_an_unmapped_selector_is_refused(
    proposals: ProposalsWorld, unmapped: str
) -> None:
    """ADR-207 §2: the selectors the rule's expressions read are compared with the proposal's
    ``unmapped_selectors`` exactly as an edge's emission is (``selector_mapped_and_unmapped``)."""
    action = native_status(proposals)
    action["value_expression"] = {
        "op": "preserve_native", "input": read("permit:/fields/physical_operating_state")
    }  # fmt: skip
    ref = emission(proposals, "emit-unmapped-field", action)
    body = proposals.mapping_body(unmapped_selectors=[unmapped])
    found = refused(lambda: _judge(proposals, ref, body))
    assert (found.kind, found.code, found.pointer) == (
        "invalid",
        "selector_mapped_and_unmapped",
        AT,
    )
    _judge(proposals, ref, proposals.mapping_body(unmapped_selectors=["other"]))
