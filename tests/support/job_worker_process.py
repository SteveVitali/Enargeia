"""A separate worker process for the crash and restart tests: ``python -m
tests.support.job_worker_process <conninfo> <scope> <tenant> <lease_seconds> <owner>``.

It runs one ``JobWorker`` of the scope and tenant (fixture witness, a handler that announces its
claim on stdout and then blocks forever, never heartbeating) and ticks until it is killed. The
parent test kills it with ``SIGKILL`` after the announcement, exactly as a crashed worker host.
"""

from __future__ import annotations

import sys
import threading

import psycopg

from engine.execution import Appointment, AttemptOutcome, Claim, JobView, Usage
from engine.scheduling import Heartbeat, JobWorker

from .execution import AvailableWitness


class Blocking:
    def reservation(self, job: JobView) -> Usage:
        return Usage.of(attempts=1, requests=1)

    def run(self, job: JobView, claim: Claim, heartbeat: Heartbeat) -> AttemptOutcome:
        print(f"claimed {job.job_id} {claim.attempt_id} {claim.fence}", flush=True)
        threading.Event().wait()  # until killed
        raise AssertionError("unreachable")


def main() -> None:
    conninfo, scope, tenant, lease, owner = sys.argv[1:6]
    worker = JobWorker(
        lambda: psycopg.connect(conninfo, autocommit=False),
        lambda conn, scope_id: AvailableWitness(),
        scope,
        tenant,
        {"acquire": Blocking()},
        budget_owners=(Appointment(tenant, owner),),
        lease_seconds=int(lease),
    )
    print("ready", flush=True)
    worker.run(threading.Event(), idle_seconds=0.2)


if __name__ == "__main__":
    main()
