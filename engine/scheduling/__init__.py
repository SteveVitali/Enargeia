"""The one job scheduler: a worker that dispatches due jobs through the execution kernel.

Modules by responsibility:

* ``handlers``: ``JobHandler``, what a job kind's owner supplies (the attempt's worst-case
  reservation and the attempt itself, renewing its claim through a heartbeat), and
  ``PayloadHandlers``, one kind's handler composed of several owners by payload prefix;
* ``worker``: ``JobWorker``, one scope's and tenant's ticks (reclaim expired claims, dispatch due
  jobs of installed kinds whose root is adopted, record each outcome) and the run loop with
  coalesced wake-ups.

It adds no scheduler state of its own: due times, claims, fences, reservations and outcomes are
the kernel's rows (``engine.execution``), so a restarted or second worker continues from them.
Nothing is started in the shipped runtime and no job kind has a handler yet; tests run the worker
in-process and as a separate process (ADR-125).
"""

from .handlers import Heartbeat, JobHandler, PayloadHandlers
from .worker import BATCH, LEASE_SECONDS, Dispatch, JobWorker, Tick

__all__ = [
    "BATCH",
    "LEASE_SECONDS",
    "Dispatch",
    "Heartbeat",
    "JobHandler",
    "JobWorker",
    "PayloadHandlers",
    "Tick",
]
