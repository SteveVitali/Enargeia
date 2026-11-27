"""Shared test doubles of the synthetic-fixture tests: the fake journey and registry the
contract-case adapter tests substitute, the forged rows and bodies they build, and the corpus tests'
companion decoder, source constants and fake C202 registries.

Nothing here edits a committed fixture, digest or expected value; every forgery is built from a deep
copy of the committed bytes. Conventions rule 23 (D-CODEORG02-1)."""

from __future__ import annotations

import copy
import dataclasses
import json
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from engine.codec import resolve_pointer
from engine.synthetic import REALM, review_journey
from engine.synthetic.contract_cases import CASE_ASSIGNMENTS
from engine.synthetic.corpus.factory import FixtureCorpus
from engine.synthetic.corpus.sources import D201_FIXTURES, E201_STATE
from engine.synthetic.corpus.specs import CORPUS
from tests.support.paths import REPO_ROOT, packet

ARTIFACTS = "/x_review_journey/artifacts"


# A forged exact parse (ADR-028): the caller's ``parsed.exact`` row is checked against the pins.
EXACT_PROBLEM = "exact parse row is not the committed original (digest or order)"


@dataclass
class FakeRegistry:
    records: tuple[Any, ...]
    assignments: tuple[Any, ...]

    def schema_assignments(self) -> tuple[Any, ...]:
        return self.assignments


@dataclass
class FakeFixture:
    """The loaded journey with selected handles replaced (for adverse cases only)."""

    base: review_journey.PopulatedFixture
    realm: str = REALM
    runtime_authority: bool = False
    parsed: Any = None
    registry: Any = None
    mutate: Callable[[str, Any], None] | None = None

    def __post_init__(self) -> None:
        self.parsed = self.parsed or self.base.parsed
        self.registry = self.registry or self.base.registry

    def selection(self, selector: str) -> Any:
        value = self.base.selection(selector)
        if self.mutate is not None:
            self.mutate(selector, value)
        return value


def journey_with_records(
    journey_fixture: review_journey.PopulatedFixture, records: tuple[Any, ...]
) -> FakeFixture:
    return FakeFixture(
        journey_fixture,
        registry=FakeRegistry(records, tuple(journey_fixture.registry.schema_assignments())),
    )


SEAM_PACKET_POS_CASE = "/schema_instance_checks/0"  # SEAM-PACKET-POS


SEAM_PACKET_POS_INDEX = next(
    i for i, a in enumerate(CASE_ASSIGNMENTS) if a.case_selector == SEAM_PACKET_POS_CASE
)


SEAM_PACKET_POS_ASSIGNMENT = CASE_ASSIGNMENTS[SEAM_PACKET_POS_INDEX]


SUBSTITUTED = "/schema_instance_checks/0"  # SEAM-PACKET-POS: invalid as a ConsumerReceipt


class AlwaysEqual(str):
    """A ``str`` subclass equal to everything (a caller-supplied handle field or member name),
    hashed as its text (so distinct member names stay distinct keys)."""

    __slots__ = ()

    def __eq__(self, other: object) -> bool:
        return True

    def __hash__(self) -> int:
        return str.__hash__(self)


def leaves(node: Any, at: str = "") -> Iterator[tuple[str, Any]]:
    if isinstance(node, dict):
        for key, value in node.items():
            yield from leaves(value, f"{at}/{key}")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from leaves(value, f"{at}/{i}")
    else:
        yield at, node


def set_leaf(node: Any, pointer: str, value: Any) -> None:
    parent, _, last = pointer.rpartition("/")
    holder = resolve_pointer(node, parent)
    holder[int(last) if isinstance(holder, list) else last] = value


CORPUS_PACKET = packet("DATA00F1")


def decode_corpus_companion(
    path: Path = CORPUS_PACKET / "companion.json",
) -> tuple[dict[str, Any], set[str]]:
    packet = json.loads(path.read_bytes())
    dictionary = packet["dictionary"]
    used: set[str] = set()

    def expand(node: Any) -> Any:
        if isinstance(node, dict):
            if set(node) == {"$packet_value"}:
                used.add(node["$packet_value"])
                return expand(dictionary[node["$packet_value"]])
            if "$packet_object" in node:
                assert set(node) <= {"$packet_object", "delete", "set"}, sorted(node)
                used.add(node["$packet_object"])
                base = expand(dictionary[node["$packet_object"]])
                assert isinstance(base, dict) and set(node.get("delete", [])) <= set(base)
                kept = {k: v for k, v in base.items() if k not in node.get("delete", [])}
                return kept | {k: expand(v) for k, v in node.get("set", {}).items()}
            assert "$packet_value" not in node, sorted(node)
            return {k: expand(v) for k, v in node.items()}
        if isinstance(node, list):
            return [expand(item) for item in node]
        return node

    roots = expand(packet["roots"])
    assert isinstance(roots, dict)
    return roots, used


def plain_source(path: str) -> Any:
    return json.loads((REPO_ROOT / path).read_bytes())


Rebuild = Callable[..., FixtureCorpus]


E201 = E201_STATE.path


BINDING = REPO_ROOT / "docs/design/engine-phase2/A3-fixture-consumption-binding.json"


D201 = D201_FIXTURES.path


def corpus_problem_codes(fixture_corpus: FixtureCorpus, location: str | None = None) -> set[str]:
    return {p.code for p in fixture_corpus.problems if location is None or p.record == location}


E201_LITERAL_PATH = "docs/design/engine-phase2/E201-backend-fixture-state.json"


C202 = "docs/design/engine-phase2/C202-contracts.json"


WRAPPER = f"{E201}#/records/150"


WRAPPER_INDEX = next(i for i, s in enumerate(CORPUS) if s.selector == "/records/150")


def forged_wrapper(fixture_corpus: FixtureCorpus) -> Any:
    """The auditor's forgery: /body and body_sha256 unchanged, everything around them not."""
    wrapper = fixture_corpus.records[WRAPPER_INDEX].body()
    wrapper.update(kind="FORGED", realm="production", extra="member")
    return wrapper


def corpus_with_record(fixture_corpus: FixtureCorpus, index: int, record: Any) -> FixtureCorpus:
    records = (*fixture_corpus.records[:index], record, *fixture_corpus.records[index + 1 :])
    return dataclasses.replace(fixture_corpus, records=records)


JOURNEY_PACKET = packet("SEM00F")


def decode_packet_rows(value: Any, layouts: list[list[str]], nodes: list[Any]) -> Any:
    if isinstance(value, dict):
        if set(value) == {"$pack"}:
            return decode_packet_rows(nodes[value["$pack"]], layouts, nodes)
        if set(value) == {"$row"}:
            row = value["$row"]
            header = layouts[row[0]]
            assert len(header) == len(row) - 1
            pairs = zip(header, row[1:], strict=True)
            return {k: decode_packet_rows(v, layouts, nodes) for k, v in pairs}
        return {k: decode_packet_rows(v, layouts, nodes) for k, v in value.items()}
    if isinstance(value, list):
        return [decode_packet_rows(v, layouts, nodes) for v in value]
    return value


def decode_packet_objects(value: Any, dictionary: dict[str, Any]) -> Any:
    if isinstance(value, dict):
        if set(value) == {"$packet_value"}:
            return decode_packet_objects(dictionary[value["$packet_value"]], dictionary)
        if "$packet_object" in value:
            base = copy.deepcopy(
                decode_packet_objects(dictionary[value["$packet_object"]], dictionary)
            )
            for key in value.get("delete", []):
                del base[key]
            for key, item in value.get("set", {}).items():
                base[key] = decode_packet_objects(item, dictionary)
            return base
        return {k: decode_packet_objects(v, dictionary) for k, v in value.items()}
    if isinstance(value, list):
        return [decode_packet_objects(v, dictionary) for v in value]
    return value
