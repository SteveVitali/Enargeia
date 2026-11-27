"""Only the corpus ``build_corpus`` sealed from the pinned sources with exactly
``schema_validator()`` passes: a constructed, copied, replaced, rewritten-in-place, read-varying or
foreign-validated corpus never passes, and each derived condition is decisive on a re-sealed corpus.
ADR-033, ADR-034."""

from __future__ import annotations

import copy
import dataclasses
import json
from collections.abc import Callable, Iterator, Sequence
from typing import Any

import pytest

from engine.schemas import SchemaValidator, schema_registry
from engine.synthetic.corpus import build_corpus, factory
from engine.synthetic.corpus.factory import (
    CorpusProblem,
    FixtureCorpus,
    FixtureFactoryRefusal,
    load_sources,
)
from engine.synthetic.corpus.generation_inputs import (
    GenerationInputsError,
    prepare_generation_inputs,
)
from engine.synthetic.corpus.references import ReferenceResolver
from engine.synthetic.corpus.sources import freeze, resolve_pointer
from engine.synthetic.corpus.specs import CORPUS, CorpusSpec
from tests.engine.synthetic.support import (
    D201,
    WRAPPER_INDEX,
    Rebuild,
    corpus_with_record,
    forged_wrapper,
)
from tests.support.paths import REPO_ROOT


def _schema_record(fixture_corpus: FixtureCorpus) -> int:
    return next(
        i
        for i, r in enumerate(fixture_corpus.records)
        if r.schema_result is not None and r.references
    )


_IN_PLACE: dict[str, Callable[[FixtureCorpus, Any], Any]] = {
    "corpus.resolver": lambda c, fixture: object.__setattr__(
        c, "resolver", ReferenceResolver(load_sources(), fixture.registry)
    ),
    "record.schema_result": lambda c, fixture: object.__setattr__(
        c.records[_schema_record(c)],
        "schema_result",
        copy.copy(c.records[_schema_record(c)].schema_result),
    ),
    "record.references": lambda c, fixture: object.__setattr__(
        c.records[_schema_record(c)],
        "references",
        tuple(list(c.records[_schema_record(c)].references)),
    ),
}


class _Without:
    """The real C202 registry without one kind."""

    def __init__(self, real: Any, kind: str) -> None:
        self.real, self.kind = real, kind

    def resolve(self, ref: Any) -> Any:
        if ref.kind == self.kind:
            raise LookupError(f"unresolved: {ref.kind} withheld")
        return self.real.resolve(ref)


class _Varying(Sequence[CorpusSpec]):
    """29 specs on the first read, the pinned 30 on every later one."""

    def __init__(self) -> None:
        self.reads = 0

    def __iter__(self) -> Iterator[CorpusSpec]:
        self.reads += 1
        return iter(CORPUS[:29] if self.reads == 1 else CORPUS)

    def __len__(self) -> int:
        return len(CORPUS)

    def __getitem__(self, index: Any) -> Any:
        return CORPUS[index]


def test_a_constructed_corpus_never_passes(fixture_corpus: FixtureCorpus) -> None:
    empty = FixtureCorpus((), (), None)  # type: ignore[arg-type]
    assert empty.passed is False
    with pytest.raises(GenerationInputsError):
        prepare_generation_inputs(empty)
    # every field the genuine one's: still not that object
    copied = dataclasses.replace(fixture_corpus)
    assert fixture_corpus.passed and copied.passed is False
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(copied)


def test_a_replaced_record_never_passes(fixture_corpus: FixtureCorpus) -> None:
    record = dataclasses.replace(
        fixture_corpus.records[WRAPPER_INDEX], _plain=forged_wrapper(fixture_corpus)
    )
    forged = corpus_with_record(fixture_corpus, WRAPPER_INDEX, record)
    assert forged.passed is False
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(forged)


def test_replaced_problems_never_pass(journey_fixture: Any) -> None:
    repeated = build_corpus(journey_fixture, corpus=(*CORPUS, CORPUS[0]))
    assert repeated.problems and not repeated.passed
    cleared = dataclasses.replace(repeated, problems=())
    assert cleared.passed is False
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(cleared)


def test_a_foreign_resolver_never_passes(
    fixture_corpus: FixtureCorpus, journey_fixture: Any
) -> None:
    foreign = ReferenceResolver(load_sources(), _Without(journey_fixture.registry, "Program"))
    replaced = dataclasses.replace(fixture_corpus, resolver=foreign)
    assert replaced.passed is False
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(replaced)


def test_each_derived_condition_is_decisive_on_a_resealed_corpus(journey_fixture: Any) -> None:
    """A fresh corpus, rewritten in place and re-sealed (simulating a forged seal), so only the
    derived record checks can refuse it."""

    def resealed(change: Callable[[FixtureCorpus], None]) -> FixtureCorpus:
        fresh = build_corpus(journey_fixture)
        assert fresh.passed
        change(fresh)
        factory._SEALED[fresh] = factory._seal_content(fresh)
        return fresh

    first = CORPUS[0]
    body = resolve_pointer(
        json.loads((REPO_ROOT / first.document.path).read_bytes()), first.selector
    )
    body["body_sha256"] = "6" * 64
    cases: dict[str, Callable[[FixtureCorpus], None]] = {
        "body": lambda c: object.__setattr__(c.records[0], "_plain", freeze(body)),
        "spec": lambda c: object.__setattr__(c.records[0], "spec", dataclasses.replace(first)),
        "record-problem": lambda c: object.__setattr__(
            c.records[0], "problems", (CorpusProblem("body", first.location, "x"),)
        ),
        "corpus-problem": lambda c: object.__setattr__(
            c, "problems", (CorpusProblem("inventory", "", "x"),)
        ),
        "short": lambda c: object.__setattr__(c, "records", c.records[:-1]),
        "list": lambda c: object.__setattr__(c, "records", list(c.records)),
    }
    for name, change in cases.items():
        assert resealed(change).passed is False, name
    unsealed = build_corpus(journey_fixture)
    assert unsealed.passed
    equal = "".join(list(unsealed.qualification))  # an equal field value, another object
    assert equal == unsealed.qualification and equal is not unsealed.qualification
    object.__setattr__(unsealed, "qualification", equal)  # in place, not re-sealed
    assert unsealed.passed is False
    reordered = build_corpus(journey_fixture)  # an in-place member reorder keeps the node hash
    flipped = dict(reversed(list(reordered.records[0].body().items())))
    object.__setattr__(reordered.records[0], "_plain", freeze(flipped))
    assert factory.fixture_python_json_ascii_sha256(flipped) == first.node_sha256
    assert reordered.passed is False


def test_a_bypassed_source_pin_is_never_sealed(rebuild_corpus: Rebuild) -> None:
    """A build whose source pin was bypassed (tests only) can pass every check but never seals."""
    corpus = rebuild_corpus(D201, lambda document: None)  # re-serialized, every node unchanged
    assert corpus.problems == () and corpus.schema_validated
    assert corpus.passed is False


def test_a_read_varying_corpus_sequence_never_passes(journey_fixture: Any) -> None:
    corpus = build_corpus(journey_fixture, corpus=_Varying())
    assert len(corpus.records) == 29
    assert corpus.passed is False
    assert any("not exactly the pinned CORPUS" in p.detail for p in corpus.problems)


def test_corpus_specs_must_be_exactly_corpus_specs(journey_fixture: Any) -> None:
    with pytest.raises(FixtureFactoryRefusal, match="exactly CorpusSpec"):
        build_corpus(journey_fixture, corpus=(*CORPUS[:-1], {"selector": "/records/177"}))  # type: ignore[arg-type]
    with pytest.raises(FixtureFactoryRefusal, match="not a sequence"):
        build_corpus(journey_fixture, corpus=5)  # type: ignore[arg-type]
    equal = build_corpus(journey_fixture, corpus=tuple(dataclasses.replace(s) for s in CORPUS))
    assert not equal.passed  # equal values, not the pinned spec objects
    assert any("not exactly the pinned CORPUS" in p.detail for p in equal.problems)


@pytest.mark.parametrize("field", list(_IN_PLACE), ids=list(_IN_PLACE))
def test_an_in_place_rewrite_of_a_sealed_field_never_passes(
    journey_fixture: Any, field: str
) -> None:
    """Each replacement is an equal value (another object), written in place and not re-sealed:
    only the seal can refuse it."""
    fresh = build_corpus(journey_fixture)
    assert fresh.passed
    index = _schema_record(fresh)
    before = (fresh.resolver, fresh.records[index].schema_result, fresh.records[index].references)
    _IN_PLACE[field](fresh, journey_fixture)
    after = (fresh.resolver, fresh.records[index].schema_result, fresh.records[index].references)
    changed = [i for i in range(3) if before[i] is not after[i]]
    assert len(changed) == 1, field
    if changed != [0]:
        assert before[changed[0]] == after[changed[0]]  # equal value, another object
    assert fresh.passed is False
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(fresh)


def test_a_caller_validator_never_passes(journey_fixture: Any) -> None:
    corpus = build_corpus(journey_fixture, validator=SchemaValidator(schema_registry()))
    assert corpus.problems == () and corpus.schema_validated is False and corpus.passed is False


def test_an_unsealed_corpus_without_problems_is_named_not_schema_validated(
    fixture_corpus: FixtureCorpus,
) -> None:
    """A corpus with no problem that is not the sealed build is refused with the reason that it
    is not a sealed build validated by the one schema validator; the reason names the current
    validator. ADR-093 (the recorded output change)."""
    copied = dataclasses.replace(fixture_corpus)
    assert copied.problems == () and not copied.passed
    with pytest.raises(GenerationInputsError) as refused:
        prepare_generation_inputs(copied)
    assert refused.value.code == "corpus"
    assert refused.value.detail == "the corpus did not pass: not a sealed schema-validated build"
