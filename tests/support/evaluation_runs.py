"""Test support for the evaluation charter, run and readout registry (EVAL02A, ADR-246).

``run_world(study=)`` is a ``DesignWorld`` with the two-study frame frozen, a study protocol
(fixture ``A`` or ``B``, exact decimals), and fixture seams nobody connects in production:
``FixtureArtifacts`` (every cited outside artifact current unless revoked or unknown; one C202
identity per arm), ``FixtureObservations`` (the producer's report: by default every arm emits
claim ``claim-<opportunity>`` on the untouched rows and abstains elsewhere) and ``FixtureJobs``
(the root's state and the admitted child jobs). Truth comes only from labels recorded by an
appointed labeler (``RunWorld.label_truth``); an outcome is never declared to the registry.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from engine.evaluation_design import LABEL_KIND, RecordState
from engine.evaluation_runs import (
    ArmBinding,
    EvaluationRuns,
    Observation,
    RunAdmission,
    RunRefusal,
    RunState,
)
from .evaluation_design import (
    AUTHOR,
    LABELER,
    REALM,
    DesignWorld,
    design_world,
    ext_ref,
    fixture_protocol,
    plain_ref,
)

Doc = dict[str, Any]
EVALUATOR = "principal-evaluator"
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
            artifact("TaskPolicyVersion"), scope,
        )  # fmt: skip


@dataclass
class FixtureObservations:
    """The producer's reports: ``reports[(arm id, opportunity)]`` overrides the default."""

    reports: dict[tuple[str, str], Observation | None] = field(default_factory=dict)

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
            )  # fmt: skip
        return Observation("abstained")


@dataclass
class FixtureJobs:
    state: str | None = "admitted"
    refuse: str | None = None
    admitted: list[RunAdmission] = field(default_factory=list)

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
        found = self.design.designs.record(REALM, self.refs["frame"]["id"],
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
            REALM, self.charter_body(**changes), tenant_id=self.design.tenant, actor=actor,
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
            REALM, self.run_body(charter, **changes), tenant_id=self.design.tenant, actor=actor,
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

    def produce(self, run: RunState) -> RunState:
        return self.runs.produce(REALM, self.design.tenant, run.run_id, now=self.design.tick())

    def completed(self, outcomes: Mapping[str, str] | None = None) -> RunState:
        """A charter, run and produced readouts with ``outcomes`` truth (default u1 supported,
        u2 contradicted: the fixture's declared 1 and 0)."""
        for opportunity_id, verdict in (outcomes or {"u1": "supported",
                                                     "u2": "contradicted"}).items():  # fmt: skip
            self.label_truth(opportunity_id, verdict)
        return self.produce(self.admit(self.charter()))


def run_world(study: str | None = "A") -> RunWorld:
    design = design_world()
    refs = design.study()
    protocol = None if study is None else design.protocol(fixture_protocol(study, refs))
    artifacts, observations, jobs = FixtureArtifacts(), FixtureObservations(), FixtureJobs()
    runs = EvaluationRuns(design.designs, artifacts, observations, jobs)
    return RunWorld(design, runs, artifacts, observations, jobs, refs, protocol)
