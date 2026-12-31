"""The values of one semantic acceptance."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

import psycopg

from engine.canonical_commits import Acceptance, CommitRefusal, Disposition
from engine.codec import VersionRef
from engine.semantic_rules import plain

if TYPE_CHECKING:
    from .dependencies import Dependency

Connection = psycopg.Connection[Any]
ID_OCTETS: Final = 512  # engine_p2.id
ASSERTION: Final = "AssertionVersion"  # the kind of a reference to an accepted assertion


def refuse(code: str, disposition: Disposition, detail: str = "") -> CommitRefusal:
    return CommitRefusal(code, disposition, detail)


def require(holds: bool, code: str, disposition: Disposition, detail: str = "") -> None:
    if not holds:
        raise refuse(code, disposition, detail)


def storable_id(value: object) -> bool:
    """Whether ``value`` is text an ``engine_p2.id`` column holds as it is."""
    if type(value) is not str or not value or len(value) > ID_OCTETS or "\x00" in value:
        return False
    try:
        return len(value.encode("utf-8")) <= ID_OCTETS
    except UnicodeEncodeError:  # a lone surrogate
        return False


@dataclass(frozen=True, slots=True)
class AssertionIdentity:
    """The identity an accepted proposal is stored under. Whoever stages the effect mints the ID,
    once and at random (08 §4), and states it here again for the same request. Nothing derives it
    (D-DATA02D-1)."""

    assertion_id: str
    version: str


@dataclass(frozen=True, slots=True)
class AcceptedAssertion:
    """One accepted assertion as its stored rows state it. ``projection_status``: what the index
    holds of its value (``lossless``, ``native_only``, ``unavailable``). ``dependencies``: what it
    rests on, by its rows, its body and the lineage manifest of its change alike."""

    identity: AssertionIdentity
    effect_id: str
    scope_id: str
    sequence: int
    projection_status: str
    _envelope: Mapping[str, Any] = field(repr=False)
    dependencies: tuple[Dependency, ...] = field(default=(), repr=False)

    def envelope(self) -> dict[str, Any]:
        """A private copy of the D201 ``AcceptedAssertionEnvelope``."""
        return dict(plain(self._envelope))

    @property
    def ref(self) -> VersionRef:
        """The exact reference to it: its identity and its record digest."""
        name = self.identity
        digest = self._envelope["record_digest"]
        return VersionRef(ASSERTION, name.assertion_id, name.version, digest)


@dataclass(frozen=True, slots=True)
class AcceptedChange:
    """What one act accepted, or had accepted before (``acceptance.replayed``)."""

    acceptance: Acceptance
    assertions: tuple[AcceptedAssertion, ...]
