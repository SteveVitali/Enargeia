"""The SEM-C07 charter and run operations, the E201-EVAL readout reads and the C201-UI18 plan
surface over ``engine.evaluation_runs``.

* ``projection``: the E201 ``ResourceState`` of a charter and an evaluation, their refs and history;
* ``owner``: ``EvaluationRunsOwner`` (the six handlers installed on the shared command registry,
  the ten reads, the BR-PROOF guard on ``sem_c07_4``/``sem_c07_6``/``sem_c07_2``) and
  ``read_evaluation_runs``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.evaluation_runs``. The shipped runtime
connects no owner, so every evaluation route refuses with a typed 503 (ADR-246). Locking and
invalidation are ``sem_c07_6`` and ``sem_c07_7`` (ADR-254).
"""

from .owner import (
    COMMANDS,
    EVALUATION_RUNS_PURPOSE,
    READS,
    EvaluationRunsOwner,
    read_evaluation_runs,
    refused,
    review_body,
    tenant_of,
)
from .projection import etag, wire_ref

__all__ = [
    "COMMANDS",
    "EVALUATION_RUNS_PURPOSE",
    "READS",
    "EvaluationRunsOwner",
    "etag",
    "read_evaluation_runs",
    "refused",
    "review_body",
    "tenant_of",
    "wire_ref",
]
