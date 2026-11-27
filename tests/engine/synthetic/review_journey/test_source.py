"""Pinned source, strict dual-view parse, selections and realm (AC1 load, AC2 refusals)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from engine.codec import canonical_json as cjson
from engine.codec import value_problems
from engine.synthetic import REALM, review_journey
from engine.synthetic.review_journey import source
from engine.synthetic.review_journey.source import (
    C202_SOURCE,
    FixtureRealmError,
    FixtureSource,
    FixtureSourceError,
    JourneyPointerError,
    resolve_pointer,
)
from tests.support.paths import REPO_ROOT


def _code(exc: pytest.ExceptionInfo[FixtureSourceError]) -> str:
    return exc.value.code


def test_loads_every_declared_selection_value_for_value(
    journey_fixture: review_journey.PopulatedFixture, journey_document: Any
) -> None:
    for selector in C202_SOURCE.selectors:
        assert journey_fixture.selection(selector) == resolve_pointer(journey_document, selector)
    assert journey_fixture.journey() == journey_document["x_review_journey"]
    assert journey_fixture.realm == REALM and journey_fixture.runtime_authority is False
    assert "no runtime eligibility" in journey_fixture.evidence_class


def test_handles_are_copies_not_the_shared_fixture(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    value = journey_fixture.value("/execution_request")
    value["program_ref"]["digest"] = "0" * 64
    journey_fixture.selection("/x_abi_ownership")["C202"].clear()
    assert journey_fixture.value("/execution_request") != value
    assert journey_fixture.selection("/x_abi_ownership")["C202"]
    with pytest.raises(FixtureSourceError) as exc:
        journey_fixture.value("/no_such_node")
    assert _code(exc) == "missing-node"


def test_corrupted_byte_is_refused(journey_source_bytes: bytes) -> None:
    corrupted = journey_source_bytes.replace(b'"0007"', b'"0008"', 1)
    assert corrupted != journey_source_bytes
    with pytest.raises(FixtureSourceError) as exc:
        review_journey.load_journey_bytes(corrupted, realm=REALM)
    assert _code(exc) == "source-hash"


def test_wrong_path_is_refused(tmp_path: Path) -> None:
    with pytest.raises(FixtureSourceError) as exc:
        review_journey.load_journey(realm=REALM, root=tmp_path)
    assert _code(exc) == "source-path"


def test_wrong_source_is_refused() -> None:
    other = (REPO_ROOT / "docs/design/engine-phase2/E201-contracts.json").read_bytes()
    with pytest.raises(FixtureSourceError) as exc:
        review_journey.load_journey_bytes(other, realm=REALM)
    assert _code(exc) == "source-hash"
    # Even pinned under its own hash, a file with another $id is not the C202 source.
    pinned = FixtureSource(
        "docs/design/engine-phase2/E201-contracts.json",
        hashlib.sha256(other).hexdigest(),
        C202_SOURCE.schema_id,
        (),
    )
    with pytest.raises(FixtureSourceError) as exc:
        source.parse_source(pinned, other)
    assert _code(exc) == "source-schema-id"


def _pinned(data: bytes) -> FixtureSource:
    return FixtureSource("crafted.json", hashlib.sha256(data).hexdigest(), "urn:x", ("/a",))


@pytest.mark.parametrize(
    "data",
    [
        b'{"$id": "urn:x", "a": 1, "a": 2}',  # duplicate key: stdlib keeps the last silently
        b'\xef\xbb\xbf{"$id": "urn:x"}',  # BOM
        b'{"$id": "urn:x", "a": NaN}',  # non-JSON number
        b'{"$id": "urn:x", "a": "\\ud800"}',  # lone surrogate
    ],
)
def test_strict_parse_refuses_what_stdlib_would_accept(data: bytes) -> None:
    with pytest.raises(FixtureSourceError) as exc:
        source.parse_source(_pinned(data), data)
    assert _code(exc) == "source-parse"


def test_lossy_number_is_refused_as_typed_value() -> None:
    data = b'{"$id": "urn:x", "a": 0.1000000000000000055511151231257827}'
    with pytest.raises(FixtureSourceError) as exc:
        source.parse_source(_pinned(data), data)
    assert _code(exc) == "typed-value"


@pytest.mark.parametrize(
    ("text", "view"),
    [
        ('{"a": 1}', {"a": 1.0}),  # float in the fixture-codec view
        ('{"a": 1, "b": 2}', {"b": 2, "a": 1}),  # key order
        ('{"a": true}', {"a": 1}),  # bool is not a number
        ('{"a": null}', {"a": "null"}),
        ('{"a": [1, 2]}', {"a": [1]}),
        ('{"a": "x"}', {"a": ["x"]}),
    ],
)
def test_typed_value_agreement_catches_each_difference(text: str, view: Any) -> None:
    assert value_problems(cjson.parse(text.encode()), view, sort=False)
    assert not value_problems(cjson.parse(text.encode()), json.loads(text), sort=False)


@pytest.mark.parametrize("realm", ["production", "staging", "", "Synthetic-Fixture", "live"])
def test_only_the_synthetic_realm_loads(
    realm: str, journey_source_bytes: bytes, tmp_path: Path
) -> None:
    with pytest.raises(FixtureRealmError):
        review_journey.load_journey_bytes(journey_source_bytes, realm=realm)
    with pytest.raises(FixtureRealmError):  # refused before any file is read
        review_journey.load_journey(realm=realm, root=tmp_path)


def test_selection_must_be_declared_and_present(
    journey_fixture: review_journey.PopulatedFixture,
) -> None:
    with pytest.raises(FixtureSourceError) as exc:
        journey_fixture.selection("/$defs")
    assert _code(exc) == "selector"
    absent = source.ParsedSource(
        FixtureSource("x", "0" * 64, "urn:x", ("/gone",)), {}, {"present": 1}
    )
    with pytest.raises(FixtureSourceError) as exc:
        source.select(absent, "/gone")
    assert _code(exc) == "missing-node"


def test_rfc6901_resolution_is_exact() -> None:
    doc = {"a/b": {"m~n": [10, 20]}, "": 1}
    assert resolve_pointer(doc, "/a~1b/m~0n/1") == 20
    assert resolve_pointer(doc, "/") == 1
    assert resolve_pointer(doc, "") is doc
    for bad in ("a", "/a~1b/m~0n/01", "/a~1b/m~0n/2", "/a~1b/m~0n/-", "/a~1b/m~0n/0/x", "/zz"):
        with pytest.raises(JourneyPointerError):
            resolve_pointer(doc, bad)
