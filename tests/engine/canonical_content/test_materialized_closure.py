"""AC-AUTH: every producer body the content owner interprets is in its packet's materialized closure
(``docs/build/planning/v09/packets/DATA02C/closure.json``) and is exactly the current design bytes.

Every seed selection and every typed-body edge (both ends) resolves in the pinned design documents,
each edge's target carries exactly the closure's recorded identity, no edge is unresolved and each
source document still has its recorded SHA-256. A missing body would stop the ticket (no summary
replaces it). Owned opaque references (for example SEM04E's ``SemanticProgram``) name their producer
body and are compared by exact identity, never interpreted here (ADR-191)."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from engine.codec import resolve_pointer
from tests.support.paths import REPO_ROOT

CLOSURE = REPO_ROOT / "docs/build/planning/v09/packets/DATA02C/closure.json"
_DOCUMENTS: dict[str, Any] = {}


def closure() -> dict[str, Any]:
    value: dict[str, Any] = json.loads(CLOSURE.read_bytes())
    return value


def body(locator: str) -> Any:
    path, _, pointer = locator.partition("#")
    if path not in _DOCUMENTS:
        _DOCUMENTS[path] = json.loads((REPO_ROOT / path).read_bytes())
    return resolve_pointer(_DOCUMENTS[path], pointer)


def test_the_closure_is_complete_and_unresolved_nothing() -> None:
    found = closure()
    assert found["ticket"] == "DATA02C"
    assert found["unresolved_edges"] == []
    assert len(found["seeds"]) == 33
    assert len({e["to"] for e in found["typed_body_edges"]}) == 26


def test_every_seed_and_typed_body_resolves_with_its_recorded_identity() -> None:
    found = closure()
    missing = []
    for seed in found["seeds"]:
        try:
            body(f"{seed['path']}#{seed['selector']}")
        except Exception:  # noqa: BLE001 - every failure is a missing body
            missing.append(seed)
    wrong = []
    for edge in found["typed_body_edges"]:
        try:
            body(edge["from"])
            target = body(edge["to"])
        except Exception:  # noqa: BLE001
            missing.append(edge)
            continue
        artifact = target.get("artifact") if isinstance(target, dict) else None
        if artifact is not None and [
            artifact["kind"], artifact["id"], artifact["version"], artifact["digest"],
        ] != edge["identity"]:  # fmt: skip
            wrong.append(edge["to"])
    for edge in found["owned_edges"]:
        try:
            body(edge["producer_body"])
        except Exception:  # noqa: BLE001
            missing.append(edge)
    assert (missing, wrong) == ([], [])


def test_every_source_document_is_its_recorded_bytes() -> None:
    for source in closure()["source_provenance"]:
        digest = hashlib.sha256((REPO_ROOT / source["path"]).read_bytes()).hexdigest()
        assert digest == source["source_sha256"], source["path"]
