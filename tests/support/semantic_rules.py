"""Builders of the typed rule, transform and operator-registry tests.

``FixtureArtifacts`` is the fixture ``PinnedArtifacts`` seam: it answers exactly the refs it was
told about (by kind, ID, version, digest and, when carried, schema version), per tenant, as
``reviewed`` or ``recorded``; ``unknown`` makes every answer unknown authority. ``rules_world``
pins the pinned review journey's operator contract, implementation and schema descriptors (and
the fixture descriptors of the seven transform operators) as reviewed for a tenant and builds the
one ``SemanticRules`` registry over them. The body builders return plain C202 bodies
(``registry_body``, ``transform_body``, ``rule_body``) whose client ``artifact`` the server
replaces. Nothing here executes an operator, a rule or a transform.
"""

from __future__ import annotations

import copy
import functools
import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

from engine.semantic_rules import (
    REGISTRY_KIND,
    RULE_KIND,
    TRANSFORM_KIND,
    RuleRefusal,
    SemanticRules,
)
from engine.synthetic import REALM as JOURNEY_REALM
from engine.synthetic.review_journey import load_journey
from engine.workbench.capability_catalog import catalog
from engine.workbench.semantic_rules import COMMANDS, READS, SEMANTIC_RULES_PURPOSE

from .source_catalog import CatalogProvider, grant

Doc = dict[str, Any]
T0 = datetime(2026, 1, 1, tzinfo=UTC)
TENANT = "tenant-rules"
OTHER = "tenant-other"
REALM = "synthetic"
OPERATORS_INDEX = 46  # the journey's ``operators-1`` OperatorRegistryVersion
RULE_INDEXES = tuple(range(6, 14))  # the journey's eight SemanticRule instances
TRANSFORM_OPERATORS = (
    "normalize_text",
    "normalize_geometry",
    "parse_date",
    "parse_decimal",
    "convert_unit",
    "lookup_codebook",
    "compose_key",
)


def unshared(value: Any) -> Any:
    """A plain copy sharing no container (frozen record views become dicts and lists)."""
    return json.loads(json.dumps(value, default=dict))


def artifact_ref(kind: str, identifier: str, version: str = "1") -> Doc:
    digest = hashlib.sha256(f"{kind}/{identifier}/{version}".encode()).hexdigest()
    return {
        "id": identifier,
        "version": version,
        "kind": kind,
        "schema_version": "1",
        "digest": digest,
    }


def version_ref(kind: str, identifier: str, version: str = "1") -> Doc:
    """A C202 ``Port_D202_VersionRef`` (no schema version)."""
    ref = artifact_ref(kind, identifier, version)
    del ref["schema_version"]
    return ref


@functools.cache
def _journey_artifacts() -> tuple[str, ...]:
    """The pinned journey's artifact instances, loaded once (as JSON texts: never shared)."""
    artifacts = load_journey(realm=JOURNEY_REALM).value("/artifacts")
    return tuple(json.dumps(a["instance"]) for a in artifacts)


def journey_instance(index: int) -> Doc:
    instance: Doc = json.loads(_journey_artifacts()[index])
    return instance


def _key(ref: Mapping[str, Any]) -> tuple[Any, ...]:
    return tuple(ref.get(n) for n in ("kind", "id", "version", "digest", "schema_version"))


@dataclass
class FixtureArtifacts:
    """The fixture ``PinnedArtifacts`` (module docstring)."""

    pinned: dict[tuple[str, str, tuple[Any, ...]], str] = field(default_factory=dict)
    unknown: bool = False
    asked: list[tuple[str, str]] = field(default_factory=list)

    def pin(self, tenant_id: str, ref: Mapping[str, Any], standing: str = "reviewed") -> None:
        self.pinned[(REALM, tenant_id, _key(ref))] = standing

    def unpin(self, tenant_id: str, ref: Mapping[str, Any]) -> None:
        self.pinned.pop((REALM, tenant_id, _key(ref)), None)

    def standing(self, realm: str, tenant_id: str, member: str, ref: Mapping[str, Any]) -> Any:
        self.asked.append((member, str(ref.get("id"))))
        if self.unknown:
            raise RuleRefusal("unavailable", "artifact_authority_unknown")
        return self.pinned.get((realm, tenant_id, _key(ref)), "absent")


def transform_entry(op: str) -> Doc:
    """A registry entry of a transform operator over fixture descriptors."""
    return {
        "op": op,
        "contract_ref": artifact_ref("ArtifactDescriptor", f"contract-{op}"),
        "implementation_ref": artifact_ref("ArtifactDescriptor", f"implementation-{op}"),
        "input_schema_ref": artifact_ref("ArtifactDescriptor", "IR-input-fixture"),
        "output_schema_ref": artifact_ref("ArtifactDescriptor", "ValueResult-fixture"),
        "deterministic": True,
        "network_allowed": False,
        "native_preservation_required": True,
    }


def registry_body(*extra: str) -> Doc:
    """The journey's ``operators-1`` with entries for the named extra operators."""
    body = journey_instance(OPERATORS_INDEX)
    body["operators"].extend(transform_entry(op) for op in extra)
    return body


GEOMETRY_REFS = (
    ("pipeline_ref", artifact_ref("ArtifactDescriptor", "pipeline-fixture")),
    ("uncertainty_rule_ref", artifact_ref("ArtifactDescriptor", "uncertainty-fixture")),
)
UNIT_EVIDENCE = version_ref("ArtifactDescriptor", "conversion-evidence-fixture")
KEY_NAMESPACE = version_ref("ArtifactDescriptor", "key-namespace-fixture")
KEY_EPOCH = version_ref("ArtifactDescriptor", "key-epoch-fixture")


def config(kind: str) -> Doc:
    """A valid parameter variant of each kind."""
    if kind == "text":
        return {
            "kind": "text",
            "unicode_version": "15.1.0",
            "normalization_form": "NFC",
            "case_mode": "preserve",
            "locale": None,
            "whitespace": "trim",
            "native_preserved": True,
        }
    if kind == "geometry":
        return {
            "kind": "geometry",
            "source_crs": "EPSG:4326",
            "target_crs": "EPSG:3857",
            "axis_order": "xy",
            **dict(copy.deepcopy(GEOMETRY_REFS)),
            "geometry_role": "site point",
            "native_preserved": True,
        }
    if kind == "lookup":
        return {
            "kind": "lookup",
            "source_namespace": "permit-status",
            "entries": [
                {"native_code": "A", "target_code": "active", "relation": "equivalent_in_scope"},
                {"native_code": "Z", "target_code": None, "relation": "no_supported_mapping"},
            ],
            "unknown_behavior": "preserve_unmapped",
        }
    if kind == "decimal":
        return {
            "kind": "decimal",
            "parameters": {
                "grammar_id": "decimal-dot",
                "decimal_separator": ".",
                "group_separator": None,
                "grouping": "none",
                "sign": "leading_minus",
                "allow_exponent": False,
                "max_precision": 18,
                "max_scale": 6,
                "rounding_mode": None,
                "full_string_match": True,
                "on_invalid": "abstain",
            },
        }
    if kind == "date":
        return {
            "kind": "date",
            "parameters": {
                "grammar_id": "iso-day",
                "formats": ["YYYY-MM-DD"],
                "calendar": "gregorian",
                "precision": "day",
                "timezone_basis": "not_applicable",
                "timezone_id": None,
                "tzdb_version": None,
                "ambiguous_format_policy": "abstain",
                "dst_fold_policy": "abstain_unless_explicit_offset",
                "nonexistent_local_time_policy": "invalid",
                "on_invalid": "abstain",
            },
        }
    if kind == "unit":
        return {
            "kind": "unit",
            "parameters": {
                "source_unit": "ft",
                "target_unit": "m",
                "dimension": "length",
                "factor_numerator": "3048",
                "factor_denominator": "10000",
                "offset_numerator": "0",
                "offset_denominator": "1",
                "basis": "international foot",
                "conversion_evidence_ref": copy.deepcopy(UNIT_EVIDENCE),
                "output_scale": 4,
                "rounding_mode": "exact_only",
                "absolute_error_bound": None,
                "currency_conversion": False,
            },
        }
    if kind == "key":
        return {
            "kind": "key",
            "parameters": {
                "namespace_ref": copy.deepcopy(KEY_NAMESPACE),
                "epoch_ref": copy.deepcopy(KEY_EPOCH),
                "components": [
                    {
                        "selector": "permit:/fields/record_id",
                        "native_type": "string",
                        "preserve_literal": True,
                    }
                ],
                "encoding": "length_delimited_utf8_v1",
                "on_missing": "abstain",
                "normalization": "none",
            },
        }
    raise KeyError(kind)


CONFIG_OF = {
    "normalize_text": "text",
    "normalize_geometry": "geometry",
    "lookup_codebook": "lookup",
    "parse_decimal": "decimal",
    "parse_date": "date",
    "convert_unit": "unit",
    "compose_key": "key",
}


def transform_body(operator: str, **changes: Any) -> Doc:
    """A TransformRule of ``operator`` bound to its fixture contract (the server replaces the
    artifact)."""
    body = {
        "artifact": artifact_ref(TRANSFORM_KIND, f"client-{operator}"),
        "operator": operator,
        "operator_contract_ref": artifact_ref("ArtifactDescriptor", f"contract-{operator}"),
        "config": config(CONFIG_OF[operator]),
    }
    return body | changes


def rule_body(rule: Mapping[str, Any]) -> Doc:
    """A SemanticRule of ``rule`` (the server replaces the artifact)."""
    return {"artifact": artifact_ref(RULE_KIND, "client-rule"), "body": copy.deepcopy(dict(rule))}


def condition(expression: Mapping[str, Any]) -> Doc:
    return rule_body({"kind": "condition", "expression": expression, "unknown_result": "unknown"})


def read(selector: str) -> Doc:
    return {"op": "read", "selector": selector}


@dataclass
class RulesWorld:
    """One registry over fixture artifacts pinned for ``TENANT`` and ``OTHER``."""

    artifacts: FixtureArtifacts
    rules: SemanticRules
    commands: int = 0

    def create(self, kind: str, body: Any, tenant: str = TENANT) -> Any:
        self.commands += 1
        return self.rules.create(
            REALM,
            kind,
            unshared(body),
            tenant_id=tenant,
            actor="author",
            command_id=f"command-{self.commands}",
            operation_id="fixture",
            now=T0,
        )

    def registry(self, *extra: str, tenant: str = TENANT) -> Any:
        return self.create(REGISTRY_KIND, registry_body(*extra), tenant)

    def transform(self, operator: str, tenant: str = TENANT, **changes: Any) -> Any:
        return self.create(TRANSFORM_KIND, transform_body(operator, **changes), tenant)

    def rule(self, body: Any, tenant: str = TENANT) -> Any:
        return self.create(RULE_KIND, body, tenant)


def pinned_refs() -> list[Doc]:
    """Every artifact the fixture world pins: the journey registry's refs, the transform
    operators' descriptors and the transforms' cited artifacts."""
    refs: list[Doc] = []
    for entry in registry_body(*TRANSFORM_OPERATORS)["operators"]:
        refs.extend(
            entry[m]
            for m in ("contract_ref", "implementation_ref", "input_schema_ref", "output_schema_ref")
        )
    refs.extend(ref for _, ref in GEOMETRY_REFS)
    refs.extend((UNIT_EVIDENCE, KEY_NAMESPACE, KEY_EPOCH))
    return refs


def rules_world(*tenants: str) -> RulesWorld:
    artifacts = FixtureArtifacts()
    for tenant in tenants or (TENANT, OTHER):
        for ref in pinned_refs():
            artifacts.pin(tenant, ref)
    return RulesWorld(artifacts, SemanticRules(artifacts, clock=lambda: T0))


def rules_grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> Any:
    """The fixture grant: the semantic rules purpose's own operations and permissions (any other
    purpose is the catalog provider's grant)."""
    scope = grant(principal_id, tenant_id, scope_ref, now, purpose)
    if purpose == SEMANTIC_RULES_PURPOSE:
        operations = frozenset(
            {"e201_precondition_read", "e201_ops_1", "e201_ops_2", *READS, *COMMANDS}
        )
        permissions = frozenset(catalog().operation(op).permission for op in operations)
        scope = replace(scope, operations=operations, permissions=scope.permissions | permissions)
    return replace(scope, **changes)


@dataclass
class SemanticRulesProvider(CatalogProvider):
    """The fixture provider of the SEM-C05 route tests: the catalog provider with the semantic
    rules purpose's own operations and permissions (records have no transport head: creates
    only)."""

    def current(self, context: Any, realm: str, purpose: str, now: datetime) -> Any:
        if self.unknown:
            return None
        scope = rules_grant(
            context.principal_id,
            context.tenant_id,
            context.principal_scope_ref,
            now,
            purpose,
            policy_epoch=self.epoch,
        )
        return replace(scope, permissions=scope.permissions - self.removed)
