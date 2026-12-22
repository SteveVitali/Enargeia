"""Admission test support: a candidate over a synthetic catalog and policy world.

``AdmissionWorld`` builds one source catalog with a candidate catalog object of ``TENANT``, the
synthetic policy world of ``tests.support.use_policy`` (resources R1-R3 recorded by the discovery
agent, their field policies, explicit appointments) and a ``CandidateAdmission`` desk over both,
with an always-available test witness and the fixture purpose class. Every F1 lifecycle step is
recorded through the registry's own write path by an appointed fixture actor (``walk``); nothing
is inferred. Fixture times are illustrative, never observations.
"""

from __future__ import annotations

import hashlib
from collections.abc import Iterable, Mapping
from datetime import datetime, timedelta
from typing import Any

from engine.admission import (
    DECISION_KIND,
    DECISION_SCHEMA,
    RESOURCE_KIND,
    RESOURCE_SCHEMA,
    ActivationInput,
    CandidateAdmission,
    Cited,
    ProposalBody,
    ProposalVersion,
    TriageInput,
    UseReview,
    UseReviewInput,
    catalog_cited,
)
from engine.source_catalog import CatalogRef, SourceCatalog
from engine.use_policy import PolicyRegistry, RecordVersion, body_sha256
from engine.workbench.admission import CandidateAdmissionOwner
from engine.workbench.commands import PathParameter, TargetHead
from engine.workbench.registration import GrantScope

from .source_catalog import CatalogProvider, catalog_object
from .use_policy import (
    APPOINTMENTS,
    FP_ID,
    LIFECYCLE_PATH,
    R1,
    T0,
    Available,
    World,
    field_policy_json,
    new_registry,
    ref,
    resource_json,
    scope_json,
    transition_json,
)

REALM = "synthetic"
TENANT = "tenant-a"
OTHER = "tenant-b"
PURPOSE = "reference-sync"
PURPOSE_CLASSES = {PURPOSE: "general"}
E201 = "urn:enargeia:phase2:E201:contracts:1"


def cited(kind: str, identifier: str) -> Cited:
    """An opaque cited reference (a rubric, readout or impact the desk keeps as cited), with an
    illustrative non-placeholder digest (a zero digest is refused, ADR-141 §6)."""
    digest = hashlib.sha256(f"{kind}/{identifier}".encode()).hexdigest()
    return Cited(f"{E201}#/$defs/{kind}", kind, identifier, "1", digest)


def use_scope(
    resources: Iterable[RecordVersion] = (R1,),
    field_policies: Iterable[RecordVersion] = (FP_ID,),
    **kw: Any,
) -> dict[str, Any]:
    """An exact F1 use scope: by default recurring acquisition of R1's identifier fields for
    internal research (an operational act: the lifecycle admits it only once active)."""
    kw.setdefault("act", "acquire_recurring")
    kw.setdefault("channels", ("internal_research",))
    kw.setdefault("purpose", PURPOSE)
    return scope_json(resources, field_policies, **kw)


class AdmissionProvider(CatalogProvider):
    """The fixture catalog provider, with the admission owner's candidate head for a triage."""

    admission: CandidateAdmissionOwner | None = None

    def target_head(
        self, operation_id: str, path_parameters: tuple[PathParameter, ...], scope: GrantScope
    ) -> TargetHead | None:
        if operation_id.startswith("c201_ui06") and self.admission is not None:
            return self.admission.target_head(operation_id, path_parameters, scope)
        return super().target_head(operation_id, path_parameters, scope)


def seeded_registry(now: datetime, appointments: Mapping[str, frozenset[str]]) -> PolicyRegistry:
    """A policy registry on ``now``'s clock (the browser server's): R1 and its identifier field
    policy recorded by appointed fixture actors, R1 walked to ``provenance_checked``."""
    registry = new_registry({**APPOINTMENTS, **appointments})
    registry.record_resource(resource_json(R1.id), actor="agent", now=now)
    registry.record_field_policy(
        field_policy_json(FP_ID.id, [R1], ["PERMIT_NUM", "STATUS"]), actor="assessor", now=now
    )
    registry.record_transition(
        transition_json(R1, "discovered", "provenance_checked", "assessor", "source_assessor",
                        now),
        now=now,
    )  # fmt: skip
    return registry


def resource_citation(registry: PolicyRegistry, resource: RecordVersion = R1) -> Cited:
    snapshot = registry.snapshot()
    assert snapshot is not None
    raw = snapshot.resources[resource].raw
    return Cited(RESOURCE_SCHEMA, RESOURCE_KIND, resource.id, resource.version,
                 body_sha256(raw))  # fmt: skip


def lose_next_review(desk: CandidateAdmission) -> None:
    """Arm ``desk`` so its next use review applies its effect and then loses the answer (a
    connection reset): the shared protocol must report the outcome unknown."""
    original = desk.review_use

    def losing(*args: Any, **kwargs: Any) -> Any:
        desk.review_use = original  # type: ignore[method-assign]
        original(*args, **kwargs)
        raise ConnectionResetError("the desk's answer was lost after its effect")

    desk.review_use = losing  # type: ignore[method-assign]


class AdmissionWorld:
    def __init__(
        self,
        appointments: Mapping[str, frozenset[str]] | None = None,
        catalog: SourceCatalog | None = None,
        purpose_classes: Mapping[str, str] = PURPOSE_CLASSES,
    ) -> None:
        self.policy = World(appointments)
        self.registry = self.policy.registry
        self.catalog = catalog or SourceCatalog()
        self.desk = CandidateAdmission(self.catalog, self.registry, Available(), purpose_classes)
        self.candidate_id = ""
        if catalog is None:
            created = self.catalog.create_object(
                REALM, catalog_object(), "author", "cmd-create", T0, tenant_id=TENANT
            )
            self.candidate_id = created.ref.id
        self.clock = T0
        self.keys = 0

    def tick(self) -> datetime:
        self.clock += timedelta(minutes=1)
        return self.clock

    def head(self, candidate_id: str | None = None) -> CatalogRef:
        state = self.catalog.record(REALM, candidate_id or self.candidate_id)
        assert state is not None
        return state.head.ref

    def readiness(self) -> str:
        state = self.catalog.record(REALM, self.candidate_id)
        assert state is not None
        return str(state.head.document["readiness"])

    def lifecycle(self, resource: RecordVersion = R1) -> str:
        snapshot = self.registry.snapshot()
        assert snapshot is not None
        return snapshot.lifecycle[resource]

    def cite_resource(self, resource: RecordVersion = R1) -> Cited:
        return resource_citation(self.registry, resource)

    def cite_decision(self, decision: RecordVersion) -> Cited:
        snapshot = self.registry.snapshot()
        assert snapshot is not None
        raw = snapshot.decisions[decision].decision.raw
        return Cited(DECISION_SCHEMA, DECISION_KIND, decision.id, decision.version,
                     body_sha256(raw))  # fmt: skip

    def walk(self, to: str, resource: RecordVersion = R1, decision: str = "D-anchor") -> None:
        """Record the F1 lifecycle steps of ``resource`` up to ``to`` by appointed actors."""
        for frm, nxt, actor, role, reviewer in LIFECYCLE_PATH:
            if self.lifecycle(resource) != frm or frm == to:
                continue
            now = self.tick()
            self.registry.record_transition(
                transition_json(resource, frm, nxt, actor, role, now, decisions=[ref(decision)]),
                now=now,
                reviewer=reviewer,
            )
            if nxt == to:
                return

    def bind(
        self, resources: Iterable[RecordVersion] = (R1,), *, actor: str = "assessor"
    ) -> tuple[RecordVersion, ...]:
        """Bind resource versions to the candidate (a platform-scope act, no tenant)."""
        self.keys += 1
        citations = tuple(self.cite_resource(r) for r in resources)
        return self.desk.bind(
            REALM, self.candidate_id, citations, actor, f"cmd-{self.keys}", self.tick()
        )

    def triage(
        self,
        decision: str = "approve",
        resources: Iterable[RecordVersion] = (R1,),
        *,
        actor: str = "assessor",
        tenant_id: str | None = TENANT,
        candidate: CatalogRef | None = None,
        citations: tuple[Cited, ...] | None = None,
    ) -> Any:
        given = TriageInput(
            candidate or self.head(),
            decision,
            citations if citations is not None else tuple(self.cite_resource(r) for r in resources),
            (cited("Rubric", "triage-rubric"), cited("Readout", "catalog-card-readout")),
            (),
        )
        self.keys += 1
        return self.desk.triage(
            REALM, self.candidate_id, given, actor, f"cmd-{self.keys}", self.tick(),
            tenant_id=tenant_id,
        )  # fmt: skip

    def review(
        self,
        scope: dict[str, Any] | None = None,
        *,
        actor: str = "evaluator",
        tenant_id: str = TENANT,
        expected_epoch: int | None = None,
        lineage: tuple[RecordVersion, ...] | None = None,
        instruments: tuple[Cited, ...] | None = None,
    ) -> UseReview:
        scope = scope or use_scope()
        order = tuple(RecordVersion(r["id"], r["version"]) for r in scope["resource_versions"])
        snapshot = self.registry.snapshot()
        assert snapshot is not None
        given = UseReviewInput(
            scope,
            instruments if instruments is not None else (cited("Instrument", "terms-of-use"),),
            lineage if lineage is not None else tuple(ref(f"LM-{r.id}") for r in order),
            snapshot.epoch if expected_epoch is None else expected_epoch,
        )
        self.keys += 1
        return self.desk.review_use(
            REALM, given, actor, f"cmd-{self.keys}", self.tick(), tenant_id=tenant_id
        )

    def decide(self, scope: dict[str, Any] | None = None, object_id: str = "D-use") -> Cited:
        """Record an effective exact-use decision over ``scope`` (no lifecycle walk)."""
        value = self.policy.decide(object_id, scope=scope or use_scope(), activate=False)
        return self.cite_decision(RecordVersion(object_id, value["version"]))

    def propose(
        self,
        scope: dict[str, Any] | None = None,
        *,
        actor: str = "assessor",
        tenant_id: str = TENANT,
        previous: Cited | None = None,
        disposition: str = "admit",
        review_owner: str = "operator",
        resource: RecordVersion = R1,
        evidence: tuple[Cited, ...] = (cited("Evidence", "licence-page"),),
        field_policies: tuple[Cited, ...] = (),
    ) -> ProposalVersion:
        body = ProposalBody(
            "R1 recurring acquisition", "draft-1", previous, self.cite_resource(resource),
            scope or use_scope(), evidence, field_policies, ("rate limit unknown",),
            disposition, review_owner,
        )  # fmt: skip
        self.keys += 1
        return self.desk.propose(
            REALM, body, actor, f"cmd-{self.keys}", self.tick(), tenant_id=tenant_id
        )

    def activate(
        self,
        proposal: ProposalVersion,
        decision: str = "approve",
        *,
        decisions: tuple[Cited, ...] = (),
        evaluation: Cited | None = None,
        actor: str = "operator",
        tenant_id: str | None = None,
        now: datetime | None = None,
    ) -> Any:
        """An activation decision; by default a platform-scope caller's (``tenant_id`` None),
        the only one that may execute an F1 transition (D-OPS03-10)."""
        given = ActivationInput(
            proposal.ref, decision, decisions, evaluation, (cited("Rubric", "activation"),), ()
        )
        self.keys += 1
        return self.desk.activate(
            REALM, given, actor, f"cmd-{self.keys}", now or self.tick(), tenant_id=tenant_id
        )


def qualified_world(
    purpose_classes: Mapping[str, str] = PURPOSE_CLASSES, **kw: Any
) -> AdmissionWorld:
    """R1 bound to the candidate, triaged once and qualified (no decision recorded)."""
    world = AdmissionWorld(purpose_classes=purpose_classes, **kw)
    world.walk("provenance_checked")
    world.bind()
    world.triage()
    world.walk("qualified")
    return world


def reasons(review: UseReview) -> set[str]:
    """The reason codes of a recorded use review's sealed evaluation."""
    return {str(r) for r in review.evaluation.record["reason_codes"]}


__all__ = [
    "OTHER",
    "PURPOSE",
    "REALM",
    "TENANT",
    "AdmissionProvider",
    "AdmissionWorld",
    "catalog_cited",
    "cited",
    "lose_next_review",
    "qualified_world",
    "reasons",
    "resource_citation",
    "seeded_registry",
    "use_scope",
]
