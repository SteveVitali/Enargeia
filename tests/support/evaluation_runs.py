"""Test support for the evaluation charter, run and readout registry (EVAL02A, ADR-246).

``run_world(study=)`` is a ``DesignWorld`` with the two-study frame frozen, a study protocol
(fixture ``A`` or ``B``, exact decimals), and fixture seams nobody connects in production:
``FixtureArtifacts`` (every cited outside artifact current unless revoked or unknown; one C202
identity per arm), ``FixtureObservations`` (the producer's report: by default every arm emits
claim ``claim-<opportunity>`` on the untouched rows and abstains elsewhere) and ``FixtureJobs``
(the root's state, the admitted child jobs and what the kernel committed for each). Truth comes
only from labels recorded by an appointed labeler (``RunWorld.label_truth``); an outcome is never
declared to the registry.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from engine.evaluation_design import LABEL_KIND, RecordState
from engine.evaluation_runs import (
    ArmBinding,
    EvaluationRuns,
    JobOutcome,
    Observation,
    RunAdmission,
    RunRefusal,
    RunState,
    Staged,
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
)

Doc = dict[str, Any]
EVALUATOR = "principal-evaluator"
ARM_AUTHOR = "principal-arm-author"
ROOT = "root-evaluation-1"
UNTOUCHED = ("u1", "u2")


def claim(opportunity_id: str) -> Doc:
    return ext_ref("RelationClaim", f"claim-{opportunity_id}")


def _key(ref: Mapping[str, Any]) -> tuple[str, ...]:
    return tuple(str(ref.get(n)) for n in ("schema_uri", "kind", "id", "version", "digest"))


@dataclass
class FixtureArtifacts:
    revoked: set[tuple[str, ...]] = field(default_factory=set)
    unknown: set[tuple[str, ...]] = field(default_factory=set)
    arms_unknown: bool = False

    def current(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> bool | None:
        if _key(ref) in self.unknown:
            return None
        return _key(ref) not in self.revoked

    def arm(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> ArmBinding | None:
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
            "population_ref": artifact("ArtifactDescriptor"),
        }  # fmt: skip
        return ArmBinding(
            artifact("SemanticProgram"), artifact("DependencyManifest"),
            artifact("TaskPolicyVersion"), scope, frozenset({ARM_AUTHOR}),
        )  # fmt: skip


@dataclass
class FixtureObservations:
    """The producer's reports: ``reports[(arm id, opportunity)]`` overrides the default."""

    reports: dict[tuple[str, str], Observation | None] = field(default_factory=dict)
    # When the default emitted outputs' latest feature was observed (``run_world``: the
    # protocol's ``feature_cutoff``, the latest time it allows; ``None``: unreported).
    features_at: datetime | None = None

    def observe(
        self, realm: str, tenant_id: str, run_id: str, arm_ref: Mapping[str, Any],
        opportunity_id: str,
    ) -> Observation | None:  # fmt: skip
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
class RunWorld:
    design: DesignWorld
    runs: EvaluationRuns
    artifacts: FixtureArtifacts
    observations: FixtureObservations
    jobs: FixtureJobs
    refs: dict[str, Doc]
    protocol: RecordState | None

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


def run_world(
    study: str | None = "A",
    *,
    tenant: str | None = None,
    now: datetime | None = None,
    realm: str | None = None,
    protocol: Callable[[Mapping[str, Any]], Doc] | None = None,
) -> RunWorld:
    """A run world over study ``study``'s frozen frame and protocol (``protocol`` builds another
    protocol body from the frame's refs, e.g. ``http_protocol``; ``None`` study: no protocol)."""
    design = design_world(now)
    if tenant is not None:
        design.tenant = tenant
    if realm is not None:
        design.realm = realm
    refs = design.study()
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
    runs = EvaluationRuns(design.designs, artifacts, observations, jobs)
    return RunWorld(design, runs, artifacts, observations, jobs, refs, recorded)
