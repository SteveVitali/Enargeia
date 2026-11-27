"""The seven additive account wire operations consumed by the fixed HTML form adapters.

The operations are selected by ``operation_id`` (the operations the account routes adapt, in
``routes.ACCOUNT``) from the pinned platform account documents in the repository checkout.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache
from types import MappingProxyType
from typing import Any, Final

from engine.checkout import repository_root
from engine.codec import RefError, VersionRef

from .documents import pinned_document
from .routes import ACCOUNT

# Repository-relative location of the pinned platform account documents.
BASE: Final = "docs/design/platform_v0_5"
# The account operations the HTML forms adapt, each from exactly one route.
FORM_OPERATION_IDS: Final = frozenset(op for ops in ACCOUNT.values() for op in ops)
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
    record: dict[str, Any] = pinned_document(repository_root() / BASE / name, PINS[name])
    return record


def _selected(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The rows of the form operations, in document order; each must occur exactly once."""
    selected = [row for row in rows if row["operation_id"] in FORM_OPERATION_IDS]
    if sorted(row["operation_id"] for row in selected) != sorted(FORM_OPERATION_IDS):
        raise ValueError("account operation rows differ")
    return selected


@cache
def _artifact_ref_kinds() -> frozenset[str]:
    schema = _source("activation.schema.json")["$defs"]["ArtifactRef"]
    return frozenset(schema["properties"]["kind"]["enum"])


def valid_signup_reference(value: Any) -> bool:
    """Activation's ArtifactRef narrows the four-member codec ``VersionRef``."""
    try:
        ref = VersionRef.from_json(value)
    except RefError:
        return False
    return ref.kind in _artifact_ref_kinds() and len(ref.id) <= 256 and len(ref.version) <= 256


@cache
def account_operations() -> Mapping[str, AccountOperation]:
    rows = _selected(_source("account-operations.json")["operations"])
    bindings = _selected(_source("browser-permission-bindings.json")["operations"])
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
