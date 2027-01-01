"""The values of a relation plan: what the owner of the observed records says of one pair, the
recorded plan, and the limits of both."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Literal, Protocol

import psycopg

from engine.interpreter import JoinRecord
from engine.semantic_proposals import TEMPORAL_COMPATIBLE, UNKNOWN_TIME
from engine.semantic_rules import plain

Connection = psycopg.Connection[Any]
Doc = Mapping[str, Any]
Node = tuple[str, str, str]  # kind, ID and version ("" for an identity without one)

PLAN: Final = "RelationPlan"
OBSERVATION: Final = "C201.NativeObservationV2"
# The schema admits 100,000 evidence references and as many checks; a plan about one pair of
# records is refused beyond these before anything of it is compared (ADR-311 §7).
EVIDENCE_MAX: Final = 1_000
CHECKS_MAX: Final = 1_000
FRAME_MAX: Final = 10_000  # records of both sides together
USES_MAX: Final = 100  # the uses that the facts of one pair were read under

Verdict = Literal["pass", "fail", "unknown", "not_applicable"]
Decision = Literal["supported", "candidate", "abstained", "contradicted"]
# What the owner of a key says of it. Only an ``authoritative`` one identifies: an address or a name
# that looks alike is ``approximate``, and a key its issuer uses again is ``reused``.
KeyBasis = Literal["authoritative", "approximate", "reused", "unknown"]
KEY_BASES: Final = ("authoritative", "approximate", "reused", "unknown")

APART: Final = "apart"  # the two records are known to share no time
# What may be said of the two records' times: a word that the contract's judge admits, unknown, or
# ``APART``. Any other word says nothing.
TEMPORAL: Final = TEMPORAL_COMPATIBLE | {UNKNOWN_TIME, APART}


@dataclass(frozen=True, slots=True)
class Key:
    """One component of a key, observed after the contract's key rule (``None``: null, missing)."""

    value: str | None
    namespace: str
    issuer: str
    basis: KeyBasis


@dataclass(frozen=True, slots=True)
class Operand:
    """One side of the pair, as its owner has it: never what the plan says of it. ``evidence``: the
    IDs of the observations that state its key."""

    subject: Doc = field(repr=False)
    type_id: str
    type_version: str
    grain: str
    keys: tuple[Key, ...] = field(repr=False)
    evidence: frozenset[str] = field(repr=False)


@dataclass(frozen=True, slots=True)
class Use:
    """One ``derive`` use that the facts were read under, in the scope it was given for."""

    scope_id: str
    binding: Doc = field(repr=False)


@dataclass(frozen=True, slots=True)
class PairFacts:
    """What was observed of one pair and of the whole frame it was found in. ``complete`` (the
    frame is whole) and ``conditions`` (every condition of the contract holds of the pair) are
    ``None`` where nobody can say. ``temporal``: one of ``TEMPORAL``. ``extent``: the valid time
    that the contract's own rule gives for exactly this pair, a D201 ``Extent``; ``None``: nobody
    can say."""

    left: Operand
    right: Operand
    lefts: tuple[JoinRecord, ...] = field(repr=False)
    rights: tuple[JoinRecord, ...] = field(repr=False)
    complete: bool | None
    conditions: bool | None
    temporal: str
    extent: Doc | None
    uses: tuple[Use, ...] = field(repr=False)


class PairObservations(Protocol):
    """The owner of the observed records. No landed owner keeps a frame outside an activated
    program's run, so nothing is connected in the shipped runtime (D-RES01D-1)."""

    def observed(
        self, realm: str, tenant_id: str, contract: Doc, left: Doc, right: Doc, extent: Doc,
        now: datetime,
    ) -> PairFacts | None:  # fmt: skip
        """What is known of the pair under the exact ``contract``; ``None``: nothing.

        It is the owner's duty to judge the valid time: ``PairFacts.extent`` is what the
        contract's ``valid_extent_rule_ref`` gives for these two records, read from them and never
        from ``extent``, which is only what the plan states. The frame is the one after the
        contract's ``multiplicity_rule_ref``: each record once."""
        ...


@dataclass(frozen=True, slots=True)
class Checked:
    """The constraint checks of one plan (D202 ``ConstraintCheck``) and what follows from them."""

    checks: tuple[Doc, ...]
    decision: Decision


def extent_bounds(extent: Doc) -> Doc:
    """An extent without its words: two that differ only in those are one time."""
    return {k: v for k, v in plain(extent).items() if k != "uncertainty_reason"}


def subject_name(subject: Doc) -> str:
    """How a frame names a subject: an entity and a source record never share a name."""
    return f"{subject['kind']}:{subject['id']}"


__all__ = [
    "APART",
    "CHECKS_MAX",
    "EVIDENCE_MAX",
    "FRAME_MAX",
    "KEY_BASES",
    "OBSERVATION",
    "PLAN",
    "TEMPORAL",
    "USES_MAX",
    "Checked",
    "Connection",
    "Decision",
    "Doc",
    "Key",
    "KeyBasis",
    "Node",
    "Operand",
    "PairFacts",
    "PairObservations",
    "Use",
    "Verdict",
    "extent_bounds",
    "subject_name",
]
