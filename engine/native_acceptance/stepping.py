"""The kernel bridge of native acceptance: each acceptance proposal is decided by one job of the
one durable-execution kernel, charged to the run's original budget root (C201 I03/I07; G4).

* ``KernelAcceptances.register`` admits the deciding job of a proposal with ``register_job`` as a
  **child of the job that owns the run's budget root ledger**: it shares that root, its approved
  limits and its cancellation scope, so an acceptance never opens a new root. Every acceptance of
  one stream uses the stream's one lease key, so the kernel's fence is monotonic across them. The
  effect key is the proposal: an admission repeated after a lost answer returns the same job. The
  G4 kind is ``accept`` with the payload ``native-acceptance:<realm>/<proposal>``.
* ``NativeAcceptanceHandler`` is the ``JobHandler`` the one scheduler runs for such a job: it opens
  its own connection with the batch's tenant as ``app.tenant_id``, runs ``accept_batch`` under the
  claim's fence, commits, and only then records the decision in process. A refusal is a known
  no-effect attempt with its code and leaves the staged batch proposable again; a commit whose
  outcome is unknown keeps the pending decision for reconciliation and is left to the scheduler
  as an unknown effect, never a guessed no-effect.

Nothing here grants, schedules or mounts anything (F-018, D-OPS02-1).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any, Final, Literal

import psycopg

from engine.control import CurrentControl
from engine.execution import (
    AttemptOutcome,
    Claim,
    CurrentContext,
    ExecutionRefusal,
    JobPlan,
    JobView,
    RecordAuthority,
    Usage,
    read_job,
    read_ledger,
    register_job,
    scoped_ref,
    stored_policy_epoch,
)

from .acceptance import accept_batch, record
from .intake import NativeIntake
from .records import AcceptanceOutcomeUnknown, AcceptanceRefusal, Proposal, RefusalKind
from .vocabulary import JOB_KIND, PAYLOAD_PREFIX, SCHEMA_OF

ATTEMPT_WINDOW: Final = timedelta(hours=1)
# A claim superseded by a later holder decides nothing and leaves the proposal to that holder.
SUPERSEDED: Final = frozenset({"stale_fence", "lease_expired"})
Connection = Any  # ``engine.database.migration.Connection``, named here as the kernel does
_KINDS: Final[dict[str, RefusalKind]] = {
    "control_unavailable": "unavailable",
    "cancelled": "conflict",
    "child_mismatch": "conflict",
    "effect_conflict": "conflict",
    "budget_exhausted": "conflict",
    "budget_expired": "conflict",
}
_TENANT: Final = b"SELECT set_config('app.tenant_id', %s, false)"


Failure = Literal["stale_fence", "cancelled", "deadline", "stale_head", "policy", "incomplete"]


def _failure(refusal: AcceptanceRefusal) -> Failure:
    """The G4 failure class of a refused acceptance attempt."""
    code = refusal.code
    if code in SUPERSEDED:
        return "stale_fence"
    if code == "cancelled":
        return "cancelled"
    if code == "deadline":
        return "deadline"
    if code == "native_head_changed":
        return "stale_head"
    if (
        refusal.kind in ("forbidden", "stale")
        or code.startswith(("store_", "extract_", "wrong_act"))
        or code.endswith("_store_scope")
        or code.startswith("field_policy_not_in_store_scope")
    ):
        return "policy"
    return "incomplete"


def payload_of(realm: str, proposal_id: str) -> str:
    return f"{PAYLOAD_PREFIX}{realm}/{proposal_id}"


def proposal_of(payload_ref: str) -> tuple[str, str] | None:
    """``(realm, proposal id)`` of an acceptance payload (``None``: another owner's job)."""
    if not payload_ref.startswith(PAYLOAD_PREFIX):
        return None
    realm, _, proposal_id = payload_ref[len(PAYLOAD_PREFIX) :].partition("/")
    return (realm, proposal_id) if realm and proposal_id else None


class KernelAcceptances:
    """Admits deciding jobs as kernel child jobs (module docstring)."""

    def __init__(
        self,
        intake: NativeIntake,
        connect: Callable[[], Connection],
        witness: Callable[[Connection, str], CurrentControl],
        scope_id: str,
        authority: RecordAuthority,
    ) -> None:
        self.intake = intake
        self._connect = connect
        self._witness = witness
        self.scope_id = scope_id
        self.authority = authority

    def register(self, realm: str, proposal: Proposal, authority_ref: str) -> str:
        """The deciding job of ``proposal`` (``AcceptanceRefusal`` when the kernel refuses;
        nothing is admitted then)."""
        staged = self.intake.staged(realm, proposal.batch_id, tenant_id=proposal.tenant_id)
        run = (
            None
            if staged is None
            else self.intake.runs.run(realm, staged.run_id, tenant_id=proposal.tenant_id)
        )
        if staged is None or run is None:
            raise AcceptanceRefusal("absent", "staged_batch_absent")
        conn = self._connect()
        try:
            conn.execute(_TENANT, (proposal.tenant_id,))
            epoch = stored_policy_epoch(conn, self.scope_id)
            if epoch is None:
                raise AcceptanceRefusal("unavailable", "control_scope_absent")
            context = CurrentContext(
                self._witness(conn, self.scope_id), self.scope_id, epoch, proposal.tenant_id
            )
            scopes = (self.scope_id,)
            ledger = read_ledger(conn, run.budget_root_id, scopes, proposal.tenant_id)
            root = (
                None
                if ledger is None
                else read_job(conn, ledger.ledger.root_job_id, scopes, proposal.tenant_id)
            )
            if ledger is None or root is None:
                raise AcceptanceRefusal("invalid", "budget_root_absent")
            row = conn.execute("SELECT clock_timestamp()").fetchone()
            conn.commit()  # a rollback would also undo the tenant setting above
            now: datetime = row[0]
            limits = ledger.ledger.limits
            job_id = scoped_ref("native-acceptance", realm, proposal.proposal_id)
            payload = payload_of(realm, proposal.proposal_id)
            plan = JobPlan(
                job_id=job_id,
                kind=JOB_KIND,
                scope_id=self.scope_id,
                tenant_id=proposal.tenant_id,
                effect_key=job_id,
                payload_ref=payload,
                payload_digest=hashlib.sha256(payload.encode()).hexdigest(),
                contract_refs=(SCHEMA_OF["NativeAcceptedBatchV2"],),
                dependencies=(),
                authority_ref=authority_ref[:256],
                budget_ledger_id=ledger.ledger.ledger_id,
                limits=limits,
                created_at=now,
                not_before=now,
                deadline_at=min(limits.expires_at, now + ATTEMPT_WINDOW),
                lease_key=scoped_ref("native-acceptance-lease", realm, staged.stream_id),
                parent_job_id=root.job_id,
                cancellation_scope_id=root.cancellation_scope_id,
            )
            registration = register_job(conn, plan, self.authority, context)
            conn.commit()
            return registration.job_id
        except ExecutionRefusal as refusal:
            conn.rollback()
            raise AcceptanceRefusal(_KINDS.get(refusal.code, "invalid"), refusal.code) from None
        finally:
            conn.close()


class NativeAcceptanceHandler:
    """The ``JobHandler`` of deciding jobs (module docstring)."""

    def __init__(
        self,
        intake: NativeIntake,
        connect: Callable[[], Connection],
        witness: Callable[[Connection, str], CurrentControl],
        scope_id: str,
        actor: str = "native acceptance worker",
    ) -> None:
        self.intake = intake
        self._connect = connect
        self._witness = witness
        self.scope_id = scope_id
        self.actor = actor

    def reservation(self, job: JobView) -> Usage:
        return Usage.of(attempts=1)

    def run(self, job: JobView, claim: Claim, heartbeat: Callable[[], datetime]) -> AttemptOutcome:
        nothing = Usage.of(attempts=1)
        found = proposal_of(str(job.spec["payload_ref"]))
        if found is None:
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "payload", nothing)
        realm, proposal_id = found
        try:
            decide(
                self.intake,
                realm,
                proposal_id,
                job_id=job.job_id,
                fence=claim.fence,
                connect=self._connect,
                witness=self._witness,
                scope_id=self.scope_id,
                actor=self.actor,
            )
        except AcceptanceRefusal as refusal:
            return AttemptOutcome(claim.attempt_id, "known_no_effect", _failure(refusal), nothing)
        return AttemptOutcome(
            claim.attempt_id, "committed", None, nothing, result_ref=payload_of(realm, proposal_id)
        )


def decide(
    intake: NativeIntake,
    realm: str,
    proposal_id: str,
    *,
    job_id: str,
    fence: int,
    connect: Callable[[], Connection],
    witness: Callable[[Connection, str], CurrentControl],
    scope_id: str,
    actor: str,
) -> str:
    """Decide one proposal in its own transaction and record the decision (module docstring);
    the decision id. ``AcceptanceRefusal``: refused, nothing written or recorded (the proposal
    records the refusal); ``AcceptanceOutcomeUnknown``: the commit's outcome is unknown."""
    _, staged = intake.work(realm, proposal_id)
    conn = connect()
    try:
        conn.execute(_TENANT, (staged.tenant_id,))
        conn.commit()
        epoch = stored_policy_epoch(conn, scope_id)
        if epoch is None:
            raise AcceptanceRefusal("unavailable", "control_scope_absent")
        context = CurrentContext(witness(conn, scope_id), scope_id, epoch, staged.tenant_id)
        try:
            prepared = accept_batch(
                conn, intake, realm, proposal_id, job_id=job_id, fence=fence, context=context
            )
        except AcceptanceRefusal as refusal:
            conn.rollback()
            if refusal.code not in SUPERSEDED:
                intake.refuse(realm, proposal_id, refusal.code, now=datetime.now(UTC))
            raise
        except psycopg.Error:
            conn.rollback()
            intake.refuse(realm, proposal_id, "native_store", now=datetime.now(UTC))
            raise AcceptanceRefusal("unavailable", "native_store") from None
        try:
            conn.commit()
        except psycopg.Error:
            intake.unknown(realm, proposal_id, prepared.document)
            raise AcceptanceOutcomeUnknown(proposal_id) from None
        return record(intake, realm, prepared, actor=actor).decision_id
    finally:
        conn.close()
