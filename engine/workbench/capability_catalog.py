"""Read-only, versioned associations from the adopted E201 workbench design.

The byte digests identify documentary sources. Nothing in this inventory issues a
permission, validates a producer instance or registers a producer schema.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

from engine.checkout import repository_root
from engine.codec import load_pinned_json, unescape

from .documents import pinned_document

# Repository-relative locations of the catalog's checkout-only documents.
PLAN: Final = "docs/build/planning/v09"
DESIGN: Final = "docs/design/engine-phase2"
STAGES: Final = ("original", "O207", "O208")
_NAMES = (
    "E201-capabilities",
    "E201-openapi",
    "E201-contracts",
    "O207-owner-overlay",
    "O208-owner-overlay",
)
_INDEX = "2053f08d757e47afb2b857797d2c390bf0428167ad6e0aea1ebef5a42f9cc7c5"
_OWNERS = "5925651b77e397a9e10131ebfbff71441d4eddfd995707cc7fe81b3221224472"


def _document(relative: str, digest: str) -> dict[str, Any]:
    obj: dict[str, Any] = pinned_document(repository_root() / relative, digest)
    return obj


def _body(value: Any) -> bytes:
    """Preserve every JSON member and its order for detached documentary copies."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


@cache
def _entries() -> dict[str, Any]:
    files = _document(f"{PLAN}/effective-index.json", _INDEX)["files"]
    return {Path(entry["path"]).stem: entry for entry in files}


def _source(name: str) -> dict[str, Any]:
    return _document(f"{DESIGN}/{name}.json", _entries()[name]["original_sha256"])


def _replace(doc: dict[str, Any], pointer: str, exists: bool, before: Any, after: Any) -> None:
    path = [unescape(s) for s in pointer.removeprefix("/").split("/")]
    node: Any = doc
    for segment in path[:-1]:
        node = node[int(segment)] if isinstance(node, list) else node[segment]
    key: str | int = int(path[-1]) if isinstance(node, list) else path[-1]
    present = isinstance(node, list) or key in node
    if present != exists or _body(node[key] if present else None) != _body(before):
        raise ValueError(f"documentary overlay before-image differs at {pointer}")
    node[key] = after


def _version(name: str, stage: str, overlays: list[dict[str, Any]]) -> dict[str, Any]:
    doc = _source(name)
    if stage == "original":
        return doc
    entry = _entries()[name]
    for clause in entry["applied_selectors"]:
        if clause["stage"] == "O203-documentary-lookup-only":
            _replace(doc, clause["selector"], True, clause["old"], clause["new"])
    for overlay in overlays:
        for edit in overlay["changes"]:
            if edit["file"] == entry["path"]:
                if (
                    edit.get("baseline_sha256", entry["original_sha256"])
                    != entry["original_sha256"]
                ):
                    raise ValueError("overlay source mismatch")
                _replace(
                    doc, edit["selector"], edit["old_exists"], edit["old_value"], edit["new_value"]
                )
    if stage == "O208":
        # This identity uses the packet's indented documentary representation.
        raw = (json.dumps(doc, ensure_ascii=False, indent=2) + "\n").encode()
        load_pinned_json(raw, entry["effective_file_sha256"], name)
    return doc


@dataclass(frozen=True, slots=True)
class Operation:
    id: str
    handler: str
    permission: str
    _binding: bytes = field(repr=False)
    _http: bytes = field(repr=False)

    def binding(self) -> dict[str, Any]:
        result: dict[str, Any] = json.loads(self._binding)
        return result

    def http(self) -> dict[str, Any]:
        result: dict[str, Any] = json.loads(self._http)
        return result


@dataclass(frozen=True, slots=True)
class Catalog:
    stage: str
    _operations: Mapping[str, Operation] = field(repr=False)
    _book: bytes = field(repr=False)
    _http_meta: bytes = field(repr=False)
    _guards: bytes = field(repr=False)
    _study: bytes = field(repr=False)
    _kinds: bytes = field(repr=False)
    _bootstrap: bytes = field(repr=False)
    _commands: bytes = field(repr=False)

    @property
    def version(self) -> str:
        return f"{self.stage}.{_INDEX}.{_OWNERS}"

    @property
    def operation_ids(self) -> tuple[str, ...]:
        return tuple(self._operations)

    def operation(self, operation_id: str) -> Operation:
        return self._operations[operation_id]

    def alias(self, alias_id: str) -> Operation:
        """A historical operation alias always consumes the existing target handler."""
        target = self.manifest()["operation_aliases"][alias_id]
        return self.operation(target)

    def manifest(self) -> dict[str, Any]:
        value: dict[str, Any] = json.loads(self._book)
        return value

    def http_metadata(self) -> dict[str, Any]:
        value: dict[str, Any] = json.loads(self._http_meta)
        return value

    def source_identities(self) -> dict[str, Any]:
        return _identities()

    def guard_definitions(self) -> dict[str, Any]:
        value: dict[str, Any] = json.loads(self._guards)
        return value

    def study_enforcement(self) -> list[dict[str, Any]]:
        """The complete E201 x-study-enforcement array at this catalog's stage."""
        value: list[dict[str, Any]] = json.loads(self._study)
        return value

    def kind_permissions(self) -> dict[str, Any]:
        value: dict[str, Any] = json.loads(self._kinds)
        return value

    def bootstrap(self) -> dict[str, Any]:
        value: dict[str, Any] = json.loads(self._bootstrap)
        return value

    def command_bootstrap(self) -> dict[str, Any]:
        """The shared command protocol's closed definitions and its five operation bindings."""
        value: dict[str, Any] = json.loads(self._commands)
        return value


def _identities() -> dict[str, Any]:
    return {
        name: {k: _entries()[name][k] for k in ("path", "original_sha256", "effective_file_sha256")}
        for name in _NAMES
    }


def _bindings(book: dict[str, Any], api: dict[str, Any]) -> Mapping[str, Operation]:
    owners = _document(f"{PLAN}/operation-owners.json", _OWNERS)
    joined: dict[str, Operation] = {}
    for cap in book["capabilities"]:
        if cap["operation_ids"] != [row["operation_id"] for row in cap["operations"]]:
            raise ValueError("ordered capability membership differs")
        for row in cap["operations"]:
            key = row["operation_id"]
            path, method = row["route"], row["method"].lower()
            wire = api["paths"][path][method]
            if (
                wire["operationId"],
                wire["x-current-permission"],
                wire["x-effect-contract"]["owner"],
            ) != (key, row["permission"], row["effect_owner"]):
                raise ValueError("HTTP association differs")
            op = Operation(
                key,
                owners[key],
                row["permission"],
                _body(row),
                _body({"method": method, "path": path, "operation": wire}),
            )
            if joined.setdefault(key, op) != op:
                raise ValueError("inconsistent operation membership")
            request = (
                wire.get("requestBody", {})
                .get("content", {})
                .get("application/json", {})
                .get("schema")
            )
            results = [wire.get("x-result-schema")]
            results.extend(
                media["schema"]
                for status, response in wire["responses"].items()
                if status.startswith("2")
                for media in response.get("content", {}).values()
            )
            if request != row["request_schema"] or row["response_schema"] not in results:
                raise ValueError("request or result schema association differs")
            if not set(row.get("milestone_guards", ())) <= set(
                wire.get("x-mandatory-handler-guards", ())
            ):
                raise ValueError("handler guard association differs")
    if joined.keys() != owners.keys() or len(joined) != sum(map(len, api["paths"].values())):
        raise ValueError("operation denominator differs")
    return MappingProxyType(joined)


def _bootstrap(api: dict[str, Any], schema: dict[str, Any], op: Operation) -> bytes:
    names = (
        "Wire_arch_c01_4",
        "CapabilityDescriptor",
        "ActionAvailability",
        "Ref",
        "VersionedRef",
        "UnversionedRef",
        "Problem",
    )
    wire = op.http()
    return _body(
        {
            "identities": _identities(),
            "method": wire["method"].upper(),
            "path": wire["path"],
            "owner": op.handler,
            "operation": wire["operation"],
            "components": api["components"],
            "registry": api["x-contract-registry"],
            "authentication": api["x-authentication"],
            "wire_schema_uri": schema["$id"],
            "definitions": {k: schema["$defs"][k] for k in names},
        }
    )


# The E201 definitions the shared command protocol reads and returns, in dependency order.
COMMAND_DEFINITIONS: Final = (
    "VersionedRef",
    "UnversionedRef",
    "Ref",
    "Scope",
    "Guard",
    "CommandContext",
    "CommandTarget",
    "CommandPrecondition",
    "LookupInput",
    "LookupIdentity",
    "Progress",
    "ActionAvailability",
    "Problem",
    "Operation",
    "LookupResult",
)
COMMAND_OPERATIONS: Final = (
    "e201_precondition_read",
    "e201_ops_2",
    "e201_ops_1",
    "e201_authoring_create",
    "e201_authoring_read",
)


def _commands(schema: dict[str, Any], bindings: Mapping[str, Operation]) -> bytes:
    return _body(
        {
            "wire_schema_uri": schema["$id"],
            "definitions": {k: schema["$defs"][k] for k in COMMAND_DEFINITIONS},
            "operations": {key: bindings[key].http() for key in COMMAND_OPERATIONS},
        }
    )


@cache
def catalog(stage: str = "O208", *, expected_version: str | None = None) -> Catalog:
    """Return a frozen, stage-specific design record. Old readouts retain their own stage."""
    if stage not in STAGES:
        raise ValueError("unknown catalog stage")
    if expected_version is not None and expected_version != f"{stage}.{_INDEX}.{_OWNERS}":
        raise ValueError("catalog version unavailable")
    names = STAGES[1 : STAGES.index(stage) + 1]
    overlays = [_source(name + "-owner-overlay") for name in names]
    book, api, schema = [_version(n, stage, overlays) for n in _NAMES[:3]]
    bindings = _bindings(book, api)
    return Catalog(
        stage,
        bindings,
        _body(book),
        _body({k: v for k, v in api.items() if k != "paths"}),
        _body({name: o["handler_guards"] for name, o in zip(names, overlays, strict=True)}),
        _body(schema["x-study-enforcement"]),
        _body(schema["x-authoring-kind-permissions"]),
        _bootstrap(api, schema, bindings["arch_c01_4"]),
        _commands(schema, bindings),
    )
