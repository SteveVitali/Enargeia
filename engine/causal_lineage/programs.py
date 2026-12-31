"""What an activation rests on, by its stored C202 bodies.

Every assertion names its activation. The activation names its program, reviews, evaluations and
promotion, and its dependency manifest names every model, prompt, ontology, rule and schema of the
program: so a changed model reaches the assertions it helped to make. An activation whose body, or
whose manifest's body, is not kept here as it was named is unread (ADR-294).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any, Final

from .records import Doc, Edge, Node

ACTIVATION: Final = "ActivationBinding"
MANIFEST: Final = "DependencyManifest"
# The members of an activation, and how each influenced what was made under it.
_MEMBERS: Final = {
    "program_ref": ("inference", "mapping"),
    "dependency_manifest_ref": ("inference", "mapping"),
    "compile_record_ref": ("inference", "mapping"),
    "profile_review_ref": ("control", "policy"),
    "evaluation_refs": ("model", "calibration"),
    "replay_impact_ref": ("control", "policy"),
    "promotion_decision_ref": ("control", "policy"),
    "task_policy_ref": ("control", "policy"),
    "authority_ref": ("control", "policy"),
}
_MAPPING, _MODEL, _POLICY = (
    ("inference", "mapping"),
    ("model", "calibration"),
    ("control", "policy"),
)
# The closed roles of an entry of a C202 manifest.
ENTRY_ROLES: Final[Mapping[str, tuple[str, str]]] = {
    "profile": _MAPPING, "proposal": _MAPPING, "ontology": ("inference", "ontology"),
    "compiler": _MAPPING, "runtime": _MAPPING, "operator_registry": _MAPPING,
    "operator": _MAPPING, "rule": _MAPPING, "join": _MAPPING, "review": _POLICY,
    "model": _MODEL, "prompt": _MODEL, "schema": _MAPPING, "task_policy": _POLICY,
    "budget": _POLICY, "package": _MAPPING, "evidence": ("feature", "evidence"),
    "test": _MODEL, "dependency": _MAPPING,
}  # fmt: skip


def activation_edges(node: Node, body: Doc) -> Iterator[Edge]:
    for member, (role, kind) in _MEMBERS.items():
        named = body[member]
        for ref in named if isinstance(named, (list, tuple)) else [named]:
            yield Edge(node, _named(ref), role, kind, f"/{member}")


def manifest_edges(node: Node, body: Doc) -> Iterator[Edge]:
    """Each entry, and what the entry itself needs."""
    for entry in body["entries"]:
        role, kind = ENTRY_ROLES[entry["role"]]
        named = _named(entry["ref"])
        yield Edge(node, named, role, kind, "/entries")
        for needed in entry["requires"]:
            parent = _named(needed)
            if parent != named:
                yield Edge(named, parent, "inference", "mapping", "/entries/requires")


def _named(ref: Mapping[str, Any]) -> Node:
    return str(ref["kind"]), str(ref["id"]), str(ref.get("version") or "")


__all__ = ["ACTIVATION", "ENTRY_ROLES", "MANIFEST", "activation_edges", "manifest_edges"]
