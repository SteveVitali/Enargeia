"""What a scope of a release pins, and that nobody's silence is filled in (ADR-324 §3)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from engine.canonical_commits import CommitRefusal
from engine.codec import VersionRef
from engine.generation_releases import scope_vector
from engine.generation_releases.references import compiler_ref
from engine.generation_releases.validation import require_covered, serve_bindings
from engine.schemas import D201, schema_validator
from tests.support.canonical_commits import TENANT
from tests.support.canonical_projections import body, read_row
from tests.support.generation_releases import COMPILER, FixtureSources, serve_binding

MODULE = ("fixture-module", "1", "c" * 64)
EPOCHS = {"A": 3}


def connection(known: bool = True) -> Any:
    """The registry: every predicate that is asked about is of one module."""

    def execute(query: bytes, params: Any) -> Any:
        rows = [(name, version, *MODULE) for name, version in zip(*params, strict=True)]
        return SimpleNamespace(fetchall=lambda: rows if known else rows[1:])

    return SimpleNamespace(execute=execute)


def pinned(rows: Any, sources: Any = None, *, known: bool = True) -> Any:
    return scope_vector(
        connection(known), TENANT, (("A", 4),), rows, EPOCHS, sources or FixtureSources()
    )


def refused(act: Any) -> str:
    with pytest.raises(CommitRefusal) as caught:
        act()
    assert caught.value.disposition in ("unavailable", "forbidden")
    return caught.value.code


def test_each_reference_is_named_once_and_in_one_order() -> None:
    rows = [read_row("two", body("decimal")), read_row("one", body())]
    (scope,) = pinned(rows)
    assert (
        schema_validator()
        .validate(scope, D201.uri, "/$defs/ReleaseScope", version=D201.version, digest=D201.sha256)
        .valid
    )
    assert pinned(list(reversed(rows))) == [scope]
    assert scope["ontology_refs"] == [
        {"kind": "OntologyModule", "id": MODULE[0], "version": "1", "digest": MODULE[2]}
    ]
    assert scope["mapping_refs"] == [body()["mapping_ref"]]
    assert [ref["id"] for ref in scope["native_acceptance_refs"]] == ["native-batch-v2-1"]
    assert (scope["knowledge_sequence"], scope["policy_epoch_at_build"]) == (4, 3)


def test_what_nobody_states_is_refused_by_its_name() -> None:
    row = read_row("one", body())
    assert refused(lambda: pinned([])) == "scope_without_assertions"
    assert refused(lambda: pinned([row], known=False)) == "ontology_unstated"
    found = body()
    found["mapping_ref"] = None
    unmapped = SimpleNamespace(accepted=row.accepted, predicate=row.predicate, body=found)
    assert refused(lambda: pinned([unmapped])) == "mapping_unstated"


def raising() -> Any:
    raise KeyError("x")


@pytest.mark.parametrize("answer", [lambda: None, lambda: True, lambda: {"a": 1}, raising])
def test_an_owner_that_gives_no_answer_of_the_kind_has_said_nothing(answer: Any) -> None:
    def silent(name: str) -> FixtureSources:
        return FixtureSources({name: answer})

    row = read_row("one", body())
    unused: Any = None
    assert refused(lambda: pinned([row], silent("views"))) == "scope_views_unstated"
    assert refused(lambda: compiler_ref(silent("compiler"), "engine-query/1")) == (
        "compiler_unstated"
    )
    assert refused(lambda: serve_bindings(unused, TENANT, silent("serving"))) == (
        "serve_use_unstated"
    )


def test_the_compiler_is_the_one_that_the_generation_names() -> None:
    assert compiler_ref(FixtureSources(), "engine-query/1") == COMPILER.to_json()
    for other in (VersionRef("QueryCompiler", "engine-query", "2", "a" * 64),
                  VersionRef("Another", "engine-query", "1", "a" * 64)):  # fmt: skip
        sources = FixtureSources({"compiler": lambda found=other: found})
        assert refused(lambda s=sources: compiler_ref(s, "engine-query/1")) == "compiler_differs"


def test_the_uses_are_of_serving_and_few() -> None:
    unused: Any = None
    derive = serve_binding() | {"gate_act": "derive"}
    for said in ([], [serve_binding()] * 257, [serve_binding(), derive]):
        sources = FixtureSources({"serving": lambda found=said: found})
        asked = refused(lambda s=sources: serve_bindings(unused, TENANT, s))
        assert asked == "serve_use_unstated"


@pytest.mark.parametrize("member", ["resource_versions", "field_policy_versions"])
def test_the_uses_cover_every_resource_and_field_policy_of_what_was_accepted(member: str) -> None:
    rows, binding = [read_row("one", body())], serve_binding()
    require_covered(rows, [binding])
    binding["f1_evaluation"]["request_scope"][member].pop()
    assert refused(lambda: require_covered(rows, [binding])) == "use_not_covering"
    require_covered(rows, [binding, serve_binding()])  # together they do
