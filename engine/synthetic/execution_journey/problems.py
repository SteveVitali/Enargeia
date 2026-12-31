"""How a journey factory reports: one problem record, one check's collector and the wrapper that
makes a body no check can read a problem, never an exception and never a pass."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final

# The exceptions a check (or an owner leg) raises on a body whose shape it cannot read.
UNEVALUABLE: Final = (KeyError, TypeError, IndexError, AttributeError, ValueError)
# RFC 3339 ``date-time`` in UTC with the ``Z`` designator (seconds required, fraction optional).
_UTC_INSTANT: Final = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z", re.ASCII)


@dataclass(frozen=True, slots=True)
class JourneyProblem:
    """``check`` names the rule (``inventory``, ``schema:<definition>``, ``owner:<owner>``,
    ``digest:<subject>``, ``join:<relation>``, ``clock:<rule>``, ``policy:<rule>``,
    ``reference:<kind>``, ...), ``pointer`` the RFC 6901 location in the journey and ``detail``
    what differs."""

    check: str
    pointer: str
    detail: str


class Checker:
    """Collects one check's problems."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.problems: list[JourneyProblem] = []

    def require(self, condition: bool, pointer: str, detail: str) -> None:
        if not condition:
            self.problems.append(JourneyProblem(self.name, pointer, detail))


def guarded(check: str, run: Callable[[], list[JourneyProblem]]) -> list[JourneyProblem]:
    """``run``'s problems; a body it cannot read is one ``unevaluable`` problem of ``check``."""
    try:
        return run()
    except UNEVALUABLE as exc:
        return [JourneyProblem(check, "", f"unevaluable: {type(exc).__name__}: {exc}")]


def utc_instant(text: object) -> datetime:
    """The instant a journey body states: strict RFC 3339 UTC (``...Z``), else ``ValueError``."""
    if type(text) is not str or not _UTC_INSTANT.fullmatch(text):
        raise ValueError(f"{text!r} is not an RFC 3339 UTC instant")
    return datetime.fromisoformat(text)


def run_checks[Selected](
    checks: Iterable[tuple[str, Callable[[Selected, Checker], None]]], selected: Selected
) -> list[JourneyProblem]:
    """Every named check over ``selected``, in order: what each reported before a body it could
    not read is kept, and that body is an ``unevaluable`` problem."""
    problems: list[JourneyProblem] = []
    for name, check in checks:
        checker = Checker(name)
        try:
            check(selected, checker)
        except UNEVALUABLE as exc:
            checker.require(False, "", f"unevaluable: {type(exc).__name__}: {exc}")
        problems += checker.problems
    return problems


def split_conflicts(
    refusals: Sequence[JourneyProblem], pinned: Sequence[JourneyProblem]
) -> tuple[list[JourneyProblem], list[JourneyProblem]]:
    """``(conflicts, problems)`` of what was refused: the pinned source conflicts found, in the
    order and as often as they were reported (a slice carrying another list never passes), and as
    problems every other refusal and every pinned one that no longer holds."""
    conflicts = [p for p in refusals if p in pinned]
    problems = [p for p in refusals if p not in pinned]
    problems += [
        JourneyProblem(p.check, p.pointer, f"pinned source conflict no longer holds: {p.detail}")
        for p in pinned
        if p not in refusals
    ]
    return conflicts, problems
