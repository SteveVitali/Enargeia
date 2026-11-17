"""The closed E201 capability/operation registry (115a deliverable 2 and AC1).

``load_registry`` reads the pinned ``docs/design/engine-phase2/E201-capabilities.json``
bytes (any byte change refuses) plus the recorded ``operation-owners.json`` index and
produces the fixed-denominator registry: all 84 declared capability entries, all 478
declared operations and all 478 canonical routes — plus the 17 route aliases that
dispatch to their canonical operation and the 9 pruned operations kept visible as
``unsupported``. No operation is silently dropped and no placeholder or reduced view is
published: every operation whose owning ticket has not landed is registered with its
owner named, and only a test-injected provider can make an operation ``available``.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

from .contracts import ActionAvailability
from .packet import REPO_ROOT

CAPABILITIES_PATH: Final = "docs/design/engine-phase2/E201-capabilities.json"
CAPABILITIES_SHA256: Final = "e905a74714e54d9823a496b396f30a81bbd01fd0bc240a399ad886f8b23ca453"
OWNERS_PATH: Final = "docs/build/planning/v09/operation-owners.json"
OWNERS_SHA256: Final = "5925651b77e397a9e10131ebfbff71441d4eddfd995707cc7fe81b3221224472"
# This worker's own ticket id: the owner recorded for every operation whose handler has
# not yet landed is the *owning* ticket from the index, never ADMIN01A-1 itself.
SELF_TICKET: Final = "ADMIN01A-1"

_SEGMENT = re.compile(r"\{([A-Za-z0-9_]+)\}")


class RegistryError(ValueError):
    """The pinned capability source or owner index fails a closed-registry invariant."""


@dataclass(frozen=True, slots=True)
class OperationDeclaration:
    """One E201 operation: its route, schemas, permission and effect owner."""

    operation_id: str
    method: str
    route: str
    request_schema: dict[str, Any] | None
    response_schema: dict[str, Any] | None
    permission: str
    effect_owner: str


@dataclass(frozen=True, slots=True)
class CapabilityEntry:
    """One declared E201 capability descriptor, preserved verbatim in the registry."""

    capability_id: str
    title: str | None
    module: str | None
    ui_route: str | None
    panels: tuple[str, ...]
    decisive_fields: tuple[str, ...]
    operation_ids: tuple[str, ...]
    producer_state_authority: str | None
    display_states: tuple[str, ...]
    evidence: tuple[str, ...]
    acceptance_tests: tuple[str, ...]
    permission: str | None
    producer: str | None
    integrates: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class OperationBinding:
    """A resolved route → operation binding with its owning ticket and provider."""

    operation: OperationDeclaration
    owner_ticket: str
    producer_capability_id: str | None
    provider: Any | None
    via_alias: str | None  # the alias route the request arrived on, or None


@dataclass(frozen=True, slots=True)
class RouteAlias:
    route: str
    method: str
    operation_id: str


class OperationProvider:
    """Protocol: a supported handler stand-in injected at registry construction.

    Landing owner tickets (ADMIN01B, ADMIN02, DATA04D/05, …) will implement the real
    handlers; the registry only accepts providers as injected construction input so the
    mounted surface can never self-declare an operation available.
    """

    def dispatch(self, binding: OperationBinding, context: Any, request: Any) -> Any:
        """Return a response dict ({status, body}) or a problems.Problem."""
        raise NotImplementedError


def _pattern_regex(pattern: str) -> re.Pattern[str]:
    parts = []
    cursor = 0
    for match in _SEGMENT.finditer(pattern):
        parts.append(re.escape(pattern[cursor : match.start()]))
        parts.append(r"[A-Za-z0-9_\-]+")
        cursor = match.end()
    parts.append(re.escape(pattern[cursor:]))
    return re.compile("^" + "".join(parts) + "$")


@dataclass(slots=True)
class CapabilityRegistry:
    """The closed registry: exactly the declared capabilities/operations/routes."""

    capabilities: tuple[CapabilityEntry, ...]
    operations: dict[str, OperationDeclaration]
    owners: dict[str, str]
    route_aliases: tuple[RouteAlias, ...]
    pruned_operations: dict[str, Any]
    fixed_denominator_rule: str
    additional_ids: tuple[str, ...]
    producer_denominator: int
    inherited_duties: tuple[Any, ...]
    operation_aliases: dict[str, str]
    providers: dict[str, OperationProvider] = field(default_factory=dict)
    _by_route: dict[tuple[str, str], tuple[str, str | None]] = field(default_factory=dict)
    _regexes: list[tuple[re.Pattern[str], str, str, str | None]] = field(default_factory=list)
    _producer_of: dict[str, str | None] = field(default_factory=dict)

    # ---- construction ---------------------------------------------------------

    @classmethod
    def load(
        cls,
        *,
        root: Path = REPO_ROOT,
        providers: dict[str, OperationProvider] | None = None,
    ) -> CapabilityRegistry:
        cap_raw = (root / CAPABILITIES_PATH).read_bytes()
        if hashlib.sha256(cap_raw).hexdigest() != CAPABILITIES_SHA256:
            raise RegistryError(f"{CAPABILITIES_PATH} does not match its pinned SHA-256")
        own_raw = (root / OWNERS_PATH).read_bytes()
        if hashlib.sha256(own_raw).hexdigest() != OWNERS_SHA256:
            raise RegistryError(f"{OWNERS_PATH} does not match its recorded SHA-256")
        document = json.loads(cap_raw)
        owner_doc = json.loads(own_raw)
        return cls.from_documents(document, owner_doc, providers=providers or {})

    @classmethod
    def from_documents(
        cls,
        document: dict[str, Any],
        owner_doc: Any,
        *,
        providers: dict[str, OperationProvider],
    ) -> CapabilityRegistry:
        entries = tuple(
            CapabilityEntry(
                capability_id=c["id"],
                title=c.get("title"),
                module=c.get("module"),
                ui_route=c.get("ui_route"),
                panels=tuple(c.get("panels", ())),
                decisive_fields=tuple(c.get("decisive_fields", ())),
                operation_ids=tuple(c.get("operation_ids", ())),
                producer_state_authority=c.get("producer_state_authority"),
                display_states=tuple(c.get("display_states", ())),
                evidence=tuple(c.get("evidence", ())),
                acceptance_tests=tuple(c.get("acceptance_tests", ())),
                permission=c.get("permission"),
                producer=c.get("producer"),
                integrates=tuple(c.get("integrates", ())),
            )
            for c in document["capabilities"]
        )
        for entry in entries:
            declared = [
                o["operation_id"]
                for c in document["capabilities"]
                if c["id"] == entry.capability_id
                for o in c.get("operations", ())
            ]
            if list(entry.operation_ids) != declared:
                raise RegistryError(f"{entry.capability_id}: operation_ids differ from operations")
        operations: dict[str, OperationDeclaration] = {}
        producer_of: dict[str, str | None] = {}
        for entry in document["capabilities"]:
            for op in entry.get("operations", ()):
                op_id = op["operation_id"]
                declaration = OperationDeclaration(
                    operation_id=op_id,
                    method=op["method"].upper(),
                    route=op["route"],
                    request_schema=op.get("request_schema"),
                    response_schema=op.get("response_schema"),
                    permission=op["permission"],
                    effect_owner=op["effect_owner"],
                )
                if op_id in operations:
                    # A shared operation may be listed by several capabilities, but
                    # only under one identical declaration and one producer.
                    if operations[op_id] != declaration:
                        raise RegistryError(f"operation {op_id} declared inconsistently")
                    continue
                operations[op_id] = declaration
                producer_of[op_id] = entry["id"]

        # The owner index is a closed {operation_id: owning-ticket} mapping.
        if not isinstance(owner_doc, dict):
            raise RegistryError("owner index is not an object")
        owners = {str(op_id): str(ticket) for op_id, ticket in owner_doc.items()}
        missing = [op for op in operations if op not in owners]
        extra = [op for op in owners if op not in operations]
        if missing or extra:
            raise RegistryError(
                f"owner index does not cover the closed operation set "
                f"(missing={len(missing)} extra={len(extra)})"
            )

        for op_id in providers:
            if op_id not in operations:
                raise RegistryError(f"provider injected for undeclared operation {op_id}")

        aliases = tuple(
            RouteAlias(
                route=a["old"],
                method=a.get("method", "").upper(),
                operation_id=a["operation_id"],
            )
            for a in document.get("route_aliases", ())
        )
        for alias in aliases:
            if alias.operation_id not in operations:
                raise RegistryError(f"route alias {alias.route} targets undeclared operation")

        registry = cls(
            capabilities=entries,
            operations=operations,
            owners=owners,
            route_aliases=aliases,
            pruned_operations=document.get("pruned_operations", {}),
            fixed_denominator_rule=document.get("fixed_denominator_rule", ""),
            additional_ids=tuple(document.get("additional_capability_ids", ())),
            producer_denominator=int(document.get("producer_denominator", 0)),
            inherited_duties=tuple(document.get("inherited_manual_duties", ())),
            operation_aliases=dict(document.get("operation_aliases", {})),
            providers=dict(providers),
            _producer_of=producer_of,
        )
        leaked = set(registry.pruned_operations) & set(operations)
        if leaked:
            raise RegistryError(f"pruned operations also declared as operations: {sorted(leaked)}")
        registry._index_routes()
        return registry

    def _index_routes(self) -> None:
        seen: set[tuple[str, str]] = set()
        for op in self.operations.values():
            key = (op.method, op.route)
            if key in seen:
                raise RegistryError(f"duplicate canonical route {op.method} {op.route}")
            seen.add(key)
            self._by_route[key] = (op.operation_id, None)
        for alias in self.route_aliases:
            canonical = self.operations[alias.operation_id]
            method = alias.method or canonical.method
            key = (method, alias.route)
            if key in seen:
                raise RegistryError(f"route alias collides with {method} {alias.route}")
            seen.add(key)
            self._by_route[key] = (alias.operation_id, alias.route)
        # Literal routes first (exact match); templated routes go through regexes.
        for (method, route), (op_id, via) in self._by_route.items():
            if "{" in route:
                self._regexes.append((_pattern_regex(route), method, op_id, via))

    # ---- queries ---------------------------------------------------------------

    def resolve(self, method: str, path: str) -> OperationBinding | None:
        """The closed route→operation binding; aliases resolve to their canonical op."""
        key = (method.upper(), path)
        if key in self._by_route:
            op_id, via = self._by_route[key]
            return self._binding(op_id, via)
        for pattern, m, op_id, via in self._regexes:
            if m == method.upper() and pattern.match(path):
                return self._binding(op_id, via)
        return None

    def _binding(self, op_id: str, via: str | None) -> OperationBinding:
        return OperationBinding(
            operation=self.operations[op_id],
            owner_ticket=self.owners[op_id],
            producer_capability_id=self._producer_of.get(op_id),
            provider=self.providers.get(op_id),
            via_alias=via,
        )

    def routes(self) -> tuple[tuple[str, str, str], ...]:
        """Every registered (method, route, operation_id), canonical + alias."""
        out = []
        for (method, route), (op_id, _via) in self._by_route.items():
            out.append((method, route, op_id))
        return tuple(out)

    def unavailable_reason(self, op_id: str) -> str:
        """The owner-named unavailable reason for a not-yet-landed operation."""
        owner = self.owners[op_id]
        producer = self._producer_of.get(op_id)
        if producer and producer != owner:
            return f"owner {owner} has not landed (producer {producer})"
        return f"owner {owner} has not landed"

    def availability(self, op_id: str, *, owner_role: str = "admin") -> ActionAvailability:
        """The honest ActionAvailability: available only through an injected provider;
        unlanded owners are blocked (their prerequisite ticket is absent); pruned
        operations are unsupported."""
        if op_id in self.pruned_operations:
            return ActionAvailability(
                operation_id=op_id,
                state="unsupported",
                reason_code=f"pruned: {self.pruned_operations[op_id]}",
                prerequisite_refs=(),
                owner_role=owner_role,
                precondition_operation_id=None,
            )
        if op_id not in self.operations:
            raise RegistryError(f"undeclared operation {op_id}")
        if op_id in self.providers:
            return ActionAvailability(
                operation_id=op_id,
                state="available",
                reason_code=None,
                prerequisite_refs=(),
                owner_role=owner_role,
                precondition_operation_id=None,
            )
        return ActionAvailability(
            operation_id=op_id,
            state="blocked",
            reason_code=self.unavailable_reason(op_id),
            prerequisite_refs=(),
            owner_role=owner_role,
            precondition_operation_id=None,
        )

    def capability_view(self, capability_id: str) -> dict[str, Any]:
        """One capability as the discovery API emits it (all entries, honest states)."""
        entry = self.require_capability(capability_id)
        return self._entry_view(entry)

    def capabilities_view(self) -> dict[str, Any]:
        """The full closed denominator: every declared entry plus unavailable members."""
        return {
            "denominator": {
                "capabilities": len(self.capabilities),
                "producer_denominator": self.producer_denominator,
                "additional_capability_ids": list(self.additional_ids),
                "operations": len(self.operations),
                "canonical_routes": len({(o.method, o.route) for o in self.operations.values()}),
                "route_aliases": len(self.route_aliases),
                "pruned_operations": len(self.pruned_operations),
                "inherited_manual_duties": len(self.inherited_duties),
                "operation_aliases": len(self.operation_aliases),
                "fixed_denominator_rule": self.fixed_denominator_rule,
            },
            "capabilities": [self._entry_view(e) for e in self.capabilities],
        }

    def _entry_view(self, entry: CapabilityEntry) -> dict[str, Any]:
        return {
            "capability_id": entry.capability_id,
            "title": entry.title,
            "module": entry.module,
            "ui_route": entry.ui_route,
            "panels": list(entry.panels),
            "decisive_fields": list(entry.decisive_fields),
            "producer_state_authority": entry.producer_state_authority,
            "display_states": list(entry.display_states),
            "evidence": list(entry.evidence),
            "acceptance_tests": list(entry.acceptance_tests),
            "permission": entry.permission,
            "producer": entry.producer,
            "integrates": list(entry.integrates),
            "operations": [self.availability(op_id).to_json() for op_id in entry.operation_ids],
        }

    def require_capability(self, capability_id: str) -> CapabilityEntry:
        for entry in self.capabilities:
            if entry.capability_id == capability_id:
                return entry
        raise RegistryError(f"undeclared capability {capability_id}")

    def shell_modules(self) -> tuple[tuple[str, str], ...]:
        """The (module, ui_route) pairs the shell's navigation exposes, in source order."""
        seen: list[tuple[str, str]] = []
        for entry in self.capabilities:
            if entry.module and entry.ui_route:
                pair = (entry.module, entry.ui_route)
                if pair not in seen:
                    seen.append(pair)
        return tuple(seen)


def load_registry(
    *, root: Path = REPO_ROOT, providers: dict[str, OperationProvider] | None = None
) -> CapabilityRegistry:
    return CapabilityRegistry.load(root=root, providers=providers)


__all__ = [
    "CAPABILITIES_PATH",
    "CAPABILITIES_SHA256",
    "OWNERS_PATH",
    "CapabilityEntry",
    "CapabilityRegistry",
    "OperationBinding",
    "OperationDeclaration",
    "OperationProvider",
    "RegistryError",
    "RouteAlias",
    "load_registry",
]
