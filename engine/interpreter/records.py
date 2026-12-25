"""The refusal and the seams of the value runtime.

``RuntimeRefusal`` is the one error: a refused act produced no result at all (a compile or bind
refusal, a cancelled or exhausted run, an unavailable dependency). A typed ``ValueResult`` failure
(``invalid``, ``unknown``, ``abstained``) is not a refusal: it is the run's answer.

The seams are everything the runtime reads but never owns. Every input an operator consults is
passed in and pinned: the time-zone rules of an exact tz database version (``ZoneRules``), the
coordinate reference systems and transform pipelines (``CrsDefinition``, ``Pipeline``), the
Unicode tables of an exact Unicode version (``UnicodeTables``), the recorded rules, transforms and
operator registry versions (``RuleSource``) and the compiled interpreted programs of the C202
compiler and IR registry (``CompiledPrograms``, absent until its owner lands). No operator opens a
file, a socket, a database or a clock, and none reads the process locale or time zone.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, Literal, Protocol

RefusalKind = Literal["absent", "cancelled", "exhausted", "invalid", "stale", "unavailable"]


class RuntimeRefusal(Exception):
    """A refused act: nothing was produced. ``pointer`` names the offending expression or member
    (a canonical JSON pointer into the evaluated body)."""

    def __init__(self, kind: RefusalKind, code: str, pointer: str | None = None) -> None:
        super().__init__(f"{kind}: {code}" + ("" if pointer is None else f" at {pointer}"))
        self.kind: RefusalKind = kind
        self.code = code
        self.pointer = pointer


class ZoneRules(Protocol):
    """The rules of one time zone of one exact tz database version."""

    @property
    def zone_id(self) -> str: ...

    @property
    def tzdb_version(self) -> str: ...

    def offsets(self, local: datetime) -> tuple[timedelta, ...]:
        """Every UTC offset the naive wall time ``local`` has in this zone, in ascending order:
        none when it does not exist (a gap), one when it is unique, two when it is folded."""
        ...


@dataclass(frozen=True, slots=True)
class CrsDefinition:
    """One pinned coordinate reference system: its exact identifier, the axis order its
    coordinates are stated in (``xy``: easting/longitude first), whether it is geographic and the
    inclusive finite bounds of each axis in ``xy`` order."""

    crs_id: str
    axis_order: Literal["xy", "yx"]
    geographic: bool
    bounds: tuple[tuple[Decimal, Decimal], tuple[Decimal, Decimal]]


@dataclass(frozen=True, slots=True)
class Pipeline:
    """One pinned coordinate transform pipeline, named by the exact ``ArtifactRef`` a geometry
    transform cites: its source and target CRS and the pure transform of one ``xy`` position
    (``None`` is the identity pipeline: no transform, the CRS still validated). The transform
    runs under an explicit local decimal context (``geometry.PIPELINE_PRECISION`` digits,
    half-even, the widest exponent range, ``Inexact`` untrapped), never the host's ambient one."""

    ref: Mapping[str, Any] = field(repr=False)
    source_crs: str
    target_crs: str
    transform: Callable[[tuple[Decimal, Decimal]], tuple[Decimal, Decimal]] | None = None


@dataclass(frozen=True, slots=True)
class UnicodeTables:
    """The Unicode tables of one exact Unicode version: normalization, full case folding and the
    White_Space property, pinned (never the host locale)."""

    version: str
    normalize: Callable[[str, str], str] = field(repr=False)
    casefold: Callable[[str], str] = field(repr=False)
    white_space: frozenset[int] = field(repr=False)


@dataclass(frozen=True, slots=True)
class PinnedInputs:
    """Every pinned table the runtime may consult. A zone is keyed by ``(tzdb_version,
    zone_id)``; a pipeline by its exact ``(kind, id, version, digest)``. An absent entry is an
    unknown zone, CRS or pipeline: a typed outcome, never a guess or a default."""

    unicode: UnicodeTables | None = None
    zones: Mapping[tuple[str, str], ZoneRules] = field(default_factory=dict)
    crs: Mapping[str, CrsDefinition] = field(default_factory=dict)
    pipelines: Mapping[tuple[str, str, str, str], Pipeline] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Authority:
    """One judgment a binding rests on, kept in the order ``bind`` made it so every evaluation
    replays exactly that order (ADR-198): the run's operator registry version (``registry``),
    an expression's exact citations (``citations``), a transform read of ``operator``
    (``transform``) or a condition rule read (``condition``), at ``pointer``."""

    act: Literal["registry", "citations", "transform", "condition"]
    pointer: str
    ref: Mapping[str, Any] | None = field(default=None, repr=False)
    operator: str | None = None
    citations: tuple[Any, ...] = field(default=(), repr=False)


class RuleSource(Protocol):
    """The recorded rules, transforms and operator registry versions one evaluation binds, each
    resolved exactly and judged current at the moment of the read (never by ID alone, never a
    newer version). A record that does not resolve raises ``RuntimeRefusal("absent", ...)``; one
    that no longer holds ``RuntimeRefusal("stale", ...)``; unknown authority
    ``RuntimeRefusal("unavailable", ...)``."""

    def transform(self, ref: Mapping[str, Any], operator: str, pointer: str) -> Mapping[str, Any]:
        """The decoded ``TransformRule`` body ``ref`` names, of exactly ``operator``."""
        ...

    def condition(self, ref: Mapping[str, Any], pointer: str) -> Mapping[str, Any]:
        """The decoded condition ``SemanticRule`` body ``ref`` names."""
        ...

    def registry(self, ref: Mapping[str, Any], pointer: str) -> Mapping[str, Any]:
        """The decoded ``OperatorRegistryVersion`` body ``ref`` names."""
        ...

    def judge(self, citations: Sequence[Any]) -> None:
        """Judge an expression's exact citations (the rule owner's ``value_citations``) as the
        rule owner judges its own: a reference that does not resolve or bind as its slot expects
        raises ``RuntimeRefusal("invalid", ...)``; unknown authority ``unavailable``."""
        ...

    def rejudge(self, acts: Sequence[Authority], charge: Callable[[Authority, int], None]) -> None:
        """Judge ``acts`` again in their order, each exactly as ``registry``, ``judge``,
        ``transform`` or ``condition`` judged it at bind (the first that no longer holds raises as
        it would there), with one currentness walk shared by the whole call, so each distinct
        record is judged at most once per call. After each act ``charge(act, n)`` is told the
        ``n`` records and citations that act newly judged; it may raise to stop the call."""
        ...


class CompiledPrograms(Protocol):
    """The C202 compiler and IR registry: the exact compiled ``SemanticProgram`` an execution
    binds (its validated closed IR; the program itself is the executable)."""

    def program(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> Mapping[str, Any]:
        """The program ``ref`` names exactly, else ``RuntimeRefusal("absent", ...)``; unknown
        authority raises ``RuntimeRefusal("unavailable", ...)``."""
        ...


class _NoCompiledPrograms:
    """No compiler and IR registry is connected: every program read is ``unavailable``."""

    def program(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> Mapping[str, Any]:
        raise RuntimeRefusal("unavailable", "compiler_registry_unavailable")


NO_COMPILED_PROGRAMS: CompiledPrograms = _NoCompiledPrograms()


@dataclass(frozen=True, slots=True)
class StepBudget:
    """The pure run's own bounds: at most ``max_nodes`` expression evaluations and
    ``max_input_records`` observations per run, checked before each step (a wall-clock limit or
    an expiry is the mounted executor's, which owns the clock). ``cancelled`` is asked before
    every observation and expression; once it answers true nothing more is produced."""

    max_nodes: int
    max_input_records: int
    cancelled: Callable[[], bool] = field(default=lambda: False, repr=False)
