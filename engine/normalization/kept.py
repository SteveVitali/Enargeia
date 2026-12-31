"""The kept records of normalization runs: how a run is recorded as a preview or an execution, and
what of them a reader may be told now.

``RecordedAs`` is the kernel's ``Runs`` over the one store (``RunRecords``) in one mode. A preview
and an execution are two records: a preview is never found, replayed or served as the execution of
its effect, and an execution never stands in for a preview. One run ID names one request in a
tenant, so the two records of a run always answer the same request.

``KeptRuns`` judges every record again when it is read, because the use it ran under may have
ended since. The gate of current use is asked for every scope of the record's base. A run is told
only when the use of each of its records stands now:

* one that no longer stands, another tenant's run and one that never was give the same answer,
  ``absent``: nothing says that a withheld run exists, or how many do;
* an answer nobody can give is ``unavailable`` for the run, and marks a list as incomplete. It is
  never an empty list and never an ``absent`` run.

A list reads newest first and stops at ``LISTED_MAX`` runs the reader may see.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Final

from engine.canonical_commits import UseGate
from engine.evaluation_design import instant_of
from engine.semantic_rules import freeze

from .documents import check_result, instant, result_digest
from .ports import RunRecords
from .records import (
    Connection,
    Doc,
    KeptRun,
    ListedRun,
    Mode,
    NormalizationRefusal,
    RecordedRun,
    RunUse,
    asked,
    document,
    known,
    require,
    texts,
)

LISTED_MAX: Final = 1000
ABSENT: Final = "normalization_absent"
_UNKNOWN: Final = "run_records_unknown"
_USE_UNKNOWN: Final = "current_use_unknown"
_MODES: Final = ("preview", "execution")


def use_of(request: Doc) -> RunUse:
    """The use and the base ``request`` ran under."""
    return RunUse(
        request["execution_request"]["current_policy_binding"],
        tuple(cut["scope_id"] for cut in request["base_snapshot"]),
    )


@dataclass(frozen=True, slots=True)
class RecordedAs:
    """The kernel's ``Runs`` over ``records``, in one ``mode`` for one actor."""

    records: RunRecords
    mode: Mode
    actor_id: str
    clock: Callable[[Connection], datetime]

    def recorded(self, conn: Connection, tenant_id: str, effect_key: str) -> RecordedRun | None:
        return self.records.effect(conn, tenant_id, self.mode, effect_key)

    def record(self, conn: Connection, tenant_id: str, run: RecordedRun, request: Doc) -> None:
        for kept in _records(self.records, conn, tenant_id, request["run_id"]):
            require(kept.run.fingerprint == run.fingerprint, "conflict", "run_id_used", "/run_id")
        at = self.clock(conn)
        self.records.keep(
            conn, tenant_id, KeptRun(self.mode, run, freeze(request), self.actor_id, at)
        )


@dataclass(frozen=True, slots=True)
class Listing:
    """The IDs of the runs a reader may be told of now, the latest first; ``unknown``: the current
    use of some run could not be judged; ``more``: older runs the reader may see are not here."""

    run_ids: tuple[str, ...]
    unknown: bool
    more: bool


@dataclass(frozen=True, slots=True)
class KeptRuns:
    """The kept runs a reader may be told of now (module docstring)."""

    records: RunRecords
    use: UseGate | None

    def listing(self, conn: Connection, tenant_id: str, now: datetime) -> Listing:
        found = asked(lambda: self.records.listed(conn, tenant_id), _UNKNOWN)
        require(found is not None, "unavailable", _UNKNOWN)
        rows = asked(lambda: iter(found), _UNKNOWN)  # type: ignore[arg-type]
        shown: list[str] = []
        unknown = False
        while True:
            row = asked(lambda: next(rows, None), _UNKNOWN)
            if row is None:
                return Listing(tuple(shown), unknown, False)
            exact = type(row) is ListedRun and texts(row.run_id) and type(row.uses) is tuple
            require(exact and bool(row.uses), "unavailable", _UNKNOWN)
            standing = self._stands(row.uses, tenant_id, now)
            if standing is None:
                unknown = True
            elif standing:
                if len(shown) == LISTED_MAX:
                    return Listing(tuple(shown), unknown, True)
                shown.append(row.run_id)

    def read(
        self, conn: Connection, tenant_id: str, run_id: str, now: datetime
    ) -> tuple[KeptRun, ...]:
        """Every record of the run, in the order they were kept, each exactly as recorded."""
        kept = _records(self.records, conn, tenant_id, run_id)
        require(bool(kept), "absent", ABSENT)
        standing = self._stands([use_of(k.request) for k in kept], tenant_id, now)
        require(standing is not None, "unavailable", _USE_UNKNOWN)
        require(standing is True, "absent", ABSENT)
        return kept

    def _stands(self, uses: Sequence[RunUse], tenant_id: str, now: datetime) -> bool | None:
        """Whether every use stands now in every scope it read; ``None``: nobody can say."""
        known_all = True
        for use in uses:
            stands = self._use_stands(use, tenant_id, now)
            if stands is False:
                return False
            known_all = known_all and stands is True
        return True if known_all else None

    def _use_stands(self, use: Any, tenant_id: str, now: datetime) -> bool | None:
        """One use: ended by its own clock, refused by the gate, or unknown."""
        gate, answers = self.use, []
        try:
            binding = document(lambda: use.binding, _USE_UNKNOWN, "/")
            evaluation = binding["f1_evaluation"]
            ends = (evaluation["valid_until"], evaluation["request_scope"]["valid_until"])
            if any(instant_of(now) >= instant(t, "/") for t in ends if t is not None):
                return False
            if gate is None or not use.scope_ids:
                return None
            answers = [gate.judge(binding, scope, tenant_id, now) for scope in use.scope_ids]
        except Exception:  # whatever an owner raises, it did not say yes
            return None
        if any(answer is False for answer in answers):
            return False
        return True if all(answer is True for answer in answers) else None


def _records(
    records: RunRecords, conn: Connection, tenant_id: str, run_id: str
) -> tuple[KeptRun, ...]:
    """The store's records of one run, each checked to be exactly what was recorded."""
    found = known(lambda: records.run(conn, tenant_id, run_id), (tuple, list), _UNKNOWN, "/run_id")
    return tuple(_exact(kept, run_id) for kept in found)


def _exact(kept: Any, run_id: str) -> KeptRun:
    differs = "run_record_not_exact"
    require(type(kept) is KeptRun and type(kept.run) is RecordedRun, "unavailable", differs)
    run, at = kept.run, kept.recorded_at
    exact = (
        kept.mode in _MODES
        and texts(kept.actor_id, run.effect_key, run.fingerprint, run.result_digest)
        and type(at) is datetime
        and at.utcoffset() is not None
        and run.completed is True
    )
    require(exact, "unavailable", differs)
    request = document(lambda: kept.request, differs, "/")
    result = document(lambda: run.result, differs, "/")
    try:
        check_result(request, result)
        same = (
            request["run_id"] == run_id
            and request["request_fingerprint"] == run.fingerprint
            and request["execution_request"]["effect_key"] == run.effect_key
            and result_digest(result) == run.result_digest
        )
    except (NormalizationRefusal, KeyError, TypeError):
        same = False
    require(same, "unavailable", differs)
    whole = RecordedRun(run.effect_key, run.fingerprint, freeze(result), run.result_digest, True)
    return KeptRun(kept.mode, whole, freeze(request), kept.actor_id, at)
