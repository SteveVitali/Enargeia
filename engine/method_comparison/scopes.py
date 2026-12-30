"""Whether an arm's scope lies within the frozen promotion predicate's ``max_scope`` (F201: a
promotion is scoped, never wider than the predicate allows; ADR-261 §3).

Every member of the C202 ``Scope`` is compared: the task kind, relation class, consequence class and
population are equal, and the families (the horizon), sources, jurisdictions and representation
versions are each named and among the maximum's. An empty list names nothing: it is unknown, and an
unknown scope lies within only a maximum that names nothing there either.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

_SINGLE: Final = ("task_kind", "relation_class", "consequence_class", "population_ref")
_LISTS: Final = ("family_ids", "source_refs", "jurisdictions", "representation_versions")


def scope_beyond(scope: Mapping[str, Any], maximum: Mapping[str, Any]) -> tuple[str, ...]:
    """The members in which ``scope`` is not shown to lie within ``maximum`` (empty: within)."""
    beyond = [name for name in _SINGLE if scope.get(name) is None or scope[name] != maximum[name]]
    for name in _LISTS:
        named, allowed = scope.get(name), list(maximum[name])
        within = named is not None and all(v in allowed for v in named)
        if not within or bool(named) is not bool(allowed):
            beyond.append(name)
    return tuple(beyond)
