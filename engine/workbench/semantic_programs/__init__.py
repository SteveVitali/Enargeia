"""The SEM-C05 compiled-program operations over ``engine.semantic_programs``.

* ``projection``: a compiled program's E201 ``ResourceState``, its E201 refs, the compile
  target's head and the program's immutable history;
* ``owner``: ``SemanticProgramsOwner`` (the ``sem_c05_6`` compile handler installed on the shared
  command registry, the three reads) and ``read_semantic_programs``, the shared read path of the
  browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.semantic_programs``. The shipped runtime
connects no owner, so every SEM-C05 program route refuses with a typed 503 (ADR-203).
"""

from .owner import (
    COMMANDS,
    READS,
    SEMANTIC_PROGRAMS_PURPOSE,
    SemanticProgramsOwner,
    read_semantic_programs,
)

__all__ = [
    "COMMANDS",
    "READS",
    "SEMANTIC_PROGRAMS_PURPOSE",
    "SemanticProgramsOwner",
    "read_semantic_programs",
]
