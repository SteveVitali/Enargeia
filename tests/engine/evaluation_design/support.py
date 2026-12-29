"""The decoder oracle of the evaluation design tests and a refusal helper.

``oracle()`` is the one schema validator over the one registry extended with the E201 evaluation
definitions the closed decoders read (E201 is not a production selection; its bytes are checked
against the SHA-256 the EVAL01A packet pins): an independent check of the decoders, never a
second production validator (ADR-178 §2, ADR-225 §2).
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from functools import cache
from typing import Any

import pytest

from engine.codec import unescape
from engine.evaluation_design import E201, MILESTONE_KIND, O207, O208, DesignRefusal
from engine.schemas import (
    D201,
    D202,
    SchemaDocument,
    SchemaValidator,
    Selection,
    schema_registry,
)
from tests.support.paths import REPO_ROOT

E201_PATH = "docs/design/engine-phase2/E201-contracts.json"
E201_SHA256 = "2ec338fc52a1c8d26093b1026a884a9a8f4c0bcb6beb6b0225ec6c026ccd8ba0"
E201_DOCUMENT = SchemaDocument(path=E201_PATH, uri=E201, version="1", sha256=E201_SHA256)
# The definitions the decoders and the owner's wire bodies are checked against; the oracle
# registers their whole E201 closure (``closure``), so every local ``$ref`` resolves.
ROOTS = (
    "ConfidenceMethod",
    "EvaluationMetricPolicy",
    "EvaluationOpportunityManifest",
    "EvaluationRubric",
    "EvaluationRuleSet",
    "EvaluationSplitInspection",
    "EvaluationSplitPolicy",
    "FrameDraft",
    "LabelDecision",
    "MinimumSamplePolicy",
    "PromotionPredicate",
    "StrataPolicy",
    "StudyProtocolV1",
    "Operation",
    "Problem",
    "Wire_e201_eval_1",
    "Wire_e201_eval_2",
    "Wire_e201_eval_3",
    "Wire_e201_evaluation_metric_policies_get",
    "Wire_e201_evaluation_split_policies_get",
    "Wire_e201_evaluationrubric_inspect",
)


@cache
def e201_defs() -> dict[str, Any]:
    defs: dict[str, Any] = json.loads((REPO_ROOT / E201_PATH).read_bytes())["$defs"]
    return defs


def closure(roots: tuple[str, ...]) -> tuple[str, ...]:
    """Every E201 definition reachable from ``roots`` through local ``$ref`` (sorted)."""
    defs, prefix = e201_defs(), f"{E201}#/$defs/"
    found: set[str] = set()
    pending = list(roots)
    while pending:
        name = pending.pop()
        if name in found:
            continue
        found.add(name)
        stack: list[Any] = [defs[name]]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                target = node.get("$ref")
                if isinstance(target, str) and target.startswith(prefix):
                    pending.append(target.removeprefix(prefix))
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)
    return tuple(sorted(found))


@cache
def oracle() -> SchemaValidator:
    registered = {entry.uri for entry in schema_registry().entries()}
    selections = [
        Selection(E201_DOCUMENT, f"/$defs/{name}")
        for name in closure(ROOTS)
        if f"{E201}#/$defs/{name}" not in registered
    ]
    registry = schema_registry().extend("EVALUATION-DESIGN-TEST-ORACLE", selections)
    return SchemaValidator(registry)


def oracle_valid(instance: Any, definition: str) -> bool:
    result = oracle().validate(
        instance, E201, f"/$defs/{definition}", version="1", digest=E201_SHA256
    )
    return bool(result.valid)


# --- the milestone protocol oracle (PROOF03A, ADR-238) -------------------------------------------
# ``milestone_oracle()`` is the one schema validator over the one registry extended with the
# effective O207 contracts (the committed O207 bytes with the O208 owner overlay's O207 edits
# applied, checked against the planning ``effective-index.json`` effective SHA-256), the committed
# O208 contracts (their ``BusinessProtocol`` is the effective one) and the E201 closure above.

DESIGN = "docs/design/engine-phase2"
O207_PATH = f"{DESIGN}/O207-contracts.json"
O208_PATH = f"{DESIGN}/O208-contracts.json"
O208_OVERLAY = f"{DESIGN}/O208-owner-overlay.json"
EFFECTIVE_INDEX = "docs/build/planning/v09/effective-index.json"


def _index_entry(path: str) -> Mapping[str, Any]:
    index = json.loads((REPO_ROOT / EFFECTIVE_INDEX).read_bytes())
    found: Mapping[str, Any] = next(e for e in index["files"] if e["path"] == path)
    return found


def _set(doc: Any, pointer: str, value: Any) -> None:
    path = [unescape(p) for p in pointer.removeprefix("/").split("/")]
    node = doc
    for part in path[:-1]:
        node = node[int(part)] if isinstance(node, list) else node[part]
    node[int(path[-1]) if isinstance(node, list) else path[-1]] = value


@cache
def effective_o207_bytes() -> bytes:
    """The effective O207 contracts: the committed bytes (checked against their original
    SHA-256) with the O208 overlay's O207 edits, in the packet's indented representation, checked
    against the effective SHA-256 the planning index pins."""
    entry = _index_entry(O207_PATH)
    raw = (REPO_ROOT / O207_PATH).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == entry["original_sha256"]
    doc = json.loads(raw)
    overlay = json.loads((REPO_ROOT / O208_OVERLAY).read_bytes())
    for change in overlay["changes"]:
        if change["file"] == O207_PATH:
            _set(doc, change["selector"], change["new_value"])
    effective = (json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode()
    assert hashlib.sha256(effective).hexdigest() == entry["effective_file_sha256"]
    return effective


D202_PASS_THROUGH = ("TypeRef", "Extent", "PredicateRef")


@cache
def oracle_o207_bytes() -> bytes:
    """The effective O207 contracts as the oracle registers them: ``effective_o207_bytes`` with
    each reference to a D202 pass-through definition (D202 ``TypeRef``, ``Extent`` and
    ``PredicateRef`` are exactly ``{"$ref": "D201-contracts.json#/$defs/<same name>"}``, a
    file-relative reference no URN-based registry resolves) replaced by the D201 definition it
    names. The equivalence is asserted on the committed D202 bytes; nothing else changes."""
    d202 = json.loads((REPO_ROOT / D202.path).read_bytes())["$defs"]
    prefix = f"{D202.uri}#/$defs/"
    for name in D202_PASS_THROUGH:
        assert d202[name] == {"$ref": f"D201-contracts.json#/$defs/{name}"}
    doc = json.loads(effective_o207_bytes())

    def rewrite(node: Any) -> None:
        if isinstance(node, dict):
            target = node.get("$ref")
            if type(target) is str and target.startswith(prefix):
                name = target.removeprefix(prefix)
                if name in D202_PASS_THROUGH:
                    node["$ref"] = f"{D201.uri}#/$defs/{name}"
            for value in node.values():
                rewrite(value)
        elif isinstance(node, list):
            for value in node:
                rewrite(value)

    rewrite(doc)
    return (json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode()


@cache
def milestone_oracle() -> SchemaValidator:
    oracle_bytes = oracle_o207_bytes()
    o207 = SchemaDocument(O207_PATH, O207, "1", hashlib.sha256(oracle_bytes).hexdigest())
    o208_sha = _index_entry(O208_PATH)["original_sha256"]
    o208 = SchemaDocument(O208_PATH, O208, "1", o208_sha)
    registered = {entry.uri for entry in schema_registry().entries()}
    e201 = [
        Selection(E201_DOCUMENT, f"/$defs/{name}")
        for name in closure((*ROOTS, "StudyProtocolRef", "VersionedRef"))
        if f"{E201}#/$defs/{name}" not in registered
    ]
    own = [
        Selection(o207, f"/$defs/{name}")
        for name in (
            "MilestoneProtocolV1",
            "MilestoneProtocolV1Ref",
            "IdentityScope",
            "SourcePopulation",
            "Threshold",
        )
    ] + [Selection(o208, "/$defs/BusinessProtocol")]
    own += [
        Selection(D201, f"/$defs/{name}")
        for name in ("TypeRef", "Extent", "PredicateRef", "Id", "Point")
        if f"{D201.uri}#/$defs/{name}" not in registered
    ]
    registry = schema_registry().extend(
        "MILESTONE-PROTOCOL-TEST-ORACLE", [*e201, *own], sources={O207_PATH: oracle_bytes}
    )
    return SchemaValidator(registry)


def milestone_valid(instance: Any, definition: str = MILESTONE_KIND) -> bool:
    digest = hashlib.sha256(oracle_o207_bytes()).hexdigest()
    result = milestone_oracle().validate(
        instance, O207, f"/$defs/{definition}", version="1", digest=digest
    )
    return bool(result.valid)


def refusal(act: Callable[[], Any]) -> DesignRefusal:
    with pytest.raises(DesignRefusal) as caught:
        act()
    return caught.value
