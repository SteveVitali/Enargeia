"""The decoder oracle of the evaluation design tests and a refusal helper.

``oracle()`` is the one schema validator over the one registry extended with the E201 evaluation
definitions the closed decoders read (E201 is not a production selection; its bytes are checked
against the SHA-256 the EVAL01A packet pins): an independent check of the decoders, never a
second production validator (ADR-178 §2, ADR-225 §2).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from functools import cache
from typing import Any

import pytest

from engine.evaluation_design import E201, DesignRefusal
from engine.schemas import SchemaDocument, SchemaValidator, Selection, schema_registry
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


def refusal(act: Callable[[], Any]) -> DesignRefusal:
    with pytest.raises(DesignRefusal) as caught:
        act()
    return caught.value
