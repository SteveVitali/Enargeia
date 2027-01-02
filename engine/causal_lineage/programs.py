"""What an activation rests on, by its stored C202 bodies.

Every assertion names its activation. The activation names its program, reviews, evaluations and
promotion, and its dependency manifest names every model, prompt, ontology, rule and schema of the
program: so a changed model reaches the assertions it helped to make. The manifest is the closure
(C202 ``closure_complete``): each entry says all that it needs, so an entry is read with it, and so
is the program, which names the same manifest (``semantic_eligibility`` accepts no other).

An activation is unread when its body or its manifest's is not kept here, has another shape than
C202's, or is stored under a logical digest that is not its own (ADR-294). The digest that the
assertion names it by is not compared again here, and a body that was registered under another
digest profile is taken as stored.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
from typing import Any, Final

from engine.canonical_commits import conforms
from engine.schemas import C202

from .nodes import VERSIONLESS
from .records import Doc, Edge, Node

ACTIVATION: Final = "ActivationBinding"
MANIFEST: Final = "DependencyManifest"
PROGRAM: Final = "SemanticProgram"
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

# C202's own word for a record of F1.
_F1: Final[Mapping[str, str]] = {
    "source_resource": "F1.SourceResource", "field_policy": "F1.FieldPolicy",
    "use_decision": "F1.AdmissionDecision",
}  # fmt: skip


def read_program(
    node: Node, body_of: Callable[[Node], Doc | None]
) -> tuple[set[Edge], set[Node]] | None:
    """Every edge from the activation ``node`` upwards, and the nodes that are read with it."""
    body = body_of(node)
    if body is None or not _is(node, body, ACTIVATION):
        return None
    edges = set(activation_edges(node, body))
    manifest = _named(body["dependency_manifest_ref"])
    closure = body_of(manifest)
    if closure is None or not _is(manifest, closure, MANIFEST):
        return None
    program = _named(body["program_ref"])
    edges.add(Edge(program, manifest, *_MAPPING, "/dependency_manifest_ref"))
    edges |= set(manifest_edges(manifest, closure))
    return edges, {node, program, manifest, *(_named(e["ref"]) for e in closure["entries"])}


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


def _is(node: Node, body: Doc, kind: str) -> bool:
    return conforms(body, C202, kind) and _named(body["artifact"]) == node


def _named(ref: Mapping[str, Any]) -> Node:
    """The record of a C202 reference under the name that an accepted assertion has for it."""
    kind = _F1.get(ref["kind"], str(ref["kind"]))
    return kind, str(ref["id"]), "" if kind in VERSIONLESS else str(ref.get("version") or "")


__all__ = [
    "ACTIVATION",
    "ENTRY_ROLES",
    "MANIFEST",
    "PROGRAM",
    "activation_edges",
    "manifest_edges",
    "read_program",
]
