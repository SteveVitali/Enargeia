"""The one refusal of the eligibility check and the values its owners' ports answer with.

A ``Held`` is one owner's recorded body with its ``digest`` **recomputed from that body** by the
identity profile its owner seals under (``Held.sealed``: the C202 logical artifact), never
copied from a reference: the check compares it with the reference that named the record. An
answer carries facts (bodies, authors, decisions, instants, an owner's own reasons), never a
verdict of this check.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Literal

from engine.semantic_rules import artifact_digest

Ref = Mapping[str, Any]
RefusalKind = Literal["absent", "conflict", "forbidden", "invalid", "stale", "unavailable"]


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
    nothing: ``unavailable`` ``unknown``, never an untyped failure and never an answer."""
    try:
        return ask()
    except EligibilityRefusal:
        raise
    except Exception:
        raise EligibilityRefusal("unavailable", unknown, pointer) from None


@dataclass(frozen=True, slots=True)
class Held:
    """One recorded body (module docstring). ``author_ids``: who recorded it (empty: its owner
    names nobody, which is unknown authorship, never "no author"); ``recorded_at``: when."""

    body: Mapping[str, Any] = field(repr=False)
    digest: str
    author_ids: frozenset[str] = frozenset()
    recorded_at: datetime | None = None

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
    """One compile: the program and the three records it stands on."""

    program: Held
    manifest: Held
    compile_record: Held
    proposal: Held


@dataclass(frozen=True, slots=True)
class DecidedSubject:
    """What was reviewed: ``refs`` the exact versions carrying the judged version's meaning (a
    decision on any of them decides it), ``authors`` who recorded each version up to and including
    it, by its ``(id, version)``, and ``decisions`` every decision on ``refs`` in the book's order
    (the last one stands)."""

    refs: tuple[Ref, ...]
    authors: Mapping[tuple[str, str], frozenset[str]]
    decisions: tuple[Held, ...]


@dataclass(frozen=True, slots=True)
class JoinHeld:
    """An approved join contract, judged current by its owner, and its proposal's review."""

    contract: Held
    review: DecidedSubject


@dataclass(frozen=True, slots=True)
class PolicyHeld:
    """A task policy version and what its owner says no longer holds for it now."""

    policy: Held
    omissions: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EvaluationHeld:
    """An evaluation binding, whether its readout is locked now, the environment its run was
    executed in (``None``: it was not executed by a run) and its owner's reasons it may no longer
    be relied on."""

    binding: Held
    locked: bool
    run_environment: str | None
    invalidated: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ActiveHead:
    """The current activation of a binding's slot, from its owner (``ref`` ``None``: the owner
    knows there is none). An owner that does not know answers ``None`` instead of a head."""

    ref: Ref | None


@dataclass(frozen=True, slots=True)
class ControlState:
    """One control scope's stored policy epoch and control generation, read under lock."""

    policy_epoch: int
    control_generation: int
