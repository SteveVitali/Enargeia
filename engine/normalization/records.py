"""The refusal of the normalization kernel and the values its ports answer with.

A refused run produced and recorded nothing. ``NormalizationRefusal.kind`` is a canonical
disposition (``engine.canonical_commits``) or ``exhausted`` (a limit of the request) and ``code``
a stable reason. An answer carries facts, never a verdict; ``None`` always means unknown.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Final, Literal

import psycopg

from engine.canonical_commits import CommitRefusal
from engine.execution import ExecutionRefusal
from engine.interpreter import RuntimeRefusal
from engine.semantic_eligibility import EligibilityRefusal
from engine.semantic_rules import RuleRefusal, require_plain

Doc = Mapping[str, Any]
Connection = psycopg.Connection[Any]
RefusalKind = Literal[
    "absent", "conflict", "exhausted", "forbidden", "invalid", "stale", "unavailable"
]
Mode = Literal["preview", "execution"]
RETRYABLE = (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected)
# What each owner's own words mean here; an execution code not named is unknown authority.
_RUNTIME: Mapping[str, RefusalKind] = {"cancelled": "exhausted"}
_EXECUTION: Mapping[str, RefusalKind] = {
    "stale_fence": "stale",
    "lease_expired": "stale",
    "cancelled": "stale",
    "deadline": "stale",
    "effect_conflict": "conflict",
}
MAX_ANSWER_NODES: Final = 1 << 20  # values in one owner's JSON answer


class NormalizationRefusal(Exception):
    """The run is refused; nothing was recorded. ``pointer`` names the failing member (of the
    ``NormalizeRequest`` unless it says otherwise)."""

    def __init__(self, kind: RefusalKind, code: str, pointer: str = "/") -> None:
        super().__init__(f"{kind}: {code} at {pointer}")
        self.kind: RefusalKind = kind
        self.code = code
        self.pointer = pointer


def require(holds: bool, kind: RefusalKind, code: str, pointer: str = "/") -> None:
    if not holds:
        raise NormalizationRefusal(kind, code, pointer)


def asked[Answer](ask: Callable[[], Answer], unknown: str, pointer: str = "/") -> Answer:
    """One question to an owner. Its own typed refusal keeps its kind and code; anything else it
    raises means it said nothing: ``unavailable`` ``unknown``. Only a serialization failure or a
    deadlock stays itself: the caller runs the whole transaction again."""
    try:
        return ask()
    except (NormalizationRefusal, *RETRYABLE):
        raise
    except EligibilityRefusal as refusal:
        raise NormalizationRefusal(refusal.kind, refusal.code, refusal.pointer) from None
    except RuntimeRefusal as refusal:
        kind = _RUNTIME.get(refusal.kind, refusal.kind)
        raise NormalizationRefusal(kind, refusal.code, refusal.pointer or pointer) from None  # type: ignore[arg-type]
    except ExecutionRefusal as refusal:
        kind = _EXECUTION.get(refusal.code, "unavailable")
        raise NormalizationRefusal(kind, refusal.code, pointer) from None
    except RuleRefusal as refusal:
        raise NormalizationRefusal("invalid", refusal.code, refusal.pointer or pointer) from None
    except CommitRefusal as refusal:
        raise NormalizationRefusal(refusal.disposition, refusal.code, pointer) from None
    except Exception:
        raise NormalizationRefusal("unavailable", unknown, pointer) from None


def known[Answer](
    ask: Callable[[], Answer | None], shape: type | tuple[type, ...], unknown: str, pointer: str
) -> Answer:
    """``asked``, where ``None`` or an answer that is not exactly of ``shape`` is unknown too: a
    subclass can answer a comparison with anything."""
    answer = asked(ask, unknown, pointer)
    if answer is None or type(answer) not in (shape if isinstance(shape, tuple) else (shape,)):
        raise NormalizationRefusal("unavailable", unknown, pointer)
    return answer


class _TooLarge(ValueError):
    """More than ``MAX_ANSWER_NODES`` values."""


def document(
    ask: Callable[[], object], unknown: str, pointer: str, too_large: str | None = None
) -> dict[str, Any]:
    """An owner's JSON object as a private plain copy, before any member of it is read. ``None``,
    a cycle, more than ``MAX_ANSWER_NODES`` values and whatever is no plain JSON (``require_plain``:
    a subclass, too deep a nesting) are unknown. The answer is measured before it is copied, each of
    its containers once, so refusing one that is too large costs no copy of it. ``too_large`` is the
    ``exhausted`` code of a document that is known and too large, not unknown."""
    answer = asked(ask, unknown, pointer)
    try:
        _measure(answer, {})
        copied = _copied(answer)
        require_plain(copied)
    except _TooLarge:
        if too_large is not None:
            raise NormalizationRefusal("exhausted", too_large, pointer) from None
        copied = None
    except Exception:
        copied = None
    if type(copied) is not dict:
        raise NormalizationRefusal("unavailable", unknown, pointer)
    return copied


_OBJECTS: Final = (dict, MappingProxyType)
_ARRAYS: Final = (list, tuple)


def _measure(value: Any, sizes: dict[int, int]) -> int:
    """How many values a copy of ``value`` holds; one past the bound raises, as does one that holds
    itself (``RecursionError``). A container two members share is counted for each of them and
    read once."""
    if type(value) not in (*_OBJECTS, *_ARRAYS):
        return 1
    if id(value) not in sizes:
        nodes = 1
        for child in value.values() if type(value) in _OBJECTS else value:
            nodes += _measure(child, sizes)
            if nodes > MAX_ANSWER_NODES:
                raise _TooLarge
        sizes[id(value)] = nodes
    return sizes[id(value)]


def _copied(value: Any) -> Any:
    if type(value) in _OBJECTS:
        return {k: _copied(v) for k, v in value.items()}
    if type(value) in _ARRAYS:
        return [_copied(v) for v in value]
    return value


def texts(*values: object) -> bool:
    """Whether every value is exactly a text that names something."""
    return all(type(v) is str and bool(v) for v in values)


@dataclass(frozen=True, slots=True)
class EmissionWords:
    """What the owner of an emitted predicate states about each assertion of it, and no input
    artifact does: its output grain, why its valid extent is unknown and, for a relation, the
    scope the source declares it in."""

    output_grain: str
    uncertainty_reason: str
    relation_scope: str | None = None

    def __post_init__(self) -> None:
        scope = () if self.relation_scope is None else (self.relation_scope,)
        if not texts(self.output_grain, self.uncertainty_reason, *scope):
            raise TypeError("not EmissionWords")


@dataclass(frozen=True, slots=True)
class RecordedRun:
    """One recorded run effect: its key, fingerprint, exact original result, the digest of that
    result (``documents.result_digest``), and whether the record's owner knows that it completed
    (``completed`` false: the outcome is unknown)."""

    effect_key: str
    fingerprint: str
    result: Doc = field(repr=False)
    result_digest: str
    completed: bool


@dataclass(frozen=True, slots=True)
class JobHeld:
    """The running job a run acts for, read under its own locks: what it is authorized to do, of
    which kind and for exactly which payload (``jobs``), under which root and cancellation scope,
    and when its current attempt was claimed."""

    effect_key: str
    kind: str
    payload_ref: str
    payload_digest: str
    root_ledger_id: str
    cancellation_scope_id: str
    cancellation_generation: int
    claimed_at: Any


@dataclass(frozen=True, slots=True)
class Authority:
    """A current use under which a kept effect was served again: who asked, and when."""

    binding: Doc = field(repr=False)
    actor_id: str
    at: Any


@dataclass(frozen=True, slots=True)
class KeptRun:
    """One run as its store keeps it: how it ran (a preview is never served as an execution), the
    exact request it answered, who asked for it and when it was recorded. Immutable but for
    ``authorities``, which only grows: the uses, after the request's own, that the same effect was
    served under."""

    mode: Mode
    run: RecordedRun
    request: Doc = field(repr=False)
    actor_id: str
    recorded_at: Any
    authorities: tuple[Authority, ...] = ()


@dataclass(frozen=True, slots=True)
class ListedRecord:
    """What is needed to judge whether one record may be told: how it ran, what its result is
    named by, the scopes of the base it read and every use it was served under, the first first."""

    mode: Mode
    result_digest: str
    scope_ids: tuple[str, ...]
    uses: tuple[Doc, ...] = field(repr=False)


@dataclass(frozen=True, slots=True)
class ListedRun:
    """One run ID and every record kept of it."""

    run_id: str
    records: tuple[ListedRecord, ...]


@dataclass(frozen=True, slots=True)
class NormalizationRun:
    """The exact D202 ``NormalizeResult``. ``replayed``: the recorded result of the same effect,
    judged again now and served unchanged."""

    result: Doc = field(repr=False)
    replayed: bool
