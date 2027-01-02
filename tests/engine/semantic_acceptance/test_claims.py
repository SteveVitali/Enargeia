"""What a change's lineage manifest may say of assertions accepted before it, and that the act
judges the manifest of every change, whatever content it has (ADR-298 §1). The store is a double
that answers as the two statements would; that PostgreSQL does is in ``test_claims_pg``."""

from __future__ import annotations

import copy
from dataclasses import astuple, dataclass, field
from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.semantic_acceptance import AssertionIdentity, claims
from engine.semantic_acceptance import act as act_module
from engine.semantic_acceptance.accepted_content import ChangeContent, Proposed
from tests.support.accepted_group import Answer
from tests.support.canonical_commits import TENANT, _staged, d201_example

Doc = dict[str, Any]
ONE = AssertionIdentity("fixture-assertion-1", "1")
OLD = AssertionIdentity("a0", "1")
RECORD = "a" * 64  # the record digest of every accepted one


def ref(kind: str, name: str, digest: str = RECORD) -> Doc:
    return {"kind": kind, "id": name, "version": "1", "digest": digest}


def edge(child: str = ONE.assertion_id, parent: str = "a0", **changes: Any) -> Doc:
    found = copy.deepcopy(_staged()["lineage_manifest"][0]["edges"][0]) | {
        "child": ref("AssertionVersion", child), "parent": ref("AssertionVersion", parent),
        "role": "selection", "dependency_kind": "negative_coverage",
        "field_selectors": ["/status"],
    }  # fmt: skip
    return found | changes


@dataclass
class Store:
    """``held``: ``(id, version) -> (tenant, scope, commit)``; ``rows``: their dependencies."""

    held: dict[tuple[str, str], tuple[str, str, int]] = field(default_factory=dict)
    rows: set[tuple[str, ...]] = field(default_factory=set)
    asked: int = 0

    def execute(self, query: bytes, params: Any) -> Answer:
        self.asked += 1
        assert b"j.tenant_id IS DISTINCT FROM %(tenant)s" in query
        found = {k: cut for k, (tenant, *cut) in self.held.items()
                 if tenant == params["tenant"] and cut[0] in params["scopes"]}  # fmt: skip
        if b"assertion_dependency" not in query:
            asked = zip(params["ids"], params["versions"], strict=True)
            return Answer((*key, *found[key]) for key in asked if key in found)
        asked = zip(*(params[c] for c in claims._CLAIM), strict=True)
        return Answer((*c, *found[c[:2]]) for c in asked if c in self.rows and c[:2] in found)


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch) -> Store:
    found = Store({astuple(OLD): (TENANT, "A", 4)})  # type: ignore[dict-item]

    def read(conn: Any, tenant: str, identity: AssertionIdentity) -> Any:
        assert (tenant, conn) == (TENANT, found)
        return SimpleNamespace(ref=SimpleNamespace(digest=RECORD))

    monkeypatch.setattr(claims, "read_accepted_assertion", read)
    return found


def judge(store: Any, *edges: Doc, scopes: tuple[str, ...] = ("A", "B")) -> None:
    claims.require_claims(store, TENANT, edges, {ONE}, {"A": 4, "B": 1}, scopes)


def code_of(act: Any, *args: Any, **named: Any) -> str:
    with pytest.raises(CommitRefusal) as caught:
        act(*args, **named)
    return caught.value.code


def test_a_later_record_is_never_the_parent_of_an_earlier_commit(store: Store) -> None:
    judge(store, edge())
    for held in ((TENANT, "A", 5), (TENANT, "B", 2), (TENANT, "C", 0), ("another", "A", 1), None):
        store.held = {} if held is None else {("a0", "1"): held}
        assert code_of(judge, store, edge()) == "dependency_not_accepted"
    store.held = {("a0", "1"): (TENANT, "A", 4)}
    assert code_of(judge, store, edge(), scopes=("B",)) == "dependency_not_accepted"


def test_one_of_the_same_change_and_what_has_another_owner_ask_nothing(store: Store) -> None:
    """The digest of one of the change itself covers the commit that is being made."""
    judge(store, edge(parent=ONE.assertion_id, child="b") | {"child": ref("Artifact", "x")})
    judge(store, edge() | {"parent": ref("SemanticProgram", "p")})
    judge(store)
    assert not store.asked


def test_an_accepted_parent_is_named_by_its_record_digest(store: Store) -> None:
    other = edge() | {"parent": ref("AssertionVersion", "a0", "b" * 64)}
    assert code_of(judge, store, other) == "dependency_digest_differs"
    assert code_of(judge, store, edge(), other) == "dependency_digest_differs"
    # whatever child it has: one of the change's artifacts here
    other["child"] = ref("CanonicalBundle", "x")
    assert code_of(judge, store, other) == "dependency_digest_differs"


def test_a_parent_that_cannot_be_read_is_not_compared(
    store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(claims, "read_accepted_assertion", lambda *_: None)
    assert code_of(judge, store, edge()) == "dependency_digest_differs"


def test_the_parents_of_one_change_are_bounded(
    store: Store, monkeypatch: pytest.MonkeyPatch
) -> None:
    store.held[("a2", "1")] = (TENANT, "A", 1)
    monkeypatch.setattr(claims, "DEPENDENCIES_MAX", 2)
    judge(store, edge(), edge(parent="a2"))
    store.held[("a3", "1")] = (TENANT, "A", 1)
    many = [edge(parent=p) for p in ("a0", "a2", "a3")]
    assert code_of(judge, store, *many) == "dependencies_exhausted"


def test_nobody_restates_what_an_accepted_assertion_rests_on(store: Store) -> None:
    program = ref("SemanticProgram", "p")
    said = edge(child="a0") | {
        "parent": program,
        "role": "inference",
        "dependency_kind": "mapping",
        "field_selectors": ["/x", "/y"],
    }
    row = ("a0", "1", "SemanticProgram", "p", "1", "inference", "mapping")
    assert code_of(judge, store, said) == "dependency_child_differs"
    store.rows = {(*row, "/x")}
    assert code_of(judge, store, said) == "dependency_child_differs"  # one field more
    store.rows = {(*row, "/x"), (*row, "/y")}
    judge(store, said)
    for held in ((TENANT, "A", 5), ("another", "A", 1), (TENANT, "C", 1)):
        store.held[("a0", "1")] = held
        assert code_of(judge, store, said) == "dependency_child_differs"
    store.held = {}  # one that was never accepted
    assert code_of(judge, store, said) == "dependency_child_differs"


# --- the act ----------------------------------------------------------------------------------
@pytest.fixture
def rests(store: Store, monkeypatch: pytest.MonkeyPatch) -> Any:
    change: Any = SimpleNamespace(input_vector=(("A", 4), ("B", 1)), readable_scopes=("A", "B"))
    body = d201_example(10)["instance"]["proposal"]

    def asked(
        *edges: Doc, roots: tuple[str, ...] = ("a0",), whole: bool = True, **more: Any
    ) -> Any:
        lineage = {"edges": list(edges), "roots": [ref("AssertionVersion", r) for r in roots]}
        monkeypatch.setattr(act_module, "change_lineage", lambda *_: lineage | more)
        effects = {body["effect_id"]: Proposed("A", body)} if whole else {}
        named = {effect: ONE for effect in effects}
        conn: Any = store
        return act_module._dependencies(conn, change, ChangeContent(effects), named, TENANT)

    return asked


def test_the_act_judges_the_manifest_before_it_writes(rests: Any, store: Store) -> None:
    assert "a0" in {d.parent_id for d in rests(edge())[ONE]}
    itself = edge(parent=ONE.assertion_id)
    assert code_of(rests, itself, roots=()) == "dependency_cycle"
    store.held = {}
    assert code_of(rests, edge()) == "dependency_not_accepted"


def test_a_change_without_assertions_has_its_manifest_judged(rests: Any, store: Store) -> None:
    artifact = {"child": ref("SupportAttachment", "x")}
    assert rests(edge() | artifact, whole=False) == {}
    assert store.asked
    unknown = {"unknown_influence_reason": "labels not recorded"}
    assert code_of(rests, whole=False, **unknown) == "dependency_influence_unknown"
    wrong = edge() | artifact | {"parent": ref("AssertionVersion", "a0", "b" * 64)}
    assert code_of(rests, wrong, whole=False) == "dependency_digest_differs"
    assert code_of(rests, edge(child="a0", parent="a2"), roots=("a2",), whole=False) == (
        "dependency_not_accepted")  # fmt: skip


def test_a_cycle_through_a_body_of_the_change_is_refused(rests: Any) -> None:
    program = d201_example(10)["instance"]["proposal"]["program_ref"]
    back = edge(parent=ONE.assertion_id) | {"child": program}
    assert code_of(rests, back, roots=(ONE.assertion_id,)) == "dependency_cycle"
