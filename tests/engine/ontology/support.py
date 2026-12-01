"""Builders shared by the ontology registry tests: pinned design documents, decoded versions and
a registry walked through its lifecycle.

``pinned(path)`` reads a design document under the exact SHA-256 the FUND05 packet records for it
(the packet's documentary roots), so a test never reads an unpinned copy. ``registered`` creates a
module version; ``activated`` walks it through an independent review and activation, citing
exactly the references the registry publishes.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from functools import cache
from typing import Any

from engine.codec import Json, load_pinned_json
from engine.ontology import (
    REVIEW_RUBRIC,
    ModuleState,
    OntologyRegistry,
    VersionRecord,
    activation_target,
    decode_module_version,
    impact,
)
from tests.support.paths import REPO_ROOT, packet

REALM = "synthetic"
T0 = datetime(2026, 1, 1, tzinfo=UTC)
AUTHOR, REVIEWER, OPERATOR = "principal-author", "principal-reviewer", "principal-operator"


def _decode(value: Any, nodes: list[Any]) -> Any:
    if isinstance(value, dict):
        if set(value) == {"$pack"}:
            return _decode(nodes[value["$pack"]], nodes)
        return {k: _decode(v, nodes) for k, v in value.items()}
    if isinstance(value, list):
        return [_decode(v, nodes) for v in value]
    return value


@cache
def _pins() -> dict[str, str]:
    """Design path -> SHA-256, from the FUND05 packet's documentary roots."""
    raw = json.loads((packet("FUND05") / "contracts.json").read_text(encoding="utf-8"))
    roots = _decode(raw["roots"], raw["nodes"])
    sources = [r["source"] for r in roots if "original_sha256" in r.get("source", {})]
    return {source["path"]: source["original_sha256"] for source in sources}


def pinned(path: str) -> Json:
    """The exact codec value of a pinned design document (``docs/design/...``)."""
    return load_pinned_json((REPO_ROOT / path).read_bytes(), _pins()[path], path)


def at(seconds: int) -> datetime:
    return T0 + timedelta(seconds=seconds)


def registered(
    registry: OntologyRegistry, document: dict[str, Any], author: str = AUTHOR, seconds: int = 0
) -> VersionRecord:
    """Create (no parent) or revise (a parent) one version from ``document``."""
    version = decode_module_version(document)
    if version.parent_ref is None:
        return registry.create(REALM, version, author, f"cmd-{version.version}", at(seconds))
    return registry.revise(
        REALM, version.module_id, version, author, f"cmd-{version.version}", at(seconds)
    )


def state(registry: OntologyRegistry, module_id: str) -> ModuleState:
    found = registry.module(REALM, module_id)
    assert found is not None
    return found


def approve(
    registry: OntologyRegistry, module_id: str, reviewer: str = REVIEWER, decision: str = "approve"
) -> Any:
    current = state(registry, module_id)
    impact_ref, _ = impact(current, current.head, "activate")
    return registry.review(
        REALM,
        module_id,
        current.head.ref,
        decision,
        reviewer,
        (REVIEW_RUBRIC, impact_ref, (), ()),
        f"review-{len(current.reviews)}",
        at(10),
    )


def activate(registry: OntologyRegistry, module_id: str, operator: str = OPERATOR) -> VersionRecord:
    """Activate the exact activation target, citing its approving review and impact."""
    current = state(registry, module_id)
    target = activation_target(current)
    approval = current.approval(target)
    readouts = () if approval is None else (approval.ref,)
    impact_ref, _ = impact(current, target, "activate")
    return registry.activate(
        REALM,
        module_id,
        target.ref,
        operator,
        (REVIEW_RUBRIC, impact_ref, readouts),
        f"activate-{target.version.version}",
        at(20),
    )


def activated(registry: OntologyRegistry, document: dict[str, Any]) -> VersionRecord:
    record = registered(registry, document)
    approve(registry, record.version.module_id)
    return activate(registry, record.version.module_id)
