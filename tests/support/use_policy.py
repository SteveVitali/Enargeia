"""Use-policy test support: a synthetic policy world built only through the registry's write path.

Every actor, appointment, resource, field and decision here is synthetic test data (fixture
times are illustrative, not observations). Appointments are supplied explicitly, as a caller
must; nothing is inferred. ``World.request`` builds the exact server-classified UseRequest;
``Available`` is a test witness standing in for the current-control witness. The use-policy
tests' ``policy_world`` fixture is a fresh ``World``; the schema-validator tests build their
corpus from the same ``World``.

Every registry here is made by ``new_registry``: in process by default, or, inside
``durable_registries(factory)``, with the record store ``factory()`` returns (the use-policy
suite runs once per backend; ADR-132).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime, timedelta
from typing import Any

from engine.use_policy import (
    DIMENSIONS,
    ContributingInput,
    CustomerEntitlement,
    PolicyRegistry,
    RecordVersion,
    UseRequest,
    UseScope,
    format_time,
)
from engine.use_policy.durable_records import IN_PROCESS, RecordStore

# Synthetic, illustrative fixture clock (not an observation date).
T0 = datetime(2030, 1, 1, tzinfo=UTC)
T1 = T0 + timedelta(hours=1)
DAY = timedelta(days=1)

APPOINTMENTS: Mapping[str, frozenset[str]] = {
    "assessor": frozenset({"source_assessor"}),
    "assessor2": frozenset({"source_assessor"}),
    "operator": frozenset({"accountable_operator"}),
    "reviewer": frozenset({"independent_reviewer"}),
    "researcher": frozenset({"researcher"}),
    "collector": frozenset({"collector"}),
    "agent": frozenset({"discovery_agent"}),
    "quality": frozenset({"quality_owner"}),
    "evaluator": frozenset({"policy_evaluator"}),
}


_STORE: ContextVar[tuple[Callable[[], RecordStore], list[tuple[PolicyRegistry, RecordStore]]]
                   | None] = ContextVar("policy_store", default=None)  # fmt: skip


def new_registry(appointments: Mapping[str, frozenset[str]] | None = None) -> PolicyRegistry:
    """A fresh registry on the active backend (each durable registry gets a store of its own)."""
    active = _STORE.get()
    if active is None:
        return PolicyRegistry(appointments, store=IN_PROCESS)
    factory, made = active
    store = factory()
    registry = PolicyRegistry(appointments, store=store)
    made.append((registry, store))
    return registry


@contextmanager
def durable_registries(
    factory: Callable[[], RecordStore],
) -> Iterator[list[tuple[PolicyRegistry, RecordStore]]]:
    """Inside the block, ``new_registry`` gives each registry the store ``factory()`` returns;
    the block receives the list of ``(registry, store)`` pairs made so far."""
    made: list[tuple[PolicyRegistry, RecordStore]] = []
    token = _STORE.set((factory, made))
    try:
        yield made
    finally:
        _STORE.reset(token)


class Available:
    """Test witness standing in for the current-control witness: always available."""

    def available(self, tenant_id: str, now: datetime) -> bool:
        return True


def ref(object_id: str, version: str = "1") -> RecordVersion:
    return RecordVersion(object_id, version)


def kv(value: str) -> dict[str, Any]:
    return {"value": value, "unknown_owner": None}


def unknown(owner: str = "operator") -> dict[str, Any]:
    return {"value": None, "unknown_owner": owner}


def evidence() -> dict[str, Any]:
    return {
        "path_or_url": "synthetic://fixture",
        "selector": "/",
        "capture_class": "operator_decision",
        "observed_at": None,
        "effective_at": None,
        "hash": None,
        "hash_subject": None,
        "limitations": ["synthetic fixture"],
    }


def scope_json(
    resources: Iterable[RecordVersion],
    field_policies: Iterable[RecordVersion],
    *,
    act: str = "serve",
    purpose: str = "reference-sync",
    channels: Iterable[str] = ("pull_api",),
    actors: Iterable[str] = ("svc-api",),
    recipients: Iterable[str] = ("tenant-a",),
    jurisdictions: Iterable[str] = ("US-NY",),
    nexus: dict[str, Any] | None = None,
    processors: Iterable[dict[str, Any]] | None = None,
    valid_from: datetime = T0,
    valid_until: datetime | None = None,
) -> dict[str, Any]:
    return {
        "resource_versions": [r.to_json() for r in sorted(set(resources))],
        "field_policy_versions": [r.to_json() for r in sorted(set(field_policies))],
        "actors": list(actors),
        "act": act,
        "purpose": purpose,
        "channels": list(channels),
        "recipients": list(recipients),
        "source_jurisdictions": list(jurisdictions),
        "actor_nexus": nexus or kv("US"),
        "recipient_jurisdictions": [kv("US")],
        "processors": list(processors or [kv("first-party")]),
        "storage_locations": [kv("us-east")],
        "valid_from": format_time(valid_from),
        "valid_until": None if valid_until is None else format_time(valid_until),
    }


def dim(
    name: str,
    status: str = "allowed_for_defined_use",
    *,
    review_by: datetime = T0 + 90 * DAY,
    hard: datetime | None = None,
    conditions: Iterable[dict[str, Any]] = (),
    blocked_act: str | None = None,
    basis: bool = True,
) -> dict[str, Any]:
    return {
        "dimension": name,
        "status": status,
        "allowed_scope": "synthetic scope",
        "basis_refs": [evidence()] if basis else [],
        "interpretation": "synthetic interpretation",
        "counterevidence": [],
        "conditions": list(conditions),
        "blocked_act": blocked_act,
        "owner": "assessor",
        "review_by": format_time(review_by),
        "hard_expires_at": None if hard is None else format_time(hard),
        "triggers": ["material change"],
    }


def condition(state: str = "satisfied", *, evidenced: bool = True) -> dict[str, Any]:
    return {
        "id": "C1",
        "predicate": "synthetic prerequisite",
        "evidence_refs": [evidence()] if evidenced else [],
        "state": state,
        "owner": "assessor",
        "before_act": "serve",
    }


def decision_json(
    object_id: str,
    scope: dict[str, Any],
    *,
    version: str = "1",
    supersedes: RecordVersion | None = None,
    dims: Mapping[str, dict[str, Any]] | None = None,
    record_state: str = "effective",
    assessed_at: datetime = T0,
    review_by: datetime = T0 + 90 * DAY,
    hard: datetime | None = None,
    unresolved: Iterable[str] = (),
    prohibited: Iterable[str] = (),
    assessor: str = "assessor",
) -> dict[str, Any]:
    overrides = dict(dims or {})
    return {
        "id": object_id,
        "version": version,
        "supersedes": None if supersedes is None else supersedes.to_json(),
        "scope": scope,
        "route": "R1",
        "dimensions": [overrides.get(n, dim(n)) for n in DIMENSIONS],
        "assessor": assessor,
        "reviewer": kv("reviewer"),
        "accountable_operator": "operator",
        "authority_reference": "synthetic-authority",
        "assessed_at": format_time(assessed_at),
        "review_by": format_time(review_by),
        "hard_expires_at": None if hard is None else format_time(hard),
        "record_state": record_state,
        "prohibited_uses": list(prohibited),
        "retention_policy_ref": "retention-synthetic",
        "unresolved_use_ids": list(unresolved),
    }


def resource_json(object_id: str, version: str = "1") -> dict[str, Any]:
    return {
        "id": object_id,
        "version": version,
        "issuer": "Synthetic Issuer",
        "institution": "Synthetic Institution",
        "jurisdiction": "US-NY",
        "host": "synthetic.example",
        "platform": "synthetic",
        "dataset_namespace": "synthetic",
        "resource_native_id": f"native-{object_id}",
        "aliases": [],
        "provenance_refs": [evidence()],
        "native_schema_ref": "schema-synthetic",
        "grain": "record",
        "coverage_limits": ["synthetic"],
        "lifecycle": "discovered",
    }


def field_policy_json(
    object_id: str,
    resources: Iterable[RecordVersion],
    fields: Iterable[str],
    *,
    version: str = "1",
    data_class: str = "native_factual_linkable",
    projection: str | None = "projection-synthetic",
    notices: Iterable[str] = ("notice-attribution",),
    excluded_purposes: Iterable[str] = (),
) -> dict[str, Any]:
    return {
        "id": object_id,
        "version": version,
        "resource_versions": [r.to_json() for r in resources],
        "native_fields": list(fields),
        "data_class": data_class,
        "necessity": "synthetic task",
        "retain_rule": "synthetic",
        "extraction_transform_ref": None,
        "output_projection_ref": projection,
        "decision_refs": [ref("D-anchor").to_json()],
        "attribution_notice_refs": list(notices),
        "excluded_purposes": list(excluded_purposes),
        "retention_ref": "retention-synthetic",
        "correction_route": "synthetic",
    }


def transition_json(
    resource: RecordVersion,
    from_state: str,
    to_state: str,
    actor: str,
    role: str,
    at: datetime,
    decisions: Iterable[RecordVersion] = (ref("D-anchor"),),
) -> dict[str, Any]:
    return {
        "resource_ref": resource.to_json(),
        "use_scope_ref": ref("scope-synthetic").to_json(),
        "from_state": from_state,
        "to_state": to_state,
        "actor": actor,
        "delegated_role": role,
        "at": format_time(at),
        "evidence_refs": [evidence()],
        "decision_versions": [d.to_json() for d in decisions],
        "reason": "synthetic transition",
    }


LIFECYCLE_PATH = (
    ("discovered", "provenance_checked", "assessor", "source_assessor", None),
    ("provenance_checked", "access_reviewed", "assessor", "source_assessor", None),
    ("access_reviewed", "rights_reviewed", "assessor", "source_assessor", None),
    ("rights_reviewed", "sampled", "collector", "collector", None),
    ("sampled", "qualified", "quality", "quality_owner", "reviewer"),
    ("qualified", "active", "operator", "accountable_operator", None),
)
R1, R2, R3 = ref("R1"), ref("R2"), ref("R3")
FP_ID, FP_PERSON, FP_EXCLUDED, FP_INTERNAL = (
    ref("FP-id"),
    ref("FP-person"),
    ref("FP-x"),
    ref("FP-i"),
)
FP_R2, FP_R3 = ref("FP-r2"), ref("FP-r3")
ENT = ref("ENT-a")


class World:
    """A registry with three synthetic resources and a permitting serve decision on R1/R2."""

    def __init__(self, appointments: Mapping[str, frozenset[str]] | None = None) -> None:
        # ``appointments`` adds explicitly appointed principals (never inferred) to the fixture's.
        self.registry = new_registry({**APPOINTMENTS, **(appointments or {})})
        self.control = Available()
        r = self.registry
        for res in (R1, R2, R3):
            r.record_resource(resource_json(res.id), actor="agent", now=T0)
        policies = (
            field_policy_json(FP_ID.id, [R1], ["PERMIT_NUM", "STATUS"]),
            field_policy_json(FP_PERSON.id, [R1], ["OWNER_NAME"], data_class="personal_restricted"),
            field_policy_json(
                FP_EXCLUDED.id, [R1], ["DESCRIPTION"], data_class="excluded_unclassified"
            ),
            field_policy_json(FP_INTERNAL.id, [R1], ["GEO_ID"], projection=None),
            field_policy_json(FP_R2.id, [R2], ["PERMIT_NUM"], notices=("notice-r2",)),
            field_policy_json(FP_R3.id, [R3], ["PERMIT_NUM"]),
        )  # fmt: skip
        for p in policies:
            r.record_field_policy(p, actor="assessor", now=T0)

    def all_r1(self) -> list[RecordVersion]:
        return [FP_ID, FP_PERSON, FP_EXCLUDED, FP_INTERNAL]

    def decide(
        self,
        object_id: str = "D1",
        resources: Iterable[RecordVersion] = (R1, R2),
        field_policies: Iterable[RecordVersion] | None = None,
        *,
        purpose_class: str = "general",
        actor: str = "assessor",
        now: datetime = T0,
        scope: dict[str, Any] | None = None,
        activate: bool = True,
        **kw: Any,
    ) -> dict[str, Any]:
        scope_kw = {k: kw.pop(k) for k in list(kw) if k in _SCOPE_KEYS}
        fps = field_policies if field_policies is not None else [*self.all_r1(), FP_R2, FP_R3]
        value = decision_json(
            object_id, scope or scope_json(resources, fps, **scope_kw), assessed_at=now, **kw
        )
        self.registry.record_decision(value, actor=actor, purpose_class=purpose_class, now=now)
        if activate and value["record_state"] == "effective":
            for resource in value["scope"]["resource_versions"]:
                self.activate(
                    ref(resource["id"], resource["version"]), ref(object_id, value["version"]), now
                )
        return value

    def activate(
        self, resource: RecordVersion, decision: RecordVersion, now: datetime = T0
    ) -> None:
        """Walk a discovered resource to ``active`` through the registry's transition path."""
        snapshot = self.registry.snapshot()
        assert snapshot is not None, "the registry failed closed"
        if snapshot.lifecycle[resource] != "discovered":
            return
        for frm, to, actor, role, reviewer in LIFECYCLE_PATH:
            self.registry.record_transition(
                transition_json(resource, frm, to, actor, role, now, decisions=[decision]),
                now=now,
                reviewer=reviewer,
            )

    def entitle(self, **kw: Any) -> CustomerEntitlement:
        values: dict[str, Any] = {
            "ref": ENT,
            "supersedes": None,
            "tenant_id": "tenant-a",
            "recipients": frozenset({"tenant-a"}),
            "acts": frozenset({"serve"}),
            "channels": frozenset({"pull_api"}),
            "purposes": frozenset({"reference-sync"}),
            "resources": frozenset({R1, R2}),
            "valid_from": T0,
            "valid_until": T0 + 30 * DAY,
        }
        values.update(kw)
        entitlement = CustomerEntitlement(**values)
        self.registry.record_entitlement(entitlement, actor="operator", now=T0)
        return entitlement

    def request(
        self,
        inputs: Iterable[ContributingInput] | None = None,
        *,
        purpose_class: str = "general",
        lineage_complete: bool = True,
        tenant_id: str | None = "tenant-a",
        delegation: RecordVersion | None = None,
        entitlement: RecordVersion | None = ENT,
        field_policies: Iterable[RecordVersion] | None = None,
        **scope_kw: Any,
    ) -> UseRequest:
        items = tuple(inputs) if inputs is not None else (value_input(R1, ["PERMIT_NUM"]),)
        snap = self.registry.snapshot()
        assert snap is not None, "the registry failed closed"
        fps = field_policies
        if fps is None:
            fps = {
                p.ref
                for i in items
                for ref_ in snap.current_field_policies
                if i.resource in (p := snap.field_policies[ref_]).resource_versions
                and p.native_fields & i.fields
            }
        scope = UseScope.from_json(scope_json([i.resource for i in items], fps, **scope_kw))
        return UseRequest(
            scope=scope,
            purpose_class=purpose_class,
            inputs=items,
            lineage_complete=lineage_complete,
            tenant_id=tenant_id,
            delegation=delegation,
            entitlement=entitlement,
        )


_SCOPE_KEYS = frozenset(
    {"act", "purpose", "channels", "actors", "recipients", "jurisdictions", "nexus",
     "processors", "valid_from", "valid_until"}
)  # fmt: skip


def value_input(
    resource: RecordVersion,
    fields: Iterable[str],
    *,
    required: Iterable[str] = (),
    roles: Iterable[str] = ("value",),
    lineage: str | None = None,
    tenant_id: str | None = None,
) -> ContributingInput:
    return ContributingInput(
        lineage_ref=ref(lineage or f"LM-{resource.id}"),
        resource=resource,
        fields=frozenset(fields),
        roles=frozenset(roles),
        required_fields=frozenset(required),
        tenant_id=tenant_id,
    )


# F1 contract /use_decisions: (id, status, unresolved). Documentary history of the superseded
# Toronto selection, kept for the tests that check it is never permission: never an
# AdmissionDecision and never consulted by the evaluator (formerly a production constant).
HISTORICAL_TORONTO_USE_DECISIONS = (
    ("M01", "allowed_for_defined_use", ()),
    ("M02", "withheld", ("U02",)),
    ("M03", "withheld", ("U02",)),
    ("M04", "withheld", ("U01",)),
    ("M05", "withheld", ("U01", "U02")),
    ("M06", "withheld", ("U01",)),
    ("M07", "withheld", ("U01",)),
    ("M08", "conditional", ("U05",)),
    ("M09", "withheld", ("U03",)),
    ("M10", "withheld", ("U01",)),
    ("M11", "conditional", ("U04",)),
    ("M12", "conditional", ("U01", "U04")),
    ("M13", "withheld", ()),
    ("M14", "withheld", ("U01", "U04")),
    ("M15", "withheld", ("U05",)),
    ("M16", "withheld", ("U06",)),
)
