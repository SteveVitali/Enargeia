"""The C202 ``EmissionRule`` owner: exact versions, checked citations, the proposal seam."""

from __future__ import annotations

import copy

import pytest

from engine.semantic_programs import EMISSION_KIND, ProgramRefusal
from tests.support.semantic_knowledge import REALM
from tests.support.semantic_programs import ProgramsWorld
from tests.support.semantic_proposals import EMISSION_INDEXES, _rewrite
from tests.support.semantic_rules import journey_instance


def _body(programs: ProgramsWorld, index: int = EMISSION_INDEXES[0]) -> dict[str, object]:
    body: dict[str, object] = _rewrite(journey_instance(index), programs.base.table)
    return body


def _create(programs: ProgramsWorld, body: object) -> object:
    return programs.emissions.create(
        REALM, copy.deepcopy(body), tenant_id=programs.tenant, actor="emission-author",
        command_id=programs.command(), now=programs.now(),
    )  # fmt: skip


def test_each_version_is_recorded_once_under_a_server_identity(programs: ProgramsWorld) -> None:
    body = _body(programs)
    first, second = _create(programs, body), _create(programs, body)
    assert first.ref["kind"] == EMISSION_KIND  # type: ignore[attr-defined]
    assert first.ref["id"] != second.ref["id"]  # type: ignore[attr-defined]
    found = programs.emissions.rule(REALM, programs.tenant, first.ref)  # type: ignore[attr-defined]
    assert found is not None and found["action"] == body["action"]
    newer = dict(first.ref) | {"version": "2"}  # type: ignore[attr-defined]
    assert programs.emissions.rule(REALM, programs.tenant, newer) is None
    assert programs.emissions.rule(REALM, "another-tenant", first.ref) is None  # type: ignore[attr-defined]


def test_the_mapping_owner_resolves_edges_through_this_registry(programs: ProgramsWorld) -> None:
    mapping = programs.proposed_mapping()
    edge = mapping.head.document()["edges"][0]
    assert edge["emission_rule_ref"] in programs.emission_refs.values()
    body = programs.base.mapping_body()
    body["edges"][0]["emission_rule_ref"] = dict(edge["emission_rule_ref"]) | {"digest": "d" * 64}
    from engine.semantic_proposals import ProposalRefusal

    with pytest.raises(ProposalRefusal) as refused:
        programs.base.create_mapping(body)
    assert refused.value.code == "emission_rule_unresolved"


def test_a_body_outside_the_schema_is_refused(programs: ProgramsWorld) -> None:
    body = _body(programs)
    body["action"] = {"op": "emit_code", "source": "print(1)"}
    with pytest.raises(ProgramRefusal) as refused:
        _create(programs, body)
    assert refused.value.code == "emission_schema_invalid"


@pytest.mark.parametrize("member", ["valid_extent_rule_ref", "support_selector_refs"])
def test_an_unresolved_or_stale_cited_rule_is_refused(programs: ProgramsWorld, member: str) -> None:
    body = _body(programs)
    action = body["action"]
    assert isinstance(action, dict)
    wrong = {"id": "no-such-rule", "version": "1", "kind": "SemanticRule", "schema_version": "1",
             "digest": "f" * 64}  # fmt: skip
    action[member] = [wrong] if member.endswith("refs") else wrong
    with pytest.raises(ProgramRefusal) as refused:
        _create(programs, body)
    assert refused.value.code == "emission_rule_ref_unresolved"


@pytest.mark.parametrize(
    ("expression", "code"),
    [
        ({"op": "read", "selector": "nosuchalias::bad"}, "selector_malformed"),
        (
            {"op": "lookup_codebook", "input": {"op": "read", "selector": "permit:/fields/status"},
             "codebook_ref": {"id": "unpinned-codebook", "version": "1",
                              "kind": "ArtifactDescriptor", "schema_version": "1",
                              "digest": "e" * 64},
             "unknown_behavior": "abstain"},
            None,
        ),
    ],
)  # fmt: skip
def test_every_expression_citation_is_judged_by_the_rule_owner(
    programs: ProgramsWorld, expression: dict[str, object], code: str | None
) -> None:
    body = _body(programs)
    action = body["action"]
    assert isinstance(action, dict)
    action["value_expression"] = expression
    with pytest.raises(ProgramRefusal) as refused:
        _create(programs, body)
    assert refused.value.code != "emission_schema_invalid"
    if code is not None:
        assert refused.value.code == code


def test_an_abstaining_rule_cites_nothing(programs: ProgramsWorld) -> None:
    action = {"op": "abstain", "reason": "not representable"}
    recorded = _create(programs, {"artifact": _body(programs)["artifact"], "action": action})
    assert recorded.document()["action"]["op"] == "abstain"  # type: ignore[attr-defined]
