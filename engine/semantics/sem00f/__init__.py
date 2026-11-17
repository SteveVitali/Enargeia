"""SEM00F — the test-only exact populated C202 semantic fixture library and validator.

Loads the complete adopted populated journey ``C202-contracts.json /x_review_journey`` (66
artifacts, 63 scenario-registry records) from the committed, SHA-256-pinned bytes, proves its
static integrity with the full original recipe plus typed checks (``journey``), and hands later
consumers exact immutable handles (``registry``): bodies by complete typed identity, schema
source assignments (recorded, not interpreted: schema validation is DATA00F0's), journey
values, and the other C202 selections conserved unchanged for their owners (mutation guards,
correction instances, schema checks, ABI ownership, digest contract).

It owns no operation and reuses the FUND02 codec, fixture digest codec and typed refs (no
second path). Loading is refused outside the realm ``synthetic-fixture``. The fixture
establishes static integrity only; it grants no runtime eligibility, source use, human truth
or production activation. Integrated C202 conformance is SEM05; E201 stateful/J01/actual proof
is PROOF04.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from . import journey, registry, source
from .journey import (
    FixtureIntegrityError,
    JourneyReport,
    Problem,
    journey_problems,
    validate_journey,
)
from .registry import FixtureRecord, FixtureRegistry, FixtureResolutionError, SchemaAssignment
from .source import (
    C202_SOURCE,
    EVIDENCE_CLASS,
    JOURNEY_SELECTOR,
    REALM,
    REPO_ROOT,
    FixtureRealmError,
    FixtureSource,
    FixtureSourceError,
    ParsedSource,
    PointerError,
    resolve_pointer,
)

RUNTIME_AUTHORITY: Final = False


@dataclass(frozen=True, slots=True)
class PopulatedFixture:
    """The validated adopted journey and its exact handles (synthetic test state only)."""

    parsed: ParsedSource
    report: JourneyReport
    registry: FixtureRegistry
    realm: str = REALM
    evidence_class: str = EVIDENCE_CLASS
    runtime_authority: bool = RUNTIME_AUTHORITY
    _journey: Any = field(default=None, repr=False)

    def journey(self) -> Any:
        """A fresh deep copy of the whole journey."""
        return copy.deepcopy(self._journey)

    def value(self, pointer: str) -> Any:
        """A deep copy of one journey node by RFC 6901 pointer (e.g. ``/execution_request``)."""
        try:
            return copy.deepcopy(resolve_pointer(self._journey, pointer))
        except PointerError as exc:
            raise FixtureSourceError("missing-node", str(exc)) from exc

    def selection(self, selector: str) -> Any:
        """A deep copy of one declared C202 selection, conserved byte-value for value."""
        return copy.deepcopy(source.select(self.parsed, selector))


def load_fixture_bytes(data: bytes, *, realm: str) -> PopulatedFixture:
    """Load from bytes that must be the exact pinned source; refuse any other realm first."""
    source.require_realm(realm)
    parsed = source.parse_source(C202_SOURCE, data)
    for selector in C202_SOURCE.selectors:
        source.select(parsed, selector)
    journey_value = source.select(parsed, JOURNEY_SELECTOR)
    report = validate_journey(journey_value)
    defs = parsed.fixture_view.get("$defs", {})
    for row in journey_value["artifacts"]:
        if row["schema_def"] not in defs or row["schema_def"] not in registry.SEMANTIC_BODY_OWNERS:
            raise FixtureSourceError("schema-source", f"{row['id']}: {row['schema_def']}")
    return PopulatedFixture(
        parsed=parsed,
        report=report,
        registry=FixtureRegistry.build(journey_value),
        realm=realm,
        _journey=journey_value,
    )


def load_fixture(*, realm: str, root: Path = REPO_ROOT) -> PopulatedFixture:
    """Load the committed adopted fixture (realm ``synthetic-fixture`` only)."""
    source.require_realm(realm)
    return load_fixture_bytes(source.read_source(C202_SOURCE, root), realm=realm)


__all__ = [
    "C202_SOURCE",
    "EVIDENCE_CLASS",
    "JOURNEY_SELECTOR",
    "REALM",
    "RUNTIME_AUTHORITY",
    "FixtureIntegrityError",
    "FixtureRealmError",
    "FixtureRecord",
    "FixtureRegistry",
    "FixtureResolutionError",
    "FixtureSource",
    "FixtureSourceError",
    "JourneyReport",
    "PopulatedFixture",
    "Problem",
    "SchemaAssignment",
    "journey",
    "journey_problems",
    "load_fixture",
    "load_fixture_bytes",
    "registry",
    "source",
    "validate_journey",
]
