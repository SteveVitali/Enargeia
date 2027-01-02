"""What an accepted assertion rests on (09 §7.1; D-DATA02D-10; ADR-293): its body's references, the
edges its change's lineage manifest states, and the rows both are kept as."""

from __future__ import annotations

import copy
import json
from collections.abc import Iterator
from dataclasses import astuple, replace
from types import SimpleNamespace
from typing import Any

import psycopg
import pytest

from engine.canonical_commits import CommitRefusal, conforms
from engine.checkout import repository_root
from engine.schemas import D201, D202
from engine.semantic_acceptance import (
    REFINES,
    ROLES,
    AssertionIdentity,
    body_dependencies,
    edge_problem,
    has_cycle,
    key_of,
    read_accepted,
    read_accepted_assertion,
    stated_dependencies,
    stated_digests,
    undeclared_parents,
)
from engine.semantic_acceptance import dependencies as module
from engine.semantic_acceptance.dependencies import edges_by_child, require_sound
from tests.support.accepted_group import AcceptedGroup
from tests.support.canonical_commits import TENANT, _staged, d201_example
from tests.support.canonical_content import d202_example
from tests.support.change_cases import decimal, literal, proposal
from tests.support.semantic_eligibility import AssertionWorld

Doc = dict[str, Any]
ONE = AssertionIdentity("fixture-assertion-1", "1")
ENTITY = {"kind": "entity", "id": "e", "identity_scope": "s",
          "type": {"id": "Permit", "version": "2"}}  # fmt: skip


@pytest.fixture
def group(monkeypatch: pytest.MonkeyPatch) -> AcceptedGroup:
    found = AcceptedGroup()
    found.install(monkeypatch)
    return found


def edge(role: str = "selection", kind: str = "negative_coverage", parent: str = "a0",
         **changes: Any) -> Doc:  # fmt: skip
    found = copy.deepcopy(_staged()["lineage_manifest"][0]["edges"][0])
    found["child"] |= {"id": ONE.assertion_id, "version": ONE.version}
    found["parent"] = {"kind": "AssertionVersion", "id": parent, "version": "1", "digest": "a" * 64}
    return found | {"role": role, "dependency_kind": kind, "field_selectors": ["/status"]} | changes


def references(node: Any, at: str = "") -> Iterator[tuple[str, Doc]]:
    """Every object of the body that names something by an ID, with its pointer."""
    if isinstance(node, dict):
        if type(node.get("id")) is str:
            yield at, node
        for member, value in node.items():
            yield from references(value, f"{at}/{member}")
    elif isinstance(node, list):
        for value in node:
            yield from references(value, at)


def code_of(act: Any, *args: Any) -> str:
    with pytest.raises(CommitRefusal) as caught:
        act(*args)
    return caught.value.code


# --- the vocabulary -------------------------------------------------------------------------
def test_the_roles_and_kinds_are_the_designs_own() -> None:
    document = json.loads((repository_root() / D201.path).read_bytes())
    members = document["$defs"]["LineageEdge"]["properties"]
    assert set(members["role"]["enum"]) == set(ROLES)
    assert set(members["dependency_kind"]["enum"]) == set(REFINES)
    assert len(ROLES) == 10


def test_the_roles_a_kind_refines_are_the_designs() -> None:
    """09 §7.1 ("exclusions/negative_coverage as selection, mapping/ontology as inference,
    calibration as model/label, policy as control", publication "is membership plus control") and
    the table of 08 §6, member by member. ``evidence`` alone is not narrowed by either."""
    assert dict(REFINES) == {
        "evidence": set(ROLES),
        "negative_coverage": {"selection"},
        "mapping": {"inference"},
        "ontology": {"inference"},
        "calibration": {"model", "label"},
        "policy": {"control"},
        "publication": {"membership", "control"},
        "projection": {"membership", "control"},
        "identity": {"membership", "inference"},
        "other_registered": set(),
    }


@pytest.mark.parametrize("kind", sorted(REFINES))
def test_a_kind_refines_only_its_roles(kind: str) -> None:
    said = {role: edge_problem(edge(role, kind)) for role in ROLES}
    assert {r for r, problem in said.items() if problem is None} == REFINES[kind]
    expected = "dependency_rule_unregistered" if kind == "other_registered" else (
        "dependency_kind_role_differs")  # fmt: skip
    assert {p for p in said.values() if p is not None} <= {expected}


def test_release_and_content_are_two_dependencies_on_one_publication() -> None:
    edges = [edge("membership", "publication"), edge("control", "publication")]
    body = d201_example(10)["instance"]["proposal"]
    found = [d for d in stated_dependencies(ONE, body, edges, "A") if d.parent_id == "a0"]
    assert [(d.role, d.dependency_kind) for d in found] == [
        ("control", "publication"), ("membership", "publication")]  # fmt: skip


# --- the body -------------------------------------------------------------------------------
@pytest.mark.parametrize("number", [10, 11])
def test_every_reference_of_a_published_body_is_a_dependency(number: int) -> None:
    body = d201_example(number)["instance"]["proposal"]
    named = {(k[1], k[2]) for k, *_ in body_dependencies(body)}
    asked = {(r["id"], str(r.get("version", ""))) for _, r in references(body)}
    assert asked <= named
    extraction = (key_of(body["extraction_ref"]), "value", "evidence", "/extraction_ref")
    assert extraction in set(body_dependencies(body))
    seen = [k for k, role, kind, at in body_dependencies(body)
            if (role, kind, at) == ("value", "evidence", "/observation_clocks")]  # fmt: skip
    assert seen == [key_of(c["observation_ref"]) for c in body["observation_clocks"]] != []


def test_a_row_has_an_empty_version_only_for_a_parent_without_one() -> None:
    """What the database test of the accepted rows expects of the same two bodies."""
    bodies = [d201_example(n)["instance"]["proposal"] for n in (10, 11)]
    found = {k[0] for body in bodies for k, *_ in body_dependencies(body) if not k[2]}
    assert found == {"C201.NativeAcceptedBatchV2", "C201.NativeObservationV2",
                     "D201.SourceRecordHandleV2", "F1.UseEvaluation", "projection"}  # fmt: skip


def test_the_design_manifest_states_nothing_the_bodies_do_not() -> None:
    """``lineage-AB`` was written by hand from bodies 10 and 11; the derivation finds each edge."""
    edges = _staged()["lineage_manifest"][0]["edges"]
    for number in (10, 11):
        envelope = d201_example(number)["instance"]
        identity = AssertionIdentity(envelope["assertion_id"], envelope["version"])
        found = {(d.parent, d.role, d.dependency_kind, d.field_selector)
                 for d in stated_dependencies(identity, envelope["proposal"], [], "A")}  # fmt: skip
        published = {
            (key_of(e["parent"]), e["role"], e["dependency_kind"], selector)
            for e in edges if e["child"]["id"] == identity.assertion_id
            for selector in e["field_selectors"]
        }  # fmt: skip
        assert published and published <= found


VALUES: list[tuple[str, Any, Doc, tuple[Any, ...]]] = [
    ("concept", literal("concept", id="active", version="3"), {},
     ("concept_revision", "active", "3", "inference", "ontology", "/value/literal")),
    ("entity", literal("entity", id="e", entity_type={"id": "Permit", "version": "2"}), {},
     ("entity_anchor", "e", "", "membership", "identity", "/value/literal")),
    ("entity", literal("entity", id="e", entity_type={"id": "Permit", "version": "2"}), {},
     ("type_revision", "Permit", "2", "inference", "ontology", "/value/literal/entity_type")),
    ("decimal", decimal(unit="m2"), {},
     ("unit_definition", "m2", "", "inference", "ontology", "/value/literal/unit")),
    ("native", {"kind": "inherited_native", "value": {
        "kind": "CodeValue", "mapping_ref": {"id": "codes", "version": "4"}}}, {},
     ("F3.CodeMapping", "codes", "4", "inference", "mapping", "/value/value/mapping_ref")),
    ("native", {"kind": "inherited_native", "value": {
        "kind": "EntityLinkValue", "target": {"kind": "source_record", "id": "r"}}}, {},
     ("D201.SourceRecordHandleV2", "r", "", "membership", "identity", "/value/value/target")),
    ("native", {"kind": "inherited_native", "value": {
        "kind": "EntityLinkValue",
        "target": {"kind": "source_resource", "ref": {"id": "s", "version": "2"}}}}, {},
     ("F1.SourceResource", "s", "2", "membership", "identity", "/value/value/target")),
    ("native", {"kind": "inherited_native", "value": {
        "kind": "NativeValue", "cell": {"policy_ref": {"id": "p", "version": "2"}}}}, {},
     ("F1.FieldPolicy", "p", "2", "control", "policy", "/value/value/cell/policy_ref")),
    ("object", None, {"object": ENTITY},
     ("entity_anchor", "e", "", "membership", "identity", "/object")),
    ("object", None, {"subject": ENTITY},
     ("type_revision", "Permit", "2", "inference", "ontology", "/subject/type")),
    ("text", literal("text", value="x"), {"approved_join_ref": {
        "kind": "ApprovedJoinContract", "id": "j", "version": "2", "digest": "a" * 64}},
     ("ApprovedJoinContract", "j", "2", "inference", "mapping", "/approved_join_ref")),
    ("text", literal("text", value="x"), {"rule_model_ref": {
        "kind": "RuleModel", "id": "m", "version": "2", "digest": "a" * 64}},
     ("RuleModel", "m", "2", "model", "calibration", "/rule_model_ref")),
]  # fmt: skip


@pytest.mark.parametrize(("kind", "value", "changes", "expected"), VALUES)
def test_what_a_value_or_an_end_names_is_a_dependency(
    assertions: AssertionWorld, kind: str, value: Any, changes: Doc, expected: tuple[Any, ...]
) -> None:
    found = [(*k, *rest) for k, *rest in
             body_dependencies(proposal(assertions, kind, value, **changes))]  # fmt: skip
    assert found.count(expected) == 1


def test_contrary_evidence_and_controls_are_dependencies(assertions: AssertionWorld) -> None:
    body = proposal(assertions, "text", literal("text", value="x"))
    contrary = copy.deepcopy(body["support"][0]) | {"selector": "/other"}
    contrary["observation_ref"] |= {"id": "adverse"}
    found = [(*k, *rest) for k, *rest in body_dependencies(body | {"contrary": [contrary]})]
    adverse = [f for f in found if f[1] == "adverse"]
    assert [f[3:] for f in adverse] == [("contrary_evidence", "evidence", "/other")]
    use = body["current_policy_binding"]["f1_evaluation"]
    controls = {f[0] for f in found if f[3] == "control"}
    assert {"F1.UseEvaluation", "retention_policy", "ActivationBinding"} <= controls
    assert (("F1.UseEvaluation", use["id"], "", "control", "policy", "/current_policy_binding")
            in found)  # fmt: skip
    for refs, kind in ((use["request_scope"]["resource_versions"], "F1.SourceResource"),
                       (use["request_scope"]["field_policy_versions"], "F1.FieldPolicy"),
                       (use["decision_versions"], "F1.AdmissionDecision"),
                       (use["input_lineage_refs"], "F6.LineageManifest")):  # fmt: skip
        assert {(kind, r["id"], r["version"]) for r in refs} <= {f[:3] for f in found}


# --- the manifest ---------------------------------------------------------------------------
def test_an_edge_that_only_excluded_a_record_is_kept_with_its_scope() -> None:
    body = d201_example(10)["instance"]["proposal"]
    alone = stated_dependencies(ONE, body, [], "A")
    found = stated_dependencies(ONE, body, [edge(parent_scope="B")], "A")
    (added,) = set(found) - set(alone)
    assert astuple(added) == ("AssertionVersion", "a0", "1", "B", "selection",
                              "negative_coverage", "/status")  # fmt: skip
    both = stated_dependencies(ONE, body, [edge(field_selectors=["/status", "/date"])], "A")
    assert {d.field_selector for d in set(both) - set(alone)} == {"/status", "/date"}
    other = edge(parent_scope="B")
    other["child"]["id"] = "another"  # of another assertion of the change
    assert stated_dependencies(ONE, body, [other], "A") == alone


def test_the_manifest_says_where_a_parent_of_the_body_was_read() -> None:
    body = d201_example(10)["instance"]["proposal"]
    named = body["program_ref"]
    stated = edge("inference", "mapping", parent_scope="B") | {
        "parent": named, "field_selectors": ["/program_ref"]}  # fmt: skip
    found = [d for d in stated_dependencies(ONE, body, [stated], "A") if d.parent_id == named["id"]]
    assert [(d.parent_scope, d.field_selector) for d in found] == [("B", "/program_ref")]
    again = stated | {"parent_scope": "A"}
    assert code_of(stated_dependencies, ONE, body, [stated, again], "A") == (
        "dependency_scope_differs")  # fmt: skip


def test_two_kinds_of_one_influence_cannot_both_be_kept() -> None:
    body = d201_example(10)["instance"]["proposal"]
    twice = [edge("membership", "publication"), edge("membership", "projection")]
    assert code_of(stated_dependencies, ONE, body, twice, "A") == "dependency_kind_differs"


def test_an_assertion_has_a_bounded_number_of_dependencies(monkeypatch: pytest.MonkeyPatch) -> None:
    body = d201_example(10)["instance"]["proposal"]
    count = len(stated_dependencies(ONE, body, [], "A"))
    monkeypatch.setattr(module, "DEPENDENCIES_MAX", count)
    assert len(stated_dependencies(ONE, body, [], "A")) == count
    assert code_of(stated_dependencies, ONE, body, [edge()], "A") == "dependencies_exhausted"


def manifest(*edges: Doc, roots: tuple[str, ...] = ("a0",)) -> Doc:
    named = [{"kind": "AssertionVersion", "id": r, "version": "1"} for r in roots]
    return {"edges": list(edges), "roots": named}


def test_a_manifest_is_sound_or_refused() -> None:
    require_sound(manifest(edge(), edge("control", "policy")))
    assert code_of(require_sound, manifest(edge("value", "policy"))) == (
        "dependency_kind_role_differs")  # fmt: skip
    assert code_of(require_sound, manifest(edge("value", "other_registered"))) == (
        "dependency_rule_unregistered")  # fmt: skip
    back = edge()
    back["child"], back["parent"] = back["parent"], back["child"]
    assert code_of(require_sound, manifest(edge(), back)) == "dependency_cycle"
    itself = edge()
    itself["parent"] = itself["child"]
    assert code_of(require_sound, manifest(itself)) == "dependency_cycle"


def test_a_closure_that_omits_an_assertion_it_rests_on_is_refused() -> None:
    require_sound(_staged()["lineage_manifest"][0])  # the design's own complete manifest
    assert code_of(require_sound, manifest(edge(), roots=("another",))) == (
        "dependency_root_undeclared")  # fmt: skip
    further = edge(parent="a1") | {"child": edge()["parent"]}
    require_sound(manifest(edge(), further, roots=("a1",)))  # a0 is followed to a1
    assert undeclared_parents(manifest(edge(), further, roots=())) == [
        ("AssertionVersion", "a1", "1")]  # fmt: skip


def test_an_influence_that_the_manifest_does_not_know_is_no_complete_closure() -> None:
    """D202 ``DependencyManifest.unknown_influence_reason``: 09 §7.1 "an unknown influence" holds
    the change, and an accepted record cannot say later what it rested on."""
    known = _staged()["lineage_manifest"][0]
    assert known["unknown_influence_reason"] is None
    unknown = known | {"unknown_influence_reason": "labels not recorded"}
    assert conforms(unknown, D202, "DependencyManifest")  # the shape alone does not forbid it
    assert code_of(require_sound, unknown) == "dependency_influence_unknown"


def test_a_cycle_through_a_body_is_a_cycle() -> None:
    """The body says that ``a1`` rests on its program, the manifest that the program rests on it."""
    program = ("SemanticProgram", "p", "1")
    one = ("AssertionVersion", ONE.assertion_id, ONE.version)
    back = edge()
    back["child"] = dict(zip(("kind", "id", "version"), program, strict=True))
    back["parent"] = dict(zip(("kind", "id", "version"), one, strict=True))
    stated = manifest(back, roots=(ONE.assertion_id,))
    require_sound(stated)
    assert code_of(lambda: require_sound(stated, [(one, program)])) == "dependency_cycle"
    back["child"] = {"kind": "F3.SourceRecordHandle", "id": "r"}  # one handle under its two kinds
    handle = ("D201.SourceRecordHandleV2", "r", "")
    assert code_of(lambda: require_sound(stated, [(one, handle)])) == "dependency_cycle"


def test_a_parent_that_both_name_has_one_digest() -> None:
    body = d201_example(10)["instance"]["proposal"]
    program = body["program_ref"]
    assert stated_digests(body)[key_of(program)] == {program["digest"]}
    said = edge("inference", "mapping") | {"parent": program, "field_selectors": ["/program_ref"]}
    stated_dependencies(ONE, body, [said], "A")
    for selector in ("/program_ref", "/elsewhere"):
        other = said | {"parent": program | {"digest": "0" * 64}, "field_selectors": [selector]}
        assert code_of(stated_dependencies, ONE, body, [other], "A") == "dependency_digest_differs"
    twice = [edge(), edge("contrary_evidence", "evidence")]  # of a parent that the body has not
    stated_dependencies(ONE, body, twice, "A")
    twice[1]["parent"]["digest"] = "b" * 64
    assert code_of(stated_dependencies, ONE, body, twice, "A") == "dependency_digest_differs"


def test_a_field_through_which_the_body_says_one_influence_has_no_other() -> None:
    body = d201_example(10)["instance"]["proposal"]
    said = {"parent": body["program_ref"], "field_selectors": ["/program_ref"]}
    for role, kind in (("contrary_evidence", "evidence"), ("value", "evidence")):
        other = edge(role, kind) | said
        assert code_of(stated_dependencies, ONE, body, [other], "A") == "dependency_role_differs"
    kind = edge("inference", "ontology") | said
    assert code_of(stated_dependencies, ONE, body, [kind], "A") == "dependency_kind_differs"
    further = edge("model", "calibration") | said | {"field_selectors": ["/elsewhere"]}
    program = key_of(body["program_ref"])
    found = [d for d in stated_dependencies(ONE, body, [further], "A") if d.parent == program]
    assert {(d.role, d.field_selector) for d in found} == {
        ("inference", "/program_ref"), ("model", "/elsewhere")}  # fmt: skip


def test_the_other_name_of_a_handle_says_nothing_else_about_it() -> None:
    """F3 and D201 name one source record handle by two kinds (``as_stored``)."""
    body = d201_example(10)["instance"]["proposal"]
    handle, other = body["subject"]["id"], "F3.SourceRecordHandle"

    def named(kind: str, role: str, of: str, **changes: Any) -> Doc:
        found = edge(role, of, field_selectors=["/subject"], **changes)
        found["parent"] = {"kind": kind, "id": handle, "digest": "a" * 64}
        return found

    for kind in ("D201.SourceRecordHandleV2", other):
        assert code_of(stated_dependencies, ONE, body, [named(kind, "selection", "evidence")],
                       "A") == "dependency_role_differs"  # fmt: skip
        assert code_of(stated_dependencies, ONE, body, [named(kind, "membership", "evidence")],
                       "A") == "dependency_kind_differs"  # fmt: skip
    two = [named("D201.SourceRecordHandleV2", "membership", "identity"),
           named(other, "membership", "identity", parent_scope="B")]  # fmt: skip
    assert code_of(stated_dependencies, ONE, body, two, "A") == "dependency_scope_differs"
    found = stated_dependencies(ONE, body, two[1:], "A")
    assert {(d.parent_kind, d.parent_scope) for d in found if d.parent_id == handle} == {
        ("D201.SourceRecordHandleV2", "B"), (other, "B")}  # fmt: skip


def test_the_edges_of_every_child_are_grouped_once() -> None:
    other = edge(parent="a1")
    other["child"]["id"] = "another"
    found = edges_by_child([edge(), other, edge(parent="a2")])
    assert {k[1]: [e["parent"]["id"] for e in v] for k, v in found.items()} == {
        ONE.assertion_id: ["a0", "a2"], "another": ["a1"]}  # fmt: skip


def test_the_designs_incomplete_closure_has_a_valid_shape_and_no_valid_meaning() -> None:
    """D202 schema example 7. Its kind ``assertion`` is D201's ``AssertionVersion``."""
    example = d202_example(7)
    assert (example["schema_valid"], example["semantic_valid"]) == (True, False)
    assert conforms(example["instance"], D202, "DependencyManifest")
    text = json.dumps(example["instance"]).replace('"assertion"', '"AssertionVersion"')
    assert code_of(require_sound, json.loads(text)) == "dependency_root_undeclared"
    text = text.replace('"cov1"', '"a0"').replace('"coverage"', '"AssertionVersion"')
    require_sound(json.loads(text))  # what its guard asks for


def test_a_cycle_is_found_however_deep_or_wide_the_graph() -> None:
    deep = [(n, n + 1) for n in range(20_000)]
    assert not has_cycle(deep) and has_cycle([*deep, (20_000, 0)])
    assert not has_cycle([(0, n) for n in range(1, 5_000)] * 2)
    assert not has_cycle([(0, 1), (0, 2), (1, 3), (2, 3)]) and not has_cycle([])


# --- the rows -------------------------------------------------------------------------------
def test_a_reading_gives_the_dependencies_its_rows_body_and_manifest_state(
    group: AcceptedGroup,
) -> None:
    found = read_accepted(group.conn, TENANT, group.group_id) or ()
    edges = _staged()["lineage_manifest"][0]["edges"]
    for one in found:
        body = one.envelope()["proposal"]
        assert one.dependencies == stated_dependencies(one.identity, body, edges, one.scope_id)
        assert read_accepted_assertion(group.conn, TENANT, one.identity) == one


@pytest.mark.parametrize("change", ["missing", "extra", "role", "kind", "scope", "version", "none"])
def test_rows_that_are_not_the_stated_ones_are_said(group: AcceptedGroup, change: str) -> None:
    rows = group.dependency_rows(None)
    first = rows[0]
    altered = {
        "missing": rows[1:],
        "extra": [*rows, (*first[:3], "another", *first[4:])],
        "role": [(*first[:6], "feature", *first[7:]), *rows[1:]],
        "kind": [(*first[:7], "evidence", first[8]), *rows[1:]],
        "scope": [(*first[:5], "C", *first[6:]), *rows[1:]],
        "version": [(*first[:4], "9", *first[5:]), *rows[1:]],
        "none": [],
    }
    group.dependencies = altered[change]
    with pytest.raises(CommitRefusal, match="accepted_dependencies_differ"):
        read_accepted(group.conn, TENANT, group.group_id)


def test_a_manifest_that_is_gone_or_altered_leaves_the_group_unread(group: AcceptedGroup) -> None:
    key = next(k for k in group.artifacts if k[0] == "DependencyManifest")
    scope, uri, body = group.artifacts[key]
    group.artifacts[key] = (scope, uri, body | {"edges": body["edges"][1:]})
    with pytest.raises(CommitRefusal, match="lineage_digest_differs"):
        read_accepted(group.conn, TENANT, group.group_id)
    del group.artifacts[key]
    for reading in (
        lambda: read_accepted(group.conn, TENANT, group.group_id),
        lambda: read_accepted_assertion(group.conn, TENANT, ONE),
    ):
        with pytest.raises(CommitRefusal, match="lineage_unavailable"):
            reading()


def test_the_dependencies_do_not_enter_an_envelope(group: AcceptedGroup) -> None:
    one = (read_accepted(group.conn, TENANT, group.group_id) or ())[0]
    assert replace(one, dependencies=()).envelope() == one.envelope() == group.envelopes[0]


@pytest.mark.parametrize("error", [
    psycopg.errors.ForeignKeyViolation, psycopg.errors.StringDataRightTruncation,
    psycopg.errors.ProgramLimitExceeded,
])  # fmt: skip
def test_a_row_that_the_database_cannot_keep_is_a_typed_refusal(error: Any) -> None:
    """The last: the text of one key is longer than an index entry holds."""

    def execute(*_: Any) -> Any:
        raise error("no")

    body = d201_example(10)["instance"]["proposal"]
    conn: Any = SimpleNamespace(execute=execute)
    stated = {ONE: stated_dependencies(ONE, body, [], "A")}
    assert code_of(module.write_dependencies, conn, stated) == "dependency_row_refused"
