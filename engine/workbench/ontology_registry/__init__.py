"""The ONT-REG module, type and predicate registry operations over ``engine.ontology``.

* ``projection``: the E201 module ``ResourceState`` (lifecycle, actions with their exact cited
  prerequisites, omissions), ``OntologyVersion`` documents and ``HistoryEntry`` values;
* ``owner``: ``OntologyRegistryOwner`` (handlers installed on the shared command registry, the
  reads, the transport head) and ``read_ontology``, the shared read path of the browser and API
  clients.

Django-free: the view adapter is ``engine.workbench.views.ontology_registry``. The shipped
runtime connects no registry owner, so every ONT-REG route refuses with a typed 503 (ADR-123).
"""

from .owner import COMMANDS, MEANING_PURPOSE, READS, OntologyRegistryOwner, read_ontology

__all__ = ["COMMANDS", "MEANING_PURPOSE", "READS", "OntologyRegistryOwner", "read_ontology"]
