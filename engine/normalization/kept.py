"""The kept records of normalization runs: how a run is recorded as a preview or an execution, and
what of them a reader may be told now.

``RecordedAs`` is the kernel's ``Runs`` over the one store (``RunRecords``) in one mode. A preview
and an execution are two records: a preview is never found, replayed or served as the execution of
its effect, and an execution never stands in for a preview. One run ID names one request in a
tenant, so the two records of a run always answer the same request.

**Who may be told of a run** (ADR-281 §1). ``KeptRuns`` judges every record again whenever it is
read, by itself. A record stands when one of the uses under which exactly its effect was served
stands now: the request's own, or one of a later replay, which the kernel judged in full before
``RecordedAs.served`` kept it. A use stands when it is current in every scope of the base that the
run read (``current_use``): its own clock, its owner's answer, and that scope's stored policy epoch,
control and barrier in the reader's snapshot. An answer nobody can give is unknown, and what is
refused outweighs what is unknown.

It is judged twice. ``listing`` and ``read`` judge by the stored rows, in the read-only snapshot
the records come from. ``released`` judges what they found again once the answer is complete, by
the rows as they are then, the current witness and a fresh clock, in a transaction of its own.
The witness may wait for a row, so the clock that judges the uses is read after the last scope was
observed (ADR-283 §2).
Nothing of a listing or a read is given to anyone before that. It observes every scope of
everything found once, in the one ascending order in which every owner takes the scopes' rows,
before it judges any run: the landed witness locks the row (ADR-282 §2). Then:

* a run with an execution is told by it: not at all when the execution does not stand, whatever
  the preview says, because the run would look like one that was only previewed;
* one exact result, asked for by its digest, is told by its own record alone, also a preview whose
  run is not told (ADR-282 §1). Whoever shows it says that it may be one, in every case with the
  same words (ADR-283 §4);
* a preview that does not stand is left out of what is told of its run;
* a run that is not told gives the answer of one that never was, ``absent``: nothing says that it
  exists, or how many do;
* what nobody can judge is ``unavailable`` for the run and marks a list or a history as unknown.
  It is never an empty list and never an ``absent`` run.

A list looks at the latest ``LISTED_MAX`` runs of the tenant and at no other, told or not.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from itertools import islice
from typing import Any, Final

from engine.canonical_commits import UseGate
from engine.evaluation_design import instant_of
from engine.semantic_eligibility import ObservedControl, StoredControls
from engine.semantic_rules import freeze, plain

from .current_use import has_ended, require_permit, require_use
from .documents import check_result, result_digest
from .jobs import payload_of
from .ports import RunRecords
from .records import (
    RETRYABLE,
    Authority,
    Connection,
    Doc,
    KeptRun,
    ListedRecord,
    ListedRun,
    Mode,
    NormalizationRefusal,
    RecordedRun,
    asked,
    document,
    known,
    require,
    texts,
)

LISTED_MAX: Final = 1000
AUTHORITIES_MAX: Final = 32  # later uses of one record whose own end has not come
ABSENT: Final = "normalization_absent"
_UNKNOWN: Final = "run_records_unknown"
_USE_UNKNOWN: Final = "current_use_unknown"
_MODES: Final = ("preview", "execution")
Verdict = bool | None  # ``None``: nobody can say


def listed_record(kept: KeptRun) -> ListedRecord:
    """What a list needs of ``kept``."""
    own = kept.request["execution_request"]["current_policy_binding"]
    return ListedRecord(
        kept.mode,
        kept.run.result_digest,
        tuple(cut["scope_id"] for cut in kept.request["base_snapshot"]),
        (own, *(authority.binding for authority in kept.authorities)),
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
        at = self._now(conn)
        self.records.keep(
            conn, tenant_id, KeptRun(self.mode, run, freeze(request), self.actor_id, at)
        )

    def served(self, conn: Connection, tenant_id: str, request: Doc) -> None:
        """A record served under a use it does not name yet keeps that use too. Those whose
        own end has come stay with it and do not count. One that can keep no more is not served:
        its caller could not read what the receipt names."""
        found = _records(self.records, conn, tenant_id, request["run_id"])
        kept = next((k for k in found if k.mode == self.mode), None)
        if kept is None or kept.run.fingerprint != request["request_fingerprint"]:
            raise NormalizationRefusal("unavailable", _UNKNOWN)
        binding = request["execution_request"]["current_policy_binding"]
        if any(plain(binding) == plain(use) for use in listed_record(kept).uses):
            return
        now = self._now(conn)
        open_ones = [a for a in kept.authorities if not has_ended(a.binding, instant_of(now))]
        require(len(open_ones) < AUTHORITIES_MAX, "conflict", "run_authorities_exhausted")
        authority = Authority(freeze(binding), self.actor_id, now)
        self.records.authorize(conn, tenant_id, self.mode, kept.run.effect_key, authority)

    def _now(self, conn: Connection) -> datetime:
        now = self.clock(conn)
        require(_moment(now), "unavailable", "clock_unknown")
        return now


@dataclass(frozen=True, slots=True)
class Listing:
    """The IDs of the runs a reader may be told of now among the latest ``LISTED_MAX``, the latest
    first; ``unknown``: whether some run may be told could not be judged."""

    run_ids: tuple[str, ...]
    unknown: bool


@dataclass(frozen=True, slots=True)
class Told:
    """The records of one run a reader may be told of now, in the order they were kept, each
    exactly as recorded. ``unknown``: whether another may be told could not be judged. ``exact``:
    they were asked for by the digest of their result, and say nothing of the run beside it."""

    records: tuple[KeptRun, ...]
    unknown: bool
    exact: bool = False

    @property
    def shown(self) -> KeptRun:
        """The record that is told: the execution once there is one, else the preview."""
        return next((k for k in self.records if k.mode == "execution"), self.records[0])


@dataclass(frozen=True, slots=True)
class KeptRuns:
    """The kept runs a reader may be told of now (module docstring). ``controls`` is the landed
    reader of a scope's stored control; the reader's transaction may be read-only."""

    records: RunRecords
    use: UseGate | None
    controls: StoredControls

    def listing(
        self, conn: Connection, tenant_id: str, now: datetime, only: str | None = None
    ) -> Listing:
        """``only``: the run of this ID, or the one with a record whose result has this digest."""
        judge = _Judge(self, conn, tenant_id, now, False)
        found = asked(lambda: self.records.listed(conn, tenant_id), _UNKNOWN)
        require(found is not None, "unavailable", _UNKNOWN)
        told: list[str] = []
        unknown = False
        for row in asked(lambda: _latest(found), _UNKNOWN):  # type: ignore[arg-type]
            if not _listed_exactly(row):
                raise NormalizationRefusal("unavailable", _UNKNOWN)
            if only is None or row.run_id == only:
                verdict = judge.run(row.records)
            else:
                verdict = _any(judge.record(r) for r in row.records if r.result_digest == only)
            if verdict is None:
                unknown = True
            elif verdict:
                told.append(row.run_id)
        return Listing(tuple(told), unknown)

    def read(
        self, conn: Connection, tenant_id: str, run_id: str, now: datetime, only: str | None = None
    ) -> Told:
        """What may be told of the run, once it is ``released``. ``only``, unless it is the run's
        own ID: of its records those whose result has this digest, each for itself."""
        kept = _records(self.records, conn, tenant_id, run_id)
        exact = only is not None and only != run_id
        if exact:
            kept = tuple(k for k in kept if k.run.result_digest == only)
        return _told(_Judge(self, conn, tenant_id, now, False), kept, exact)

    def released(
        self, conn: Connection, tenant_id: str, found: Sequence[Told],
        clock: Callable[[Connection], datetime],
    ) -> tuple[tuple[Told | NormalizationRefusal, ...], datetime]:  # fmt: skip
        """What of each of ``found`` may be told now, or the refusal of one that may not, and the
        moment its uses were judged at. A deadlock or a serialization failure that a witness, a
        row or a gate raises stays itself: the caller judges all of it again."""
        scopes: dict[str, ObservedControl | None] = {}

        def judge() -> _Judge:
            return _Judge(self, conn, tenant_id, clock(conn), True, scopes)

        cuts = (cut for t in found for k in t.records for cut in k.request["base_snapshot"])
        for scope_id in sorted({cut["scope_id"] for cut in cuts}):
            judge().control(scope_id)
        last = judge()
        return tuple(_still(last, told) for told in found), last.now


def _told(judge: _Judge, kept: Sequence[KeptRun], exact: bool) -> Told:
    verdicts = [judge.record(listed_record(k)) for k in kept]
    execution = [v for k, v in zip(kept, verdicts, strict=True) if k.mode == "execution"]
    stands = _any(verdicts if exact else execution or verdicts)
    require(stands is not None, "unavailable", _USE_UNKNOWN)
    require(stands is True, "absent", ABSENT)
    told = tuple(k for k, verdict in zip(kept, verdicts, strict=True) if verdict is True)
    # two records with one result: either gives the whole of what was asked for
    return Told(told, None in verdicts and not exact, exact)


def _still(judge: _Judge, told: Told) -> Told | NormalizationRefusal:
    try:
        now = _told(judge, told.records, told.exact)
    except NormalizationRefusal as refusal:
        return refusal
    return replace(now, unknown=now.unknown or told.unknown)


@dataclass(frozen=True, slots=True)
class _Judge:
    """One pass of a reader's judgements, at one clock."""

    owners: KeptRuns
    conn: Connection
    tenant_id: str
    now: datetime
    witnessed: bool  # whether a scope's witness is asked too
    scopes: dict[str, ObservedControl | None] = field(default_factory=dict)

    def run(self, records: Sequence[ListedRecord]) -> Verdict:
        """By its execution once there is one, else by its preview."""
        execution = [r for r in records if r.mode == "execution"]
        return _any(map(self.record, execution or records))

    def record(self, record: ListedRecord) -> Verdict:
        """By any use it was served under, the latest first."""
        return _any(self._use(use, record.scope_ids) for use in reversed(record.uses))

    def _use(self, use: Any, scope_ids: tuple[str, ...]) -> Verdict:
        try:
            binding = document(lambda: use, _USE_UNKNOWN, "/")
            return _all([self._in_scope(binding, scope) for scope in scope_ids])
        except RETRYABLE:
            raise
        except Exception:  # whatever an owner raises, it did not say yes
            return None

    def _in_scope(self, binding: Doc, scope_id: str) -> Verdict:
        control = self.control(scope_id)
        if control is not None and control.barrier_installed:
            return False
        own = binding["f1_evaluation"]["policy_epoch"]
        moment = instant_of(self.now)
        try:
            # a use that ended or is refused does not stand, whether or not its scope can be read
            require_use(binding, own if control is None else control.policy_epoch, moment, moment)
            require_permit(self.owners.use, binding, scope_id, self.tenant_id, self.now)
        except NormalizationRefusal as refusal:
            return False if refusal.kind in ("forbidden", "stale") else None
        return True if control is not None and control.available else None

    def control(self, scope_id: str) -> ObservedControl | None:
        """The scope as it was first observed; ``None``: nobody could say."""
        if scope_id not in self.scopes:
            controls = self.owners.controls
            try:
                if self.witnessed:
                    seen = controls.observed(self.conn, self.tenant_id, scope_id, self.now)
                else:
                    seen = controls.stored(self.conn, scope_id)
            except RETRYABLE:
                raise
            except Exception:
                seen = None
            self.scopes[scope_id] = seen if type(seen) is ObservedControl else None
        return self.scopes[scope_id]


def _any(verdicts: Iterable[Verdict]) -> Verdict:
    """Whether one holds; asked only until one does."""
    unknown = False
    for verdict in verdicts:
        if verdict is True:
            return True
        unknown = unknown or verdict is None
    return None if unknown else False


def _all(verdicts: Sequence[Verdict]) -> Verdict:
    """Whether each holds; none at all says nothing."""
    if any(verdict is False for verdict in verdicts):
        return False
    return True if verdicts and all(verdict is True for verdict in verdicts) else None


def _latest(found: Iterable[ListedRun]) -> list[ListedRun]:
    return list(islice(found, LISTED_MAX))


def _moment(value: object) -> bool:
    return type(value) is datetime and value.utcoffset() is not None


def _listed_exactly(row: Any) -> bool:
    """A run ID and at most one record of each mode, each with the uses and scopes it needs."""
    if type(row) is not ListedRun or not texts(row.run_id) or type(row.records) is not tuple:
        return False
    for r in row.records:
        exact = type(r) is ListedRecord and type(r.scope_ids) is tuple and type(r.uses) is tuple
        if not exact or not texts(r.mode, r.result_digest, *r.scope_ids) or not r.uses:
            return False
    return _one_of_each([r.mode for r in row.records]) and bool(row.records)


def _one_of_each(modes: Sequence[str]) -> bool:
    return len(set(modes)) == len(modes) and set(modes) <= set(_MODES)


def _records(
    records: RunRecords, conn: Connection, tenant_id: str, run_id: str
) -> tuple[KeptRun, ...]:
    """The store's records of one run, each checked to be exactly what was recorded."""
    found = known(lambda: records.run(conn, tenant_id, run_id), (tuple, list), _UNKNOWN, "/run_id")
    exact = tuple(_exact(kept, run_id) for kept in found)
    require(_one_of_each([k.mode for k in exact]), "unavailable", "run_record_not_exact")
    return exact


def _exact(kept: Any, run_id: str) -> KeptRun:
    differs = "run_record_not_exact"
    require(type(kept) is KeptRun and type(kept.run) is RecordedRun, "unavailable", differs)
    run = kept.run
    exact = (
        texts(kept.mode, kept.actor_id, run.effect_key, run.fingerprint, run.result_digest)
        and kept.mode in _MODES
        and _moment(kept.recorded_at)
        and run.completed is True
        and type(kept.authorities) is tuple
        and all(
            type(a) is Authority and texts(a.actor_id) and _moment(a.at) for a in kept.authorities
        )
    )
    require(exact, "unavailable", differs)
    request = document(lambda: kept.request, differs, "/")
    result = document(lambda: run.result, differs, "/")
    uses = [document(lambda a=a: a.binding, differs, "/") for a in kept.authorities]  # type: ignore[misc]
    try:
        check_result(request, result)
        same_run = (
            request["run_id"] == run_id
            and payload_of(request)[1] == request["request_fingerprint"] == run.fingerprint
            and request["execution_request"]["effect_key"] == run.effect_key
            and result_digest(result) == run.result_digest
        )
    except (NormalizationRefusal, KeyError, TypeError):
        same_run = False
    require(same_run, "unavailable", differs)
    whole = RecordedRun(run.effect_key, run.fingerprint, freeze(result), run.result_digest, True)
    authorities = tuple(
        Authority(freeze(use), a.actor_id, a.at)
        for use, a in zip(uses, kept.authorities, strict=True)
    )
    return KeptRun(kept.mode, whole, freeze(request), kept.actor_id, kept.recorded_at, authorities)
