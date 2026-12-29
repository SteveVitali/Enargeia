"""The SEM-C06/SEM-C13 task execution operations over ``engine.semantic_tasks``.

* ``projection``: the E201 ``ResourceState`` of a task and its operation, their refs and history;
* ``owner``: ``SemanticTasksOwner`` (the three handlers installed on the shared command registry,
  the eight reads, the BR-PROOF guard on ``sem_c06_4``/``sem_c06_2``) and
  ``read_semantic_tasks``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.semantic_tasks``. The shipped runtime
connects no owner, so every task route refuses with a typed 503 (ADR-242). Task configuration
(``sem_c06_7``-``24``) is ``engine.workbench.task_configuration``'s.
"""

from .owner import (
    COMMANDS,
    EXHAUSTED_ROOT_COMMANDS,
    READS,
    SEMANTIC_TASKS_PURPOSE,
    SemanticTasksOwner,
    read_semantic_tasks,
)

__all__ = [
    "COMMANDS",
    "EXHAUSTED_ROOT_COMMANDS",
    "READS",
    "SEMANTIC_TASKS_PURPOSE",
    "SemanticTasksOwner",
    "read_semantic_tasks",
]
