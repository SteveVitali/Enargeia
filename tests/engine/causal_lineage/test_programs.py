"""What an activation rests on, by its stored bodies, and which records end the graph (ADR-294,
ADR-298)."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.causal_lineage import DOMAINS, Node, StoredLineage, as_stored, stored
from engine.causal_lineage.graph import GROUP
from engine.causal_lineage.nodes import LEAVES, VERSIONLESS, root_problem
from engine.causal_lineage.programs import ENTRY_ROLES, read_program
from engine.codec import owner_digest
from engine.semantic_acceptance import body_dependencies
from tests.support.canonical_commits import d201_example
from tests.support.causal_lineage import LineageWorld, assertion, every_domain, stored_artifact
from tests.support.semantic_eligibility import TENANT

ACTIVATION: Node = ("ActivationBinding", "activation-1", "1")
CLOSURE: Node = ("DependencyManifest", "dependency-closure-1", "1")
PROGRAM: Node = ("SemanticProgram", "program-1", "1")
A = assertion("a")


def read(**bodies: Any) -> Any:
    """The journey's activation; ``bodies``: what is stored instead, by ID."""

    def body_of(node: Node) -> Any:
        return bodies.get(node[1], stored_artifact(node[1]))

    return read_program(ACTIVATION, body_of)


def test_every_member_of_an_activation_influences_what_was_made_under_it() -> None:
    edges, _ = read()
    stated = {(e.parent[0], e.role, e.dependency_kind, e.selector)
              for e in edges if e.child == ACTIVATION}  # fmt: skip
    assert stated == {
        ("SemanticProgram", "inference", "mapping", "/program_ref"),
        ("DependencyManifest", "inference", "mapping", "/dependency_manifest_ref"),
        ("CompileRecord", "inference", "mapping", "/compile_record_ref"),
        ("SemanticReviewDecision", "control", "policy", "/profile_review_ref"),
        ("EvaluationBinding", "model", "calibration", "/evaluation_refs"),
        ("ReplayImpact", "control", "policy", "/replay_impact_ref"),
        ("PromotionDecision", "control", "policy", "/promotion_decision_ref"),
        ("TaskPolicyVersion", "control", "policy", "/task_policy_ref"),
        ("ArtifactDescriptor", "control", "policy", "/authority_ref"),
    }
    # every reference of the body but two: what it came after, and where it was sent
    body = stored_artifact("activation-1")
    assert body is not None
    named = {name for name in body if name.endswith(("_ref", "_refs"))}
    assert named - {e[3][1:] for e in stated} == {"expected_previous_binding_ref", "outbox_ref"}


def test_an_entry_of_the_closure_rests_on_all_that_it_needs() -> None:
    edges, nodes = read()
    closure = stored_artifact("dependency-closure-1")
    assert closure is not None
    needs = {(e.child[1], e.parent[1]) for e in edges if e.selector == "/entries/requires"}
    assert needs == {(entry["ref"]["id"], needed["id"]) for entry in closure["entries"]
                     for needed in entry["requires"]}  # fmt: skip
    assert ("emit-native-status", "status-selector") in needs
    entries = {(e.parent[1], e.role) for e in edges if e.selector == "/entries"}
    assert entries == {(e["ref"]["id"], ENTRY_ROLES[e["role"]][0]) for e in closure["entries"]}
    assert {ACTIVATION, PROGRAM, CLOSURE} <= nodes
    assert any((e.child, e.parent) == (PROGRAM, CLOSURE) for e in edges)


def test_a_record_that_only_an_entry_needs_reaches_the_assertion(lineage: LineageWorld) -> None:
    """The review of the profile rests on it by ``requires``, and no body names it as a parent."""
    lineage.records.accept("a")
    graph = lineage.graph(domains=every_domain())
    found = graph.impact(lineage.conn, TENANT, [("SemanticRule", "status-selector", "1")])
    assert A in found.affected and ("EmissionRule", "emit-native-status", "1") in found.affected
    # and one record is one node, whichever contract names it
    for root in (("C201.NativeObservationV2", "native-licence-v2-1", ""),
                 ("F1.SourceResource", "licence-codebook-resource", "1"),
                 ("F1.UseEvaluation", "document-extraction", "")):  # fmt: skip
        assert {CLOSURE, A} <= graph.impact(lineage.conn, TENANT, [root]).affected.keys(), root


def _without(name: str, member: str) -> Any:
    body = stored_artifact(name)
    assert body is not None
    del body[member]
    return body


def _renamed(name: str, member: str, value: str) -> Any:
    body = stored_artifact(name)
    assert body is not None
    body["artifact"] = body["artifact"] | {member: value}
    return body


def _with_role(role: str) -> Any:
    body = copy.deepcopy(stored_artifact("dependency-closure-1"))
    assert body is not None
    body["entries"][0]["role"] = role
    return body


@pytest.mark.parametrize(
    "stored",
    [
        {"activation-1": {}},
        {"activation-1": _without("activation-1", "program_ref")},
        {"activation-1": _without("activation-1", "evaluation_refs")},
        {"activation-1": _renamed("activation-1", "id", "another")},
        {"activation-1": _renamed("activation-1", "version", "2")},
        {"activation-1": stored_artifact("program-1")},
        {"dependency-closure-1": None},
        {"dependency-closure-1": _without("dependency-closure-1", "entries")},
        {"dependency-closure-1": _renamed("dependency-closure-1", "id", "another")},
        {"dependency-closure-1": _with_role("nobody listed it")},
    ],
    ids=lambda stored: next(iter(stored)),
)
def test_a_body_that_is_not_what_it_is_stored_as_is_not_read(
    lineage: LineageWorld, monkeypatch: pytest.MonkeyPatch, stored: dict[str, Any]
) -> None:
    assert read(**stored) is None
    lineage.records.accept("a")
    artifact = lineage.records.artifact

    def kept(conn: Any, node: Node, scopes: Any) -> Any:
        return stored[node[1]] if node[1] in stored else artifact(conn, node, scopes)

    monkeypatch.setattr(lineage.records, "artifact", kept)
    graph = lineage.graph(domains=every_domain())
    found = graph.impact(lineage.conn, TENANT, [("SemanticRule", "status-selector", "1")])
    assert {ACTIVATION, A} <= found.uncertain.keys() and not found.none


def test_a_program_that_only_another_scope_keeps_is_not_read(lineage: LineageWorld) -> None:
    lineage.records.accept("b", scope="B")
    found = lineage.graph(domains=every_domain()).impact(lineage.conn, TENANT, [PROGRAM])
    assert found.uncertain[ACTIVATION] == frozenset({"unread"})


@pytest.mark.parametrize(
    ("changes", "kept"),
    [
        ({}, True), ({"digest": "0" * 64}, False), ({"body": "text"}, False),
        ({"profile": "another/1", "digest": "0" * 64}, True), ({"body": {"x": 1.5}}, False),
    ],
)  # fmt: skip
def test_a_stored_body_is_the_one_that_its_digest_names(changes: Any, kept: bool) -> None:
    body = stored_artifact("activation-1")
    logical = "logical-artifact/1"
    held = {"body": body, "digest": owner_digest(logical, body).hex, "profile": logical} | changes
    row = (held["body"], held["digest"], held["profile"])
    conn: Any = SimpleNamespace(execute=lambda query, values: SimpleNamespace(fetchone=lambda: row))
    found = StoredLineage().artifact(conn, ACTIVATION, ["A"])
    assert (found is not None) == kept


def test_the_knowledge_of_a_group_is_what_each_member_stands_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kept: dict[Any, Any] = {("A", 3): {"A": 3, "B": 1}, ("C", 1): {"C": 1, "B": 2}}
    view = SimpleNamespace(members=(("A", 3), ("C", 1)))
    monkeypatch.setattr(stored, "read_group", lambda *a: view if a[2] == "g" else None)
    monkeypatch.setattr(stored, "stored_frontier", lambda conn, cut: kept.get(cut))
    conn: Any = None
    assert StoredLineage().frontier(conn, TENANT, "g") == {"A": 3, "B": 2, "C": 1}
    assert StoredLineage().frontier(conn, TENANT, "other") is None
    del kept["C", 1]  # what one member stands on is not kept: nobody knows the base
    with pytest.raises(CommitRefusal, match="knowledge_vector_unavailable"):
        StoredLineage().frontier(conn, TENANT, "g")


# --- which records end the graph ----------------------------------------------------------------
def test_every_kind_that_is_named_is_read_or_has_its_reason() -> None:
    """The bodies of D201 examples 10 and 11 and the members of the journey's activation."""
    edges, nodes = read()
    named = {e.parent for e in edges if e.child == ACTIVATION}
    for index in (10, 11):
        body = d201_example(index)["instance"]["proposal"]
        named |= {as_stored(parent) for parent, *_ in body_dependencies(body)}
    assert len(named) > 30
    for node in named:
        assert node in nodes or LEAVES.get(node[0]), node
        assert root_problem(node) is None, node  # and so each can be asked about


def test_nothing_that_is_made_of_other_records_ends_the_graph() -> None:
    made = {"AssertionVersion", "SupportAttachment", "ActivationBinding", "DependencyManifest",
            "SemanticProgram", "ModelProgramVersion", "FeatureSet", "LabelSet", "TrainingSet",
            "CandidateIndex", "MembershipPlan", "QueryResult", "Projection", GROUP}  # fmt: skip
    assert not made & LEAVES.keys()
    assert not {"SemanticMappingProfile", "EmissionRule", "SemanticRule"} & LEAVES.keys()
    assert all(LEAVES.values())
    assert "evaluations" in DOMAINS  # which the reason of three kinds names
    assert "identity_resolution" in DOMAINS
    assert {"F1.UseEvaluation", "entity_anchor", "projection"} <= VERSIONLESS
