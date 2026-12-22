"""The C201-UI17 owner: suppression and recovery on the shared command protocol.

``ContainmentOwner`` installs the handlers of ``c201_ui17_1`` (lineage impact), ``c201_ui17_3``
(containment: install a proposed serving barrier, or advance a propagation run one bounded step)
and ``c201_ui17_4`` (author a recovery plan version) on the shared command registry
(``CommandRegistry.with_handler`` only), each declared to run under the ``operations
containment`` purpose only, so the browser and API clients reach the same handler after the
shared protocol's admission, idempotency, scope, policy-epoch, control-generation and
budget-root checks. ``read_containment`` serves ``c201_ui17_2`` (the recovery-runs list) after the
same current-scope check.

Every effect is the F6 authority's (``engine.provenance``): impact is its bounded lineage
traversal over the caller's view plus the semantic impact leg (absent: the readout is
``partial``); a barrier is installed only under the current-control witness (else 503, nothing
installed); a run advances only behind its effective barrier bound to its directive, through the
registered layer consumers. A barrier or run is the caller's when its tenant scope is the
caller's tenant and every manifest a run's directive affects is visible to the caller; anything
else is absent (404). A tenantless (platform-wide) barrier or run is never installed or advanced
through a tenant grant: no platform-scope authority exists in the contract, so it is refused
(403 ``platform_scope_required``, ADR-133 §5). Refusals map to the closed Problem: absent 404,
stale or state conflict 409, invalid record 422, barrier not bound to the directive 409,
exhausted budget 429, unknown current control 503. A recovery plan is a proposal: the
recovery-runs read shows each plan's head with its creating receipt and the prerequisites still
missing, counting only the caller's own barriers and dispositions (no restore manifest or
readiness exists until the restore owner connects; no canary has run).

Nothing is connected in the shipped runtime (``Runtime.containment`` is ``None``): every UI17 route
refuses with a typed 503 (ADR-130).
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any, Final

from engine.codec import encode
from engine.control import is_available
from engine.provenance import (
    LINEAGE_MANIFEST,
    PROPAGATION_RUN,
    SERVING_BARRIER,
    ArtifactKey,
    ImpactReadout,
    ProvenanceAuthority,
    RecordRejected,
    Refused,
    version_of,
)
from engine.security import SecurityContext

from ..capability_catalog import Catalog
from ..commands import (
    CommandRefusal,
    CommandRegistry,
    CommandService,
    FieldReader,
    Invocation,
    OwnerResult,
    PathParameter,
    Progress,
    Ref,
    TargetHead,
    decode_control_input,
)
from ..operations import decode_recovery_plan
from ..registration import GrantScope
from ..resources import E201, page, query_parameters
from .plans import PlanBook, PlanVersion

CONTAINMENT_PURPOSE: Final = "operations containment"
READS: Final = ("c201_ui17_2",)
COMMANDS: Final = ("c201_ui17_1", "c201_ui17_3", "c201_ui17_4")
DIRECTIONS: Final = ("inbound", "outbound", "both")
EDGE_KINDS: Final = ("lineage", "semantic")
_GRAPH: Final = ("root_refs", "direction", "edge_kinds", "max_depth", "max_nodes", "max_edges",
                 "cut_ref")  # fmt: skip
_REFUSED: Final = {
    "run_busy": ("conflict", 409),
    "barrier_absent": ("absent", 404),
    "run_absent": ("absent", 404),
    "barrier_stale": ("conflict", 409),
    "run_stale": ("conflict", 409),
    "barrier_state": ("conflict", 409),
    "barrier_not_installed": ("conflict", 409),
    "barrier_scope_mismatch": ("conflict", 409),
    "run_completed": ("conflict", 409),
    "budget_exhausted": ("budget_exhausted", 429),
    "current_control_unavailable": ("current_authority_unknown", 503),
}
_RUN_PRESENTATION: Final = {
    "queued": "waiting",
    "in_progress": "running",
    "completed_with_limits": "succeeded",
    "failed": "failed",
    "requires_decision": "blocked",
}


def _refused(error: Refused | RecordRejected) -> CommandRefusal:
    if isinstance(error, RecordRejected):
        return CommandRefusal("invalid_semantics", 422, f"f6_{error.code}")
    code, status = _REFUSED.get(error.code, ("current_authority_unknown", 503))
    return CommandRefusal(code, status, error.code)


def _digest(record: Mapping[str, Any]) -> str:
    return hashlib.sha256(encode(record)).hexdigest()


def _audit(invocation: Invocation) -> Ref:
    return Ref(E201, "AuditRecord", invocation.command_id)


def _bounded(reader: FieldReader, value: object, pointer: str, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        reader.fail(pointer, "range")
        return low
    return value


def decode_graph_input(plain: object, pointer: str = "/input") -> dict[str, Any]:
    """The E201 ``GraphInput`` at ``pointer`` (400 with every field error otherwise)."""
    reader = FieldReader()
    got = reader.members(plain, pointer, _GRAPH)
    roots = reader.refs(got.get("root_refs"), f"{pointer}/root_refs")
    if not 1 <= len(roots) <= 20:
        reader.fail(f"{pointer}/root_refs", "items")
    direction = got.get("direction")
    if direction not in DIRECTIONS:
        reader.fail(f"{pointer}/direction", "enum")
    kinds = reader.items(got.get("edge_kinds"), f"{pointer}/edge_kinds")
    for index, kind in enumerate(kinds):
        reader.text(kind, f"{pointer}/edge_kinds/{index}")
    graph = {
        "roots": roots,
        "direction": direction,
        "edge_kinds": tuple(k for k in kinds if type(k) is str),
        "max_depth": _bounded(reader, got.get("max_depth"), f"{pointer}/max_depth", 0, 3),
        "max_nodes": _bounded(reader, got.get("max_nodes"), f"{pointer}/max_nodes", 1, 200),
        "max_edges": _bounded(reader, got.get("max_edges"), f"{pointer}/max_edges", 0, 500),
        "cut": reader.ref(got.get("cut_ref"), f"{pointer}/cut_ref"),
    }
    reader.done("graph_input_shape")
    return graph


def _root(ref: Ref) -> Any:
    """A lineage manifest by its exact version, else the F6 artifact the ref names."""
    if ref.kind == "LineageManifest" and ref.version is not None:
        return version_of({"id": ref.id, "version": ref.version})
    if ref.version is None:
        return ("unversioned_owned_record", ref.kind, ref.id)
    return ("versioned_owned_record", ref.kind, ref.id, ref.version)


class ContainmentOwner:
    """The owner of the C201-UI17 handlers and the recovery-runs read (module docstring)."""

    def __init__(self, authority: ProvenanceAuthority, catalog: Catalog) -> None:
        self.authority = authority
        self.catalog = catalog
        self.plans = PlanBook()

    def install(self, registry: CommandRegistry) -> CommandRegistry:
        """``registry`` with the three command handlers, each under the containment purpose."""
        handlers = {
            "c201_ui17_1": self.impact,
            "c201_ui17_3": self.contain,
            "c201_ui17_4": self.plan,
        }
        for operation_id in COMMANDS:
            registry = registry.with_handler(
                operation_id, handlers[operation_id], purpose=CONTAINMENT_PURPOSE
            )
        return registry

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        """Every UI17 command is a collection command: no single target head (``None``)."""
        return None

    # --- refs -------------------------------------------------------------------------------

    def _manifest_ref(self, record: Mapping[str, Any]) -> Ref:
        ref = record["ref"]
        return Ref(LINEAGE_MANIFEST, "LineageManifest", ref["id"], ref["version"], _digest(record))

    def _barrier_ref(self, record: Mapping[str, Any]) -> Ref:
        ref = record["ref"]
        return Ref(SERVING_BARRIER, "ServingBarrier", ref["id"], ref["version"], _digest(record))

    def _run_ref(self, record: Mapping[str, Any], revision: int) -> Ref:
        return Ref(PROPAGATION_RUN, "PropagationRun", record["id"], str(revision), _digest(record))

    # --- command handlers -------------------------------------------------------------------

    def impact(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui17_1``: the bounded lineage impact plus the semantic leg."""
        graph = decode_graph_input(invocation.input)
        unknown = [k for k in graph["edge_kinds"] if k not in EDGE_KINDS]
        if unknown:
            raise CommandRefusal("invalid_semantics", 422, "edge_kind_unknown")
        roots = [_root(r) for r in graph["roots"]]
        # Lineage edges unless only other kinds were asked for (then the roots alone).
        kinds = graph["edge_kinds"]
        depth = graph["max_depth"] if not kinds or "lineage" in kinds else 0
        tenant = invocation.scope.tenant_id
        self._require_control(tenant, invocation)
        readout = self.authority.impact_for(
            tenant, roots, graph["direction"], depth, graph["max_nodes"], graph["max_edges"]
        )
        complete = readout.impact_state == "complete_for_declared_scope"
        return OwnerResult(
            target_ref=None,
            job_id=None,
            producer_state="succeeded" if complete else "partial",
            progress=Progress(
                len(readout.lineage.nodes),
                len(readout.lineage.nodes) if complete else None,
                "lineage manifests",
                None,
            ),
            result_refs=self._impact_refs(readout, tenant),
            audit_ref=_audit(invocation),
        )

    def _require_control(self, tenant_id: str, invocation: Invocation) -> None:
        if not is_available(self.authority.control, tenant_id, invocation.now):
            raise CommandRefusal("current_authority_unknown", 503, "current_control_unavailable")

    @staticmethod
    def _visible(tenant_of_record: object, tenant_id: str) -> bool:
        """A shared record, or one of the caller's own tenant; another tenant's is absent."""
        return tenant_of_record is None or tenant_of_record == tenant_id

    def _run_visible(self, record: Mapping[str, Any], tenant_id: str) -> bool:
        """A run is the caller's to see when its barrier scope is visible and every manifest its
        directive affects is visible (a shared run over another tenant's data is absent)."""
        if not self._visible(record["impact_scope"]["tenant_id"], tenant_id):
            return False
        for raw in record["directive"]["affected_lineage_refs"]:
            manifest = self.authority.lineage.get(version_of(raw))
            if manifest is None or not self._visible(manifest.tenant_id, tenant_id):
                return False
        return True

    def _impact_refs(self, readout: ImpactReadout, tenant_id: str) -> tuple[Ref, ...]:
        found = []
        for node in readout.lineage.nodes:
            manifest = self.authority.lineage.get(node)
            if manifest is not None:
                found.append(self._manifest_ref(manifest.record))
        artifacts: frozenset[ArtifactKey] = readout.lineage.artifacts
        nodes = set(readout.lineage.nodes)
        for barrier in self.authority.barriers.barriers():
            if (
                self._visible(barrier.tenant_id, tenant_id)
                and barrier.effective
                and any(
                    barrier.covers(gate, artifacts, self._resources(nodes), tenant_id, None)
                    for gate in barrier.record["enforcement_gates"]
                )
            ):
                found.append(self._barrier_ref(barrier.record))
        for run in self.authority.runs.runs():
            if not self._run_visible(run.record, tenant_id):
                continue
            named = {
                (r["id"], r["version"]) for r in run.record["directive"]["affected_lineage_refs"]
            }
            if named & {(n.id, n.version) for n in nodes}:
                found.append(self._run_ref(run.record, run.revision))
        return tuple(found)

    def _resources(self, nodes: set[Any]) -> frozenset[Any]:
        return frozenset(
            r
            for n in nodes
            if (m := self.authority.lineage.get(n)) is not None
            for r in m.resources
        )

    def contain(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui17_3``: install a proposed barrier, or advance a run behind its barrier."""
        control = decode_control_input(invocation.input)
        target, checkpoint = control.target_ref, control.checkpoint_ref
        if target.kind not in ("ServingBarrier", "PropagationRun"):
            raise CommandRefusal("invalid_semantics", 422, "containment_target_kind")
        if (
            checkpoint is None
            or checkpoint.version is None
            or (checkpoint.kind, checkpoint.id) != (target.kind, target.id)
        ):
            raise CommandRefusal("precondition_required", 428, "containment_checkpoint_required")
        tenant = invocation.scope.tenant_id
        if target.kind == "ServingBarrier":
            held = self.authority.barriers.current(target.id)
            visible = held is not None and self._visible(held.tenant_id, tenant)
            owner_tenant = None if held is None else held.tenant_id
        else:
            current = self.authority.runs.current(target.id)
            visible = current is not None and self._run_visible(current.record, tenant)
            owner_tenant = None if current is None else current.record["impact_scope"]["tenant_id"]
        if not visible:
            raise CommandRefusal("absent", 404, "containment_target_absent")
        if owner_tenant is None:
            # Platform-wide containment needs a platform-scope authority the contract does not
            # define; a tenant grant never acts for every tenant (ADR-133 §5, D-OPS03-10).
            raise CommandRefusal("forbidden", 403, "platform_scope_required")
        self._require_control(tenant, invocation)
        try:
            if target.kind == "ServingBarrier":
                return self._install(invocation, target.id, checkpoint.version, control.basis_refs)
            if not checkpoint.version.isdecimal():
                raise CommandRefusal("conflict", 409, "run_stale")
            run = self.authority.advance(target.id, int(checkpoint.version), invocation.now)
        except (Refused, RecordRejected) as error:
            raise _refused(error) from None
        record = run.record
        settled = sum(o["state"] not in ("pending", "running", "unavailable")
                      for o in record["layer_outcomes"])  # fmt: skip
        barrier = self.authority.barriers.current(record["barrier_ref"]["id"])
        refs = [self._run_ref(record, run.revision)]
        if barrier is not None:
            refs.append(self._barrier_ref(barrier.record))
        return OwnerResult(
            target_ref=refs[0],
            job_id=None,
            producer_state=_RUN_PRESENTATION[run.state],
            progress=Progress(settled, len(record["layer_outcomes"]), "layers", None),
            result_refs=tuple(refs),
            audit_ref=_audit(invocation),
        )

    def _install(
        self, invocation: Invocation, barrier_id: str, version: str, basis: tuple[Ref, ...]
    ) -> OwnerResult:
        evidence = [
            {
                "path_or_url": f"{ref.schema_uri}#{ref.kind}/{ref.id}",
                "selector": ref.version or "/",
                "capture_class": "operator_decision",
                "observed_at": None,
                "effective_at": None,
                "hash": ref.digest,
                "hash_subject": None if ref.digest is None else "E201 Ref digest",
                "limitations": ["operator-cited control basis; not observed by the engine"],
            }
            for ref in basis
        ]
        # Cited refs are control basis, never containment evidence: only a gate's owner can show
        # containment of its path, so the barrier stays ``containment_unverified`` (effective).
        barrier = self.authority.install_barrier(
            barrier_id,
            version_of({"id": barrier_id, "version": version}),
            [],
            invocation.now,
            control_basis=evidence,
        )
        ref = self._barrier_ref(barrier.record)
        return OwnerResult(
            target_ref=ref,
            job_id=None,
            producer_state="succeeded" if barrier.state == "installed" else "partial",
            progress=Progress(1, 1, "serving barrier", None),
            result_refs=(ref,),
            audit_ref=_audit(invocation),
        )

    def plan(self, invocation: Invocation) -> OwnerResult:
        """``c201_ui17_4``: append one recovery plan version (a proposal; nothing restores)."""
        plan = decode_recovery_plan(invocation.input)
        version = self.plans.append(
            invocation.scope.tenant_id, invocation.realm, plan, invocation.principal_id,
            invocation.command_id, invocation.now,
        )  # fmt: skip
        return OwnerResult(
            target_ref=version.ref,
            job_id=None,
            producer_state="succeeded",
            progress=Progress(1, 1, "recovery plan version", None),
            result_refs=(version.ref,),
            audit_ref=_audit(invocation),
        )

    # --- the recovery-runs read -------------------------------------------------------------

    def missing_prerequisites(self, head: PlanVersion, tenant_id: str, now: datetime) -> list[str]:
        """What a restore under ``head`` still lacks, in a fixed order (never inferred met)."""
        body = head.plan.body
        missing = ["restore_manifest_unavailable", "restore_readiness_unavailable"]
        if not is_available(self.authority.control, tenant_id, now):
            missing.append("current_control_unavailable")
        if "P12_backup_restore" in self.authority.adapters.missing():
            missing.append("backup_copy_adapter_missing")
        retention = body["retention_disposition_ref"]
        held = None
        if retention.get("kind") == "RetentionDisposition" and "version" in retention:
            ref = version_of(retention)
            if self._disposition_visible(ref, tenant_id) and self.authority.disposition(ref):
                # The plan's version must be known; the ID's current head decides (ADR-134 §5).
                held = self.authority.disposition_versions(ref.id)[-1]
        # One reason whether the disposition is unknown, another tenant's or not retaining.
        if held is None or not held.retains_now(now):
            missing.append("retention_disposition_unresolved")
        for side in ("negative", "positive"):
            declared = body[f"{side}_canary_refs"]
            missing.append(f"{side}_canaries_{'not_run' if declared else 'undeclared'}")
        if any(
            b.effective and self._visible(b.tenant_id, tenant_id)
            for b in self.authority.barriers.barriers()
        ):
            missing.append("effective_barriers_to_reconcile")
        return missing

    def _disposition_visible(self, ref: Any, tenant_id: str) -> bool:
        """A disposition is the caller's to see when a manifest visible to the caller pins its
        ID (dispositions carry no tenant of their own)."""
        return any(
            m.retention_ref.id == ref.id and self._visible(m.tenant_id, tenant_id)
            for m in self.authority.lineage.manifests()
        )

    def read(
        self,
        grant: GrantScope,
        query: Mapping[str, str],
        receipt: Callable[[str], dict[str, Any] | None],
        now: datetime,
    ) -> dict[str, Any]:
        """``c201_ui17_2`` for ``grant`` (already checked): each plan head, paged by plan ID."""
        cursor, limit, only = query_parameters(query)
        records = [r for r in self.plans.records(grant.tenant_id, grant.realm)
                   if only is None or r.plan_id == only]  # fmt: skip
        if cursor is not None:
            records = [r for r in records if r.plan_id > cursor]
        shown, more = records[:limit], len(records) > limit
        items, omissions = [], []
        for record in shown:
            operation = receipt(record.head.command_id)
            if operation is None:
                omissions.append("receipt_unavailable")
                continue
            items.append({
                "plan": record.head.plan.body,
                "manifest": None,
                "readiness": None,
                "operation": operation,
                "negative_canary_readouts": [],
                "positive_canary_readouts": [],
                "missing_prerequisites": self.missing_prerequisites(
                    record.head, grant.tenant_id, now
                ),
            })  # fmt: skip
        next_cursor = shown[-1].plan_id if more and shown else None
        return page(items, next_cursor, sorted(set(omissions)), grant, "RecoveryInspectionPage")


def read_containment(
    service: CommandService,
    owner: ContainmentOwner | None,
    context: SecurityContext,
    operation_id: str,
    identifier: str,
    query: Mapping[str, str],
) -> dict[str, Any]:
    """Serve the C201-UI17 read for the signed-in principal under current authority."""
    if operation_id not in READS:
        raise CommandRefusal("absent", 404, "unknown_operation")
    now = service.clock()
    grant = service.scope_for(context, CONTAINMENT_PURPOSE, operation_id, now)
    if owner is None:
        raise CommandRefusal("dependency_unavailable", 503, "containment_unavailable")
    ledger = service.state.ledger

    def receipt(command_id: str) -> dict[str, Any] | None:
        # Only the caller's own retained receipt, as the receipt read itself answers it.
        entry = ledger.by_command(command_id, now)
        if (
            entry is None
            or entry.operation is None
            or (entry.namespace.principal_id, entry.namespace.tenant_id, entry.namespace.realm)
            != (grant.principal_id, grant.tenant_id, grant.realm)
        ):
            return None
        wired: dict[str, Any] = entry.operation.wire()
        return wired

    return owner.read(grant, query, receipt, now)


__all__ = [
    "COMMANDS",
    "CONTAINMENT_PURPOSE",
    "READS",
    "ContainmentOwner",
    "decode_graph_input",
    "read_containment",
]
