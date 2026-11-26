"""The seven additive account wire operations consumed by the fixed HTML form adapters."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from pathlib import Path
from types import MappingProxyType
from typing import Any

from engine.foundation.fund02 import RefError, VersionRef
from engine.foundation.fund02.conformance import load_source

BASE = Path(__file__).resolve().parents[3] / "docs/design/platform_v0_5"
PINS = {
    "account-operations.json": "334dae65f32731de598159234ee710039f206025a19020d637c0f050b87d1f44",
    "account.openapi.json": "a2805b84ccaf455d3ab96194441b306a559a16d96e3d28b39f7827b9f2e314d1",
    "activation.schema.json": "37aefb39eda8beb6bcb956d41fc69f83e312255f1a0f81f6a8e0558a88b11737",
    "browser-permission-bindings.json": (
        "2d8977bb73d49e1cf09bb285dedd248c4606ca870ab986e6a081af4ef9914f68"
    ),
}


@dataclass(frozen=True, slots=True)
class AccountOperation:
    name: str
    method: str
    path: str
    request_schema: str
    response_schema: str
    success_status: int
    owner_required: bool
    proof: str
    current_checks: str
    recent_auth_seconds: int | None
    security: tuple[tuple[str, ...], ...]
    fields: tuple[str, ...]

    @property
    def form_fields(self) -> frozenset[str]:
        fields = frozenset(self.fields)
        return fields - {"purpose"} if self.name == "requestRecovery" else fields


def _source(name: str) -> dict[str, Any]:
    data = (BASE / name).read_bytes()
    load_source(data, PINS[name], name)
    record: dict[str, Any] = json.loads(data)
    return record


@cache
def _artifact_ref_kinds() -> frozenset[str]:
    schema = _source("activation.schema.json")["$defs"]["ArtifactRef"]
    return frozenset(schema["properties"]["kind"]["enum"])


def valid_signup_reference(value: Any) -> bool:
    """Activation's ArtifactRef narrows the four-member FUND02 VersionRef."""
    try:
        ref = VersionRef.from_json(value)
    except RefError:
        return False
    return ref.kind in _artifact_ref_kinds() and len(ref.id) <= 256 and len(ref.version) <= 256


@cache
def account_operations() -> Mapping[str, AccountOperation]:
    rows = _source("account-operations.json")["operations"][:7]
    bindings = _source("browser-permission-bindings.json")["operations"][18:25]
    api = _source("account.openapi.json")
    schemas = _source("activation.schema.json")["$defs"]
    result = {}
    for row, binding in zip(rows, bindings, strict=True):
        name = row["operation_id"]
        wire = api["paths"][row["path"]][row["method"]]
        if (
            binding["method"],
            binding["path"],
            binding["operation_id"],
            binding["security_alternatives"],
        ) != (row["method"], row["path"], wire["operationId"], wire["security"]) or wire[
            "operationId"
        ] != name:
            raise ValueError("account wire binding differs")
        result[name] = AccountOperation(
            name,
            row["method"].upper(),
            row["path"],
            row["request_schema"],
            row["response_schema"],
            row["success_status"],
            row["owner_session_required"],
            binding["permission_or_proof"],
            binding["current_checks"],
            binding["recent_auth_seconds"],
            tuple(tuple(alt) for alt in wire["security"]),
            tuple(schemas[row["request_schema"]]["required"]),
        )
    return MappingProxyType(result)
