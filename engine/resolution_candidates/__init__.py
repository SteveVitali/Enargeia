"""Finding the pairs of entities that are worth judging, with a whole account of what was searched
and what was not (09 §5.1; REQ-P2-RES-0003; ADR-342 to ADR-347).

It finds candidates. It judges no pair, makes nothing a member of anything and measures no recall: a
complete search is complete for the declared passes over the declared frame, and a pair that it does
not have may still be one entity (``true_link_recall_claim`` is always null).

Modules by responsibility:

* ``declared``: the blocking policy, its passes and the ``ResolutionTask``;
* ``inputs``: the accepted assertions of a population, and whether they may be used;
* ``passes``: keys, partitions and pairs, in memory;
* ``accounting``: the account, the outcome's word and the one check of a ``CandidateRun``;
* ``record_store``: the one writer of this package's sealed records;
* ``runs``: freezing a frame, admitting a run and reading it; ``attempts``: running it.

Django-free. Nothing here starts a worker, and no grant is added (F-018).
"""

from .accounting import (
    CANDIDATES,
    DEFERRED,
    INCOMPLETE,
    NONE_FOUND,
    outcome_of,
    pair_id,
    run_problems,
)
from .attempts import DOCUMENT_OCTETS, CandidateRunHandler
from .declared import (
    FAMILIES,
    RUNNABLE,
    UNAVAILABLE,
    BlockingPass,
    BlockingPolicy,
    Side,
    Task,
    decode_passes,
    decode_task,
)
from .inputs import Bounds, Judge, uses_of
from .record_store import FRAME_KIND, PLAN_KIND, RUN_KIND, TASK_KIND
from .runs import (
    JOB_KIND,
    PAYLOAD_PREFIX,
    RUNS_MAX,
    Frame,
    PolicyStanding,
    Population,
    Request,
    Run,
    admit,
    database_now,
    declare_policy,
    document_of,
    freeze_population,
    read_frame,
    read_run,
    read_runs,
)

__all__ = [
    "CANDIDATES",
    "DEFERRED",
    "DOCUMENT_OCTETS",
    "FAMILIES",
    "FRAME_KIND",
    "INCOMPLETE",
    "JOB_KIND",
    "NONE_FOUND",
    "PAYLOAD_PREFIX",
    "PLAN_KIND",
    "RUNNABLE",
    "RUNS_MAX",
    "RUN_KIND",
    "TASK_KIND",
    "UNAVAILABLE",
    "BlockingPass",
    "BlockingPolicy",
    "Bounds",
    "CandidateRunHandler",
    "Frame",
    "Judge",
    "PolicyStanding",
    "Population",
    "Request",
    "Run",
    "Side",
    "Task",
    "admit",
    "database_now",
    "declare_policy",
    "decode_passes",
    "decode_task",
    "document_of",
    "freeze_population",
    "outcome_of",
    "pair_id",
    "read_frame",
    "read_run",
    "read_runs",
    "run_problems",
    "uses_of",
]
