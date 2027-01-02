"""AC-AUTH: every body this owner interprets, renders, compares or hashes is in the complete
materialized closure of its pinned packet, and is exactly the current design bytes.

The packet (``docs/build/planning/v09/packets/SEM01C/contract.factored.json``) is decoded by its
own stated rule (``readable-json-object-overrides/1``); from the interpreted roots (C202
``MappingProposal``, ``MappingEdge``, ``JoinabilityProposal``, ``ApprovedJoinContract``,
``SemanticReviewDecision``, ``SemanticMappingProfile``, ``SemanticEvidenceView``, ``SemanticRule``
and ``EmissionRule``; E201 the wire bodies of the sixteen owned operations,
``OntologyExtensionDraft``, ``OntologyVersion`` (the extension's proposed signature),
``ControlInput``, ``ReviewInput``, ``Operation``, ``Problem`` and ``ResourceState``) every ``$ref``
is followed through the actual design documents. Each definition reached must be a selection of the
packet with exactly its current body, and each source file must still have its pinned original
SHA-256. A missing body would stop the ticket (no summary replaces it). The generic E201
``AuthoredDocument`` union is not a root: the packet delegates it to its producer (the shared
authoring dispatcher) as a selected closed variant of exactly the ``OntologyExtensionDraft`` kind,
which this owner contributes through ``with_kind``. Every other cited artifact (predicates,
ontology references, workloads, evidence documents, migration plans) is compared by exact identity
through the ``ProposalReferences`` seam, never read (ADR-188).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from engine.codec import resolve_pointer
from tests.support.paths import REPO_ROOT

PACKET = REPO_ROOT / "docs/build/planning/v09/packets/SEM01C/contract.factored.json"
DESIGN = "docs/design/engine-phase2/"
C201, C202, E201 = (
    f"{DESIGN}C201-contracts.json",
    f"{DESIGN}C202-contracts.json",
    f"{DESIGN}E201-contracts.json",
)
F1 = "docs/design/F1_artifacts/P01_contract.json"
OPERATIONS = (
    *(f"sem_c04_{i}" for i in range(1, 8)),
    "e201_semantic_join_proposals_post",
    "e201_semantic_join_proposals_get",
    "e201_semantic_joins_get",
    *(f"sem_c12_{i}" for i in range(1, 7)),
)
CLOSURE_SIZE = 69  # the roots and their transitive definitions, counted once
ROOTS = (
    *(
        (C202, f"/$defs/{name}")
        for name in (
            "MappingProposal",
            "MappingEdge",
            "JoinabilityProposal",
            "ApprovedJoinContract",
            "SemanticReviewDecision",
            "SemanticMappingProfile",
            "SemanticEvidenceView",
            "SemanticRule",
            "EmissionRule",
        )
    ),
    *((E201, f"/$defs/Wire_{op}") for op in OPERATIONS),
    *(
        (E201, f"/$defs/{name}")
        for name in (
            "OntologyExtensionDraft",
            "OntologyVersion",
            "ControlInput",
            "ReviewInput",
            "Operation",
            "Problem",
            "ResourceState",
        )
    ),
)


def _expand(value: Any, dictionary: dict[str, Any]) -> Any:
    """The packet's decode rule: ``$packet_value`` expands recursively; ``$packet_object``
    expands the whole entry, deletes exactly ``delete`` and sets exactly ``set``."""
    if isinstance(value, dict):
        if set(value) == {"$packet_value"}:
            return _expand(dictionary[value["$packet_value"]], dictionary)
        if "$packet_object" in value:
            base = dict(_expand(dictionary[value["$packet_object"]], dictionary))
            for name in value.get("delete", []):
                del base[name]
            for name, item in value.get("set", {}).items():
                base[name] = _expand(item, dictionary)
            return base
        return {k: _expand(v, dictionary) for k, v in value.items()}
    if isinstance(value, list):
        return [_expand(v, dictionary) for v in value]
    return value


def _decoded() -> dict[str, Any]:
    raw = json.loads(PACKET.read_text(encoding="utf-8"))
    assert raw["encoding"] == "readable-json-object-overrides/1"
    (root,) = _expand(raw["roots"], raw["dictionary"])
    decoded: dict[str, Any] = root
    return decoded


def _document(path: str) -> Any:
    return json.loads((REPO_ROOT / path).read_text(encoding="utf-8"))


def _target(ref: str, path: str, uris: dict[str, str]) -> tuple[str, str]:
    base, _, fragment = ref.partition("#")
    if base == "":
        file = path
    elif base in uris:
        file = uris[base]
    else:
        file = DESIGN + base
    if file == F1 and not fragment.startswith("/type_system"):
        fragment = "/type_system/schema" + fragment
    return file, fragment


def _refs(value: Any) -> list[str]:
    if isinstance(value, dict):
        found = [value["$ref"]] if isinstance(value.get("$ref"), str) else []
        return found + [r for v in value.values() for r in _refs(v)]
    if isinstance(value, list):
        return [r for v in value for r in _refs(v)]
    return []


def test_every_interpreted_body_is_in_the_materialized_closure() -> None:
    packet = _decoded()
    sources = {k: v["path"] for k, v in packet["sources"].items()}
    selected = {(sources[s["source"]], s["selector"]): s["body"] for s in packet["selections"]}
    uris = {b["uri"]: b["source_path"] for b in packet["uri_bindings"]}
    uris["urn:enargeia:schema:F1:1.0.0"] = F1
    documents = {path: _document(path) for path in set(sources.values())}
    seen: set[tuple[str, str]] = set()
    pending = list(ROOTS)
    missing: list[tuple[str, str]] = []
    while pending:
        path, selector = pending.pop()
        if (path, selector) in seen:
            continue
        seen.add((path, selector))
        body = resolve_pointer(documents[path], selector)
        if selected.get((path, selector)) != body:
            missing.append((path, selector))
        pending += [_target(ref, path, uris) for ref in _refs(body)]
    assert missing == []
    assert (
        len(seen) == CLOSURE_SIZE
    )  # the closure is real: the roots and their transitive definitions


def test_the_packet_sources_are_the_current_design_bytes() -> None:
    packet = _decoded()
    for source in packet["sources"].values():
        data = (REPO_ROOT / source["path"]).read_bytes()
        pinned = source.get("original_sha256", source["effective_file_sha256"])
        assert hashlib.sha256(data).hexdigest() == pinned, source["path"]


def test_the_authored_document_union_is_a_delegated_closed_variant() -> None:
    packet = _decoded()
    delegated = [
        e for e in packet["delegated_edges"]
        if e["source"] == [E201, "/$defs/AuthoredDocument"]
    ]  # fmt: skip
    assert delegated
    assert all(e["edge_class"] == "selected_closed_variant" for e in delegated)
    assert all(e["selected_kinds"] == ["OntologyExtensionDraft"] for e in delegated)
    selectors = {(s["source"], s["selector"]) for s in packet["selections"]}
    assert all(sel != "/$defs/AuthoredDocument" for _, sel in selectors)
