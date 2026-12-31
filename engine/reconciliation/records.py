"""The values of a reconciliation: the question, what was accepted about it and the answer."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Final, Literal

import psycopg

from engine.canonical_commits import CommitRefusal, Disposition
from engine.codec import CodecError, VersionRef, encode
from engine.semantic_acceptance import ASSERTION
from engine.semantic_rules import plain

Doc = Mapping[str, Any]
Connection = psycopg.Connection[Any]
Cut = Mapping[str, int]  # the last knowledge sequence of each scope that counts
State = Literal["supported_single", "supported_set", "conflict", "unknown", "unavailable"]
Multiplicity = Literal["one", "many", "unknown"]
RETRYABLE: Final = (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected)

ATTACHMENT: Final = "SupportAttachment"
OBSERVATION: Final = "C201.NativeObservationV2"


def refuse(code: str, disposition: Disposition, detail: str = "") -> CommitRefusal:
    return CommitRefusal(code, disposition, detail)


def require(holds: bool, code: str, disposition: Disposition, detail: str = "") -> None:
    if not holds:
        raise refuse(code, disposition, detail)


@dataclass(frozen=True, slots=True)
class Question:
    """What is said of one subject by one exact predicate over one exact valid extent, as the
    accepted assertions state it. ``question_id`` is its name (``stored``)."""

    question_id: str
    subject: Doc
    predicate: Doc
    valid_extent: Doc


@dataclass(frozen=True, slots=True)
class PredicateFacts:
    """The registered revision of the question's predicate, and the subject's registered type."""

    multiplicity: Multiplicity
    relation_semantics: str
    subject_type: str


@dataclass(frozen=True, slots=True)
class Statement:
    """One accepted assertion. ``origins``: the capture each supporting observation of its own body
    goes back to, by observation ID; ``resources``: the source resources they came from. Both are
    ``None`` when an observation could not be read. ``corrected``: one of them was superseded.
    ``later``: the captures of the support attached to it since. They count for what shares an
    origin and for nothing else."""

    ref: VersionRef
    scope_id: str
    sequence: int
    body: Doc = field(repr=False)
    origins: Mapping[str, str] | None = None
    resources: frozenset[str] | None = None
    corrected: bool = False
    later: frozenset[str] = frozenset()
    saying: bytes | None = field(init=False, repr=False)  # equal for two that say exactly one thing

    def __post_init__(self) -> None:
        members = ("value", "object", "polarity", "operation", "mapping_ref")
        try:
            said = encode([plain(self.body[name]) for name in members])
        except CodecError:  # a binary float has no exact text
            said = None
        object.__setattr__(self, "saying", said)


@dataclass(frozen=True, slots=True)
class Alternative:
    """One value that is spoken of. ``support`` asserts it; ``contrary`` asserts another where only
    one can hold, or denies it; ``undecided`` does neither. How many support it is no measure of
    its truth."""

    value: Doc
    support: tuple[VersionRef, ...]
    contrary: tuple[VersionRef, ...] = ()
    undecided: tuple[VersionRef, ...] = ()


@dataclass(frozen=True, slots=True)
class Judgement:
    """What the accepted assertions say together at one cut. It elects no winner and makes no
    identity. ``alternatives``: every asserted value, in the order of the smallest reference that
    supports it. Under a scoped authority they are the authority's own, and ``dissent`` holds what
    the other sources say, whatever that is. An assertion whose sources could not be read is in
    neither, only in ``groups``.

    ``groups``: the assertions with evidence that they share an origin. Two groups are not two
    independent sources: nobody states independence, and ``reasons`` says so. ``reasons`` are the
    codes of ``judgement.REASONS``."""

    state: State
    alternatives: tuple[Alternative, ...]
    denied: tuple[VersionRef, ...]
    groups: tuple[tuple[VersionRef, ...], ...]
    reasons: tuple[str, ...]
    policy: str
    dissent: tuple[Alternative, ...] = ()


def value_of(body: Doc) -> dict[str, Any]:
    """The value or the object that an assertion states, as an exact plain document."""
    found = body["object"] if body["object"] is not None else body["value"]
    return dict(plain(found))


__all__ = [
    "ASSERTION",
    "ATTACHMENT",
    "OBSERVATION",
    "RETRYABLE",
    "Alternative",
    "Connection",
    "Cut",
    "Doc",
    "Judgement",
    "Multiplicity",
    "PredicateFacts",
    "Question",
    "State",
    "Statement",
    "refuse",
    "require",
    "value_of",
]
