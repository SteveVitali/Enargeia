"""AC-AUTH: every body this owner interprets, renders, compares or hashes is in the complete
materialized closure of its pinned packet, and is exactly the current design bytes.

The packet (``docs/build/planning/v09/packets/SEM01B/contract.factored.json``) is decoded by its own
stated rule (``readable-json-object-overrides/1``); from the interpreted roots (C202
``SemanticMappingProfile``, ``DomainKnowledgePackage``, ``SemanticReviewDecision``,
``SemanticEvidenceView``; E201 ``KnowledgeDefinition``, ``RetrievalManifest``, ``OntologyVersion``;
F1 ``UseEvaluation``; the E201 wire bodies of the fourteen owned operations and of the shared
review decision, ``ControlInput``, ``ReviewInput``, ``StatusDocument``, ``Operation`` and
``Problem``) every ``$ref`` is followed through the actual design documents. Each definition reached
must be a selection of the packet with exactly its current body, and each source file must still
have its pinned original SHA-256. A missing body would stop the ticket (no summary replaces it).
No producer body outside the closure is interpreted: the other artifacts a package cites (rules,
examples, counterexamples, rubrics) are carried by exact identity and returned whole, never
interpreted (ADR-178 §2).
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from engine.codec import resolve_pointer
from tests.support.paths import REPO_ROOT

PACKET = REPO_ROOT / "docs/build/planning/v09/packets/SEM01B/contract.factored.json"
DESIGN = "docs/design/engine-phase2/"
C201, C202, E201 = (
    f"{DESIGN}C201-contracts.json",
    f"{DESIGN}C202-contracts.json",
    f"{DESIGN}E201-contracts.json",
)
F1 = "docs/design/F1_artifacts/P01_contract.json"
OPERATIONS = (
    *(f"sem_c02_{i}" for i in range(1, 7)),
    *(f"sem_c03_{i}" for i in range(1, 9)),
    "sem_review_decisions_create",
)
ROOTS = (
    *(
        (C202, f"/$defs/{name}")
        for name in (
            "SemanticMappingProfile",
            "DomainKnowledgePackage",
            "SemanticReviewDecision",
            "SemanticEvidenceView",
        )
    ),
    (F1, "/type_system/schema/$defs/UseEvaluation"),
    *((E201, f"/$defs/Wire_{op}") for op in OPERATIONS),
    *(
        (E201, f"/$defs/{name}")
        for name in (
            "ControlInput",
            "ReviewInput",
            "StatusDocument",
            "Operation",
            "Problem",
            "KnowledgeDefinition",
            "RetrievalManifest",
            "OntologyVersion",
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
    assert len(seen) >= 50  # the closure is real: the roots and their transitive definitions


def test_the_packet_sources_are_the_current_design_bytes() -> None:
    packet = _decoded()
    for source in packet["sources"].values():
        data = (REPO_ROOT / source["path"]).read_bytes()
        pinned = source.get("original_sha256", source["effective_file_sha256"])
        assert hashlib.sha256(data).hexdigest() == pinned, source["path"]
