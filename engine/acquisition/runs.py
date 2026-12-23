"""Acquisition runs: immutable plans, every partition and attempt, durable evidence and exact
checkpoints (F2 §§4-5, C201 §§7.1-7.3; C201-UI09/UI11; REQ-ACQ-0001, REQ-P2-DISC-0006/0010).

``AcquisitionRuns.plan_run`` freezes a ``RunPlan`` of one exact, qualified stream version: the
capability the run acquires through (the first of ``RUN_CAPABILITIES`` the stream qualifies now),
one **required** ``PartitionPlan`` per pageable template of the stream's admitted route (an
``offset`` or ``cursor`` parameter pages; a parameterless template is one page, or byte-range
windows when the stream also qualifies ``range_resume``), the effective limits, the budget root,
the use review's exact evaluation (``PolicyBinding``) and the stream's accepted-native head the
run expects. Every partition stays in the manifest, whatever happens to it.

``run_step`` performs one job attempt under the kernel claim's fence: it reads pages through the
``Collector`` (each one a fresh egress plan, an origin token and SEC01's guards) **outside** the
lock and commits each read **under** it, atomically: the ``FetchAttempt``, the ``EvidenceObject``
(the bytes are kept privately; a duplicate fetch is a distinct observation even when its bytes
are stored once), the partition's counters and state and its next ``Checkpoint`` are written
together or not at all. A commit refuses a holder behind the run's fence (``stale_fence``: a
reclaimed holder never commits) or a cancellation generation that moved (cancel wins before the
commit). The step stops at the first of: its frozen reservation (pages), a cancelled run, a lost
claim, a refusal of current authority (the run is ``suspended``: no fallback route), a
``Retry-After`` (the partition's retry count is charged), the one origin budget refusing, or no
work left. A named boundary seam (``BOUNDARIES``) lets tests kill the process at each durable
boundary; a crash before ``commit`` loses only the read (refetched by the next attempt as a new
observation), never a counter or a checkpoint.

Each committed page is checked first: rows above the plan's ``json_page_rows`` bound quarantine
the partition with safe counts (never truncated); retained bytes above the plan's
``retained_bytes`` stop it ``partial``; a repeated cursor or a page that makes no progress while
the source says more is ``partial``; a response that departs from the checkpoint's validator,
coding, media type or cursor, or a byte-range window that is not exactly the ``206`` asked for
(a ``200`` is never concatenated) stops the partition before anything is committed.

When every required partition is ``validated`` the run is ``staged`` (acceptance into a native
head is the acceptance owner's, DISC03C); a required partition that failed, was quarantined or is
partial makes the run ``partial`` (or ``failed`` when none validated): it can never be narrowed
into a smaller success. ``coverage`` states what the run supports: an unknown denominator stays
unknown, and only a complete immutable or snapshot-proven frame supports
``not_observed_in_declared_view_only``; a complete mutable sweep supports only
``not_seen_during_sweep`` (C201 I10, EX2).

``resume`` continues an incomplete run only when every checkpoint binding holds (C201 I05; AC1);
a resumed mutable sweep records a widened observation interval and claims nothing it did before.
``retry`` gives a failed partition a bounded new attempt under the same effect identity, never
when an attempt's outcome is unknown. ``cancel`` moves the cancellation generation. Replay plans
and retention actions are immutable proposals (no network, no reconstruction, no deletion here).

In process (D-DISC03B-1): one lock, no database object, no grant.
"""

from __future__ import annotations

import secrets
import threading
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final, cast

from engine.codec import JsonValue, owner_digest
from engine.egress import EgressPlan
from engine.native_contracts import STREAM_KIND, ContractRecord, ContractRef, NativeContracts
from engine.use_policy import GateFailure, body_sha256, evaluate_use

from . import documents as docs
from .checkpoints import (
    Representation,
    binding_problems,
    content_total,
    cursor_reference,
    range_problems,
    representation_of,
    response_problems,
)
from .collector import Collector, FetchResult
from .records import AcquisitionRefusal, PageReader, PageReading, StepReport
from .vocabulary import (
    ATTEMPT_KIND,
    CURSOR_PARAMETERS,
    EVIDENCE_KIND,
    OFFSET_PARAMETERS,
    PAGES_PER_ATTEMPT,
    PARTITION_DONE,
    PARTITION_KIND,
    RUN_CAPABILITIES,
    RUN_KIND,
    RUN_TERMINAL,
    SCHEMA_OF,
)

BOUNDARIES: Final = ("before_fetch", "after_fetch", "inside_commit", "after_commit")
# A partition reason a retry may answer (a transient or budget stop); every other stop is final
# for the run (a quarantine, a changed representation or binding, a denial).
RETRYABLE: Final = frozenset(
    {
        "retry_after",
        "origin_budget_exhausted",
        "exchange",
        "status",
        "budget:request_seconds",
        "egress:request_time_spent",
    }
)


def _no_fault(boundary: str) -> None:
    """The shipped boundary seam: no fault (tests inject a crash at a named boundary)."""


def _ids(prefix: str) -> str:
    return f"{prefix}-{secrets.token_hex(12)}"


def plan_digest(run_id: str, plan: Mapping[str, Any]) -> str:
    """The ``logical-artifact/1`` identity of a run's immutable plan (the sole codec)."""
    record = {
        "artifact": {"kind": RUN_KIND, "id": run_id, "version": "1"},
        "schema_uri": SCHEMA_OF[RUN_KIND],
        "document": dict(plan),
    }
    return owner_digest("logical-artifact/1", cast(JsonValue, record)).hex


@dataclass
class _Partition:
    partition_id: str
    template: str
    mode: str  # "offset", "cursor", "single" or "range"
    parameter: str | None
    plan: dict[str, Any]
    first: str | None = None  # a cursor partition's first-page template
    required: bool = True
    state: str = "planned"
    reason: str | None = None
    pages: int = 0
    rows: int = 0
    wire: int = 0
    decoded: int = 0
    retained: int = 0
    requests: int = 0
    position: int = 0
    cursor: str | None = None
    cursors: set[str] = field(default_factory=set)
    kept: Representation | None = None
    checkpoints: list[dict[str, Any]] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    retries: int = 0

    def counters(self) -> dict[str, int]:
        return {
            "requests": self.requests,
            "wire_bytes": self.wire,
            "decoded_bytes": self.decoded,
            "retained_bytes": self.retained,
            "rows": self.rows,
            "pages": self.pages,
        }


@dataclass(frozen=True, slots=True)
class RunEvent:
    sequence: int
    at: datetime
    actor_id: str
    action: str
    command_id: str
    basis: tuple[Mapping[str, Any], ...] = ()


@dataclass(frozen=True, slots=True)
class Evidence:
    """One retained evidence object: its F2 document and its private bytes' digest."""

    evidence_id: str
    run_id: str
    tenant_id: str
    document: Mapping[str, Any] = field(repr=False)
    sha256: str
    captured_at: datetime


@dataclass(frozen=True, slots=True)
class Proposal:
    """An immutable replay-plan or retention-action proposal and what it was judged as."""

    proposal_id: str
    kind: str
    tenant_id: str
    targets: tuple[str, ...]
    body: Mapping[str, Any] = field(repr=False)
    state: str
    reasons: tuple[str, ...]
    recorded_at: datetime
    recorded_by: str
    command_id: str


@dataclass
class _Run:
    run_id: str
    realm: str
    tenant_id: str
    stream_id: str
    stream: dict[str, Any]
    stream_ref: ContractRef
    capability: str
    trigger: str
    schedule_id: str | None
    budget_root_id: str
    review_id: str
    plan: dict[str, Any]
    digest: str
    consistency: str
    limits: dict[str, int]
    partitions: dict[str, _Partition]
    created_at: datetime
    created_by: str
    command_id: str
    state: str = "planned"
    reason: str | None = None
    attempts: list[dict[str, Any]] = field(default_factory=list)
    events: list[RunEvent] = field(default_factory=list)
    generation: int = 0
    fence: int = 0
    holder: str | None = None
    open_attempts: set[str] = field(default_factory=set)
    jobs: dict[str, Mapping[str, int]] = field(default_factory=dict)
    widened: bool = False
    revision: int = 0


@dataclass(frozen=True, slots=True)
class RunView:
    """A frozen view of one run (deep copies of its documents)."""

    run_id: str
    realm: str
    tenant_id: str
    stream_id: str
    stream_ref: ContractRef
    capability: str
    trigger: str
    schedule_id: str | None
    budget_root_id: str
    plan: Mapping[str, Any] = field(repr=False)
    digest: str
    consistency: str
    state: str
    reason: str | None
    partitions: tuple[Mapping[str, Any], ...] = field(repr=False)
    partition_states: tuple[tuple[str, str, str | None], ...]
    attempts: tuple[Mapping[str, Any], ...] = field(repr=False)
    checkpoints: tuple[Mapping[str, Any], ...] = field(repr=False)
    events: tuple[RunEvent, ...]
    generation: int
    fence: int
    job_ids: tuple[str, ...]
    open_attempts: tuple[str, ...]
    widened: bool
    revision: int
    coverage: Mapping[str, Any] = field(repr=False)

    @property
    def etag(self) -> str:
        return f'"{self.digest[:32]}-{self.revision}"'

    def ref(self) -> tuple[str, str, str]:
        return (self.run_id, "1", self.digest)


def _thaw(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {k: _thaw(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [_thaw(v) for v in value]
    return value


class AcquisitionRuns:
    """The in-process registry and stepper of acquisition runs (module docstring)."""

    def __init__(
        self,
        contracts: NativeContracts,
        collector: Collector,
        reader: PageReader | None,
        boundary: Callable[[str], None] = _no_fault,
    ) -> None:
        self.contracts = contracts
        self.collector = collector
        self.reader = reader
        self._boundary = boundary
        self._lock = threading.RLock()
        self._runs: dict[tuple[str, str], _Run] = {}
        self._triggers: dict[tuple[str, str], str] = {}
        self._evidence: dict[tuple[str, str], Evidence] = {}
        self._blobs: dict[str, bytes] = {}
        self._proposals: dict[tuple[str, str], Proposal] = {}

    # --- planning ---------------------------------------------------------------------------

    def plan_run(
        self,
        realm: str,
        stream_id: str,
        *,
        tenant_id: str,
        budget_root_id: str,
        actor: str,
        command_id: str,
        now: datetime,
        trigger: str,
        schedule_id: str | None = None,
        expected: ContractRef | None = None,
    ) -> RunView:
        """Freeze a run of the stream's current version for ``trigger`` (a slot identity or a
        command); the same trigger returns the same run. ``AcquisitionRefusal`` when the
        stream is absent, retired, not the expected head, qualifies no run capability, or has
        no pageable template, or when its use review does not permit acquisition now."""
        with self._lock:
            known = self._triggers.get((realm, trigger))
            if known is not None:
                return self._view(self._runs[(realm, known)])
            record = self._stream(realm, stream_id, tenant_id)
            head = record.head
            if expected is not None and expected != head.ref:
                raise AcquisitionRefusal("conflict", "stream_not_head")
            capability, plan = self._capability(realm, stream_id, tenant_id, now, head.ref)
            document = head.body()
            evaluation = self._evaluation(realm, document, tenant_id, now)
            run_id = _ids("acquisition-run")
            effective = plan.effective
            limits = {
                "rows": effective.rows,
                "wire_bytes": effective.wire_bytes,
                "decoded_bytes": effective.decoded_bytes,
                "retained_bytes": effective.retained_bytes,
                "requests": None,
                "pages": None,
            }
            ranged = self._qualifies(realm, stream_id, "range_resume", tenant_id, now, head.ref)
            partitions = self._partitions(run_id, plan, ranged, evaluation, document)
            consistency = (
                "immutable_object"
                if ranged
                else ("source_snapshot_proven" if capability == "snapshot" else "mutable_sweep")
            )
            run_budget = docs.budget(
                effective.rows,
                effective.wire_bytes,
                effective.decoded_bytes,
                effective.retained_bytes,
                effective.request_seconds,
                effective.retries,
            )
            body = {
                "kind": RUN_KIND,
                "id": run_id,
                "version": "1",
                "parent_run_id": None,
                "replay_plan_id": None,
                "contract_ref": docs.version_ref(head.ref.document()),
                "frame": docs.frame(f"frame-{run_id}", document, list(partitions), consistency),
                "partition_refs": list(partitions),
                "created_at": docs.wire_time(now),
                "owner": tenant_id,
                "purpose": str(evaluation["request_scope"]["purpose"]),
                "execution_authority_ref": str(document["policy_evaluation"]["id"]),
                "policy_binding": evaluation["binding"],
                "budget": run_budget,
                "lease_key": f"acquisition-lease:{realm}/{stream_id}",
                "lease_fence": 0,
                "lease_expires_at": docs.wire_time(now),
                "expected_prior_head": None,
                "idempotency_key": f"{stream_id}/{document['source_epoch']}/{run_id}/acquire",
            }
            digest = plan_digest(run_id, body)
            run = _Run(
                run_id,
                realm,
                tenant_id,
                stream_id,
                document,
                head.ref,
                capability,
                trigger,
                schedule_id,
                budget_root_id,
                str(document["policy_evaluation"]["id"]),
                body,
                digest,
                consistency,
                cast(dict[str, int], limits),
                partitions,
                now,
                actor,
                command_id,
            )
            self._runs[(realm, run_id)] = run
            self._triggers[(realm, trigger)] = run_id
            self._event(run, now, actor, "plan", command_id)
            return self._view(run)

    def _stream(self, realm: str, stream_id: str, tenant_id: str) -> ContractRecord:
        record = self.contracts.record(realm, stream_id, tenant_id=tenant_id)
        if record is None or record.kind != STREAM_KIND:
            raise AcquisitionRefusal("absent", "stream_absent")
        if record.retired:
            raise AcquisitionRefusal("conflict", "stream_retired")
        return record

    def _qualifies(
        self,
        realm: str,
        stream_id: str,
        capability: str,
        tenant_id: str,
        now: datetime,
        expected: ContractRef,
    ) -> bool:
        try:
            self.collector.plan(realm, stream_id, capability, now, tenant_id, expected)
        except AcquisitionRefusal:
            return False
        return True

    def _capability(
        self, realm: str, stream_id: str, tenant_id: str, now: datetime, expected: ContractRef
    ) -> tuple[str, EgressPlan]:
        first: AcquisitionRefusal | None = None
        for capability in RUN_CAPABILITIES:
            try:
                plan = self.collector.plan(realm, stream_id, capability, now, tenant_id, expected)
            except AcquisitionRefusal as refusal:
                if refusal.kind == "unavailable":
                    raise
                first = first or refusal
                continue
            return capability, plan
        raise AcquisitionRefusal("invalid", f"stream_not_qualified:{first.code if first else ''}")

    def _evaluation(
        self, realm: str, stream: Mapping[str, Any], tenant_id: str, now: datetime
    ) -> dict[str, Any]:
        """The use review's exact request judged now by the one evaluator, as an F2
        ``PolicyBinding`` (a non-permit or unknown authority refuses the act)."""
        desk = self.contracts.desk
        review = desk.review(realm, str(stream["policy_evaluation"]["id"]))
        if review is None or review.tenant_id != tenant_id:
            raise AcquisitionRefusal("invalid", "policy_evaluation_unknown")
        outcome = evaluate_use(review.request, desk.policy, desk.control, now)
        if isinstance(outcome, GateFailure):
            raise AcquisitionRefusal("unavailable", "policy_service_unavailable")
        if outcome.result != "permit":
            raise AcquisitionRefusal("forbidden", f"use_{outcome.result}")
        record = outcome.to_json()
        binding = docs.policy_binding(record, stream["retention_ref"], body_sha256(record))
        return {"binding": binding, "request_scope": record["request_scope"]}

    def _partitions(
        self,
        run_id: str,
        plan: EgressPlan,
        ranged: bool,
        evaluation: Mapping[str, Any],
        stream: Mapping[str, Any],
    ) -> dict[str, _Partition]:
        effective = plan.effective
        found: dict[str, _Partition] = {}
        # A cursor template pages from the parameterless template of the same path (its first
        # page), which is then no partition of its own.
        firsts = {t.path: t.name for t in plan.templates if not t.parameters}
        cursored = {t.path for t in plan.templates
                    if t.parameters and set(t.parameters) <= CURSOR_PARAMETERS}  # fmt: skip
        for template in plan.templates:
            names = set(template.parameters)
            first = None
            if names and names <= OFFSET_PARAMETERS:
                mode, parameter = "offset", next(iter(names))
            elif names and names <= CURSOR_PARAMETERS:
                if template.path not in firsts:
                    continue  # no first page: the cursor template cannot start a partition
                mode, parameter, first = "cursor", next(iter(names)), firsts[template.path]
            elif not names and template.path not in cursored:
                mode, parameter = ("range" if ranged else "single"), None
            else:
                continue  # a template with any other parameter is not a refresh partition
            partition_id = f"{run_id}/partition-{len(found) + 1}"
            body = {
                "kind": PARTITION_KIND,
                "id": partition_id,
                "run_id": run_id,
                "required": True,
                "method": "GET",
                "resource_url": f"template:{template.name}",
                "query_parameters": [],
                "auth_mechanism": "none",
                "body_ref": None,
                "filter_expression": None,
                "sort_fields": [],
                "limit": None,
                "offset": 0 if mode == "offset" else None,
                "cursor_before": None,
                "boundary_lower": None,
                "boundary_upper": None,
                "expected_rows": docs.counter(None, "rows", "source declares no count"),
                "budget": docs.budget(
                    effective.rows,
                    effective.wire_bytes,
                    effective.decoded_bytes,
                    effective.retained_bytes,
                    effective.request_seconds,
                    effective.retries,
                ),
                "policy_binding": evaluation["binding"],
            }
            found[partition_id] = _Partition(
                partition_id, template.name, mode, parameter, body, first=first
            )
        if not found:
            raise AcquisitionRefusal("invalid", "no_pageable_template")
        return found

    # --- the kernel job's view --------------------------------------------------------------

    def register_job(self, realm: str, run_id: str, job_id: str) -> Mapping[str, int]:
        """Freeze the worst-case usage of the run's next attempt (``job_id``): this many pages at
        the plan's byte and row bounds; it never grows for that job (frozen per job)."""
        with self._lock:
            run = self._runs[(realm, run_id)]
            frozen = run.jobs.get(job_id)
            if frozen is None:
                pages = PAGES_PER_ATTEMPT
                frozen = {
                    "requests": pages,
                    "input_bytes": pages * run.limits["wire_bytes"],
                    "decoded_bytes": pages * run.limits["decoded_bytes"],
                    "records": pages * run.limits["rows"],
                }
                run.jobs[job_id] = frozen
            return dict(frozen)

    def reservation(self, realm: str, run_id: str, job_id: str) -> Mapping[str, int] | None:
        with self._lock:
            run = self._runs.get((realm, run_id))
            return None if run is None else run.jobs.get(job_id)

    # --- stepping ---------------------------------------------------------------------------

    def run_step(
        self,
        realm: str,
        run_id: str,
        holder: str,
        fence: int,
        clock: Callable[[], datetime],
        heartbeat: Callable[[], datetime],
        *,
        reservation: Mapping[str, int],
    ) -> StepReport:
        """One attempt under ``(holder, fence)`` (module docstring). Only a claim behind the
        run's fence at the start raises ``stale_fence``; every later end reports the usage."""
        usage = {"requests": 0, "input_bytes": 0, "decoded_bytes": 0, "records": 0}
        committed = False
        with self._lock:
            run = self._runs.get((realm, run_id))
            if run is None:
                raise AcquisitionRefusal("absent", "run_absent")
            if fence < run.fence or (fence == run.fence and run.holder not in (None, holder)):
                raise AcquisitionRefusal("conflict", "stale_fence")
            run.fence, run.holder = fence, holder
            if run.state in RUN_TERMINAL or run.state == "staged":
                return StepReport(usage, False, run.state)
            if run.state == "planned":
                self._set(run, "leased")
            generation = run.generation
        pages = 0
        limit = int(reservation.get("requests", 0))
        while True:
            with self._lock:
                if (fence, holder) != (run.fence, run.holder):
                    return StepReport(usage, committed, "stale_fence")
                if run.generation != generation:
                    return StepReport(usage, committed, "cancelled")
                partition = next(
                    (p for p in run.partitions.values() if p.state not in PARTITION_DONE), None
                )
                if partition is None:
                    self._finish(run, clock())
                    return StepReport(usage, committed, "no_work")
                if pages >= limit:
                    return StepReport(usage, committed, "reservation")
                request = self._next_request(run, partition)
                self._set(run, "fetching")
            now = clock()
            self._boundary("before_fetch")
            try:
                result = self.collector.fetch(
                    realm,
                    run.tenant_id,
                    run.stream_id,
                    run.capability,
                    run.stream_ref,
                    request["template"],
                    request["params"],
                    request["headers"],
                    _retries(run, partition),
                    now,
                )
            except AcquisitionRefusal as refusal:
                with self._lock:
                    if refusal.kind == "unavailable":
                        return StepReport(usage, committed, refusal.code)
                    if refusal.code == "origin_budget_exhausted":
                        return StepReport(usage, committed, refusal.code)
                    # Current authority no longer admits the act: the run stops, no fallback.
                    if (fence, holder) == (run.fence, run.holder):
                        run.reason = refusal.code
                        self._set(run, "suspended")
                        self._event(
                            run,
                            now,
                            "acquisition runs",
                            f"suspended:{refusal.code}",
                            f"step:{holder}:{fence}",
                        )
                        committed = True
                    return StepReport(usage, committed, refusal.code)
            pages += 1
            usage["requests"] += 1
            usage["input_bytes"] += result.wire_bytes
            usage["decoded_bytes"] += result.decoded_bytes
            self._boundary("after_fetch")
            with self._lock:
                if (fence, holder) != (run.fence, run.holder):
                    return StepReport(usage, committed, "stale_fence")
                if run.generation != generation:
                    return StepReport(usage, committed, "cancelled")
                outcome = self._commit(run, partition, request, result, now, fence)
                committed = True
                usage["records"] += outcome
            self._boundary("after_commit")
            heartbeat()
            if result.outcome == "retry_after":
                return StepReport(usage, committed, "retry_after")

    def _next_request(self, run: _Run, partition: _Partition) -> dict[str, Any]:
        params: dict[str, object] = {}
        headers: tuple[tuple[str, str], ...] = ()
        template = partition.template
        if partition.mode == "offset" and partition.parameter is not None:
            params[partition.parameter] = partition.position
        elif partition.mode == "cursor" and partition.parameter is not None:
            if partition.cursor is None:
                template = partition.first or template
            else:
                params[partition.parameter] = partition.cursor
        elif partition.mode == "range":
            window = min(run.limits["wire_bytes"], run.limits["decoded_bytes"])
            start = partition.position
            headers = (("Range", f"bytes={start}-{start + window - 1}"),)
            if partition.kept is not None and partition.kept.validator is not None:
                headers += (("If-Range", partition.kept.validator),)
        return {
            "template": template,
            "params": params,
            "headers": headers,
            "cursor": partition.cursor,
        }

    def _commit(
        self,
        run: _Run,
        partition: _Partition,
        request: Mapping[str, Any],
        result: FetchResult,
        now: datetime,
        fence: int,
    ) -> int:
        """Commit one read atomically (module docstring); returns the rows it counted."""
        attempt_id = _ids("fetch-attempt")
        status, reason, rows = "received", None, 0
        reading: PageReading | None = None
        seen: Representation | None = None
        body = result.body
        ranged_status = (
            partition.mode == "range"
            and result.status is not None
            and 200 <= result.status <= 299
            and result.status != 206
        )
        if ranged_status:
            # A range window not answered 206 is never read on (EX3): whatever its body.
            status = "quarantined"
            reason = range_problems(result.status or 0, result.headers, 0, 0, None)[0]
        elif result.outcome == "body" and body is not None:
            total = content_total(result.headers) if partition.mode == "range" else None
            kept_total = None if partition.kept is None else partition.kept.total
            seen = representation_of(result.headers, total or kept_total)
            problems: tuple[str, ...] = ()
            if partition.mode == "range":
                window = min(run.limits["wire_bytes"], run.limits["decoded_bytes"])
                problems = range_problems(
                    result.status or 0,
                    result.headers,
                    partition.position,
                    partition.position + window - 1,
                    None if partition.kept is None else partition.kept.total,
                )
                if (
                    partition.kept is not None
                    and partition.kept.validator is not None
                    and (seen.validator != partition.kept.validator)
                ):
                    problems = ("validator_changed", *problems)
                if seen.validator is None:
                    problems = ("validator_absent", *problems)
            else:
                try:
                    if self.reader is None:
                        raise AcquisitionRefusal("unavailable", "page_reader_unavailable")
                    reading = self.reader.read(body, seen.media_type, seen.encoding)
                except AcquisitionRefusal:
                    problems = ("page_reader_unavailable",)
                except Exception:  # an unreadable page is quarantined, never guessed
                    problems = ("page_unreadable",)
                if reading is not None:
                    problems = response_problems(
                        partition.kept if partition.pages else None,
                        seen,
                        requested_cursor=request["cursor"],
                        echoed_cursor=reading.echoed_cursor,
                    )
            if problems:
                status, reason = "quarantined", problems[0]
            elif reading is not None and reading.rows > run.limits["rows"]:
                status, reason = "quarantined", "page_rows_exceeded"
            elif partition.retained + len(body) > run.limits["retained_bytes"]:
                status, reason = "partial", "retained_bytes_exceeded"
            elif reading is not None:
                rows = reading.rows
        else:
            status = {
                "stopped": "failed",
                "retry_after": "failed",
                "failed": "failed",
                "budget": "partial",
                "refused_body": "quarantined",
                "quarantined": "quarantined",
            }[result.outcome]
            reason = result.reason
        self._boundary("inside_commit")
        # Everything below is applied together (nothing above changed recorded state).
        evidence_ids: list[str] = []
        if status == "received" and body is not None:
            evidence = self._evidence_object(run, attempt_id, body, result, now)
            evidence_ids.append(evidence.evidence_id)
        attempt = self._attempt(
            run, partition, attempt_id, result, status, reason, now, evidence_ids, rows
        )
        run.attempts.append(attempt)
        partition.requests += 1
        partition.wire += result.wire_bytes
        partition.decoded += result.decoded_bytes
        if status != "received":
            if result.outcome == "retry_after":
                partition.retries += 1
                partition.reason = "retry_after"
            else:
                partition.state, partition.reason = status, reason
            self._event(
                run,
                now,
                "acquisition runs",
                f"partition {partition.state}:{reason}",
                f"commit:{attempt_id}",
            )
            self._after_partition(run, now)
            return 0
        if body is None or seen is None:  # a received read always has its body and representation
            raise AcquisitionRefusal("invalid", "received_without_body")
        partition.pages += 1
        partition.retained += len(body)
        partition.evidence += evidence_ids
        partition.rows += rows
        partition.kept = (
            seen
            if partition.kept is None
            else Representation(
                partition.kept.validator or seen.validator,
                seen.media_type,
                seen.encoding,
                seen.total if seen.total is not None else partition.kept.total,
            )
        )
        done = self._advance(partition, reading, len(body))
        if partition.state == "planned":
            partition.state = "requesting"
        if done is not None:
            partition.state, partition.reason = done
        self._checkpoint(run, partition, attempt_id, now, fence)
        if done is not None:
            self._event(
                run, now, "acquisition runs", f"partition {partition.state}", f"commit:{attempt_id}"
            )
        self._after_partition(run, now)
        return rows

    def _advance(
        self, partition: _Partition, reading: PageReading | None, size: int
    ) -> tuple[str, str | None] | None:
        """Move the partition past the committed page; its final state when it ends."""
        if partition.mode == "range":
            partition.position += size
            total = partition.kept.total if partition.kept is not None else None
            if total is not None and partition.position >= total:
                return ("validated", None)
            return None
        if partition.mode == "single":
            return ("validated", None)
        if reading is None:  # a paged page is committed only with its reading
            return ("quarantined", "page_unreadable")
        if partition.mode == "offset":
            partition.position += reading.rows
            if reading.rows == 0 and reading.more is True:
                return ("partial", "zero_progress")
            if reading.more is False or (reading.more is None and reading.rows == 0):
                return ("validated", None)
            return None
        following = reading.next_cursor
        if following is None:
            if reading.more is True:
                return ("partial", "cursor_missing")
            return ("validated", None)
        if following in partition.cursors or following == partition.cursor:
            return ("partial", "cursor_repeated")
        if partition.cursor is not None:
            partition.cursors.add(partition.cursor)
        partition.cursor = following
        return None

    def _after_partition(self, run: _Run, now: datetime) -> None:
        if all(p.state in PARTITION_DONE for p in run.partitions.values()):
            self._finish(run, now)

    def _finish(self, run: _Run, now: datetime) -> None:
        if run.state in RUN_TERMINAL or run.state == "staged":
            return
        states = [p.state for p in run.partitions.values() if p.required]
        if all(s == "validated" for s in states):
            self._set(run, "staged")
        elif any(s == "validated" for s in states):
            self._set(run, "partial")
        else:
            self._set(run, "failed")
        self._event(run, now, "acquisition runs", f"run {run.state}", f"finish:{run.run_id}")

    def _evidence_object(
        self, run: _Run, attempt_id: str, body: bytes, result: FetchResult, now: datetime
    ) -> Evidence:
        evidence_id = _ids("evidence")
        sha = docs.sha256_hex(body)
        self._blobs.setdefault(sha, body)  # bytes deduplicated; observations never
        media = dict(result.headers).get("content-type")
        document = {
            "kind": EVIDENCE_KIND,
            "id": evidence_id,
            "attempt_refs": [attempt_id],
            "capture_class": "original_response_bytes",
            "private_storage_ref": f"in-process:{sha}",
            "access_class": "tenant-private",
            "availability": "available",
            "byte_size": docs.counter(len(body), "bytes", "retained decoded body"),
            "hash_algorithm": "sha256",
            "hash_value": sha,
            "hash_scope": "original_bytes",
            "hash_clock": docs.clock(now, "hash computed"),
            "capture_write_clock": docs.clock(now, "capture written"),
            "media_type": media or "application/octet-stream",
            "encoding": dict(result.headers).get("content-encoding"),
            "archive_member_ref": None,
            "source_locator_ref": f"request:{result.request_digest}",
            "transform_ref": None,
            "omitted_field_selectors": [],
            "retention_ref": docs.version_ref(run.stream["retention_ref"]),
            "policy_binding": run.plan["policy_binding"],
            "replay_level": "original_bytes",
            "limits": [],
        }
        evidence = Evidence(evidence_id, run.run_id, run.tenant_id, document, sha, now)
        self._evidence[(run.realm, evidence_id)] = evidence
        return evidence

    def _attempt(
        self,
        run: _Run,
        partition: _Partition,
        attempt_id: str,
        result: FetchResult,
        status: str,
        reason: str | None,
        now: datetime,
        evidence_ids: list[str],
        rows: int,
    ) -> dict[str, Any]:
        prior = [a for a in run.attempts if a["partition_id"] == partition.partition_id]
        headers = result.headers
        return {
            "kind": ATTEMPT_KIND,
            "id": attempt_id,
            "run_id": run.run_id,
            "partition_id": partition.partition_id,
            "attempt_number": len(prior) + 1,
            "prior_attempt_id": prior[-1]["id"] if prior else None,
            "request_fingerprint": result.request_digest,
            "actual_url_ref": f"request:{result.request_digest}",
            "actual_method": "GET",
            "actual_query_ref": f"request:{result.request_digest}",
            "auth_mechanism": "none",
            "request_clock": docs.clock(now, "request sent"),
            "receipt_clock": docs.clock(
                now if result.status is not None else None, "response received", "no response"
            ),
            "status": status,
            "http_status": result.status,
            "media_type": dict(headers).get("content-type"),
            "encoding": dict(headers).get("content-encoding"),
            "relevant_headers_ref": (
                None if not headers else f"headers:{docs.text_digest(repr(headers))}"
            ),
            "redirect_chain_refs": list(result.redirect_chain),
            "payload_validation": "passed"
            if status == "received"
            else ("failed" if status == "quarantined" else "unknown"),
            "error_code": reason,
            "safe_error_detail": None,
            "bytes_application": docs.counter(result.decoded_bytes, "bytes", "decoded body"),
            "bytes_wire": docs.counter(result.wire_bytes, "bytes", "wire body"),
            "rows_parsed": (
                docs.counter(rows, "rows", "page reader")
                if status == "received"
                else docs.counter(None, "rows", "page not read")
            ),
            "rows_selected": docs.counter(None, "rows", "selection is the parser owner's"),
            "omitted_fields_count": docs.counter(None, "fields", "projection is the parser's"),
            "elapsed_seconds": docs.duration(result.elapsed_seconds),
            "budget_remaining_ref": f"budget-root:{run.budget_root_id}",
            "evidence_object_refs": evidence_ids,
            "policy_binding": run.plan["policy_binding"],
        }

    def _checkpoint(
        self, run: _Run, partition: _Partition, attempt_id: str, now: datetime, fence: int
    ) -> None:
        kept = partition.kept
        validator = None
        if kept is not None and kept.validator is not None:
            validator = docs.evidence_ref("source_observation", attempt_id)
        cursor = (
            None
            if partition.cursor is None
            else docs.evidence_ref("evidence_object", cursor_reference(partition.cursor))
        )
        unit = (
            f"bytes:{partition.position}"
            if partition.mode == "range"
            else (f"page:{partition.pages}")
        )
        document = docs.checkpoint(
            checkpoint_id=_ids("checkpoint"),
            recorded_at=now,
            retention=run.stream["retention_ref"],
            inputs=[docs.evidence_ref("source_observation", attempt_id)],
            run_id=run.run_id,
            partition_id=partition.partition_id,
            plan_digest=run.digest,
            stream=run.stream,
            consistency=run.consistency,
            validator_ref=validator,
            variant_hex=None if kept is None else kept.variant,
            last_durable_unit=unit,
            cursor_ref=cursor,
            evidence_refs=[docs.evidence_ref("evidence_object", e) for e in partition.evidence],
            counters=partition.counters(),
            limits=run.limits,
            budget_root_id=run.budget_root_id,
            cancellation_generation=run.generation,
            lease_fence=fence,
        )
        partition.checkpoints.append(document)
        run.revision += 1

    # --- controls ---------------------------------------------------------------------------

    def cancel(
        self,
        realm: str,
        run_id: str,
        target: tuple[str, str, str],
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str,
        basis: tuple[Mapping[str, Any], ...] = (),
    ) -> RunView:
        """Cancel the run: the generation moves first, so a running step's next commit is
        refused (cancel wins before commit); every unfinished partition stays listed,
        ``cancelled``. A finished run cannot be cancelled (``run_finished``)."""
        with self._lock:
            run = self._owned(realm, run_id, tenant_id, target)
            if run.state in RUN_TERMINAL or run.state == "staged":
                raise AcquisitionRefusal("conflict", "run_finished")
            run.generation += 1
            for partition in run.partitions.values():
                if partition.state not in PARTITION_DONE:
                    partition.state, partition.reason = "cancelled", "cancelled"
            run.reason = "cancelled"
            self._set(run, "cancelled")
            self._event(run, now, actor, "cancel", command_id, basis)
            return self._view(run)

    def resume(
        self,
        realm: str,
        run_id: str,
        target: tuple[str, str, str],
        checkpoint_id: str | None,
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str,
        basis: tuple[Mapping[str, Any], ...] = (),
    ) -> RunView:
        """Admit the continuation of an incomplete run from its checkpoints (module
        docstring); refused with the first binding that no longer holds."""
        with self._lock:
            run = self._owned(realm, run_id, tenant_id, target)
            suspended = run.state == "suspended"
            if (run.state in RUN_TERMINAL and not suspended) or run.state == "staged":
                raise AcquisitionRefusal("conflict", "run_finished")
            if run.open_attempts:
                raise AcquisitionRefusal("conflict", "outcome_unknown")
            record = self._stream(realm, run.stream_id, tenant_id)
            current = record.head.body()
            latest = {
                c["envelope"]["id"] for p in run.partitions.values() for c in p.checkpoints[-1:]
            }
            if checkpoint_id is not None and checkpoint_id not in latest:
                raise AcquisitionRefusal("conflict", "checkpoint_not_latest")
            for partition in run.partitions.values():
                if partition.state in PARTITION_DONE or not partition.checkpoints:
                    continue
                problems = binding_problems(
                    partition.checkpoints[-1],
                    {
                        "plan_digest": docs.digest(run.digest, "manifest"),
                        "stream_ref": current["ref"],
                        "source_epoch": current["source_epoch"],
                        "connector_ref": current["connector_ref"],
                        "parser_ref": current["parser_ref"],
                        "projection_ref": current["projection_ref"],
                        "budget_root_id": run.budget_root_id,
                        "cancellation_generation": run.generation,
                        "cursor": partition.cursor,
                    },
                )
                if problems:
                    raise AcquisitionRefusal("conflict", problems[0])
            if suspended:
                # A suspended run continues only once current authority admits the act again.
                if not self._qualifies(
                    realm, run.stream_id, run.capability, tenant_id, now, run.stream_ref
                ):
                    raise AcquisitionRefusal("forbidden", "authority_not_restored")
                run.reason = None
                self._set(run, "fetching")
            if run.consistency == "mutable_sweep":
                run.widened = True  # a resumed sweep widens its interval and claims nothing
            self._event(run, now, actor, "resume", command_id, basis)
            run.revision += 1
            return self._view(run)

    def retry(
        self,
        realm: str,
        run_id: str,
        target: tuple[str, str, str],
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str,
        basis: tuple[Mapping[str, Any], ...] = (),
    ) -> RunView:
        """Reopen every failed required partition whose reason a retry may answer, from its
        last checkpoint, under the run's same effect identity, or continue a partition left open
        by a ``Retry-After`` (refused when any attempt's outcome is unknown, a partition's stop
        is final, its retries are spent, or nothing waits for a retry)."""
        with self._lock:
            run = self._owned(realm, run_id, tenant_id, target)
            if run.open_attempts:
                raise AcquisitionRefusal("conflict", "outcome_unknown")
            if run.state not in ("partial", "failed", "fetching", "leased"):
                raise AcquisitionRefusal("conflict", f"run_{run.state}")
            reopened = []
            waiting = False  # a partition still open after a Retry-After
            for partition in run.partitions.values():
                if partition.state in ("planned", "requesting"):
                    waiting = waiting or partition.reason == "retry_after"
                    continue
                if partition.state == "validated":
                    continue
                if not _retryable(partition.reason):
                    raise AcquisitionRefusal("conflict", "incompatible_checkpoint")
                if _retries(run, partition) <= 0:
                    raise AcquisitionRefusal("exhausted", "retries_exhausted")
                reopened.append(partition)
            if not reopened and not waiting:
                raise AcquisitionRefusal("conflict", "nothing_to_retry")
            for partition in reopened:
                partition.retries += 1
                partition.state = "requesting" if partition.pages else "planned"
                partition.reason = None
            if run.state in ("partial", "failed"):
                self._set(run, "fetching")
            self._event(run, now, actor, "retry", command_id, basis)
            return self._view(run)

    def mark_open(self, realm: str, run_id: str, attempt: str, open_: bool) -> None:
        """Record that a kernel attempt of the run is held with an unknown outcome (a
        reconciliation hold) or settled; a retry or resume waits until none is open."""
        with self._lock:
            run = self._runs.get((realm, run_id))
            if run is not None:
                (run.open_attempts.add if open_ else run.open_attempts.discard)(attempt)

    # --- evidence, replay and retention -----------------------------------------------------

    def evidence(self, realm: str, evidence_id: str, *, tenant_id: str) -> Evidence | None:
        with self._lock:
            found = self._evidence.get((realm, evidence_id))
            return found if found is not None and found.tenant_id == tenant_id else None

    def evidence_list(self, realm: str, *, tenant_id: str) -> tuple[Evidence, ...]:
        with self._lock:
            return tuple(
                e for (r, _), e in self._evidence.items() if r == realm and e.tenant_id == tenant_id
            )

    def retained_bytes(self, evidence: Evidence) -> bytes | None:
        """The evidence object's retained bytes (``None``: not retained)."""
        with self._lock:
            return self._blobs.get(evidence.sha256)

    def availability(self, realm: str, evidence_id: str, *, tenant_id: str) -> dict[str, Any]:
        """The F2 ``TemporalAvailability`` of one evidence object's run: discrete captures."""
        with self._lock:
            found = self.evidence(realm, evidence_id, tenant_id=tenant_id)
            if found is None:
                raise AcquisitionRefusal("absent", "evidence_absent")
            same = [e for e in self._evidence.values() if e.run_id == found.run_id]
            kept = [e for e in same if e.sha256 in self._blobs]
            times = sorted(e.captured_at for e in kept)
            return docs.availability(
                times[0] if times else None,
                times[-1] if times else None,
                "discrete_observations_only" if kept else "unavailable",
                f"run {found.run_id}",
                [e.evidence_id for e in kept],
                "original_bytes" if kept else "unavailable",
                ["captures are discrete observations; nothing between them is claimed"],
            )

    def propose(
        self,
        realm: str,
        kind: str,
        body: Mapping[str, Any],
        targets: tuple[str, ...],
        actor: str,
        command_id: str,
        now: datetime,
        *,
        tenant_id: str,
    ) -> Proposal:
        """Append an immutable replay-plan or retention-action proposal naming exact evidence
        objects of the tenant. A replay whose evidence is no longer retained is recorded
        ``unavailable`` (nothing is reconstructed); a proposal never fetches, parses or
        deletes anything."""
        with self._lock:
            reasons: list[str] = []
            for target in targets:
                found = self.evidence(realm, target, tenant_id=tenant_id)
                if found is None:
                    raise AcquisitionRefusal("absent", "evidence_absent")
                if found.sha256 not in self._blobs:
                    reasons.append(f"not_retained:{target}")
            state = "unavailable" if reasons else "requested"
            proposal = Proposal(
                _ids(kind.lower()),
                kind,
                tenant_id,
                tuple(targets),
                _thaw(body),
                state,
                tuple(reasons),
                now,
                actor,
                command_id,
            )
            self._proposals[(realm, proposal.proposal_id)] = proposal
            return proposal

    def proposals(self, realm: str, evidence_id: str, *, tenant_id: str) -> tuple[Proposal, ...]:
        """The tenant's proposals naming one evidence object, in recording order."""
        with self._lock:
            return tuple(
                p
                for (r, _), p in self._proposals.items()
                if r == realm and p.tenant_id == tenant_id and evidence_id in p.targets
            )

    # --- reads ------------------------------------------------------------------------------

    def run(self, realm: str, run_id: str, *, tenant_id: str) -> RunView | None:
        with self._lock:
            found = self._runs.get((realm, run_id))
            if found is None or found.tenant_id != tenant_id:
                return None
            return self._view(found)

    def runs(self, realm: str, *, tenant_id: str) -> tuple[RunView, ...]:
        with self._lock:
            return tuple(
                self._view(r)
                for (rr, _), r in self._runs.items()
                if rr == realm and r.tenant_id == tenant_id
            )

    def view_of(self, realm: str, run_id: str) -> RunView | None:
        """The run whatever its tenant: for the kernel bridge, which acts in the run's own."""
        with self._lock:
            found = self._runs.get((realm, run_id))
            return None if found is None else self._view(found)

    def run_of_job(self, realm: str, job_id: str) -> tuple[str, Mapping[str, int]] | None:
        with self._lock:
            for (r, run_id), run in self._runs.items():
                if r == realm and job_id in run.jobs:
                    return run_id, run.jobs[job_id]
            return None

    # --- internals --------------------------------------------------------------------------

    def _owned(self, realm: str, run_id: str, tenant_id: str, target: tuple[str, str, str]) -> _Run:
        run = self._runs.get((realm, run_id))
        if run is None or run.tenant_id != tenant_id:
            raise AcquisitionRefusal("absent", "run_absent")
        if target != (run.run_id, "1", run.digest):
            raise AcquisitionRefusal("conflict", "run_ref_differs")
        return run

    @staticmethod
    def _set(run: _Run, state: str) -> None:
        if run.state != state:
            run.state = state
            run.revision += 1

    @staticmethod
    def _event(
        run: _Run,
        now: datetime,
        actor: str,
        action: str,
        command_id: str,
        basis: tuple[Mapping[str, Any], ...] = (),
    ) -> None:
        run.events.append(
            RunEvent(len(run.events) + 1, now, actor, action[:256], command_id, basis)
        )

    def _view(self, run: _Run) -> RunView:
        return RunView(
            run.run_id,
            run.realm,
            run.tenant_id,
            run.stream_id,
            run.stream_ref,
            run.capability,
            run.trigger,
            run.schedule_id,
            run.budget_root_id,
            _thaw(run.plan),
            run.digest,
            run.consistency,
            run.state,
            run.reason,
            tuple(_thaw(p.plan) for p in run.partitions.values()),
            tuple((p.partition_id, p.state, p.reason) for p in run.partitions.values()),
            tuple(_thaw(a) for a in run.attempts),
            tuple(_thaw(c) for p in run.partitions.values() for c in p.checkpoints),
            tuple(run.events),
            run.generation,
            run.fence,
            tuple(run.jobs),
            tuple(sorted(run.open_attempts)),
            run.widened,
            run.revision,
            coverage(run),
        )


def _retries(run: _Run, partition: _Partition) -> int:
    """The partition's remaining retries under the plan's effective ``retries``."""
    allowed = int(run.plan["budget"]["retry_attempts"] or 0)
    return max(0, allowed - partition.retries)


def _retryable(reason: str | None) -> bool:
    if reason is None:
        return False
    return reason in RETRYABLE or reason.split(":", 1)[0] in {"exchange", "status"}


def coverage(run: _Run) -> dict[str, Any]:
    """What the run supports (module docstring): the observed rows, an unknown denominator kept
    unknown, the completeness of the declared frame and the strongest absence it allows."""
    required = [p for p in run.partitions.values() if p.required]
    complete = bool(required) and all(p.state == "validated" for p in required)
    provable = run.consistency in ("immutable_object", "source_snapshot_proven")
    if complete and provable and not run.widened:
        completeness, absence = "complete_in_frame", "not_observed_in_declared_view_only"
    elif complete:
        completeness, absence = "unknown", "not_seen_during_sweep"
    else:
        completeness, absence = "partial", "none"
    return {
        "observed_rows": sum(p.rows for p in required),
        "denominator": None,
        "denominator_basis": "source declares no count",
        "completeness": completeness,
        "absence": absence,
        "missing_partitions": [p.partition_id for p in required if p.state != "validated"],
    }
