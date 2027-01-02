"""Finding the pairs of entities that are worth judging, with a whole account of what was searched
and what was not (09 §5.1; REQ-P2-RES-0003; ADR-342 to ADR-347, ADR-350).

It finds candidates. It judges no pair, makes nothing a member of anything and measures no recall: a
search is complete when each declared pass looked at every eligible record of the declared frame and
nothing is unknown, and a pair that it does not have may still be one entity
(``true_link_recall_claim`` is always null).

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
from .attempts import CandidateRunHandler
from .declared import (
    FAMILIES,
    RUNNABLE,
    SAME_TARGET,
    UNAVAILABLE,
    BlockingPass,
    BlockingPolicy,
    Side,
    Task,
    decode_passes,
    decode_task,
)
from .inputs import Bounds, Judge, features, uses_of
from .passes import NO_KEY, Eligible, Feature
from .record_store import FRAME_KIND, PLAN_KIND, RUN_KIND, TASK_KIND
from .runs import (
    DOCUMENT_OCTETS,
    JOB_KIND,
    PAYLOAD_PREFIX,
    Frame,
    PolicyStanding,
    Population,
    Request,
    Run,
    Statement,
    admit,
    database_now,
    declare_policy,
    freeze_population,
    read_frame,
    read_run,
    read_runs,
    runs_as_read,
    told_of,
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
    "NO_KEY",
    "PAYLOAD_PREFIX",
    "PLAN_KIND",
    "RUNNABLE",
    "RUN_KIND",
    "SAME_TARGET",
    "TASK_KIND",
    "UNAVAILABLE",
    "BlockingPass",
    "BlockingPolicy",
    "Bounds",
    "CandidateRunHandler",
    "Eligible",
    "Feature",
    "Frame",
    "Judge",
    "PolicyStanding",
    "Population",
    "Request",
    "Run",
    "Side",
    "Statement",
    "Task",
    "admit",
    "database_now",
    "declare_policy",
    "decode_passes",
    "decode_task",
    "features",
    "freeze_population",
    "outcome_of",
    "pair_id",
    "read_frame",
    "read_run",
    "read_runs",
    "run_problems",
    "runs_as_read",
    "told_of",
    "uses_of",
]
