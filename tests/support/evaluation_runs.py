"""Test support for the evaluation charter, run and readout registry (EVAL02A, ADR-246).

``run_world(study=)`` is a ``DesignWorld`` with the two-study frame frozen, a study protocol
(fixture ``A`` or ``B``, exact decimals), and fixture seams nobody connects in production:
``FixtureArtifacts`` (every cited outside artifact current unless revoked or unknown; one C202
identity per arm), ``FixtureObservations`` (the producer's report: by default every arm emits
claim ``claim-<opportunity>`` on the untouched rows and abstains elsewhere) and ``FixtureJobs``
(the root's state, the admitted child jobs and what the kernel committed for each). Truth comes
only from labels recorded by an appointed labeler (``RunWorld.label_truth``); an outcome is never
declared to the registry. ``FixtureLockEvidence`` holds only the refs a test gave it; nothing a
lock cites resolves by default.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import pytest

from engine.evaluation_design import (
    LABEL_KIND,
    EvaluationDesigns,
    RecordState,
    stated_groups,
)
from engine.evaluation_runs import (
    ArmBinding,
    EvaluationRuns,
    EvidenceStanding,
    JobOutcome,
    LockRequest,
    MetricComputation,
    Observation,
    RowOutcome,
    RunAdmission,
    RunRefusal,
    RunState,
    Staged,
    compute_metric,
)

from .evaluation_design import (
    AUTHOR,
    LABELER,
    DesignWorld,
    design_world,
    ext_ref,
    fixture_protocol,
    plain_ref,
    retime,
    study_bodies,
)

Doc = dict[str, Any]
EVALUATOR = "principal-evaluator"
ARM_AUTHOR = "principal-arm-author"
REVIEWER = "principal-independent-reviewer"
REVIEWER_ROLE = "independent_evaluator"
ROOT = "root-evaluation-1"
UNTOUCHED = ("u1", "u2")


def claim(opportunity_id: str) -> Doc:
    return ext_ref("RelationClaim", f"claim-{opportunity_id}")


def compute_stated(
    body: Mapping[str, Any], estimand: Mapping[str, Any], outcomes: Mapping[str, RowOutcome], *,
    harm_stopped: bool,
) -> MetricComputation:  # fmt: skip
    """``compute_metric`` over a body whose frame links nothing more than its rows state."""
    return compute_metric(
        body, estimand, outcomes, groups=stated_groups(body), harm_stopped=harm_stopped
    )


def count_by_split_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Declare that a readout is counted, and locked, as before ADR-263: by the rows' split keys
    alone. Where no such seam exists the run owner already counts so."""

    def by_split_key(
        designs: EvaluationDesigns, realm: str, tenant_id: str, protocol_ref: Mapping[str, Any]
    ) -> Any:
        protocol = designs.study_protocol(realm, protocol_ref, tenant_id=tenant_id)
        assert protocol is not None
        body = protocol.body()
        for row in body["opportunities"]:
            for member in tuple(row):
                if member.endswith(("_cluster_id", "_family_id")):
                    row[member] = None
            row["sampling_unit_id"] = row["publisher_lineage_id"] = row["opportunity_id"]
        return stated_groups(body)

    for module in ("registry", "locking"):  # a readout's production and its lock
        monkeypatch.setattr(
            f"engine.evaluation_runs.{module}.independent_groups", by_split_key, raising=False
        )


def _key(ref: Mapping[str, Any]) -> tuple[str, ...]:
    return tuple(str(ref.get(n)) for n in ("schema_uri", "kind", "id", "version", "digest"))


@dataclass
class FixtureArtifacts:
    revoked: set[tuple[str, ...]] = field(default_factory=set)
    unknown: set[tuple[str, ...]] = field(default_factory=set)
    arms_unknown: bool = False
    arm_authors: frozenset[str] = frozenset({ARM_AUTHOR})
    fails: set[str] = field(default_factory=set)  # the questions (current, arm) it raises on

    def current(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> bool | None:
        if "current" in self.fails:
            raise ConnectionError("synthetic: the artifact owner is unreachable")
        if _key(ref) in self.unknown:
            return None
        return _key(ref) not in self.revoked

    def arm(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> ArmBinding | None:
        if "arm" in self.fails:
            raise ConnectionError("synthetic: the artifact owner is unreachable")
        if self.arms_unknown:
            return None

        def artifact(kind: str) -> Doc:
            return {"id": f"{kind}-{ref['id']}", "version": "1", "kind": kind,
                    "schema_version": "1", "digest": "a" * 64}  # fmt: skip

        scope = {
            "task_kind": "semantic_mapping", "family_ids": ["H3"], "source_refs": [],
            "jurisdictions": ["synthetic-jurisdiction"], "representation_versions": [],
            "relation_class": "source_declared_shared_site",
            "consequence_class": "source-native-association-only",
            # One population for every arm: the arms of a run are measured for the same scope.
            "population_ref": artifact("ArtifactDescriptor") | {"id": "population-1"},
        }  # fmt: skip
        return ArmBinding(
            artifact("SemanticProgram"), artifact("DependencyManifest"),
            artifact("TaskPolicyVersion"), scope, self.arm_authors,
        )  # fmt: skip


@dataclass
class FixtureObservations:
    """The producer's reports: ``reports[(arm id, opportunity)]`` overrides the default."""

    reports: dict[tuple[str, str], Observation | None] = field(default_factory=dict)
    # When the default emitted outputs' latest feature was observed (``run_world``: the
    # protocol's ``feature_cutoff``, the latest time it allows; ``None``: unreported).
    features_at: datetime | None = None
    fails: bool = False

    def observe(
        self, realm: str, tenant_id: str, run_id: str, arm_ref: Mapping[str, Any],
        opportunity_id: str,
    ) -> Observation | None:  # fmt: skip
        if self.fails:
            raise ConnectionError("synthetic: the producer is unreachable")
        key = (str(arm_ref["id"]), opportunity_id)
        if key in self.reports:
            return self.reports[key]
        if opportunity_id in UNTOUCHED:
            return Observation(
                "emitted", claim(opportunity_id),
                output_refs=(ext_ref("Draft", f"draft-{arm_ref['id']}-{opportunity_id}"),),
                cost_refs=(ext_ref("UsageRecord", f"usage-{arm_ref['id']}-{opportunity_id}"),),
                features_at=self.features_at,
            )  # fmt: skip
        return Observation("abstained")


@dataclass
class FixtureJobs:
    """The root's state, the admitted child jobs and the kernel's recorded outcome per job
    (``outcomes``: what ``finish`` committed; no entry: the job is still ``running``)."""

    state: str | None = "admitted"
    refuse: str | None = None
    admitted: list[RunAdmission] = field(default_factory=list)
    outcomes: dict[str, JobOutcome | None] = field(default_factory=dict)

    def outcome(self, realm: str, tenant_id: str, job_id: str) -> JobOutcome | None:
        return self.outcomes.get(job_id, JobOutcome("running", None, None, None))

    def commit(self, staged: Staged) -> None:
        """The kernel's ``finish`` of exactly the staged attempt."""
        self.outcomes[staged.job_id] = JobOutcome(
            "succeeded", staged.attempt_id, "committed", staged.result_ref
        )

    def root_state(self, realm: str, tenant_id: str, budget_root_id: str) -> str | None:
        return self.state

    def register(self, admission: RunAdmission) -> str:
        if self.refuse is not None:
            raise RunRefusal("conflict", self.refuse)
        self.admitted.append(admission)
        return f"job-{len(self.admitted)}"


@dataclass
class FixtureLockEvidence:
    """What other owners hold of a lock's or invalidation's citations: only the exact refs
    ``held`` in the role they are held in are ``current``; ``supersede`` leaves a ref recorded but
    replaced (``unknown``: the owner cannot answer; ``fails``: it raises in those roles;
    ``during``: what else happens while it is asked)."""

    held: set[tuple[str, tuple[str, ...]]] = field(default_factory=set)
    replaced: set[tuple[str, tuple[str, ...]]] = field(default_factory=set)
    unknown: bool = False
    fails: set[str] = field(default_factory=set)
    during: Callable[[str], None] | None = None
    asked: list[tuple[str, str]] = field(default_factory=list)

    def hold(self, role: str, ref: Mapping[str, Any]) -> Doc:
        self.held.add((role, _key(ref)))
        return dict(ref)

    def drop(self, role: str, ref: Mapping[str, Any]) -> None:
        self.held.remove((role, _key(ref)))

    def supersede(self, role: str, ref: Mapping[str, Any]) -> None:
        self.drop(role, ref)
        self.replaced.add((role, _key(ref)))

    def resolves(
        self, realm: str, tenant_id: str, role: str, ref: Mapping[str, Any],
        evaluation_ref: Mapping[str, Any],
    ) -> EvidenceStanding | None:  # fmt: skip
        self.asked.append((role, str(evaluation_ref["id"])))
        if self.during is not None:
            self.during(role)
        if role in self.fails:
            raise ConnectionError(f"synthetic: the {role} owner is unreachable")
        if self.unknown:
            return None
        if (role, _key(ref)) in self.held:
            return "current"
        return "superseded" if (role, _key(ref)) in self.replaced else "absent"


@dataclass
class RunWorld:
    design: DesignWorld
    runs: EvaluationRuns
    artifacts: FixtureArtifacts
    observations: FixtureObservations
    jobs: FixtureJobs
    refs: dict[str, Doc]
    protocol: RecordState | None
    evidence: FixtureLockEvidence = field(default_factory=FixtureLockEvidence)

    @property
    def frame(self) -> RecordState:
        found = self.design.designs.record(self.design.realm, self.refs["frame"]["id"],
                                           tenant_id=self.design.tenant)  # fmt: skip
        assert found is not None
        return found

    @property
    def arms(self) -> list[Doc]:
        if self.protocol is None:
            return [ext_ref("arm", name) for name in ("arm-baseline", "arm-fixed", "arm-agent")]
        return [plain_ref(r) for r in self.protocol.head.body()["candidate_artifact_refs"]]

    def charter_body(self, **changes: Any) -> Doc:
        arms = self.arms
        body: Doc = {
            "task_kind": "synthetic_fixture",
            "candidate_refs": arms,
            "baseline_ref": arms[0],
            "frame_ref": self.refs["frame"],
            "split_manifest_ref": self.refs["split"],
            "metric_policy_ref": self.design.refs["metric"],
            "oracle_ref": ext_ref("oracle", "eval-oracle"),
            "reviewer_role": "independent_evaluator",
            "budget_root_id": ROOT,
            "truth_basis": "independent_human",
        }
        if self.protocol is not None:
            body["study_protocol_ref"] = plain_ref(self.protocol.head.ref)
        return {k: v for k, v in (body | changes).items() if v is not None}

    def charter(self, actor: str = AUTHOR, **changes: Any) -> Any:
        return self.runs.create_charter(
            self.design.realm, self.charter_body(**changes), tenant_id=self.design.tenant,
            actor=actor,
            command_id=self.design.command(), operation_id="sem_c07_11", now=self.design.tick(),
        )  # fmt: skip

    def run_body(self, charter: Any, **changes: Any) -> Doc:
        body: Doc = {
            "charter_ref": plain_ref(charter.head.ref),
            "frame_ref": self.refs["frame"],
            "split_manifest_ref": self.refs["split"],
            "arm_refs": self.arms,
            "oracle_ref": ext_ref("oracle", "eval-oracle"),
            "artifact_manifest_ref": ext_ref("input_manifest", "eval-artifacts"),
            "environment": "synthetic",
        }
        if "study_protocol_ref" in charter.head.body:
            body["study_protocol_ref"] = plain_ref(charter.head.body["study_protocol_ref"])
        return {k: v for k, v in (body | changes).items() if v is not None}

    def admit(self, charter: Any, actor: str = EVALUATOR, root: str = ROOT,
              **changes: Any) -> RunState:  # fmt: skip
        return self.runs.admit_run(
            self.design.realm, self.run_body(charter, **changes), tenant_id=self.design.tenant,
            actor=actor,
            command_id=self.design.command(), operation_id="sem_c07_4", now=self.design.tick(),
            admitted_root=root,
        )  # fmt: skip

    def label_truth(
        self, opportunity_id: str, verdict: str, actor: str = LABELER, **changes: Any
    ) -> RecordState:
        """An appointed labeler's independent-human label of the untouched claim."""
        operational = {"supported": "supported", "contradicted": "unsupported"}.get(
            verdict, "unknown"
        )
        reason = None if verdict in ("supported", "contradicted") else "synthetic uncertainty"
        body: Doc = {
            "opportunity_ref": self.design.opportunity_ref(self.frame, opportunity_id),
            "rubric_ref": self.design.refs["rubric"],
            "claim_ref": claim(opportunity_id),
            "verdict": operational,
            "truth_basis": "independent_human",
            "evidence_refs": [ext_ref("EvidenceSpan", f"span-{opportunity_id}")],
            "contrary_refs": [],
            "supersedes_ref": None,
            "reviewer_authority_ref": ext_ref("Appointment", "appointment-1"),
            "active_seconds": 120,
            "original_truth_verdict": verdict,
            "uncertainty_reason": reason,
        }
        self.design.appoint(actor, "labeler")
        return self.design.create(LABEL_KIND, body | changes, actor=actor)

    def stage(self, run: RunState) -> Staged:
        """The trusted handler's staging inside a claimed attempt of the run's own job."""
        return self.runs.stage(
            self.design.realm, run.tenant_id, run.run_id, job_id=run.job_id,
            attempt_id=f"attempt-{run.job_id}", now=self.design.tick(),
        )  # fmt: skip

    def produce(self, run: RunState) -> RunState:
        """Stage, the kernel's commit of exactly that attempt, then settlement."""
        self.jobs.commit(self.stage(run))
        return self.runs.settle(
            self.design.realm, run.tenant_id, run.run_id, now=self.design.tick()
        )

    def completed(self, outcomes: Mapping[str, str] | None = None) -> RunState:
        """A charter, run and produced readouts with ``outcomes`` truth (default u1 supported,
        u2 contradicted: the fixture's declared 1 and 0)."""
        for opportunity_id, verdict in (outcomes or {"u1": "supported",
                                                     "u2": "contradicted"}).items():  # fmt: skip
            self.label_truth(opportunity_id, verdict)
        return self.produce(self.admit(self.charter()))

    def reviewed(self, outcomes: Mapping[str, str] | None = None) -> RunState:
        """A completed run, its appointed independent reviewer and the impact it will cite."""
        run = self.completed(outcomes)
        self.design.appoint(REVIEWER, REVIEWER_ROLE)
        self.evidence.hold("impact", ext_ref("ImpactAssessment", "impact-1"))
        return run

    def review_body(self, run: RunState, index: int = 0, **changes: Any) -> Doc:
        """The exact approving ``ReviewInput`` of one arm's evaluation."""
        outcome = run.outcomes[index]
        readout = outcome.readout
        body: Doc = {
            "candidate_ref": plain_ref(outcome.binding.ref),
            "decision": "approve",
            "rubric_ref": self.design.refs["rubric"],
            "readout_refs": [] if readout is None else [plain_ref(readout.ref)],
            "impact_ref": ext_ref("ImpactAssessment", "impact-1"),
            "remaining_obligation_refs": [],
        }
        return body | changes

    def lock_body(self, run: RunState, index: int = 0, **changes: Any) -> Doc:
        """The ``EvaluationProtocolLockRequest`` of one arm; ``changes`` name its own members,
        any other name a ``ReviewInput`` member."""
        readout = run.outcomes[index].readout
        assert readout is not None and self.protocol is not None
        own = {k: v for k, v in changes.items() if k.startswith("study_")}
        return {
            "review": self.review_body(
                run, index, **{k: v for k, v in changes.items() if k not in own}
            ),
            "study_protocol_ref": plain_ref(self.protocol.head.ref),
            "study_readout_ref": plain_ref(readout.ref),
        } | own

    def lock(
        self, run: RunState, body: Doc | None = None, *, index: int = 0, actor: str = REVIEWER,
        root: str = ROOT, tenant: str | None = None, at: datetime | None = None,
        reason: str = "synthetic: reviewed", **changes: Any,
    ) -> tuple[RunState, Any]:  # fmt: skip
        """One lock through the registry (``body``: the whole request instead of the exact one)."""
        sent = self.lock_body(run, index, **changes) if body is None else body
        request = LockRequest(**sent) if "review" in sent else LockRequest(sent)
        return self.runs.lock_readout(
            self.design.realm, str(run.outcomes[index].binding.ref["id"]), request,
            tenant_id=tenant or self.design.tenant, actor=actor,
            command_id=self.design.command(), operation_id="sem_c07_6",
            now=at or self.design.tick(), admitted_root=root, reason=reason,
        )  # fmt: skip

    def invalidate(
        self, run: RunState, *, index: int = 0, actor: str = REVIEWER, root: str = ROOT,
        tenant: str | None = None, reason: str = "synthetic: withdrawn", **changes: Any,
    ) -> tuple[RunState, Any]:  # fmt: skip
        binding = run.outcomes[index].binding.ref
        body: Doc = {"target_ref": plain_ref(binding), "checkpoint_ref": None, "basis_refs": []}
        return self.runs.invalidate(
            self.design.realm, str(binding["id"]), body | changes, reason=reason,
            tenant_id=tenant or self.design.tenant, actor=actor,
            command_id=self.design.command(), operation_id="sem_c07_7",
            now=self.design.tick(), admitted_root=root,
        )  # fmt: skip

    def current(
        self, run: RunState, index: int = 0, at: datetime | None = None
    ) -> tuple[Doc, list[str]]:
        """SP-READ of one arm's readout."""
        return self.runs.current_readout(
            self.design.realm, self.design.tenant, run, run.outcomes[index],
            at or self.design.tick(),
        )  # fmt: skip


def run_world(
    study: str | None = "A",
    *,
    tenant: str | None = None,
    now: datetime | None = None,
    realm: str | None = None,
    protocol: Callable[[Mapping[str, Any]], Doc] | None = None,
    promotion_expires: int | None = None,
    by: Mapping[str, str] | None = None,
    metrics: list[Doc] | None = None,
    **overrides: Any,
) -> RunWorld:
    """A run world over study ``study``'s frozen frame and protocol (``protocol`` builds another
    protocol body from the frame's refs, e.g. ``http_protocol``; ``None`` study: no protocol);
    ``promotion_expires`` defines the frame's promotion predicate's ``expires_after_seconds``;
    ``by`` names another author of a frame input (``DesignWorld.build``), ``metrics`` replaces its
    metric policy's entries and ``overrides`` its other bodies (``DesignWorld.study``;
    ``promotion``: members of the promotion predicate)."""
    design = design_world(now)
    if tenant is not None:
        design.tenant = tenant
    if realm is not None:
        design.realm = realm
    promotion = study_bodies()["promotion"] | {"expires_after_seconds": promotion_expires}
    promotion |= overrides.pop("promotion", {})
    refs = design.study(metrics=metrics, promotion=promotion, by=dict(by or {}), **overrides)
    body = None if study is None else (protocol or (lambda r: fixture_protocol(study, r)))(refs)
    if body is not None and "frame_frozen_at" not in refs:
        # The protocol's instants moved to the world's clock (its order and gaps kept), so labels
        # recorded now fall within its ``label_cutoff`` (ADR-247 §5).
        body = retime(body, design.clock)
    recorded = None if body is None else design.protocol(body)
    artifacts, observations, jobs = FixtureArtifacts(), FixtureObservations(), FixtureJobs()
    if recorded is not None:
        observations.features_at = datetime.fromisoformat(
            str(recorded.head.body()["feature_cutoff"]).replace("Z", "+00:00")
        )
    evidence = FixtureLockEvidence()
    runs = EvaluationRuns(design.designs, artifacts, observations, jobs, evidence)
    return RunWorld(design, runs, artifacts, observations, jobs, refs, recorded, evidence)
