"""The D202 content categories and their exact allocation keys (D201 §4.5, canonical §11.4).

A content item's allocation key is the UTF-8 canonical-JSON string (the one codec's encoding)
of ``[category, identity]`` (``engine.canonical_commits.allocation_key``, never a hash).
The category is the exact ``ContentManifest`` field name the item is listed under; the identity is:

* an assertion effect (``assertion_effects``): its ``effect_id``;
* a versioned plan or attachment (``membership_plans``, ``relation_plans``,
  ``support_attachments``): ``[kind, id, version]`` of its own ``artifact``;
* a publication reset obligation (a ``VersionRef``): ``[kind, id, version]``;
* a closure (``closure_refs``, a ``LogicalRef``): the complete reference as listed.

``ContentCounts`` counts the same items under its own member names (``COUNT_NAMES``).
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Final

from engine.canonical_commits import allocation_key

CATEGORIES: Final = (
    "assertion_effects",
    "membership_plans",
    "relation_plans",
    "closure_refs",
    "publication_reset_obligations",
    "support_attachments",
)
# The ContentCounts member that counts each category's items.
COUNT_NAMES: Final[Mapping[str, str]] = {
    "assertion_effects": "assertions",
    "membership_plans": "memberships",
    "relation_plans": "relations",
    "closure_refs": "closures",
    "publication_reset_obligations": "publication_obligations",
    "support_attachments": "support_attachments",
}
_VERSIONED_ARTIFACT: Final = frozenset(
    {"membership_plans", "relation_plans", "support_attachments"}
)


def identity_of(category: str, item: Mapping[str, Any]) -> Any:
    """The allocation identity of one schema-valid item of ``category`` (module docstring)."""
    if category == "assertion_effects":
        return item["effect_id"]
    if category in _VERSIONED_ARTIFACT:
        artifact = item["artifact"]
        return [artifact["kind"], artifact["id"], artifact["version"]]
    if category == "publication_reset_obligations":
        return [item["kind"], item["id"], item["version"]]
    if category == "closure_refs":
        return dict(item)
    raise ValueError(f"not a D202 content category: {category!r}")


def effect_key(category: str, item: Mapping[str, Any]) -> str:
    """The exact allocation key of one item (module docstring)."""
    return allocation_key(category, identity_of(category, item))
