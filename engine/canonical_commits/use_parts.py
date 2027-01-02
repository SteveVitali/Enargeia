"""What a use is of: the exact resources and field policies that its request names. One rule for
every owner that has to say whether some uses cover the records that they are given for (moved here
from ``engine.generation_releases``, ADR-340 §1)."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping
from typing import Any

from .refusals import CommitRefusal

Part = tuple[str, str, str]  # the member of the request, and the ID and version that it names


def parts_of(binding: Mapping[str, Any]) -> frozenset[Part]:
    """The resources and the field policies that a use is of."""
    scope = binding["f1_evaluation"]["request_scope"]
    return frozenset(
        (member, str(r["id"]), str(r["version"]))
        for member in ("resource_versions", "field_policy_versions")
        for r in scope[member]
    )


def require_parts_covered(
    needed: Iterable[Collection[Part]], uses: Iterable[Mapping[str, Any]]
) -> None:
    """Refuse uses that, taken together, leave out any part of anything that is ``needed``. Whether
    a use stands now is its gate's to say."""
    named = frozenset(part for use in uses for part in parts_of(use))
    if any(frozenset(parts) - named for parts in needed):
        raise CommitRefusal("use_not_covering", "forbidden")


__all__ = ["Part", "parts_of", "require_parts_covered"]
