"""Provenance test support: synthetic F6 records and layer consumer adapters.

Every record here is synthetic (fixture times are illustrative, not observations). The builders
return plain JSON the F6 authority must accept or refuse itself; ``ScriptedAdapter`` stands in for
a layer consumer (the physical copy and disposition owner, the semantic owner, …) and answers
with exactly the report it is given, so the authority's checks, not the adapter, decide.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from engine.control import CurrentControl
from engine.provenance import (
    LAYERS,
    AdapterRegistry,
    LayerReport,
    LayerRequest,
    LayerSpec,
    ProvenanceAuthority,
    Residual,
    SemanticImpactReport,
)
from engine.use_policy import Evaluation, PolicySource, RecordVersion, evaluate_use, format_time

from .use_policy import DAY, T0, Available, World, evidence, ref, value_input

HOUR = timedelta(hours=1)


def vref(object_id: str, version: str = "1") -> dict[str, str]:
    return {"id": object_id, "version": version}


def native(object_id: str) -> dict[str, Any]:
    """An unversioned F2 native observation (no invented version)."""
    return {
        "kind": "unversioned_owned_record",
        "owner_type": "F2.NativeObservation",
        "id": object_id,
    }


def assertion(object_id: str, version: str = "1") -> dict[str, Any]:
    return {
        "kind": "versioned_owned_record",
        "owner_type": "F3.AssertionVersion",
        "ref": vref(object_id, version),
    }


def lineage_input(
    artifact: dict[str, Any],
    parent: str | None = None,
    roles: Sequence[str] = ("value",),
) -> dict[str, Any]:
    return {
        "artifact": artifact,
        "parent_lineage_ref": None if parent is None else vref(parent),
        "selectors": ["/status"],
        "dependency_roles": list(roles),
        "limits": [],
    }


# The World's field policy of each synthetic resource's PERMIT_NUM field (tests/support/use_policy).
FIELD_POLICY_OF = {"R1": "FP-id", "R2": "FP-r2", "R3": "FP-r3"}


def manifest(
    manifest_id: str,
    *,
    output: dict[str, Any] | None = None,
    inputs: Iterable[dict[str, Any]] = (),
    origin: str = "source_native",
    resources: Iterable[str] = ("R1",),
    tenant_id: str | None = None,
    state: str = "accepted",
    complete: bool = True,
    retention: str = "RD-keep",
) -> dict[str, Any]:
    root = origin != "derived"
    resources = tuple(resources)
    return {
        "kind": "LineageManifest",
        "ref": vref(manifest_id),
        "output": output or assertion(f"out-{manifest_id}"),
        "origin": origin,
        "inputs": list(inputs) or ([lineage_input(native(f"obs-{manifest_id}"))] if root else []),
        "source_resource_refs": [vref(r) for r in resources],
        "field_policy_refs": (
            [vref(FIELD_POLICY_OF.get(r, "FP-1")) for r in resources] if root else []
        ),
        "governing_decision_refs": [vref("D1")] if root else [],
        "transform_refs": [] if root else [vref("T-1")],
        "tenant_id": tenant_id,
        "created_at": format_time(T0),
        "state": state,
        "lineage_complete": complete,
        "retention_disposition_ref": vref(retention),
        "limitations": [],
    }


def derived(manifest_id: str, *parents: str, roles: Sequence[str] = ("value",)) -> dict[str, Any]:
    inputs = [lineage_input(assertion(f"out-{p}"), parent=p, roles=roles) for p in parents]
    return manifest(manifest_id, origin="derived", inputs=inputs, resources=())


def disposition(
    disposition_id: str,
    *,
    decision: str = "retain",
    precision: str = "subject",
    retained: Sequence[str] = ("payload", "subject_selector", "coarse_scope", "process_outcome"),
    review_at: Any = T0 + 30 * DAY,
    hard_expiry: Any = None,
    replay_level: str = "projection",
    conflicts: Sequence[str] = (),
) -> dict[str, Any]:
    retaining = decision in ("retain", "restrict_retained")
    return {
        "kind": "RetentionDisposition",
        "ref": vref(disposition_id),
        "policy_or_authority_refs": [vref("D1")] if retaining else [],
        "basis_evidence": [evidence()] if retaining else [],
        "decision": decision,
        "retained_fields_or_classes": list(retained) if retaining else [],
        "identification_precision": precision,
        "purpose": "synthetic purpose",
        "readers_processors": ["first-party"] if retaining else [],
        "copy_scope": ["primary"] if retaining else [],
        "review_at": None if review_at is None else format_time(review_at),
        "hard_expiry": None if hard_expiry is None else format_time(hard_expiry),
        "unknown_owner_reason": None,
        "replay_level": replay_level,
        "conflicts": list(conflicts)
        or (["synthetic conflict"] if decision == "requires_decision" else []),
        "limitations": [],
    }


def barrier(
    barrier_id: str,
    *,
    precision: str = "resource_use",
    resources: Iterable[str] = ("R1",),
    artifacts: Iterable[dict[str, Any]] = (),
    tenant_id: str | None = None,
    product: str | None = None,
    unknown_extent: bool = False,
    gates: Sequence[str] = ("serve", "replay", "restore", "publication", "notice"),
    learned_at: datetime = T0,
    directive_id: str | None = "DIR-1",
) -> dict[str, Any]:
    return {
        "kind": "ServingBarrier",
        "ref": vref(barrier_id),
        "directive_id": directive_id,
        "scope": {
            "precision": precision,
            "artifact_refs": list(artifacts),
            "resource_refs": [vref(r) for r in resources] if precision == "resource_use" else [],
            "tenant_id": tenant_id,
            "use_profile_ref": vref("USE-1") if precision == "tenant_use" else None,
            "product_scope_ref": product,
            "withheld_fields_or_classes": ["status"],
            "unknown_extent": unknown_extent,
            "rationale": "synthetic restriction",
        },
        "learned_at": format_time(learned_at),
        "asserted_effective_at": None,
        "effective_time_basis": [],
        "installed_at": None,
        "policy_epoch": None,
        "state": "proposed",
        "enforcement_gates": list(gates),
        "control_basis_refs": [evidence()],
        "control_retention_ref": vref("RD-control"),
        "owner": "operator",
        "containment_evidence": [],
        "limitations": [],
    }


def directive(
    directive_id: str = "DIR-1",
    *,
    actions: Sequence[str] = ("restrict", "delete"),
    affected: Sequence[str] = ("LM-A",),
) -> dict[str, Any]:
    return {
        "id": directive_id,
        "policy_versions": [vref("D1", "2")],
        "affected_lineage_refs": [vref(a) for a in affected],
        "actions": list(actions),
        "basis_refs": [evidence()],
        "issued_at": format_time(T0),
        "due_at": {"value": None, "unknown_owner": "operator"},
        "controlled_copy_scope": ["primary"],
        "tombstone_policy_ref": None,
        "notice_policy_ref": None,
        "owner": "operator",
        "state": "queued",
        "uncontrolled_copy_limits": [],
    }


def budget(*, worker_seconds: float = 60, valid_for: timedelta = 7 * DAY) -> dict[str, Any]:
    return {
        "max_impact_nodes": 200,
        "max_impact_edges": 500,
        "max_bytes": 1_000_000,
        "max_worker_seconds": worker_seconds,
        "max_notice_attempts": 3,
        "max_review_seconds": 600,
        "valid_until": format_time(T0 + valid_for),
        "owner": "operator",
    }


def outcome(
    spec: LayerSpec,
    actions: Sequence[str],
    *,
    state: str = "completed",
    retained: Sequence[str] = (),
    limitations: Sequence[str] = (),
) -> dict[str, Any]:
    settled = state in ("completed", "restricted_retained", "uncontrolled")
    return {
        "layer_id": spec.layer_id,
        "owner": spec.owners,
        "actions": list(actions),
        "state": state,
        "affected_refs": [],
        "scope_description": f"{spec.layer_id} synthetic scope",
        "basis_refs": [evidence()],
        "retention_disposition_refs": [vref(r) for r in retained],
        "current_use_binding": None,
        "started_at": format_time(T0),
        "completed_at": format_time(T0 + HOUR) if state == "completed" else None,
        "evidence": [evidence()] if settled else [],
        "pending_owner_next_action": None if settled else "synthetic owner acts",
        "limitations": list(limitations),
    }


@dataclass
class ScriptedAdapter:
    """A layer consumer answering with exactly one scripted report (and counting calls)."""

    state: str = "completed"
    retained: Sequence[str] = ()
    limitations: Sequence[str] = ()
    residuals: tuple[Residual, ...] = ()
    inventoried: tuple[str, ...] | None = None  # None: every required copy class
    calls: list[LayerRequest] = field(default_factory=list)

    def dispose(self, request: LayerRequest) -> LayerReport:
        self.calls.append(request)
        spec = request.layer
        return LayerReport(
            outcome(
                spec,
                request.actions,
                state=self.state,
                retained=self.retained,
                limitations=self.limitations,
            ),
            spec.copy_classes if self.inventoried is None else self.inventoried,
            self.residuals,
        )


class CompleteSemantic:
    """A semantic impact owner stand-in whose answer is complete for every node."""

    def affected(
        self, nodes: tuple[RecordVersion, ...], tenant_id: str | None
    ) -> SemanticImpactReport:
        return SemanticImpactReport(True, nodes)


def all_adapters(**overrides: ScriptedAdapter) -> AdapterRegistry:
    """A registry with a completing scripted adapter on every layer except ``overrides``."""
    registry = AdapterRegistry()
    for spec in LAYERS:
        registry = registry.with_adapter(
            spec.layer_id, overrides.get(spec.layer_id, ScriptedAdapter())
        )
    return registry


def authority(
    policy: PolicySource,
    *,
    control: CurrentControl | None = None,
    adapters: AdapterRegistry | None = None,
    semantic: Any = None,
) -> ProvenanceAuthority:
    return ProvenanceAuthority(
        policy=policy, control=control or Available(), adapters=adapters, semantic_impact=semantic
    )


def keep(found: ProvenanceAuthority) -> None:
    """Record the default dispositions the builders name (``RD-keep``, ``RD-control``)."""
    found.record_disposition(disposition("RD-keep"))
    found.record_disposition(
        disposition("RD-control", precision="coarse", retained=("coarse_scope", "process_outcome"))
    )


def rv(object_id: str, version: str = "1") -> RecordVersion:
    return RecordVersion(object_id, version)


def permit_for(world: World, manifest_id: str, *resources: str) -> Evaluation:
    """A sealed permitting evaluation of serving exactly ``manifest_id``'s output, whose inputs
    are that manifest resting on ``resources`` (default R1): the evaluation a release of that
    manifest must carry (ADR-133 §2)."""
    inputs = [
        value_input(ref(r), ["PERMIT_NUM"], lineage=manifest_id) for r in resources or ("R1",)
    ]
    found = evaluate_use(world.request(inputs), world.registry, world.control, T0)
    assert isinstance(found, Evaluation) and found.result == "permit", found
    return found
