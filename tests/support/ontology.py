"""Ontology registry test support: module-version documents, the ONT-REG/ARCH-C01 provider and a
fixture component source.

``module_document`` builds an exact E201 ``OntologyVersion`` (plain JSON) from compact type and
predicate rows, using the registry's reference conventions (ADR-122 §2). ``PERMITS`` (H3, the
permit and permit-revision grains), ``ORGANIZATIONS`` (H1) and ``FILINGS`` (H8, a held family) are
the synthetic modules the tests register; none is a source profile or an activation of anything.
``MeaningProvider`` is the injected ``CommandProvider``: per purpose, a grant for any signed-in
principal of that purpose's own operations only (the registry purpose the ONT-REG operations, the
inventory purpose the ARCH-C01 reads; the protocol's own reads under both; no operation under any
other purpose; a test narrows or widens it, ADR-124 §4), the registry owner's own target heads and
an admitted fixture budget root. ``FixtureComponents`` is a ``ComponentSource`` over synthetic D201
components. Fixture providers are engineered stand-ins, never current-control evidence.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any

from engine.codec import Json
from engine.ontology import ContractRef, OntologyRegistry, Problem
from engine.schemas import C202, InstanceError, json_instance, schema_validator
from engine.security import SecurityContext
from engine.workbench.commands import (
    Absence,
    BudgetRootState,
    Namespace,
    PathParameter,
    Ref,
    ResultVisibility,
    TargetHead,
)
from engine.workbench.inventory import (
    INVENTORY_PURPOSE,
    ComponentEvent,
    ComponentRecord,
)
from engine.workbench.ontology_registry import MEANING_PURPOSE, OntologyRegistryOwner
from engine.workbench.registration import GrantScope

Doc = dict[str, Any]
E201 = "urn:enargeia:phase2:E201:contracts:1"
REALM = "synthetic"
BUDGET_ROOT = "ontology-root"
DIGEST = "c" * 64
PROTOCOL_OPERATIONS = frozenset({"e201_precondition_read", "e201_ops_1", "e201_ops_2"})
ONTOLOGY_OPERATIONS = PROTOCOL_OPERATIONS | frozenset(f"ont_reg_{i}" for i in range(1, 10))
INVENTORY_OPERATIONS = PROTOCOL_OPERATIONS | frozenset(f"arch_c01_{i}" for i in range(1, 6))
PERMISSIONS = frozenset(
    {
        "engine.commands.inspect",
        "engine.operations.lookup",
        "engine.operations.read",
        "engine.meaning.read",
        "engine.meaning.create",
        "engine.meaning.revisions",
        "engine.meaning.review",
        "engine.meaning.activate",
        "engine.meaning.suspend",
        "engine.meaning.retire",
    }
)


def ref(kind: str, identifier: str, version: str | None = None, digest: str | None = None) -> Doc:
    out = {"schema_uri": E201, "kind": kind, "id": identifier}
    if version is not None:
        out |= {"version": version, "digest": digest or DIGEST}
    return out


def type_ref(module_id: str, type_id: str, dependency: tuple[str, str] | None = None) -> Doc:
    """A type of the same version (unversioned) or of an exact dependency version."""
    if dependency is None:
        return ref("OntologyType", f"{module_id}/{type_id}")
    return ref("OntologyType", f"{module_id}/{type_id}", *dependency)


def type_row(type_id: str, grain: str, parents: tuple[Doc, ...] = (), definition: str = "") -> Doc:
    return {
        "type_id": type_id,
        "definition": definition or f"The {type_id} type.",
        "parent_type_refs": list(parents),
        "identity_policy_ref": ref("IdentityPolicy", grain),
    }


def predicate_row(
    predicate_id: str,
    subject: Doc,
    *,
    object_type: Doc | None = None,
    literal: str | None = None,
    cardinality: str = "many",
    mode: str = "point",
    definition: str = "",
) -> Doc:
    return {
        "predicate_id": predicate_id,
        "definition": definition or f"The {predicate_id} predicate.",
        "subject_type_ref": subject,
        "object_type_ref": object_type,
        "literal_type": literal,
        "cardinality": cardinality,
        "temporal_policy_ref": ref("TemporalPolicy", mode),
        "evidence_requirement_ref": ref("EvidenceRequirement", "source_locator"),
    }


def module_document(
    module_id: str,
    version: str,
    horizons: tuple[str, ...],
    types: list[Doc],
    predicates: list[Doc],
    *,
    parent: Doc | None = None,
    dependencies: tuple[Doc, ...] = (),
    plan: Doc | None = None,
) -> dict[str, Any]:
    return {
        "module_id": module_id,
        "version": version,
        "parent_ref": parent,
        "horizon_ids": list(horizons),
        "type_signatures": types,
        "predicate_signatures": predicates,
        "dependency_refs": list(dependencies),
        "compatibility_plan_ref": plan or ref("InitialVersion", f"{module_id}-initial"),
    }


def permits(version: str = "1", **changes: Any) -> dict[str, Any]:
    """The H3 permits module: permits and permit revisions are separate grains."""
    permit, revision = type_ref("permits", "permit"), type_ref("permits", "permit_revision")
    return module_document(
        "permits",
        version,
        ("H3",),
        [type_row("permit", "permit"), type_row("permit_revision", "permit_revision")],
        [
            predicate_row("revision_of", revision, object_type=permit),
            predicate_row(
                "work_status", permit, literal="concept", cardinality="one", mode="state_interval"
            ),
            predicate_row("estimated_cost", revision, literal="decimal", cardinality="one"),
        ],
        **changes,
    )


def organizations(version: str = "1", **changes: Any) -> dict[str, Any]:
    """The H1 organizations module (a source-described party)."""
    return module_document(
        "organizations",
        version,
        ("H1",),
        [type_row("party", "source_party"), type_row("native_record", "native_record_occurrence")],
        [
            predicate_row(
                "native_describes",
                type_ref("organizations", "native_record"),
                object_type=type_ref("organizations", "party"),
            )
        ],
        **changes,
    )


def filings(version: str = "1") -> dict[str, Any]:
    """The H8 secured-financing filings module (a held family: design only)."""
    chain = type_ref("filings", "filing_chain")
    return module_document(
        "filings",
        version,
        ("H8",),
        [type_row("filing", "filing"), type_row("filing_chain", "filing_chain")],
        [predicate_row("filing_in", type_ref("filings", "filing"), object_type=chain)],
    )


def wire_ref(contract: ContractRef | Doc) -> Doc:
    return contract.to_json() if isinstance(contract, ContractRef) else contract


def grant(
    principal_id: str, tenant_id: str, scope_ref: str, now: datetime, purpose: str, **changes: Any
) -> GrantScope:
    # Each purpose's grant names that purpose's own operations only (ADR-124 §4): the capability
    # read must decide each operation under its own purpose, never under the inventory grant.
    operations = {
        MEANING_PURPOSE: ONTOLOGY_OPERATIONS,
        INVENTORY_PURPOSE: INVENTORY_OPERATIONS,
    }.get(purpose, frozenset())
    scope = GrantScope(
        principal_id=principal_id,
        tenant_id=tenant_id,
        principal_scope_ref=scope_ref,
        realm=REALM,
        purpose=purpose,
        operations=operations,
        permissions=PERMISSIONS,
        policy_epoch="5",
        expires_at=now + timedelta(days=1),
        policy_permits=True,
        lineage_complete=True,
        retention_permits=True,
    )
    return replace(scope, **changes)


@dataclass
class MeaningProvider:
    """The injected ``CommandProvider`` of the ONT-REG and ARCH-C01 tests."""

    owner: OntologyRegistryOwner
    realm: str = REALM
    generation: int = 2
    root: BudgetRootState = "admitted"
    epoch: str = "5"
    denied: dict[str, frozenset[str]] = field(default_factory=dict)  # principal -> removed perms
    removed: frozenset[str] = frozenset()  # permissions removed from every principal

    @property
    def complete_readiness(self) -> object | None:
        return None

    def current(
        self, context: SecurityContext, realm: str, purpose: str, now: datetime
    ) -> GrantScope | None:
        scope = grant(
            context.principal_id,
            context.tenant_id,
            context.principal_scope_ref,
            now,
            purpose,
            policy_epoch=self.epoch,
        )
        removed = self.denied.get(context.principal_id, frozenset()) | self.removed
        return replace(scope, permissions=scope.permissions - removed)

    def control_generation(self, tenant_id: str, now: datetime) -> int:
        return self.generation

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        return self.owner.target_head(operation_id, path_parameters, scope)

    def budget_root(self, scope: GrantScope, budget_root_id: str) -> BudgetRootState | None:
        return self.root if budget_root_id == BUDGET_ROOT else "absent"

    def reconcile_absence(
        self, namespace: Namespace, fingerprint: str, now: datetime
    ) -> Absence | None:
        return None

    def result_visibility(
        self, scope: GrantScope, operation_id: str, result_refs: tuple[Ref, ...]
    ) -> ResultVisibility | None:
        return "available"

    def stored_claim_reliance(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> bool | None:
        return None


def component(component_id: str, kind: str = "pg_serving") -> dict[str, Any]:
    """A synthetic D201 ``Component`` document."""
    version = {
        "kind": "SchemaVersion",
        "id": f"{component_id}-schema",
        "version": "1",
        "digest": "d" * 64,
    }
    receipt = {
        "kind": "ValidationReceipt",
        "id": f"{component_id}-receipt",
        "version": "1",
        "digest": "e" * 64,
    }
    return {
        "component_id": component_id,
        "kind": kind,
        "required": True,
        "snapshot_id": f"{component_id}-snapshot-1",
        "schema_ref": version,
        "digest": "f" * 64,
        "safe_locator_ref": f"{component_id}-locator",
        "validation_receipt": receipt,
    }


def metric(scope: str) -> dict[str, Any]:
    """A synthetic G5 ``MetricObservation`` (status ``synthetic``: never a measurement)."""
    return {
        "metric": "serving_read_latency",
        "window_start": "2026-01-01T00:00:00Z",
        "window_end": "2026-01-01T00:05:00Z",
        "eligible": 10,
        "success": 9,
        "failed": 0,
        "unknown": 1,
        "excluded_invalid": 0,
        "p50": None,
        "p95": None,
        "unit": "ms",
        "clock_basis": "fixture",
        "scope": scope,
        "status": "synthetic",
    }


@dataclass
class FixtureComponents:
    """A ``ComponentSource`` over synthetic components (``fail``: the source times out)."""

    at: datetime
    documents: dict[str, dict[str, Any]] = field(default_factory=dict)
    fail: bool = False

    def components(self, grant: GrantScope) -> tuple[ComponentRecord, ...] | None:
        if self.fail:
            raise TimeoutError("component source")
        return tuple(ComponentRecord(d, "serving", self.at) for d in self.documents.values())

    def history(self, grant: GrantScope, component_id: str) -> tuple[ComponentEvent, ...] | None:
        return (ComponentEvent(self.at, "release-worker", "validated", ()),)

    def health(self, grant: GrantScope, component_id: str) -> dict[str, Any] | None:
        return metric(component_id)


class LosingRegistry(OntologyRegistry):
    """An ``OntologyRegistry`` whose next command, once armed, applies its effect and then loses
    the answer (a connection reset): the shared protocol must report the outcome unknown."""

    def __init__(self) -> None:
        super().__init__()
        self.armed = False

    def lose_next(self) -> None:
        self.armed = True

    def _answer(self, result: Any) -> Any:
        if self.armed:
            self.armed = False
            raise ConnectionResetError("the registry's answer was lost after its effect")
        return result

    def create(self, *args: Any, **kwargs: Any) -> Any:
        return self._answer(super().create(*args, **kwargs))

    def revise(self, *args: Any, **kwargs: Any) -> Any:
        return self._answer(super().revise(*args, **kwargs))

    def review(self, *args: Any, **kwargs: Any) -> Any:
        return self._answer(super().review(*args, **kwargs))

    def activate(self, *args: Any, **kwargs: Any) -> Any:
        return self._answer(super().activate(*args, **kwargs))

    def suspend(self, *args: Any, **kwargs: Any) -> Any:
        return self._answer(super().suspend(*args, **kwargs))

    def retire(self, *args: Any, **kwargs: Any) -> Any:
        return self._answer(super().retire(*args, **kwargs))


def c202_structure(proposal: Json) -> list[Problem]:
    """The structural check a consumer supplies to ``check_proposal``: the C202
    ``AssertionProposalV2`` schema through the one schema validator (every nested member closed and
    typed), each issue at its instance pointer."""
    try:
        plain = json_instance(proposal)
    except InstanceError:
        return [Problem("/", "schema_instance")]
    result = schema_validator().validate(
        plain, C202.uri, "/$defs/AssertionProposalV2", version=C202.version, digest=C202.sha256
    )
    return [Problem(i.instance_path or "/", f"schema_{i.keyword}") for i in result.issues]
