"""Running a search: one attempt of the run's job (ADR-346).

Each partition is searched and recorded in a transaction of its own, after the kernel said again
that the job may act. What was recorded stays, whatever happens to the attempt, and is never
searched again: its record is named by the frame, the pass and the partition. An attempt that begins
again, and a run that continues the task, take what is there and go on with the first partition that
is not.

Before every partition it is asked again whether the frame stands: every input may still be used,
the resolution policy is still activated and the generation is the one that was fixed. If one of
them says no, the run ends there, and the partitions that are left are ``blocked``. If nobody can
say, the attempt fails and may be tried again. If the time that the task allows an attempt is over,
the run ends ``deferred``, and the same task continues it.

The last transaction records the run. Only its commit can have an unknown outcome, which
``recorded`` settles.
"""

from __future__ import annotations

import contextlib
import json
import time
from collections.abc import Callable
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
from .inputs import Connection, Feature, Judge, features, uses_of
from .passes import WHOLE, Keys, Rest, Room, keys_of, search, unsearched
from .record_store import BLOCK_KIND, RUN_KIND, store_record
from .runs import (
    PAYLOAD_PREFIX,
    Frame,
    PolicyStanding,
    Run,
    block_body,
    block_id,
    compose,
    database_now,
    generation_stands,
    lock_tenant,
    policy_stands,
    read_blocks,
    read_frame,
    read_run,
    rows_of,
)

LOCK_WAIT: Final = "5s"
# What one answer may take, less what a page or an inspection puts around a document.
DOCUMENT_OCTETS: Final = 1_000_000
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
            # what nobody can say now may be said later; records that disagree stay so
            unknown = refusal.code == "current_use_unknown"
            return AttemptOutcome(claim.attempt_id, "known_no_effect",
                                  "transient" if unknown else "payload", used)  # fmt: skip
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
        """Whether the run was recorded, for a job whose attempt did not say. The tenant's lock is
        free only once the transaction that may have recorded it has ended."""
        if job.tenant_id is None:
            return "unknown"
        try:
            conn = self._open(job.tenant_id)
            try:
                self._lock(conn, job.tenant_id)
                held = read_run(conn, job.tenant_id, job.job_id)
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

    def _lock(self, conn: Connection, tenant_id: str) -> None:
        conn.execute(b"SELECT set_config('lock_timeout', %s, true)", (LOCK_WAIT,))
        lock_tenant(conn, tenant_id)

    def _searched(
        self, conn: Connection, tenant: str, name: str, fence: int, beat: Callable[[], datetime]
    ) -> bool:
        """Search what is left and write the run, which the caller commits. ``False``: there is no
        such run. One that is already recorded is left as it is."""
        began = self._elapsed()
        self._lock(conn, tenant)
        run = read_run(conn, tenant, name)
        frame = None if run is None else read_frame(conn, tenant, run.frame_id)
        if run is None or frame is None:
            return False
        if run.outcome is not None:
            return True
        read = features(conn, tenant, frame.population.inputs)
        populations, blocks = frame.populations(read), read_blocks(conn, tenant, frame)
        rows = rows_of(frame, empty=not populations.all)
        room, keys = self._room(frame, read), dict[str, Keys]()
        for block in blocks.values():
            room.take(block)
        rest: Rest = "deferred"
        for declared, partition_id in rows:
            if (declared.pass_id, partition_id) in blocks:
                continue
            if (self._elapsed() - began) * 1000 >= frame.task.max_elapsed_ms:
                break
            beat()
            if not self._stands(conn, tenant, frame):
                rest = "blocked"
                break
            if partition_id == WHOLE:
                found = unsearched(declared, partition_id, populations, "blocked")
            else:
                if declared.pass_id not in keys:
                    keys[declared.pass_id] = keys_of(declared, read, populations)
                made = sum(b.account.generated for (pass_id, _), b in blocks.items()
                           if pass_id == declared.pass_id)  # fmt: skip
                found = search(
                    declared, partition_id, keys[declared.pass_id], populations, room, made
                )
            self._authorized(conn, tenant, name, fence)
            store_record(conn, self.builder, block_body(tenant, frame, found), BLOCK_KIND,
                         block_id(frame, declared, partition_id), database_now(conn))  # fmt: skip
            conn.commit()
            room.take(found)
            blocks[declared.pass_id, partition_id] = found
            self._lock(conn, tenant)  # it ended with the transaction
        self._record(conn, tenant, run, compose(name, frame, read, blocks, rest), fence)
        return True

    def _room(self, frame: Frame, read: tuple[Feature, ...]) -> Room:
        """What the task lets the run hold, and what one closed document can."""
        empty = compose("r" * 512, frame, read, {}, "deferred")
        rows = len(json.dumps(empty)) + 100 * len(empty["passes"])  # the numbers of a row grow
        ends = {f.entity_id: {"type": {"id": f.type[0], "version": f.type[1]},
                              "identity_scope": f.identity_scope} for f in read}  # fmt: skip
        passes = [one.pass_id for one in frame.policy.passes]
        sizes = {
            (end["type"]["id"], end["type"]["version"], end["identity_scope"]): name
            for name, end in ends.items()
        }  # one entity of each kind of end
        each = max((len(json.dumps(candidate(frame.task.relation, (a, b), ends, passes, ())))
                    for a in sizes.values() for b in sizes.values()), default=0)  # fmt: skip
        return Room(frame.task.max_pairs, min(frame.task.max_octets, DOCUMENT_OCTETS) - rows, each)

    def _stands(self, conn: Connection, tenant: str, frame: Frame) -> bool:
        under = uses_of(conn, tenant, frame.population.inputs)
        verdict = self.judge.all_stand(conn, tenant, under, database_now)
        if verdict is None:
            raise CommitRefusal("current_use_unknown", "unavailable")
        if verdict is not True or not policy_stands(conn, tenant, frame.task, self.policies):
            return False
        return generation_stands(conn, tenant, frame)

    def _authorized(self, conn: Connection, tenant: str, job_id: str, fence: int) -> None:
        epoch = stored_policy_epoch(conn, self.scope_id)
        if epoch is None:
            raise ExecutionRefusal("control_unavailable", "no such control scope")
        witness = self._witness(conn, self.scope_id)
        context = CurrentContext(witness, self.scope_id, epoch, tenant)
        require_effect_authority(conn, job_id, fence, context)

    def _record(
        self, conn: Connection, tenant: str, run: Run, document: dict[str, Any], fence: int
    ) -> None:
        self._authorized(conn, tenant, run.run_id, fence)
        body = {"tenant_id": tenant, "plan_ref": run.plan_ref.to_json(), "run": document}
        store_record(conn, self.builder, body, RUN_KIND, run.run_id, database_now(conn))


__all__ = ["DOCUMENT_OCTETS", "CandidateRunHandler", "Finding"]
