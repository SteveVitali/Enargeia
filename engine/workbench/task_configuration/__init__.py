"""The SEM-C06 task policy, model program, prompt and model operations over
``engine.task_configuration``.

* ``projection``: the E201 ``ResourceState`` of each record, the E201 ``ModelInspection`` of a
  model, their E201 refs and their history;
* ``owner``: ``TaskConfigurationOwner`` (the six handlers installed on the shared command
  registry, the twelve reads) and ``read_task_configuration``, the shared read path of the
  browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.task_configuration``. The shipped
runtime connects no owner, so every SEM-C06 configuration route refuses with a typed 503
(ADR-182). Task execution (``sem_c06_1``-``6``) is SEM03B's.
"""

from .owner import (
    COMMANDS,
    READS,
    TASK_CONFIGURATION_PURPOSE,
    TaskConfigurationOwner,
    read_task_configuration,
)

__all__ = [
    "COMMANDS",
    "READS",
    "TASK_CONFIGURATION_PURPOSE",
    "TaskConfigurationOwner",
    "read_task_configuration",
]
