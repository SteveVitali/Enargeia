"""The SEM-C04 mapping, joinability and SEM-C12 ontology-extension operations over
``engine.semantic_proposals``.

* ``projection``: the E201 ``ResourceState`` of a mapping proposal, a joinability proposal, an
  approved join contract and an extension draft, their E201 refs, their history and an extension
  draft's E201 ``AuthoredDocument``;
* ``owner``: ``SemanticProposalsOwner`` (the eight handlers installed on the shared command
  registry, the extension draft kind's authored read, the eight reads) and
  ``read_semantic_proposals``, the shared read path of the browser and API clients.

Django-free: the view adapter is ``engine.workbench.views.semantic_proposals``. The shipped runtime
connects no owner, so every SEM-C04, join and SEM-C12 route refuses with a typed 503 (ADR-188).
"""

from .owner import (
    COMMANDS,
    READS,
    SEMANTIC_PROPOSALS_PURPOSE,
    SemanticProposalsOwner,
    read_semantic_proposals,
)

__all__ = [
    "COMMANDS",
    "READS",
    "SEMANTIC_PROPOSALS_PURPOSE",
    "SemanticProposalsOwner",
    "read_semantic_proposals",
]
