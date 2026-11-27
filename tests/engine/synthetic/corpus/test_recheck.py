"""Recheck corrections (ADR-034): ``resolve`` reads its reference once, the seal covers the
corpus resolver and each record's schema result and references in place, and A3's
committed-node comparison keeps member order.

Oracles: the committed source bytes and the review journey's genuine records. No fixture,
digest, companion or binding is edited.
"""

from __future__ import annotations

import copy
import dataclasses
from collections.abc import Callable, Iterator, Mapping
from typing import Any

import pytest

from engine.synthetic.corpus.factory import FixtureCorpus, build_corpus, load_sources
from engine.synthetic.corpus.generation_inputs import (
    GenerationInputsError,
    prepare_generation_inputs,
)
from engine.synthetic.corpus.references import (
    ReferenceResolver,
    Resolution,
    ResolutionStatus,
    reference_occurrences,
)
from engine.synthetic.corpus.sources import E201_STATE, freeze
from engine.synthetic.corpus.specs import CORPUS

E201 = E201_STATE.path
_INDEX = next(i for i, s in enumerate(CORPUS) if s.selector == "/records/150")
_FORGED = {"kind": "Forged", "id": "forged", "version": "9", "digest": "0" * 64}


class _ReadVarying(Mapping[str, Any]):
    """Iteration and item reads give ``real``; ``get`` gives ``other`` (finding 1's forgery)."""

    def __init__(self, real: dict[str, Any], other: dict[str, Any]) -> None:
        self.real, self.other = real, other

    def __getitem__(self, name: str) -> Any:
        return self.real[name]

    def __iter__(self) -> Iterator[str]:
        return iter(self.real)

    def __len__(self) -> int:
        return len(self.real)

    def get(self, name: str, default: Any = None) -> Any:
        return self.other.get(name, default)


def _identity(value: Mapping[str, Any]) -> tuple[str, str, str, str]:
    digest = value["digest"]
    return (
        value["kind"],
        value["id"],
        value["version"],
        digest["hex"] if isinstance(digest, dict) else digest,
    )


def _first_c202(
    corpus: FixtureCorpus, resolver: ReferenceResolver
) -> tuple[dict[str, Any], Resolution]:
    return next(
        (ref, resolution)
        for record in corpus.records
        for _, ref in reference_occurrences(record.body())
        for resolution in (resolver.resolve(ref)[0],)
        if resolution.form == "C202.ArtifactRef" and resolution.resolved
    )


# --- Finding 1: one snapshot of the reference ---------------------------------------------------


def test_a_read_varying_reference_is_read_once(corpus: FixtureCorpus, c202_fixture: Any) -> None:
    """A mapping that iterates as a genuine C202 ArtifactRef but whose ``get`` names a forged
    identity never pairs the forged key with the genuine body; the reverse never resolves."""
    resolver = ReferenceResolver(load_sources(), c202_fixture.registry)
    real, genuine = _first_c202(corpus, resolver)
    forged = {**_FORGED, "schema_version": real["schema_version"]}
    assert genuine.ref == _identity(real)

    resolution, body = resolver.resolve(_ReadVarying(real, forged), "at")
    assert resolution.ref == _identity(real) and resolution.ref != _identity(forged)
    assert resolution == dataclasses.replace(genuine, at="at")  # exactly the honest answer
    assert body == resolver.resolve(real)[1]

    reverse, body = resolver.resolve(_ReadVarying(forged, real), "at")
    assert reverse.status is ResolutionStatus.UNRESOLVED and body is None
    assert reverse.ref == _identity(forged)


# --- Finding 2: the seal covers the resolver, schema results and references in place -----------


def _schema_record(corpus: FixtureCorpus) -> int:
    return next(
        i for i, r in enumerate(corpus.records) if r.schema_result is not None and r.references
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


@pytest.mark.parametrize("field", list(_IN_PLACE), ids=list(_IN_PLACE))
def test_an_in_place_rewrite_of_a_sealed_field_never_passes(c202_fixture: Any, field: str) -> None:
    """Each replacement is an equal value (another object), written in place and not re-sealed:
    only the seal can refuse it."""
    fresh = build_corpus(c202_fixture)
    assert fresh.passed
    index = _schema_record(fresh)
    before = (fresh.resolver, fresh.records[index].schema_result, fresh.records[index].references)
    _IN_PLACE[field](fresh, c202_fixture)
    after = (fresh.resolver, fresh.records[index].schema_result, fresh.records[index].references)
    changed = [i for i in range(3) if before[i] is not after[i]]
    assert len(changed) == 1, field
    if changed != [0]:
        assert before[changed[0]] == after[changed[0]]  # equal value, another object
    assert fresh.passed is False
    with pytest.raises(GenerationInputsError, match=r"^corpus"):
        prepare_generation_inputs(fresh)


# --- Finding 3: A3's committed-node comparison keeps member order -------------------------------


def _reordered(node: dict[str, Any], pointer: str) -> dict[str, Any]:
    changed = copy.deepcopy(node)
    if pointer:
        changed[pointer] = dict(reversed(list(changed[pointer].items())))
        return changed
    return dict(reversed(list(changed.items())))


@pytest.mark.parametrize("pointer", ["", "body"], ids=["wrapper", "wrapper-body"])
def test_a3_refuses_a_member_reordered_wrapper(
    corpus: FixtureCorpus, monkeypatch: pytest.MonkeyPatch, pointer: str
) -> None:
    """With ``passed`` forced, a records/150 record whose members are reordered (same node
    hash, same values) is not the committed node."""
    monkeypatch.setattr(FixtureCorpus, "passed", property(lambda self: True))
    record = corpus.records[_INDEX]
    reordered = _reordered(record.body(), pointer)
    original = record.body()
    assert reordered == original  # the same values: only member order differs
    assert list(reordered.get(pointer, reordered)) != list(original.get(pointer, original))
    replaced = dataclasses.replace(record, _plain=freeze(reordered))
    records = (*corpus.records[:_INDEX], replaced, *corpus.records[_INDEX + 1 :])
    forged = dataclasses.replace(corpus, records=records)
    with pytest.raises(GenerationInputsError, match=r"^wrapper: .*not the committed node"):
        prepare_generation_inputs(forged)
    assert prepare_generation_inputs(corpus).wrapper() == record.body()
