"""The populated C202 review journey: its pinned loader, exact records and static integrity.

``load_journey`` loads the complete adopted journey ``C202-contracts.json /x_review_journey`` (66
artifacts, 63 scenario-registry records) from the committed, SHA-256-pinned bytes
(``source``), proves its static integrity with the full original recipe plus typed checks
(``integrity``), and hands consumers exact immutable handles (``records``): bodies by complete
typed identity, schema source assignments (recorded, not interpreted: schema validation is the
contract cases'), journey values, and the other C202 selections conserved unchanged for their
owners (mutation guards, correction instances, schema checks, ABI ownership, digest contract).

It owns no operation and reuses the codec, its fixture digest codec and its typed refs (no second
path). Loading is refused outside ``engine.synthetic.REALM``. The journey establishes static
integrity only; it grants no runtime eligibility, source use, human truth or production
activation. Integrated C202 conformance and the actual journey proof belong to later owners.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from engine.synthetic import REALM

from . import records, source
from .integrity import (
    FixtureIntegrityError,
    IntegrityProblem,
    JourneyReport,
    journey_problems,
    validate_journey,
)
from .records import (
    ArtifactSchemaAssignment,
    FixtureRecord,
    FixtureRegistry,
    FixtureResolutionError,
)
from .source import (
    C202_SOURCE,
    EVIDENCE_CLASS,
    JOURNEY_SELECTOR,
    FixtureRealmError,
    FixtureSource,
    FixtureSourceError,
    JourneyPointerError,
    ParsedSource,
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
        except JourneyPointerError as exc:
            raise FixtureSourceError("missing-node", str(exc)) from exc

    def selection(self, selector: str) -> Any:
        """A deep copy of one declared C202 selection, conserved byte-value for value."""
        return copy.deepcopy(source.select(self.parsed, selector))


def load_journey_bytes(data: bytes, *, realm: str) -> PopulatedFixture:
    """Load from bytes that must be the exact pinned source; refuse any other realm first."""
    source.require_realm(realm)
    parsed = source.parse_source(C202_SOURCE, data)
    for selector in C202_SOURCE.selectors:
        source.select(parsed, selector)
    journey_value = source.select(parsed, JOURNEY_SELECTOR)
    report = validate_journey(journey_value)
    defs = parsed.fixture_view.get("$defs", {})
    for row in journey_value["artifacts"]:
        if (
            row["schema_def"] not in defs
            or row["schema_def"] not in records.SEMANTIC_BODY_PROVENANCE
        ):
            raise FixtureSourceError("schema-source", f"{row['id']}: {row['schema_def']}")
    return PopulatedFixture(
        parsed=parsed,
        report=report,
        registry=FixtureRegistry.build(journey_value),
        realm=realm,
        _journey=journey_value,
    )


def load_journey(*, realm: str, root: Path | None = None) -> PopulatedFixture:
    """Load the committed adopted journey (realm ``engine.synthetic.REALM`` only) from ``root``
    (default: the repository checkout, through ``engine.checkout``)."""
    source.require_realm(realm)
    return load_journey_bytes(source.read_source(C202_SOURCE, root), realm=realm)


__all__ = [
    "C202_SOURCE",
    "EVIDENCE_CLASS",
    "JOURNEY_SELECTOR",
    "RUNTIME_AUTHORITY",
    "ArtifactSchemaAssignment",
    "FixtureIntegrityError",
    "FixtureRealmError",
    "FixtureRecord",
    "FixtureRegistry",
    "FixtureResolutionError",
    "FixtureSource",
    "FixtureSourceError",
    "IntegrityProblem",
    "JourneyPointerError",
    "JourneyReport",
    "PopulatedFixture",
    "journey_problems",
    "load_journey",
    "load_journey_bytes",
    "validate_journey",
]
