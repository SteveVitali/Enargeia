"""The baseline comparison reads and promotion proposals over ``engine.method_comparison``.

* ``projection``: the E201 ``ResourceState`` of a comparison;
* ``owner``: ``MethodComparisonOwner`` (the ``c201_ui18_4`` handler on the shared command registry
  and the two reads) and ``read_method_comparison``, the shared read path of the browser and API
  clients.

Django-free: the view adapter is ``engine.workbench.views.method_comparison``. The shipped runtime
connects no owner, so every route refuses with a typed 503 (ADR-260).
"""

from .owner import (
    COMMANDS,
    METHOD_COMPARISON_PURPOSE,
    READS,
    MethodComparisonOwner,
    read_method_comparison,
)

__all__ = [
    "COMMANDS",
    "METHOD_COMPARISON_PURPOSE",
    "READS",
    "MethodComparisonOwner",
    "read_method_comparison",
]
