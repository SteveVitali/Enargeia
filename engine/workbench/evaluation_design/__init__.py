"""The E201-EVAL frame, label, metric-policy, split-policy, rubric and authored-kind operations
over ``engine.evaluation_design``.

* ``projection``: the E201 ``ResourceState`` of each record, a frame's workload
  ``StatusDocument``, the ``AuthoredDocument`` of an authored kind, their refs and history;
* ``owner``: ``EvaluationDesignOwner`` (the seven handlers and six authored kinds installed on the
  shared command registry, the eight reads) and ``read_evaluation_design``, the shared read path
  of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.evaluation_design``. The shipped
runtime connects no owner, so every E201-EVAL design route refuses with a typed 503 (ADR-225).
"""

from .owner import (
    COMMANDS,
    EVALUATION_DESIGN_PURPOSE,
    READS,
    EvaluationDesignOwner,
    read_evaluation_design,
)

__all__ = [
    "COMMANDS",
    "EVALUATION_DESIGN_PURPOSE",
    "READS",
    "EvaluationDesignOwner",
    "read_evaluation_design",
]
