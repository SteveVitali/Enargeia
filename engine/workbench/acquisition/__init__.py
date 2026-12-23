"""The C201-UI08 refresh schedule, C201-UI09 run and C201-UI11 evidence operations over
``engine.acquisition``.

* ``projection``: the E201 ``ResourceState`` of a refresh schedule (lag, missed and coalesced
  slots, last success, budget root), an acquisition run (partitions, coverage, unknown outcomes)
  and an evidence object, and their ``HistoryEntry`` values;
* ``owner``: ``AcquisitionOwner`` (handlers installed on the shared command registry, the reads,
  the transport head, the refresh tick) and ``read_acquisition``, the shared read path of the
  browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.acquisition``. The shipped runtime
connects no owner, so every UI08/UI09/UI11 route refuses with a typed 503 (ADR-152).
"""

from .owner import (
    ACQUISITION_PURPOSE,
    COMMANDS,
    EXHAUSTED_ROOT_COMMANDS,
    READS,
    AcquisitionOwner,
    RunJobs,
    decode_disposition,
    decode_replay,
    decode_schedule,
    read_acquisition,
)

__all__ = [
    "ACQUISITION_PURPOSE",
    "COMMANDS",
    "EXHAUSTED_ROOT_COMMANDS",
    "READS",
    "AcquisitionOwner",
    "RunJobs",
    "decode_disposition",
    "decode_replay",
    "decode_schedule",
    "read_acquisition",
]
