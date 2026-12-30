"""The refusal of the normalization kernel and the values its ports answer with.

A refused run produced and recorded nothing. ``NormalizationRefusal.kind`` is a canonical
disposition (``engine.canonical_commits``) or ``exhausted`` (a limit of the request) and ``code``
a stable reason. An answer carries facts, never a verdict; ``None`` always means unknown.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

import psycopg

from engine.canonical_commits import CommitRefusal
from engine.execution import ExecutionRefusal
from engine.interpreter import RuntimeRefusal
from engine.semantic_eligibility import EligibilityRefusal
from engine.semantic_rules import RuleRefusal

Doc = Mapping[str, Any]
Connection = psycopg.Connection[Any]
RefusalKind = Literal[
    "absent", "conflict", "exhausted", "forbidden", "invalid", "stale", "unavailable"
]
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
    """``asked``, where ``None`` or an answer of another shape is unknown too."""
    answer = asked(ask, unknown, pointer)
    if answer is None or not isinstance(answer, shape):
        raise NormalizationRefusal("unavailable", unknown, pointer)
    return answer


@dataclass(frozen=True, slots=True)
class EmissionWords:
    """What the owner of an emitted predicate states about each assertion of it, and no input
    artifact does: its output grain, why its valid extent is unknown and, for a relation, the
    scope the source declares it in."""

    output_grain: str
    uncertainty_reason: str
    relation_scope: str | None = None

    def __post_init__(self) -> None:
        texts = (self.output_grain, self.uncertainty_reason)
        if any(type(t) is not str or not t for t in texts) or (
            self.relation_scope is not None
            and (type(self.relation_scope) is not str or not self.relation_scope)
        ):
            raise TypeError("not EmissionWords")


@dataclass(frozen=True, slots=True)
class RecordedRun:
    """One recorded run effect: its key, fingerprint, exact original result, and whether the
    record's owner knows that it completed (``completed`` false: the outcome is unknown)."""

    effect_key: str
    fingerprint: str
    result: Doc = field(repr=False)
    completed: bool


@dataclass(frozen=True, slots=True)
class JobHeld:
    """The running job a run acts for, read under its own locks: what it is authorized to do,
    under which root and cancellation scope, and when its current attempt was claimed."""

    effect_key: str
    root_ledger_id: str
    cancellation_scope_id: str
    cancellation_generation: int
    claimed_at: Any


@dataclass(frozen=True, slots=True)
class NormalizationRun:
    """The exact D202 ``NormalizeResult``. ``replayed``: the recorded result of the same effect,
    judged again now and served unchanged."""

    result: Doc = field(repr=False)
    replayed: bool
