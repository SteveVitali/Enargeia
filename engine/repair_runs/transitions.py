"""Which repair state may follow which, as data (09 §7.3; D202 ``x_repair_transitions``; ADR-301).

``PAIRS`` holds every allowed pair with its source and what it needs. ``source`` is the member of
``x_repair_transitions`` that states the pair. ``reading`` says what is ours where the member does
not name the pair itself. ``refusal`` names why any other pair is refused.

A pair's ``phase`` is about the run and not about the state it is in, because an interrupted run
keeps what happened before: ``undecided`` until a receipt was given (an acceptance, or the receipt
of a control-only or unchanged repair), ``decided`` from then on.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final, Literal

from .records import HISTORY_MAX

Phase = Literal["any", "undecided", "decided"]
# What a pair needs beside its evidence, its owner and current authority:
Need = Literal[
    "containment",  # a current barrier, or the evidence that none is needed
    "impact",  # the owners prove what the plan says of its impact
    "accepted_group",  # the actual group of the change that the run named
    "receipt",  # a current receipt of the owner of a control-only or unchanged repair
    "settled",  # every declared action is settled, and its layer's owner says so now
    "next_action",  # what has to happen now, and whose it is
    "nothing_lost",  # no owed action is dropped: none is owed, or another run has them all
    "new_plan",  # a plan version that supersedes the one planning found wrong
]

INITIAL: Final = "requested"
NORMAL: Final = (
    "requested", "contained", "planning", "planned", "staging", "ready", "committed", "propagating",
    "completed",
)  # fmt: skip
INTERRUPTED: Final = (
    "blocked_authority", "blocked_evidence", "deferred_budget", "stale", "failed", "cancelled",
)  # fmt: skip
STATES: Final = (*NORMAL, *INTERRUPTED)
TERMINAL: Final = frozenset({"completed", "cancelled"})


@dataclass(frozen=True, slots=True)
class Pair:
    source: str
    phase: Phase
    needs: tuple[Need, ...] = ()
    reading: str | None = None


_DECIDED_STAYS: Final = (
    "a control-only or unchanged repair that has its receipt is interrupted like one after "
    "acceptance: its resume target is propagating, and stale and cancelled are precommit words"
)


def _pairs() -> dict[tuple[str | None, str], Pair]:
    found: dict[tuple[str | None, str], Pair] = {
        (None, INITIAL): Pair("initial", "any"),
        ("requested", "contained"): Pair("normal", "undecided", ("containment",)),
        ("contained", "planning"): Pair("normal", "undecided"),
        ("planning", "planned"): Pair("normal", "undecided"),
        ("planned", "staging"): Pair("normal", "undecided"),
        ("staging", "ready"): Pair("normal", "undecided", ("impact",)),
        ("ready", "committed"): Pair("normal", "undecided", ("accepted_group",)),
        ("ready", "propagating"): Pair("normal", "undecided", ("receipt", "impact")),
        ("committed", "propagating"): Pair("normal", "decided"),
        ("propagating", "completed"): Pair(
            "normal", "decided", ("containment", "impact", "settled")
        ),
    }
    for state in NORMAL[: NORMAL.index("committed")]:
        for interrupted in INTERRUPTED:
            needs: tuple[Need, ...] = ("next_action",)
            if interrupted == "cancelled":
                needs = ("next_action", "nothing_lost")
            found[state, interrupted] = Pair("precommit_interrupts", "undecided", needs)
    for state in ("committed", "propagating"):
        for interrupted in ("blocked_authority", "blocked_evidence", "deferred_budget", "failed"):
            found[state, interrupted] = Pair(
                "postcommit_interrupts", "decided", ("next_action",),
                _DECIDED_STAYS if state == "propagating" else None,
            )  # fmt: skip
    for interrupted in INTERRUPTED[:-1]:
        stale = interrupted == "stale"
        found[interrupted, "contained"] = Pair(
            "resume_targets", "undecided", ("containment", *(("new_plan",) if stale else ())),
            "each interrupted state but cancelled resumes; the source names the targets alone",
        )  # fmt: skip
        found[interrupted, "propagating"] = Pair(
            "resume_targets", "decided", ("containment",),
            "stale is no postcommit interrupt: a stale run gets here only when the change it named "
            "turns out to have been accepted" if stale else None,
        )  # fmt: skip
        found[interrupted, "cancelled"] = Pair(
            "precommit_interrupts", "undecided", ("next_action", "nothing_lost"),
            "an interrupted run before acceptance is still one at a precommit state: without this "
            "a repair whose own job has ended could never be handed to another",
        )  # fmt: skip
    return found


PAIRS: Final[Mapping[tuple[str | None, str], Pair]] = MappingProxyType(_pairs())


# How many transitions a run may still need after one to this state, so that a full history never
# leaves it without a way: an accepted change is recorded, propagated and completed; what was
# interrupted resumes and is completed, or is cancelled.
_STILL: Final[Mapping[str, int]] = MappingProxyType(
    dict.fromkeys(TERMINAL, 0) | {"propagating": 1, "committed": 2} | dict.fromkeys(
        (s for s in INTERRUPTED if s not in TERMINAL), 2)
)  # fmt: skip


def has_room(revision: int, to_state: str) -> bool:
    """Whether transition ``revision`` to this state leaves room for what may have to follow."""
    return revision + _STILL.get(to_state, 3) < HISTORY_MAX


def refusal(from_state: str | None, to_state: str) -> str:
    """Why a pair that is not in ``PAIRS`` is refused."""
    if to_state not in STATES or (from_state is not None and from_state not in STATES):
        return "repair_state_unknown"
    if from_state is None:
        return "repair_starts_requested"
    if from_state in TERMINAL:
        return "repair_is_over"
    if to_state in INTERRUPTED and from_state in ("committed", "propagating"):
        return "decided_repair_goes_on"
    if from_state in INTERRUPTED:
        return "repair_resumes_at_its_target"
    return "repair_state_skipped"


def pair_of(from_state: str | None, to_state: str) -> Pair | None:
    return PAIRS.get((from_state, to_state))


__all__ = [
    "INITIAL",
    "INTERRUPTED",
    "NORMAL",
    "PAIRS",
    "STATES",
    "TERMINAL",
    "Need",
    "Pair",
    "Phase",
    "has_room",
    "pair_of",
    "refusal",
]
