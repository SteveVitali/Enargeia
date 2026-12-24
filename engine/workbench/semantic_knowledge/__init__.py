"""The SEM-C02 source profile and SEM-C03 knowledge package operations over
``engine.semantic_knowledge``.

* ``projection``: the E201 ``ResourceState`` of a profile and a package, their E201 refs and
  their history (a profile's history includes the review decisions on its versions);
* ``owner``: ``SemanticKnowledgeOwner`` (the eight handlers installed on the shared command
  registry, the six reads) and ``read_semantic_knowledge``, the shared read path of the browser
  and API clients.

Django-free: the view adapter is ``engine.workbench.views.semantic_knowledge``. The shipped runtime
connects no owner, so every SEM-C02 and SEM-C03 route refuses with a typed 503 (ADR-178).
"""

from .owner import (
    COMMANDS,
    READS,
    SEMANTIC_KNOWLEDGE_PURPOSE,
    SemanticKnowledgeOwner,
    read_semantic_knowledge,
)

__all__ = [
    "COMMANDS",
    "READS",
    "SEMANTIC_KNOWLEDGE_PURPOSE",
    "SemanticKnowledgeOwner",
    "read_semantic_knowledge",
]
