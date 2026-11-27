"""Corpus handles hold frozen values: bodies are deep copies, no mutable state is reachable from a
handle, and a float is refused as a non-exact number. ADR-031, ADR-032."""

from __future__ import annotations

import pytest

from engine.codec import canonical_json as cjson
from engine.codec import typed_problems
from engine.synthetic.corpus.factory import FixtureCorpus
from engine.synthetic.corpus.generation_inputs import prepare_generation_inputs
from tests.engine.synthetic.support import E201_LITERAL_PATH, WRAPPER


def test_handles_are_immutable_and_return_copies(fixture_corpus: FixtureCorpus) -> None:
    record = fixture_corpus.records[0]
    body = record.body()
    body["kind"] = "changed"
    assert record.body()["kind"] == "CommitGroupReceipt"
    with pytest.raises(AttributeError):
        record.identity_digest = "x"  # type: ignore[misc]
    with pytest.raises(LookupError):
        fixture_corpus.record(f"{E201_LITERAL_PATH}#/records/151")


def test_no_mutable_state_is_reachable_from_the_handles(fixture_corpus: FixtureCorpus) -> None:
    record = fixture_corpus.record(WRAPPER)
    before = record.body()
    for target in (record._plain, record._plain["body"]):
        with pytest.raises(TypeError):
            target["forged"] = True
    with pytest.raises(AttributeError):
        record._plain["body"]["component_receipts"].append({})
    assert typed_problems(before, record.body()) == [] and fixture_corpus.passed
    assert type(record.body()) is dict and type(record.body()["body"]["component_receipts"]) is list
    inputs = prepare_generation_inputs(fixture_corpus)
    for target in (inputs._wrapper, inputs._fields, inputs._fields["current_candidate"]):
        with pytest.raises(TypeError):
            target["forged"] = True
    assert type(inputs.current("current_candidate")) is dict
    for bodies in fixture_corpus.resolver._index.values():
        for _, body in bodies:
            with pytest.raises(TypeError):
                body.plain["forged"] = True


def test_floats_are_refused_as_non_exact_numbers() -> None:
    """A plain ``float`` is never an exact JSON number, even when exactly representable."""
    half = cjson.parse(b"0.5")
    assert typed_problems(half, half) == []
    for expected, actual in ((half, 0.5), (0.5, half), (0.5, 0.5), (1, 1.0)):
        assert typed_problems(expected, actual), (expected, actual)
