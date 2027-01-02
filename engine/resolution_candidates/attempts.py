"""Running a search: one attempt of the run's job (ADR-346, ADR-350).

Each partition is searched and recorded in a transaction of its own, after the kernel said again
that the job may act. What was recorded stays, whatever happens to the attempt, and is never
searched again: its record is named by the frame, the pass and the partition. An attempt that begins
again, and a run that continues the task, take what is there and go on with the first partition that
is not. The last partition is recorded with the run itself, in one transaction.

Every one of these transactions, the last one too, first asks whether the frame stands: every input
may still be used and no open repair names it, the resolution policy is still activated and the
generation is the one that was fixed. If one of them says no, the run ends there, and the partitions
that are left are ``blocked``. If nobody can say, or an index row is not its assertion's any more,
nothing is recorded as final: the attempt fails and may be tried again, and so may the task.

An attempt searches one partition at least. If the time that the task allows an attempt is over
after it, the run ends ``deferred``, and the same task continues it.

Only the commit of the last transaction can have an unknown outcome, which ``recorded`` settles.
"""

from __future__ import annotations

import contextlib
import json
import time
from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any, Final, Literal

from engine.canonical_commits import CommitRefusal
from engine.canonical_projections import Builder
from engine.control import CurrentControl
from engine.execution import (
    AttemptOutcome,
    Claim,
    CurrentContext,
    ExecutionRefusal,
    JobView,
    Usage,
    require_effect_authority,
    stored_policy_epoch,
)

from .accounting import candidate
from .inputs import Connection, Judge, Under, features, uses_of
from .passes import WHOLE, Feature, Rest, Room, keys_of, search, unsearched
from .record_store import BLOCK_KIND, RUN_KIND, store_record
from .runs import (
    DOCUMENT_OCTETS,
    PAYLOAD_PREFIX,
    Frame,
    PolicyStanding,
    Run,
    Statement,
    block_body,
    block_id,
    compose,
    database_now,
    generation_stands,
    lock_effect,
    policy_stands,
    read_blocks,
    read_frame,
    read_run,
    rows_of,
)

LOCK_WAIT: Final = "5s"
# What nobody can say now, and a row that the index lost, may be there when it is asked again.
# Records that disagree stay so.
_LATER: Final = frozenset(
    {"current_use_unknown", "current_policy_unknown", "accepted_index_differs",
     "candidate_record_taken"}
)  # fmt: skip
Finding = Literal["absent", "completed", "unknown"]
Failure = Literal["stale_fence", "deadline", "transient"]
_FAILURES: Final[dict[str, Failure]] = {
    "stale_fence": "stale_fence", "lease_expired": "stale_fence", "cancelled": "stale_fence",
    "deadline": "deadline",
}  # fmt: skip


class CandidateRunHandler:
    """The ``JobHandler`` of candidate runs (module docstring)."""

    def __init__(
        self, connect: Callable[[], Connection],
        witness: Callable[[Connection, str], CurrentControl], builder: Builder, scope_id: str,
        judge: Judge, policies: PolicyStanding | None, *,
        elapsed: Callable[[], float] = time.monotonic,
        on_fault: Callable[[Exception], None] = lambda fault: None,
    ) -> None:  # fmt: skip
        self._connect, self._witness, self._on_fault = connect, witness, on_fault
        self.builder, self.scope_id = builder, scope_id
        self.judge, self.policies, self._elapsed = judge, policies, elapsed

    def reservation(self, job: JobView) -> Usage:
        return Usage.of(attempts=1)

    def run(self, job: JobView, claim: Claim, heartbeat: Callable[[], datetime]) -> AttemptOutcome:
        used, tenant = Usage.of(attempts=1), job.tenant_id
        name = str(job.spec["payload_ref"]).removeprefix(PAYLOAD_PREFIX)
        if tenant is None or name != job.job_id:
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "payload", used)
        conn: Connection | None = None
        try:
            conn = self._open(tenant)
            if not self._searched(conn, tenant, name, claim.fence, heartbeat):
                return AttemptOutcome(claim.attempt_id, "known_no_effect", "payload", used)
        except ExecutionRefusal as refusal:
            failure = _FAILURES.get(refusal.code, "transient")
            return AttemptOutcome(claim.attempt_id, "known_no_effect", failure, used)
        except CommitRefusal as refusal:
            later = refusal.code in _LATER
            return AttemptOutcome(claim.attempt_id, "known_no_effect",
                                  "transient" if later else "payload", used)  # fmt: skip
        except Exception as fault:
            with contextlib.suppress(Exception):  # reporting changes no outcome
                self._on_fault(fault)
            return AttemptOutcome(claim.attempt_id, "known_no_effect", "transient", used)
        else:
            conn.commit()  # what this raises is an unknown effect, which ``recorded`` settles
        finally:
            if conn is not None:
                conn.close()
        return AttemptOutcome(claim.attempt_id, "committed", None, used, result_ref=name)

    def recorded(self, job: JobView) -> Finding:
        """Whether the run was recorded, for a job whose attempt did not say. The effect's lock is
        free only once the transaction that may have recorded it has ended."""
        if job.tenant_id is None:
            return "unknown"
        try:
            conn = self._open(job.tenant_id)
            try:
                held = self._held(conn, job.tenant_id, job.job_id)
                conn.commit()  # a server frees the lock of a closed connection only some time later
            finally:
                conn.close()
        except Exception:
            return "unknown"
        if held is None:
            return "unknown"
        return "absent" if held.outcome is None else "completed"

    def _open(self, tenant_id: str) -> Connection:
        conn = self._connect()
        conn.execute(b"SELECT set_config('app.tenant_id', %s, false)", (tenant_id,))
        conn.commit()
        return conn

    def _lock(self, conn: Connection, tenant_id: str, effect_key: str) -> None:
        conn.execute(b"SELECT set_config('lock_timeout', %s, true)", (LOCK_WAIT,))
        lock_effect(conn, tenant_id, effect_key)

    def _held(self, conn: Connection, tenant_id: str, name: str) -> Run | None:
        """The run as it is once nobody else can act for its effect key."""
        run = read_run(conn, tenant_id, name)
        if run is None:
            return None
        self._lock(conn, tenant_id, run.effect_key)
        return read_run(conn, tenant_id, name)

    def _searched(
        self, conn: Connection, tenant: str, name: str, fence: int, beat: Callable[[], datetime]
    ) -> bool:
        """Search what is left and write the run, which the caller commits. ``False``: there is no
        such run. One that is already recorded is left as it is."""
        began = self._elapsed()
        run = self._held(conn, tenant, name)
        frame = None if run is None else read_frame(conn, tenant, run.frame_id)
        if run is None or frame is None:
            return False
        if run.outcome is not None:
            return True
        names = frame.population.inputs
        read = features(conn, tenant, names, beat)
        under = uses_of(conn, tenant, names)  # an accepted row keeps the use it was accepted with
        populations, blocks = frame.populations(read), read_blocks(conn, tenant, frame)
        room, keys = self._room(frame, read), keys_of(frame.policy.passes, read, populations)
        for block in blocks.values():
            room.take(block)
        left = [row for row in rows_of(frame) if (row[0].pass_id, row[1]) not in blocks]
        rest: Rest = "deferred"
        for at, (declared, partition_id) in enumerate(left, start=1):
            beat()
            if not self._stands(conn, tenant, frame, under):
                rest = "blocked"
                break
            if at > 1 and (self._elapsed() - began) * 1000 >= frame.task.max_elapsed_ms:
                break
            if partition_id == WHOLE:
                found = unsearched(declared, partition_id, populations, "blocked")
            else:
                made = sum(b.account.generated for (pass_id, _), b in blocks.items()
                           if pass_id == declared.pass_id)  # fmt: skip
                found = search(
                    declared, partition_id, keys[declared.pass_id], populations, room, made
                )
            self._authorized(conn, tenant, name, fence)
            store_record(conn, self.builder, block_body(tenant, frame, run, found), BLOCK_KIND,
                         block_id(frame, declared, partition_id), database_now(conn))  # fmt: skip
            room.take(found)
            blocks[declared.pass_id, partition_id] = found
            if at < len(left):
                conn.commit()
                self._lock(conn, tenant, run.effect_key)  # it ended with the transaction
        # The last partition is committed with the run only, so here are rows of somebody else.
        if not left and not self._stands(conn, tenant, frame, under):
            raise CommitRefusal("frame_stands_no_more", "unavailable")
        self._record(conn, tenant, run, compose(name, frame, read, blocks, rest), fence)
        return True

    def _room(self, frame: Frame, read: tuple[Feature, ...]) -> Room:
        """What the task lets the run hold, and what one closed document can."""
        empty = compose("r" * 512, frame, read, {}, "deferred").document
        rows = len(json.dumps(empty)) + 100 * len(empty["passes"])  # the numbers of a row grow
        ends: dict[str, Any] = {f.entity_id: {"type": {"id": f.type[0], "version": f.type[1]},
                              "identity_scope": f.identity_scope} for f in read}  # fmt: skip
        passes = [one.pass_id for one in frame.policy.passes]
        sizes = {
            (end["type"]["id"], end["type"]["version"], end["identity_scope"]): name
            for name, end in ends.items()
        }  # one entity of each kind of end
        each = max((len(json.dumps(candidate(frame.task.relation, (a, b), ends, passes, ())))
                    for a in sizes.values() for b in sizes.values()), default=0)  # fmt: skip
        own = frame.task.max_octets
        return Room(frame.task.max_pairs, min(own, DOCUMENT_OCTETS) - rows, each,
                    own_octets=own < DOCUMENT_OCTETS)  # fmt: skip

    def _stands(
        self, conn: Connection, tenant: str, frame: Frame, under: Sequence[Under]
    ) -> bool:  # fmt: skip
        """Whether all that the frame rests on may still be used. Refused where nobody can say."""
        verdict = self.judge.all_stand(conn, tenant, under, database_now)
        if verdict is None:
            raise CommitRefusal("current_use_unknown", "unavailable")
        policy = policy_stands(conn, tenant, frame.task, self.policies)
        if policy is None:
            raise CommitRefusal("current_policy_unknown", "unavailable")
        return verdict and policy and generation_stands(conn, tenant, frame)

    def _authorized(self, conn: Connection, tenant: str, job_id: str, fence: int) -> None:
        epoch = stored_policy_epoch(conn, self.scope_id)
        if epoch is None:
            raise ExecutionRefusal("control_unavailable", "no such control scope")
        witness = self._witness(conn, self.scope_id)
        context = CurrentContext(witness, self.scope_id, epoch, tenant)
        require_effect_authority(conn, job_id, fence, context)

    def _record(
        self, conn: Connection, tenant: str, run: Run, found: Statement, fence: int
    ) -> None:
        self._authorized(conn, tenant, run.run_id, fence)
        body = {"tenant_id": tenant, "plan_ref": run.plan_ref.to_json(), "run": found.document,
                "spent": found.spent}  # fmt: skip
        store_record(conn, self.builder, body, RUN_KIND, run.run_id, database_now(conn))


__all__ = ["CandidateRunHandler", "Finding"]
