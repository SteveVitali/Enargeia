"""The SEM-C05 typed rule, transform and operator-registry operations over
``engine.semantic_rules``.

* ``projection``: the E201 ``ResourceState`` of each record and its E201 ref;
* ``owner``: ``SemanticRulesOwner`` (the three create handlers installed on the shared command
  registry, the three item reads) and ``read_semantic_rules``, the shared read path of the
  browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.semantic_rules``. The shipped runtime
connects no owner, so every SEM-C05 route refuses with a typed 503 (ADR-185). Compilation,
activation and execution of a semantic program are SEM02B's.
"""

from .owner import COMMANDS, READS, SEMANTIC_RULES_PURPOSE, SemanticRulesOwner, read_semantic_rules

__all__ = [
    "COMMANDS",
    "READS",
    "SEMANTIC_RULES_PURPOSE",
    "SemanticRulesOwner",
    "read_semantic_rules",
]
