"""The one refusal of the eligibility check and the values its owners' ports answer with.

A ``Held`` is one owner's recorded body with its ``digest`` **recomputed from that body** by the
identity profile its owner seals under (``Held.sealed``: the C202 logical artifact), never
copied from a reference: the check compares it with the reference that named the record and
cannot itself see that an owner copied it. The digest of a caller's own candidate is not trusted:
its store states that body's identity again (``ActivationStores.sealed_digest``). An
answer carries facts (bodies, authors, decisions, instants, an owner's own reasons), never a
verdict of this check.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, Literal

import psycopg

from engine.semantic_rules import artifact_digest

Ref = Mapping[str, Any]
RefusalKind = Literal["absent", "conflict", "forbidden", "invalid", "stale", "unavailable"]
# The two database errors that say "run the transaction again": the canonical kernel retries
# exactly these (``commit_change``), so they reach the caller as themselves.
RETRYABLE: Final = (psycopg.errors.SerializationFailure, psycopg.errors.DeadlockDetected)


class EligibilityRefusal(Exception):
    """The chain does not authorize the act now; nothing was recorded. ``kind`` is a
    ``CommitRefusal`` disposition, ``code`` a stable reason and ``pointer`` the member (of the
    activation binding, or ``/<record>/<member>`` below it) that failed."""

    def __init__(self, kind: RefusalKind, code: str, pointer: str = "/") -> None:
        super().__init__(f"{kind}: {code} at {pointer}")
        self.kind: RefusalKind = kind
        self.code = code
        self.pointer = pointer


def answered[Answer](ask: Callable[[], Answer], unknown: str, pointer: str) -> Answer:
    """One question to an owner. An owner that raises anything but this check's own refusal said
    nothing: ``unavailable`` ``unknown``, never an untyped failure and never an answer. Only a
    serialization failure or a deadlock (``RETRYABLE``) stays itself: it judges nothing and its
    caller may run the whole transaction again."""
    try:
        return ask()
    except (EligibilityRefusal, *RETRYABLE):
        raise
    except Exception:
        raise EligibilityRefusal("unavailable", unknown, pointer) from None


def _shaped(name: str, *holds: bool) -> None:
    """An answer that is not of its declared shape cannot be made: whoever builds it raises, and
    ``answered`` reads that as an owner that said nothing."""
    if not all(holds):
        raise TypeError(f"not a {name}")


def _texts(value: object, kind: type) -> bool:
    return type(value) is kind and all(type(v) is str and v for v in value)  # type: ignore[attr-defined]


def _dated(value: object) -> bool:
    return value is None or (isinstance(value, datetime) and value.utcoffset() is not None)


@dataclass(frozen=True, slots=True)
class Held:
    """One recorded body (module docstring). ``author_ids``: who recorded it (empty: its owner
    names nobody, which is unknown authorship, never "no author"); ``recorded_at``: when."""

    body: Mapping[str, Any] = field(repr=False)
    digest: str
    author_ids: frozenset[str] = frozenset()
    recorded_at: datetime | None = None

    def __post_init__(self) -> None:
        _shaped("Held", isinstance(self.body, Mapping), type(self.digest) is str,
                _texts(self.author_ids, frozenset), _dated(self.recorded_at))  # fmt: skip

    @classmethod
    def sealed(
        cls,
        body: Mapping[str, Any],
        author_ids: frozenset[str] = frozenset(),
        recorded_at: datetime | None = None,
    ) -> Held:
        """A sealed C202 record: its digest recomputed by its codec owner."""
        return cls(body, artifact_digest(body), author_ids, recorded_at)


@dataclass(frozen=True, slots=True)
class CompiledHeld:
    """One compile: the program and the three records it stands on. The proposal's ``author_ids``
    are those of every version up to the one compiled."""

    program: Held
    manifest: Held
    compile_record: Held
    proposal: Held

    def __post_init__(self) -> None:
        held = (self.program, self.manifest, self.compile_record, self.proposal)
        _shaped("CompiledHeld", all(type(h) is Held for h in held))


@dataclass(frozen=True, slots=True)
class DecidedSubject:
    """What was reviewed: ``refs`` the exact versions carrying the judged version's meaning (a
    decision on any of them decides it), ``authors`` who recorded each version up to and including
    it, by its ``(id, version)``, and ``decisions`` every decision on ``refs`` in the book's order
    (the last one stands)."""

    refs: tuple[Ref, ...]
    authors: Mapping[tuple[str, str], frozenset[str]]
    decisions: tuple[Held, ...]

    def __post_init__(self) -> None:
        _shaped(
            "DecidedSubject",
            type(self.refs) is tuple and all(isinstance(r, Mapping) for r in self.refs),
            isinstance(self.authors, Mapping)
            and all(_texts(a, frozenset) for a in self.authors.values()),
            type(self.decisions) is tuple and all(type(d) is Held for d in self.decisions),
        )


@dataclass(frozen=True, slots=True)
class JoinHeld:
    """An approved join contract, judged current by its owner, and its proposal's review."""

    contract: Held
    review: DecidedSubject

    def __post_init__(self) -> None:
        _shaped("JoinHeld", type(self.contract) is Held, type(self.review) is DecidedSubject)


@dataclass(frozen=True, slots=True)
class PolicyHeld:
    """A task policy version and what its owner says no longer holds for it now."""

    policy: Held
    omissions: tuple[str, ...]

    def __post_init__(self) -> None:
        _shaped("PolicyHeld", type(self.policy) is Held, _texts(self.omissions, tuple))


@dataclass(frozen=True, slots=True)
class EvaluationHeld:
    """An evaluation binding, when the lock that stands on its readout now was recorded
    (``locked_at``; ``None``: it is not locked), the environment its run was executed in
    (``None``: it was not executed by a run), its owner's reasons it may not be relied on now
    (``against``), the current eligibility of its study readout (``None``: it has none) and
    whether its charter was revised since (which ends nothing and supports no new claim)."""

    binding: Held
    locked_at: datetime | None
    run_environment: str | None
    against: tuple[str, ...]
    eligibility: str | None
    charter_superseded: bool

    def __post_init__(self) -> None:
        texts = (self.run_environment, self.eligibility)
        _shaped("EvaluationHeld", type(self.binding) is Held, _dated(self.locked_at),
                all(t is None or type(t) is str for t in texts), _texts(self.against, tuple),
                type(self.charter_superseded) is bool)  # fmt: skip


@dataclass(frozen=True, slots=True)
class ActiveHead:
    """The current activation of a binding's slot, from its owner (``ref`` ``None``: the owner
    knows there is none). An owner that does not know answers ``None`` instead of a head."""

    ref: Ref | None

    def __post_init__(self) -> None:
        _shaped("ActiveHead", self.ref is None or isinstance(self.ref, Mapping))


@dataclass(frozen=True, slots=True)
class Replaced:
    """One accepted assertion a change would replace, from its owner: what it is about, its exact
    predicate, the scope that owns it and whether it is still effective."""

    subject: Mapping[str, Any]
    predicate: Mapping[str, Any]
    owner: str
    effective: bool

    def __post_init__(self) -> None:
        _shaped(
            "Replaced",
            isinstance(self.subject, Mapping),
            isinstance(self.predicate, Mapping),
            type(self.owner) is str and self.owner != "",
            type(self.effective) is bool,
        )


@dataclass(frozen=True, slots=True)
class ControlState:
    """One control scope's stored policy epoch and control generation, read under lock."""

    policy_epoch: int
    control_generation: int
