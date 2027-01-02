"""The one registry of evaluation charters, runs and their trusted readouts (D-EVAL02A-1).

``EvaluationRuns(designs, artifacts, observations, jobs)`` reads the evaluation design registry
(frames, split and metric policies, labels, study and milestone protocols) and three seams it never
owns (``records``). It is tenant-private and per realm.

* **Charters** (``create_charter``, ``revise_charter``): the closed E201 body, every exact ref
  resolved under the caller's tenant: the frame an exact frozen frame (404 absent, 409
  ``frame_not_frozen``), its split and metric policy exactly the frozen frame's, each arm and
  the oracle current by their owner (``RunArtifacts``), a study protocol exactly recorded and
  equal to the charter's frame, split, candidates and the frozen frame's rubric
  (``protocol_mismatch:<member>``), a milestone protocol exactly recorded. A revision is a new
  immutable version under compare-and-set of the head; runs keep the version they bound.
* **Runs** (``admit_run``, SP-RUN; the run owner's own part after ``runnable_protocol``): the
  exact current charter version, the run's frame, split, oracle and arm set equal to it, the
  same study protocol ref (a protocol-bound charter requires it; a run never adds one), the
  protocol runnable at the server's ``now`` (D-EVAL01B-4), frozen before the run and before any
  outcome exposure, and bound by no earlier run (one frozen final look), outside artifacts
  current, an environment no gate admits refused 503, the charter's root the admitted root and
  recorded (``RunJobs.root_state``: absent 422, exhausted 429, unknown 503). The run is
  admitted as a kernel child job **before** it is recorded; a refusal records nothing. The kernel
  is asked outside this registry's lock and every rule is judged again before the run is recorded
  (ADR-268 §1); a job whose run is then refused is named (``refused_admissions``) and runs
  nothing. The same command may be admitted later on that job, but never once the job has ended
  or its handler was told that it has no run (409 ``run_job_ended``, ADR-269 §1).
* **Readouts** (``stage`` then ``settle``: the trusted job handler's act, never a route; ADR-247):
  ``stage`` computes them inside a claimed kernel attempt and keeps them unserved; ``settle``
  serves them only once the kernel committed exactly that attempt (``RunJobs.outcome``:
  ``succeeded``, the staged attempt and its ``result_ref``); a cancelled, dead-lettered or
  other attempt's job withholds them, any other kernel state keeps them unserved. Each arm's
  report on every included frozen opportunity (``RunObservations``; an unreported one leaves the run
  admitted, 503 ``observations_unreported``), truth from the label owner only
  (``EvaluationDesigns.resolved_truth`` under the charter's truth basis), complete accounting
  (``BUCKETS`` summing to the opportunity count; released-output and useful-yield bounds; the
  producer's cost references, never a cost value), one C202 ``EvaluationBinding`` per arm and,
  for a protocol-bound run, one ``StudyReadout`` per arm (``estimation``), unlocked (no run
  self-certifies promotion).
* **Locks and invalidations** (``lock_readout``, ``invalidate``; SP-LOCK, ADR-254): one independent,
  appointed reviewer's exact ``ReviewInput`` appends a locked readout version once every rule of
  ``locking`` passed on current state, under this registry's lock; an invalidation appends a
  version that ends current reliance and keeps the lock. Neither computes or changes a metric,
  a binding or an earlier version, and a lock is never a pass. A lock the first judgment finds
  fallen is recorded as ended, for good; another review may then lock the evaluation again
  (ADR-256 §7). An act records only onto the state it judged (409 ``evaluation_changed``).
* **Current reads** (``judged``, ``current_readout``, SP-READ): the stored readout with its current
  eligibility judged now (a superseded or expired protocol, an outside artifact no longer
  current, a changed truth resolution, a changed threshold predicate, a recorded invalidation or
  a lock whose reviewer or impact no longer stands is ``invalidated`` with its reason; unknown
  authority 503); the stored version is never changed.
"""

from __future__ import annotations

import copy
import itertools
import threading
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime
from typing import Any, Final

from engine.evaluation_design import (
    FRAME_KIND,
    INDEPENDENT_BASES,
    METRIC_POLICY_REFS,
    DesignRefusal,
    EvaluationDesigns,
    StudyGroups,
    content_digest,
    digest_of,
    instant_of,
    parse_instant,
    same,
)

from .documents import artifact_ref, decode_charter, decode_run_request, ref_key
from .estimation import RowOutcome, compute_metric, released_bounds
from .locking import (
    EARLY_INSTANT,
    LOCKING_DECISION,
    LockRequest,
    arm_authors,
    barred_reviewers,
    check_branch,
    check_identity,
    check_readout,
    earlier_counts,
    independent_groups,
    invalidated_members,
    judge_lock,
    locked_members,
    next_readout,
    owed_obligations,
    require_evidence,
    reviewer_appointed,
    without_earlier_bounds,
)
from .records import (
    LockEvidence,
    Observation,
    RunAdmission,
    RunArtifacts,
    RunJobs,
    RunObservations,
    RunRefusal,
    answered,
    declared_observation,
    stated_members,
)
from .states import (
    ArmOutcome,
    CharterState,
    EvaluatedState,
    HistoryEvent,
    Invalidation,
    JudgedEvaluation,
    ReadoutLock,
    Recorded,
    RefusedAdmission,
    RunState,
    Staged,
)
from .vocabulary import (
    BINDING_KIND,
    BUCKETS,
    CHARTER_KIND,
    CONTROL_KIND,
    E201,
    EVIDENCE_CLASS,
    GATED_ENVIRONMENTS,
    JOB_ENDED,
    PAYLOAD_PREFIX,
    PROMOTION_BLOCKED,
    READOUT_KIND,
    REVIEW_KIND,
    RUN_KIND,
)

ADMITTED: Final = "admitted"
COMPLETED: Final = "completed"
WITHHELD: Final = "withheld"
# Kernel states after which a staged result can never be committed (G4 terminal states).
_KERNEL_FINAL: Final = frozenset({"succeeded", "cancelled", "dead_letter"})
_OUTSIDE_CHARTER: Final = ("oracle_ref",)
_OUTSIDE_RUN: Final = ("oracle_ref", "artifact_manifest_ref")
UNTOUCHED: Final = "untouched_representative"
_INVALIDATED: Final = "invalidated:"
_OWNER: Final = "evaluation run owner"
# How often a read judges again when the evaluation changed while it was judged.
_JUDGMENTS: Final = 4
# How long (seconds) an act on a run waits for the admission of that same run to end; past it the
# admission's outcome is unknown (503).
_ADMISSION_WAIT: Final = 30.0


def _versioned(ref: Mapping[str, Any], pointer: str) -> None:
    if "version" not in ref:
        raise RunRefusal("invalid", "unversioned_ref", pointer)


def _usefulness(bucket: str, basis: str) -> bool | None:
    """Whether a row's output is confirmed useful (prose 11 §3's K): only an output whose truth
    the label owner resolved as supported on an independent basis (counting independent labels
    or their adjudication) is; an incorrect output never is; anything else (unknown truth, a
    synthetic expected or model proxy answer) is unresolved. The producer's own
    ``Observation.useful`` is never read (ADR-248 §3)."""
    if bucket == "incorrect":
        return False
    if bucket == "correct" and basis in INDEPENDENT_BASES:
        return True
    return None


def recorded_rows(accounting: Mapping[str, Any]) -> dict[str, RowOutcome]:
    """The estimation row of each opportunity one arm's recorded accounting names (``_usefulness``
    of its bucket and truth basis), so a reader recomputes any subset by the one metric rule."""
    basis = str(accounting["truth_basis"])
    return {
        str(row["opportunity_id"]): RowOutcome(
            str(row["bucket"]), _usefulness(str(row["bucket"]), basis)
        )
        for row in accounting["rows"]
    }


def _keys(refs: Sequence[Mapping[str, Any]]) -> list[tuple[str, ...]]:
    return sorted(ref_key(r) for r in refs)


def _refused(refusal: DesignRefusal) -> RunRefusal:
    return RunRefusal(refusal.kind, refusal.code, refusal.pointer)


class EvaluationRuns:
    """The registry (module docstring). Its lock is never held while the kernel is asked
    (``RunJobs``, or a job's heartbeat): the kernel waits for control scope rows, and a caller
    holding those rows waits for this lock (the current eligibility check; ADR-268 §1)."""

    def __init__(
        self,
        designs: EvaluationDesigns,
        artifacts: RunArtifacts,
        observations: RunObservations,
        jobs: RunJobs,
        evidence: LockEvidence | None = None,
    ) -> None:
        self.designs = designs
        self.artifacts = artifacts
        self.observations = observations
        self.jobs = jobs
        self.evidence = evidence
        self._lock = threading.RLock()
        self._charters: dict[tuple[str, str, str], CharterState] = {}
        self._runs: dict[tuple[str, str, str], RunState] = {}
        self._order: list[tuple[str, str, str]] = []
        self._commands: set[tuple[str, str, str]] = set()
        # The runs being registered with the kernel now, the jobs whose run was then refused and
        # the order attempts started to stage in.
        self._admitting: set[tuple[str, str, str]] = set()
        self._admission_ended = threading.Condition(self._lock)
        self._refused: dict[tuple[str, str, str], RefusedAdmission] = {}
        # Runs whose job a worker already took and found no run for: the kernel ends that job.
        self._turned_away: set[tuple[str, str, str]] = set()
        self._starts = itertools.count(1)

    # --- reads --------------------------------------------------------------------------------

    def charter(self, realm: str, charter_id: str, *, tenant_id: str) -> CharterState | None:
        with self._lock:
            return copy.deepcopy(self._charters.get((realm, tenant_id, charter_id)))

    def charters(self, realm: str, *, tenant_id: str) -> tuple[CharterState, ...]:
        with self._lock:
            return copy.deepcopy(
                tuple(s for k, s in self._charters.items() if k[:2] == (realm, tenant_id))
            )

    def run(self, realm: str, run_id: str, *, tenant_id: str) -> RunState | None:
        with self._lock:
            return copy.deepcopy(self._runs.get((realm, tenant_id, run_id)))

    def runs(self, realm: str, *, tenant_id: str) -> tuple[RunState, ...]:
        with self._lock:
            return copy.deepcopy(
                tuple(self._runs[k] for k in self._order if k[:2] == (realm, tenant_id))
            )

    def refused_admissions(self, realm: str, *, tenant_id: str) -> tuple[RefusedAdmission, ...]:
        """The kernel jobs registered for runs that were then refused: each names no recorded
        run, so its handler stops before any step (``run_absent``)."""
        with self._lock:
            return tuple(r for k, r in self._refused.items() if k[:2] == (realm, tenant_id))

    def evaluated_state(self, realm: str, run_id: str, *, tenant_id: str) -> EvaluatedState | None:
        """What a judgement of this run rests on now (``EvaluatedState``)."""
        with self._lock, self.designs.still():
            run = self._runs.get((realm, tenant_id, run_id))
            if run is None:
                return None
            charter = self._charters[(realm, tenant_id, str(run.charter_ref["id"]))]
            return copy.deepcopy(
                EvaluatedState(run, charter, self.designs.revision(realm, tenant_id))
            )

    @contextmanager
    def still(self, realm: str, judged: EvaluatedState) -> Iterator[bool]:
        """Hold this registry and the design registry still and say whether they are exactly as
        ``judged``: what the caller records inside rests on the state it judged. Never ask an
        outside owner inside."""
        with self._lock, self.designs.still():
            run = judged.run
            yield self.evaluated_state(realm, run.run_id, tenant_id=run.tenant_id) == judged

    def evaluation(
        self, realm: str, evaluation_id: str, *, tenant_id: str
    ) -> tuple[RunState, ArmOutcome] | None:
        """The run and arm whose C202 ``EvaluationBinding`` has ``evaluation_id`` (the
        evaluation's identity; its study readout, if any, is the arm's)."""
        for run in self.runs(realm, tenant_id=tenant_id):
            for outcome in run.outcomes:
                if outcome.binding.ref["id"] == evaluation_id:
                    return run, outcome
        return None

    # --- charters -----------------------------------------------------------------------------

    def create_charter(
        self, realm: str, raw: Any, *, tenant_id: str, actor: str, command_id: str,
        operation_id: str, now: datetime,
    ) -> CharterState:  # fmt: skip
        body = decode_charter(raw)
        with self._lock:
            self._check_charter(realm, tenant_id, body)
            charter_id = self._fresh(realm, tenant_id, "charter", command_id)
            recorded = self._recorded(CHARTER_KIND, charter_id, "1", body, actor, now, command_id)
            event = HistoryEvent("created", actor, now, operation_id, recorded.ref)
            state = CharterState(charter_id, tenant_id, (recorded,), (event,))
            self._charters[(realm, tenant_id, charter_id)] = state
            return copy.deepcopy(state)

    def revise_charter(
        self, realm: str, charter_id: str, raw: Any, *, expected: Mapping[str, Any] | None,
        tenant_id: str, actor: str, command_id: str, operation_id: str, now: datetime,
    ) -> CharterState:  # fmt: skip
        """A new immutable version of the charter; ``expected`` must be its current head (412)."""
        body = decode_charter(raw)
        with self._lock:
            state = self._charters.get((realm, tenant_id, charter_id))
            if state is None:
                raise RunRefusal("absent", "charter_absent")
            if expected is None or not same(expected, state.head.ref):
                raise RunRefusal("stale", "charter_head_changed")
            if body == dict(state.head.body):
                raise RunRefusal("conflict", "revision_unchanged")
            self._check_charter(realm, tenant_id, body)
            self._fresh(realm, tenant_id, "charter-revision", command_id)
            label = str(len(state.versions) + 1)
            recorded = self._recorded(CHARTER_KIND, charter_id, label, body, actor, now, command_id)
            event = HistoryEvent("revised", actor, now, operation_id, recorded.ref)
            state = replace(
                state, versions=(*state.versions, recorded), events=(*state.events, event)
            )
            self._charters[(realm, tenant_id, charter_id)] = state
            return copy.deepcopy(state)

    def _frozen_frame(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any]
    ) -> Mapping[str, Any]:
        record = self.designs.record(realm, str(ref.get("id")), tenant_id=tenant_id)
        if (
            record is None
            or record.kind != FRAME_KIND
            or record.version(str(ref["version"])) is None
        ):
            raise RunRefusal("absent", "frame_unresolved", "/frame_ref")
        if not same(ref, record.head.ref) or record.frozen is None:
            raise RunRefusal("conflict", "frame_not_frozen", "/frame_ref")
        return record.frozen

    def _check_charter(self, realm: str, tenant_id: str, body: Mapping[str, Any]) -> None:
        for name in ("frame_ref", "split_manifest_ref", "metric_policy_ref", "oracle_ref",
                     "baseline_ref"):  # fmt: skip
            _versioned(body[name], f"/{name}")
        for index, arm in enumerate(body["candidate_refs"]):
            _versioned(arm, f"/candidate_refs/{index}")
        frozen = self._frozen_frame(realm, tenant_id, body["frame_ref"])
        for name, member in (("split_manifest_ref", "split_policy_ref"),
                             ("metric_policy_ref", "metric_policy_ref")):  # fmt: skip
            if not same(body[name], frozen[member]):
                raise RunRefusal("conflict", f"{name.removesuffix('_ref')}_not_frame", f"/{name}")
        cited = [(f"/candidate_refs/{i}", r) for i, r in enumerate(body["candidate_refs"])]
        cited += [(f"/{n}", body[n]) for n in _OUTSIDE_CHARTER]
        self._current(realm, tenant_id, cited)
        if "study_protocol_ref" in body:
            protocol = self.designs.study_protocol(
                realm, body["study_protocol_ref"], tenant_id=tenant_id
            )
            if protocol is None:
                raise RunRefusal("absent", "study_protocol_unresolved", "/study_protocol_ref")
            self._protocol_matches(protocol.body(), body, frozen)
        if (
            "milestone_protocol_ref" in body
            and self.designs.milestone_protocol(
                realm, body["milestone_protocol_ref"], tenant_id=tenant_id
            )
            is None
        ):
            raise RunRefusal("absent", "milestone_protocol_unresolved", "/milestone_protocol_ref")

    @staticmethod
    def _protocol_matches(
        protocol: Mapping[str, Any], charter: Mapping[str, Any], frozen: Mapping[str, Any]
    ) -> None:
        """SP-RUN: "protocol frame/split/candidates/truth equals resolved charter and run"."""
        pairs = (
            ("frame_ref", protocol["frame_ref"], charter["frame_ref"]),
            ("split_manifest_ref", protocol["split_manifest_ref"], charter["split_manifest_ref"]),
            ("truth_rubric_ref", protocol["truth_rubric_ref"], frozen["rubric_ref"]),
        )
        for name, left, right in pairs:
            if not same(left, right):
                raise RunRefusal("conflict", f"protocol_mismatch:{name}", "/study_protocol_ref")
        if _keys(protocol["candidate_artifact_refs"]) != _keys(charter["candidate_refs"]):
            raise RunRefusal("conflict", "protocol_mismatch:candidate_refs", "/study_protocol_ref")

    def _current(
        self, realm: str, tenant_id: str, cited: Sequence[tuple[str, Mapping[str, Any]]]
    ) -> None:
        for pointer, ref in cited:
            if not self._artifact_current(realm, tenant_id, pointer, ref):
                raise RunRefusal("conflict", "artifact_not_current", pointer)

    def _artifact_current(
        self, realm: str, tenant_id: str, pointer: str, ref: Mapping[str, Any]
    ) -> bool:
        """The artifact owner's word (no answer, one that is no boolean, or an owner that
        raises: 503)."""
        unknown = "artifact_authority_unknown"
        answer = answered(lambda: self.artifacts.current(realm, tenant_id, ref), unknown, pointer)
        if type(answer) is not bool:
            raise RunRefusal("unavailable", unknown, pointer)
        return answer

    def _observed(
        self, realm: str, tenant_id: str, run_id: str, arm: Mapping[str, Any], identifier: str
    ) -> Observation | None:
        """The producer's report (``None``: none). A producer that raises, or answers with anything
        its contract does not declare (``declared_observation``), is unknown: 503."""
        unknown = "observation_authority_unknown"
        report: object = answered(
            lambda: self.observations.observe(realm, tenant_id, run_id, arm, identifier), unknown
        )
        if report is None:
            return None
        if not isinstance(report, Observation) or not declared_observation(report):
            raise RunRefusal("unavailable", unknown)
        return report

    # --- runs ---------------------------------------------------------------------------------

    def admit_run(
        self, realm: str, raw: Any, *, tenant_id: str, actor: str, command_id: str,
        operation_id: str, now: datetime, admitted_root: str,
    ) -> RunState:  # fmt: skip
        """SP-RUN and the run's admission (module docstring). ``now`` is the server's admission
        time; ``admitted_root`` the budget root the shared protocol admitted."""
        body = decode_run_request(raw)
        for name in ("charter_ref", "frame_ref", "split_manifest_ref", *_OUTSIDE_RUN):
            _versioned(body[name], f"/{name}")
        for index, arm in enumerate(body["arm_refs"]):
            _versioned(arm, f"/arm_refs/{index}")
        _, root = self._judged_admission(realm, tenant_id, body, actor, now, admitted_root)
        root_state = answered(
            lambda: self.jobs.root_state(realm, tenant_id, root), "budget_root_unknown"
        )
        if root_state is None:
            raise RunRefusal("unavailable", "budget_root_unknown")
        if root_state == "absent":
            raise RunRefusal("invalid", "budget_root_absent")
        if root_state != "admitted":
            raise RunRefusal("exhausted", "budget_exhausted")
        with self._lock:
            run_id = self._identifier(realm, tenant_id, "run", command_id)
            key = (realm, tenant_id, run_id)
            if self._admission_waited(key):  # the same command's admission ended meanwhile
                self._judged_admission(realm, tenant_id, body, actor, now, admitted_root)
                self._identifier(realm, tenant_id, "run", command_id)
            self._admitting.add(key)
        try:
            job_id = self.jobs.register(
                RunAdmission(realm, tenant_id, run_id, root, f"{operation_id}:{command_id}")
            )
            with self._lock:
                try:
                    chosen, _ = self._judged_admission(
                        realm, tenant_id, body, actor, now, admitted_root
                    )
                    if key in self._turned_away:
                        raise RunRefusal("conflict", JOB_ENDED)
                except Exception as failure:
                    code = failure.code if isinstance(failure, RunRefusal) else "judgement_failed"
                    self._refused[key] = RefusedAdmission(run_id, job_id, code, operation_id, now)
                    raise
                self._fresh(realm, tenant_id, "run", command_id)
                self._refused.pop(key, None)
                recorded = self._recorded(RUN_KIND, run_id, "1", body, actor, now, command_id)
                event = HistoryEvent("admitted", actor, now, operation_id, recorded.ref)
                state = RunState(run_id, tenant_id, recorded, copy.deepcopy(dict(chosen.ref)),
                                 job_id, ADMITTED, (event,))  # fmt: skip
                self._runs[key] = state
                self._order.append(key)
                return copy.deepcopy(state)
        finally:
            with self._lock:
                self._admitting.discard(key)
                self._admission_ended.notify_all()

    def _admission_waited(self, key: tuple[str, str, str]) -> bool:
        """Wait, with this registry's lock released, until no admission of run ``key`` is in
        progress; whether there was one."""
        if key not in self._admitting:
            return False
        if not self._admission_ended.wait_for(
            lambda: key not in self._admitting, timeout=_ADMISSION_WAIT
        ):
            raise RunRefusal("unavailable", "run_admission_pending")
        return True

    def _judged_admission(
        self, realm: str, tenant_id: str, body: Mapping[str, Any], actor: str, now: datetime,
        admitted_root: str,
    ) -> tuple[Recorded, str]:  # fmt: skip
        """Every rule of an admission this registry judges itself, on current state: the exact
        charter version and its budget root. Asked before the kernel is, and again before the
        run is recorded."""
        with self._lock:
            charter = self._charters.get((realm, tenant_id, str(body["charter_ref"]["id"])))
            chosen = (
                None if charter is None else charter.version(str(body["charter_ref"]["version"]))
            )
            if charter is None or chosen is None or not same(chosen.ref, body["charter_ref"]):
                raise RunRefusal("absent", "charter_unresolved", "/charter_ref")
            if not same(chosen.ref, charter.head.ref):
                raise RunRefusal("conflict", "charter_superseded", "/charter_ref")
            if actor in {v.author_id for v in charter.versions}:
                # The evaluator runs what someone else chartered (x-semantic-guards: independent
                # author/evaluator); a charter's author never runs it.
                raise RunRefusal("forbidden", "evaluator_not_independent")
            bound = chosen.body
            for name in ("frame_ref", "split_manifest_ref", "oracle_ref"):
                if not same(body[name], bound[name]):
                    raise RunRefusal("conflict", f"run_mismatch:{name}", f"/{name}")
            if _keys(body["arm_refs"]) != _keys(bound["candidate_refs"]):
                raise RunRefusal("conflict", "run_mismatch:arm_refs", "/arm_refs")
            for name in ("milestone_protocol_ref", "milestone_role"):
                if body.get(name) != bound.get(name):
                    raise RunRefusal("conflict", "milestone_binding_mismatch", f"/{name}")
            self._study_run(realm, tenant_id, body, bound, actor, now)
            if body["environment"] in GATED_ENVIRONMENTS:
                raise RunRefusal(
                    "unavailable", f"environment_unavailable:{body['environment']}", "/environment"
                )
            self._frozen_frame(realm, tenant_id, body["frame_ref"])
            cited = [(f"/arm_refs/{i}", r) for i, r in enumerate(body["arm_refs"])]
            cited += [(f"/{n}", body[n]) for n in _OUTSIDE_RUN]
            self._current(realm, tenant_id, cited)
            self._independent(realm, tenant_id, body, actor)
            root = str(bound["budget_root_id"])
            if root != admitted_root:
                raise RunRefusal("invalid", "budget_root_not_admitted", "/charter_ref")
            return chosen, root

    def _independent(self, realm: str, tenant_id: str, body: Mapping[str, Any], actor: str) -> None:
        """The evaluator judges truth and candidates someone else made (ADR-248 §5): never a
        labeler or an adjudicator of any label of the frame's opportunities, and never an
        author of an arm (``arm_authors``; unknown identity or authorship 503)."""
        frame = self.designs.record(realm, str(body["frame_ref"]["id"]), tenant_id=tenant_id)
        labels = () if frame is None else self.designs.labels_in(realm, frame)
        truth = {s.author_id for s in labels}
        truth |= {str(d["actor_id"]) for s in labels for d in s.decisions}
        if actor in truth:
            raise RunRefusal("forbidden", "evaluator_not_independent")
        for arm in body["arm_refs"]:
            if actor in arm_authors(self.artifacts, realm, tenant_id, arm):
                raise RunRefusal("forbidden", "evaluator_not_independent")

    def _study_run(
        self, realm: str, tenant_id: str, body: Mapping[str, Any], charter: Mapping[str, Any],
        actor: str, now: datetime,
    ) -> None:  # fmt: skip
        cited = charter.get("study_protocol_ref")
        submitted = body.get("study_protocol_ref")
        if cited is None:
            if submitted is not None:
                raise RunRefusal("conflict", "study_protocol_not_charter", "/study_protocol_ref")
            return
        if submitted is None:
            raise RunRefusal("conflict", "study_protocol_required", "/study_protocol_ref")
        if not same(submitted, cited):
            raise RunRefusal("conflict", "study_protocol_mismatch", "/study_protocol_ref")
        try:
            protocol = self.designs.runnable_protocol(realm, cited, tenant_id=tenant_id, now=now)
        except DesignRefusal as refusal:
            raise _refused(refusal) from None
        record = self.designs.record(realm, str(cited["id"]), tenant_id=tenant_id)
        if record is not None and actor in {v.author_id for v in record.versions}:
            raise RunRefusal("forbidden", "evaluator_not_independent")
        frozen = self._frozen_frame(realm, tenant_id, body["frame_ref"])
        self._protocol_matches(protocol.body(), charter, frozen)
        protocol_body = protocol.body()
        frozen_at = parse_instant(protocol_body["frozen_at"])
        if frozen_at > instant_of(now):
            raise RunRefusal("conflict", "protocol_not_frozen_before_run", "/study_protocol_ref")
        exposure = protocol_body["first_outcome_exposure_at"]
        if exposure is not None and parse_instant(exposure) < frozen_at:
            raise RunRefusal("conflict", "outcomes_exposed_before_freeze", "/study_protocol_ref")
        frame_id = str(body["frame_ref"]["id"])
        untouched = any(r["analytic_role"] == UNTOUCHED for r in protocol_body["opportunities"])
        for key, run in self._runs.items():
            if key[:2] != (realm, tenant_id) or run.state == WITHHELD:
                continue  # a withheld run served nothing: it exposed no outcome (ADR-248 §1)
            if same(run.request.body.get("study_protocol_ref"), cited):
                # One frozen final look: a second run over the same protocol would look again.
                raise RunRefusal("conflict", "protocol_outcomes_exposed", "/study_protocol_ref")
            if (
                untouched
                and run.state == ADMITTED
                and str(run.request.body["frame_ref"]["id"]) == frame_id
            ):
                # A pending run over the frame will expose its untouched outcomes when served.
                raise RunRefusal("conflict", "untouched_outcomes_pending", "/study_protocol_ref")

    # --- trusted production ---------------------------------------------------------------------

    def stage(
        self, realm: str, tenant_id: str, run_id: str, *, job_id: str, attempt_id: str,
        now: datetime, step: Callable[[], object] = lambda: None,
    ) -> Staged:  # fmt: skip
        """Compute an admitted run's trusted results inside the kernel attempt ``attempt_id`` of
        its own job, calling ``step`` (the attempt's heartbeat) before each arm, outside this
        registry's lock; nothing is kept when it raises, or when an attempt that started later
        already staged. The results stay unserved until ``settle`` (module docstring)."""
        key = (realm, tenant_id, run_id)
        with self._lock:
            self._admission_waited(key)  # its job may be claimed before the run is recorded
            if key not in self._runs:
                self._turned_away.add(key)
            run = self._stageable(key, job_id)
            started = next(self._starts)
            charter = self._charter_version(realm, tenant_id, run.charter_ref)
            frozen = self._frozen_frame(realm, tenant_id, run.request.body["frame_ref"])
            entries = [e for e in frozen["opportunities"] if e["disposition"] == "included"]
            protocol = None
            if "study_protocol_ref" in charter.body:
                protocol = self.designs.study_protocol(
                    realm, charter.body["study_protocol_ref"], tenant_id=tenant_id
                )
                if protocol is None:
                    raise RunRefusal("unavailable", "study_protocol_unavailable")
        outcomes = []
        for arm in run.request.body["arm_refs"]:
            step()
            outcomes.append(self._arm(realm, tenant_id, run, charter, arm, entries, protocol, now))
        # Within G4's 256-character reference bound whatever the realm and tenant names.
        digest = content_digest([realm, tenant_id, run_id, attempt_id, [
            [o.binding.ref, None if o.readout is None else o.readout.ref] for o in outcomes
        ]])  # fmt: skip
        result_ref = f"{PAYLOAD_PREFIX}{digest}"
        used = tuple(str(e["opportunity_id"]) for e in entries)
        staged = Staged(job_id, attempt_id, result_ref, tuple(outcomes), now, used, started)
        with self._lock:
            held = self._stageable(key, job_id)
            if held.staged is not None and held.staged.started > started:
                raise RunRefusal("conflict", "attempt_superseded")
            self._runs[key] = replace(held, staged=staged)
            return copy.deepcopy(staged)

    def _stageable(self, key: tuple[str, str, str], job_id: str) -> RunState:
        run = self._runs.get(key)
        if run is None:
            raise RunRefusal("absent", "run_absent")
        if run.state != ADMITTED:
            raise RunRefusal("conflict", "run_not_admitted")
        if job_id != run.job_id:
            raise RunRefusal("conflict", "job_not_the_runs")
        return run

    def discard(self, realm: str, tenant_id: str, run_id: str, attempt_id: str) -> None:
        """Drop what attempt ``attempt_id`` staged (its attempt stopped before it reported)."""
        with self._lock:
            run = self._runs.get((realm, tenant_id, run_id))
            if run is not None and run.staged is not None and run.staged.attempt_id == attempt_id:
                self._runs[(realm, tenant_id, run_id)] = replace(run, staged=None)

    def settle(self, realm: str, tenant_id: str, run_id: str, *, now: datetime) -> RunState:
        """Serve a staged result once the kernel committed exactly its attempt, withhold it when
        the job ended otherwise, else keep it unserved (module docstring). Unknown kernel state
        changes nothing. The kernel is asked outside this registry's lock and its answer, final
        once given, is applied to the run as it then stands."""
        asked = self.run(realm, run_id, tenant_id=tenant_id)
        if asked is None:
            raise RunRefusal("absent", "run_absent")
        if asked.state != ADMITTED:
            return asked
        try:
            answer = self.jobs.outcome(realm, tenant_id, asked.job_id)
        except RunRefusal:
            raise
        except Exception:
            # The kernel could not be read (a connection or execution error): its state is
            # unknown authority, a typed 503, never an untyped failure (ADR-248 §6).
            raise RunRefusal("unavailable", "kernel_unavailable") from None
        with self._lock:
            run = self._runs[(realm, tenant_id, run_id)]  # a recorded run is never removed
            if run.state != ADMITTED or answer is None or answer.state not in _KERNEL_FINAL:
                return copy.deepcopy(run)
            staged = run.staged
            committed = (
                staged is not None and answer.state == "succeeded"
                and answer.attempt_id == staged.attempt_id
                and answer.effect_state == "committed" and answer.result_ref == staged.result_ref
            )  # fmt: skip
            if committed:
                assert staged is not None
                # The served outcomes are exposed: a later untouched look at the same frozen
                # opportunities is refused by the design owner (ADR-248 §1).
                try:
                    self.designs.record_outcome_exposure(
                        realm, run.request.body["frame_ref"], staged.opportunity_ids,
                        tenant_id=tenant_id, exposed_by=run.request.ref, at=now,
                    )  # fmt: skip
                except DesignRefusal as refusal:
                    raise _refused(refusal) from None
                event = HistoryEvent("completed", _OWNER, now, "trusted_readout",
                                     run.request.ref)  # fmt: skip
                run = replace(run, state=COMPLETED, outcomes=staged.outcomes, staged=None,
                              events=(*run.events, event))  # fmt: skip
            else:
                reason = "attempt_not_committed" if answer.state == "succeeded" else answer.state
                event = HistoryEvent(f"withheld:{reason}", _OWNER, now,
                                     "trusted_readout", run.request.ref)  # fmt: skip
                run = replace(run, state=WITHHELD, staged=None, omissions=(f"kernel_{reason}",),
                              events=(*run.events, event))  # fmt: skip
            self._runs[(realm, tenant_id, run_id)] = run
            return copy.deepcopy(run)

    def settle_pending(self, realm: str, tenant_id: str, *, now: datetime) -> None:
        """``settle`` every admitted run of the tenant, staged or not: a job that ended before
        it staged anything is withheld and releases its protocol (ADR-248 §6)."""
        for run in self.runs(realm, tenant_id=tenant_id):
            if run.state == ADMITTED:
                self.settle(realm, tenant_id, run.run_id, now=now)

    def _charter_version(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> Recorded:
        state = self._charters[(realm, tenant_id, str(ref["id"]))]
        found = state.version(str(ref["version"]))
        assert found is not None
        return found

    def _truth(
        self, realm: str, tenant_id: str, entry: Mapping[str, Any], observed: Observation,
        basis: str, protocol: Mapping[str, Any] | None, now: datetime,
        evaluator: frozenset[str],
    ) -> tuple[str, list[dict[str, Any]], str | None]:  # fmt: skip
        """An emitted output's bucket. Under a study protocol its features must obey the
        protocol's ``feature_cutoff`` (the producer's ``features_at``; unreported or later is
        ``unknown_truth``, never relabeled) and only labels recorded by its ``label_cutoff``
        count (``resolved_truth``). With or without a protocol, a label or adjudication by the
        run's ``evaluator`` never counts (ADR-249 §1): admission judged the frame's truth
        then, and this judges it again at production and on every current read."""
        assert observed.claim_ref is not None
        cutoff = None
        if protocol is not None:
            if observed.features_at is None:
                return "unknown_truth", [], "feature_time_unreported"
            if instant_of(observed.features_at) > parse_instant(protocol["feature_cutoff"]):
                return "unknown_truth", [], "feature_after_cutoff"
            cutoff = parse_instant(protocol["label_cutoff"])
        try:
            truth = self.designs.resolved_truth(
                realm, str(entry["ref"]["id"]), observed.claim_ref, tenant_id=tenant_id,
                basis=basis, now=now, label_cutoff=cutoff, excluded_actors=evaluator,
            )  # fmt: skip
        except DesignRefusal as refusal:
            raise _refused(refusal) from None
        refs = [copy.deepcopy(dict(r)) for r in truth.label_refs]
        if truth.verdict == "supported":
            return "correct", refs, None
        if truth.verdict == "contradicted":
            return "incorrect", refs, None
        return "unknown_truth", refs, truth.reason or f"truth_{truth.verdict}"

    def _arm(
        self, realm: str, tenant_id: str, run: RunState, charter: Recorded,
        arm: Mapping[str, Any], entries: Sequence[Mapping[str, Any]], protocol: Any, now: datetime,
    ) -> ArmOutcome:  # fmt: skip
        basis = str(charter.body["truth_basis"])
        rows: dict[str, RowOutcome] = {}
        detail: list[dict[str, Any]] = []
        cost_refs: list[dict[str, Any]] = []
        truth: dict[str, Any] = {}
        harm = False
        for entry in entries:
            identifier = str(entry["opportunity_id"])
            observed = self._observed(realm, tenant_id, run.run_id, arm, identifier)
            if observed is None:
                raise RunRefusal("unavailable", f"observations_unreported:{arm['id']}/{identifier}")
            harm = harm or observed.harm_stop
            labels: list[dict[str, Any]] = []
            reason = None
            if observed.status == "emitted":
                if observed.claim_ref is None:
                    raise RunRefusal("invalid", f"claim_missing:{arm['id']}/{identifier}")
                bucket, labels, reason = self._truth(
                    realm, tenant_id, entry, observed, basis,
                    None if protocol is None else protocol.body(), now,
                    frozenset({run.request.author_id}),
                )  # fmt: skip
            elif observed.status == "cancelled":
                bucket, reason = "failed", "cancelled"
            else:
                bucket = observed.status
            rows[identifier] = RowOutcome(bucket, _usefulness(bucket, basis))
            truth[identifier] = {
                "bucket": bucket, "label_refs": labels, "stated": stated_members(observed)
            }  # fmt: skip
            cost_refs += [copy.deepcopy(dict(r)) for r in observed.cost_refs]
            detail.append({
                "opportunity_id": identifier, "bucket": bucket, "reason": reason,
                "output_refs": [copy.deepcopy(dict(r)) for r in observed.output_refs],
            })  # fmt: skip
        counts = {b: sum(r.bucket == b for r in rows.values()) for b in BUCKETS}
        bounds = released_bounds(list(rows.values()))
        accounting = {
            "opportunity_count": len(entries), "buckets": counts, "bounds": bounds,
            "rows": detail, "cost_refs": cost_refs, "truth_basis": basis,
        }  # fmt: skip
        binding = self._binding(realm, tenant_id, run, charter, arm, now)
        readout = None
        if protocol is not None:
            groups = independent_groups(self.designs, realm, tenant_id, protocol.ref)
            readout = self._readout(run, charter, arm, binding, protocol, groups, rows, harm)
        return ArmOutcome(copy.deepcopy(dict(arm)), accounting, binding, readout, truth)

    def _binding(
        self, realm: str, tenant_id: str, run: RunState, charter: Recorded,
        arm: Mapping[str, Any], now: datetime,
    ) -> Recorded:  # fmt: skip
        unknown = f"arm_identity_unknown:{arm['id']}"
        found = answered(lambda: self.artifacts.arm(realm, tenant_id, arm), unknown)
        if found is None:
            raise RunRefusal("unavailable", unknown)
        basis = str(charter.body["truth_basis"])
        environment = str(run.request.body["environment"])
        # ``pass`` and ``fail`` exist only under an adopted threshold policy; the packet's is
        # "explicitly proposed and unadopted" (11 §3) and no adoption owner exists, so every
        # result is ``inconclusive`` whatever its truth basis or counts (ADR-248 §3).
        result = "inconclusive"
        limits = [f"truth basis {basis}; no adopted threshold; no promotion from this run"]
        if same(arm, charter.body["baseline_ref"]):
            # AUTO01's baseline: a candidate only, with no empirical pass.
            limits.append("candidate_only_no_empirical_pass")
        if environment in ("synthetic", "runtime_fixture"):
            limits.append("fixture observations only: never an actual study result")
        if basis == "model_proxy":
            limits.append("model_proxy truth is not independent native or human truth")
        body = {
            "program_ref": dict(found.program_ref),
            "dependency_manifest_ref": dict(found.dependency_manifest_ref),
            "task_policy_ref": dict(found.task_policy_ref),
            "charter_ref": artifact_ref(charter.ref),
            "oracle_ref": artifact_ref(run.request.body["oracle_ref"]),
            "input_manifest_ref": artifact_ref(run.request.body["artifact_manifest_ref"]),
            "truth_basis": basis,
            "evidence_class": EVIDENCE_CLASS[environment],
            "result": result,
            "eligible_scope": copy.deepcopy(dict(found.eligible_scope)),
            "metric_readout_refs": [],
            "limits": limits,
            "completed_at": now.isoformat().replace("+00:00", "Z"),
        }
        identifier = (
            "binding-" + content_digest(["evaluation-binding", run.run_id, *ref_key(arm)])[:24]
        )
        digest = digest_of(BINDING_KIND, identifier, "1", body)
        ref = {"schema_uri": E201, "kind": BINDING_KIND, "id": identifier, "version": "1",
               "digest": digest}  # fmt: skip
        body["artifact"] = artifact_ref(ref)
        return Recorded(ref, body, _OWNER, now, run.request.command_id)

    def _readout(
        self, run: RunState, charter: Recorded, arm: Mapping[str, Any], binding: Recorded,
        protocol: Any, groups: StudyGroups, rows: Mapping[str, RowOutcome], harm: bool,
    ) -> Recorded:  # fmt: skip
        body = protocol.body()
        metrics = [
            compute_metric(body, estimand, rows, groups=groups, harm_stopped=harm)
            for estimand in body["estimands"]
        ]
        results = [m.result for m in metrics]
        dispositions = {r["disposition"] for r in results}
        if "inconclusive" in dispositions:
            eligibility = "inconclusive"
        elif dispositions == {"eligible_scoped"}:
            eligibility = "eligible_scoped"
        else:
            eligibility = (
                "descriptive_only" if "eligible_scoped" not in dispositions else "inconclusive"
            )
        looks = body["stopping"]["looks"]
        document = {
            "study_protocol_ref": dict(protocol.ref),
            "charter_ref": dict(charter.ref),
            "run_ref": dict(run.request.ref),
            "c202_evaluation_binding_ref": dict(binding.ref),
            "frame_ref": dict(run.request.body["frame_ref"]),
            "split_manifest_ref": dict(run.request.body["split_manifest_ref"]),
            "protocol": copy.deepcopy(body),
            "metrics": results,
            "actual_stop": "harm_stop" if harm else "planned_complete",
            "look_id": str(looks[-1]["look_id"]),
            "locked": False,
            "locked_by": None,
            "locked_at": None,
            "lock_review_ref": None,
            "current_eligibility": eligibility,
            "invalidation_refs": [],
        }
        identifier = "readout-" + content_digest(["study-readout", run.run_id, *ref_key(arm)])[:24]
        digest = digest_of(READOUT_KIND, identifier, "1", document)
        ref = {"schema_uri": E201, "kind": READOUT_KIND, "id": identifier, "version": "1",
               "digest": digest}  # fmt: skip
        omissions = tuple(o for m in metrics for o in m.omissions)
        stored = {"document": document, "omissions": list(omissions)}
        return Recorded(ref, stored, _OWNER, binding.at, run.request.command_id)

    # --- readout lock and invalidation (EVAL02C) ------------------------------------------------

    def _located(
        self, realm: str, tenant_id: str, evaluation_id: str
    ) -> tuple[RunState, int, CharterState]:
        """The stored run, arm index and charter of an evaluation of this tenant (else 404)."""
        for key, run in self._runs.items():
            if key[:2] != (realm, tenant_id):
                continue
            for index, outcome in enumerate(run.outcomes):
                if outcome.binding.ref["id"] == evaluation_id:
                    charter = self._charters[(realm, tenant_id, str(run.charter_ref["id"]))]
                    return run, index, charter
        raise RunRefusal("absent", "evaluation_absent")

    def _unchanged(
        self, realm: str, tenant_id: str, evaluation_id: str, judged: ArmOutcome
    ) -> tuple[RunState, int]:
        """The stored run an act judged on ``judged`` may be recorded onto: an owner asked during
        the judgment may itself have changed the evaluation, and an act never overwrites that."""
        run, index, _ = self._located(realm, tenant_id, evaluation_id)
        if run.outcomes[index] is not judged:
            raise RunRefusal("conflict", "evaluation_changed")
        return run, index

    def act_recorded(
        self, realm: str, evaluation_id: str, *, tenant_id: str, command_id: str
    ) -> bool:
        """Whether ``command_id`` recorded a lock or invalidation of this evaluation."""
        with self._lock:
            try:
                run, index, _ = self._located(realm, tenant_id, evaluation_id)
            except RunRefusal:
                return False
            outcome = run.outcomes[index]
            locks = [k for k in (*outcome.former_locks, outcome.lock) if k is not None]
            acts = [lock.review for lock in locks]
            if outcome.invalidation is not None:
                acts.append(outcome.invalidation.control)
            return command_id in {act.command_id for act in acts}

    def _act_recorded(
        self, realm: str, run: RunState, index: int, outcome: ArmOutcome, event: HistoryEvent
    ) -> tuple[RunState, ArmOutcome]:
        outcomes = (*run.outcomes[:index], outcome, *run.outcomes[index + 1 :])
        state = replace(run, outcomes=outcomes, events=(*run.events, event))
        self._runs[(realm, run.tenant_id, run.run_id)] = state
        return copy.deepcopy((state, outcome))

    def lock_readout(
        self, realm: str, evaluation_id: str, request: LockRequest, *, tenant_id: str, actor: str,
        command_id: str, operation_id: str, now: datetime, admitted_root: str, reason: str,
        pending: Sequence[str] = (),
    ) -> tuple[RunState, ArmOutcome]:  # fmt: skip
        """SP-LOCK: lock one evaluation's exact current readout under an independent review
        (``locking``; module docstring). ``reason``: the reviewer's own, kept on the lock with
        ``pending``, the duties the milestone guard reported. Every rule is judged at ``now``
        before the lock is recorded. An earlier lock that no longer stands is recorded as ended
        and replaced; one that stands refuses. A ``now`` before anything already recorded of this
        evaluation refuses (503): a lock is never older than what it locks or replaces."""
        with self._lock:
            run, index, charter = self._located(realm, tenant_id, evaluation_id)
            outcome = run.outcomes[index]
            bound = self._charter_version(realm, tenant_id, run.charter_ref).body
            if actor in barred_reviewers(self.designs, self.artifacts, realm, run, charter):
                raise RunRefusal("forbidden", "reviewer_not_independent")
            rubric = self._frozen_frame(realm, tenant_id, run.request.body["frame_ref"])[
                "rubric_ref"
            ]
            if not reviewer_appointed(self.designs, realm, tenant_id, actor, bound, rubric, now):
                raise RunRefusal("forbidden", "reviewer_not_appointed")
            check_branch(request, bound, run)
            if "\x00" in reason:
                raise RunRefusal("invalid", "nul_character")
            if outcome.invalidation is not None:
                raise RunRefusal("conflict", "evaluation_invalidated")
            if any(now < e.at for e in run.events if e.evaluation_id in (None, evaluation_id)):
                raise RunRefusal("unavailable", EARLY_INSTANT)
            if outcome.lock is not None:
                if not self._judged_lock(realm, tenant_id, run, outcome, now)[0]:
                    raise RunRefusal("conflict", "evaluation_already_locked")
                run, index, _ = self._located(realm, tenant_id, evaluation_id)
                outcome = run.outcomes[index]
                if outcome.lock is None or not outcome.lock.ended:
                    raise RunRefusal("conflict", "evaluation_changed")
            if not same(charter.head.ref, run.charter_ref):
                raise RunRefusal("conflict", "charter_superseded")
            check_identity(request, bound, run, outcome, rubric, self._readouts(realm, tenant_id))
            if request.review["decision"] != LOCKING_DECISION:
                raise RunRefusal("invalid", "review_does_not_lock", "/decision")
            if str(bound["budget_root_id"]) != admitted_root:
                raise RunRefusal("invalid", "budget_root_not_admitted")
            check_readout(self.designs, realm, run, outcome)
            for fallen in self._evaluation_reasons(realm, tenant_id, run, outcome, now):
                if not fallen.startswith(_INVALIDATED):
                    continue  # a promotion that is blocked stays named; the lock is no pass
                raise RunRefusal("conflict", f"readout_not_current:{fallen}", "/study_readout_ref")
            review = request.review
            binding = outcome.binding.ref
            require_evidence(self.evidence, realm, tenant_id, "impact",
                             [("/impact_ref", review["impact_ref"])], binding)  # fmt: skip
            owed = tuple(review["remaining_obligation_refs"])
            cited = [(f"/remaining_obligation_refs/{i}", r) for i, r in enumerate(owed)]
            require_evidence(self.evidence, realm, tenant_id, "obligation", cited, binding)
            if request.milestone_readout_ref is not None:
                require_evidence(
                    self.evidence, realm, tenant_id, "milestone_readout",
                    [("/milestone_readout_ref", request.milestone_readout_ref)], binding,
                )  # fmt: skip
            run, index = self._unchanged(realm, tenant_id, evaluation_id, outcome)
            identifier = self._fresh(realm, tenant_id, "review", command_id)
            recorded = self._recorded(REVIEW_KIND, identifier, "1", review, actor, now, command_id)
            locked = next_readout(
                outcome.head_readout, locked_members(recorded), actor, now, command_id
            )
            aggregate = copy.deepcopy(request.milestone_readout_ref)
            former = () if outcome.lock is None else (outcome.lock,)
            held = replace(
                outcome,
                lock=ReadoutLock(recorded, locked, reason, tuple(pending), aggregate),
                former_locks=(*outcome.former_locks, *former),
            )
            outstanding = tuple(owed_obligations(held))  # a replaced lock's duties included
            event = HistoryEvent(
                "locked", actor, now, operation_id, binding if locked is None else locked.ref,
                evaluation_id, (recorded.ref, *review["readout_refs"], review["impact_ref"]),
                outstanding,
            )  # fmt: skip
            return self._act_recorded(realm, run, index, held, event)

    def invalidate(
        self, realm: str, evaluation_id: str, control: Mapping[str, Any], *, reason: str,
        tenant_id: str, actor: str, command_id: str, operation_id: str, now: datetime,
        admitted_root: str,
    ) -> tuple[RunState, ArmOutcome]:  # fmt: skip
        """End current reliance on one evaluation, locked or not, for good: ``control`` (an E201
        ``ControlInput``) names exactly its C202 binding, no checkpoint, and any basis its owner
        resolves; an empty basis rests on ``reason``. The history and any lock stay."""
        with self._lock:
            run, index, _ = self._located(realm, tenant_id, evaluation_id)
            outcome = run.outcomes[index]
            bound = self._charter_version(realm, tenant_id, run.charter_ref).body
            binding = outcome.binding.ref
            if not same(control["target_ref"], binding):
                raise RunRefusal("conflict", "target_not_evaluation", "/target_ref")
            if "\x00" in reason:
                raise RunRefusal("invalid", "nul_character")
            if control["checkpoint_ref"] is not None:
                raise RunRefusal("invalid", "checkpoint_not_applicable", "/checkpoint_ref")
            if outcome.invalidation is not None:
                raise RunRefusal("conflict", "evaluation_invalidated")
            if str(bound["budget_root_id"]) != admitted_root:
                raise RunRefusal("invalid", "budget_root_not_admitted")
            basis = tuple(control["basis_refs"])
            cited = [(f"/basis_refs/{i}", r) for i, r in enumerate(basis)]
            require_evidence(self.evidence, realm, tenant_id, "basis", cited, binding)
            run, index = self._unchanged(realm, tenant_id, evaluation_id, outcome)
            identifier = self._fresh(realm, tenant_id, "invalidation", command_id)
            recorded = self._recorded(
                CONTROL_KIND, identifier, "1", control, actor, now, command_id
            )
            ended = next_readout(
                outcome.head_readout, invalidated_members(recorded), actor, now, command_id
            )
            held = replace(outcome, invalidation=Invalidation(recorded, reason, ended))
            event = HistoryEvent(
                "invalidated", actor, now, operation_id, binding if ended is None else ended.ref,
                evaluation_id, (recorded.ref, *basis),
            )  # fmt: skip
            return self._act_recorded(realm, run, index, held, event)

    def lock_blocker(
        self, realm: str, evaluation_id: str, *, tenant_id: str, actor: str, now: datetime
    ) -> str | None:
        """Why ``actor`` could not lock this evaluation now (``None``: nothing found; the lock
        itself judges everything again, with the request)."""
        with self._lock:
            run, index, charter = self._located(realm, tenant_id, evaluation_id)
            outcome = run.outcomes[index]
            if outcome.invalidation is not None:
                return "evaluation_invalidated"
            if outcome.lock is not None and not outcome.lock.ended:
                return "evaluation_already_locked"
            if self.evidence is None:
                return "impact_authority_unknown"
            try:
                if actor in barred_reviewers(self.designs, self.artifacts, realm, run, charter):
                    return "reviewer_not_independent"
                frame = self._frozen_frame(realm, tenant_id, run.request.body["frame_ref"])
                bound = self._charter_version(realm, tenant_id, run.charter_ref).body
                if not reviewer_appointed(
                    self.designs, realm, tenant_id, actor, bound, frame["rubric_ref"], now
                ):
                    return "reviewer_not_appointed"
                if not same(charter.head.ref, run.charter_ref):
                    return "charter_superseded"
                if not self._milestone_current(realm, tenant_id, bound):
                    return "milestone_protocol_superseded"
                check_readout(self.designs, realm, run, outcome)
                reasons = self._evaluation_reasons(realm, tenant_id, run, outcome, now)
                if any(r.startswith(_INVALIDATED) for r in reasons):
                    return "readout_not_current"
            except RunRefusal as refusal:
                return refusal.code
            return None

    def _readouts(self, realm: str, tenant_id: str) -> list[Mapping[str, Any]]:
        """Every recorded readout version's ref in this tenant."""
        found: list[Mapping[str, Any]] = []
        for key, run in self._runs.items():
            for outcome in run.outcomes if key[:2] == (realm, tenant_id) else ():
                acts = (outcome, *outcome.former_locks, outcome.lock, outcome.invalidation)
                held = [act.readout for act in acts if act is not None]
                found += [readout.ref for readout in held if readout is not None]
        return found

    def _stored(self, realm: str, run: RunState, outcome: ArmOutcome) -> ArmOutcome:
        """The outcome as recorded now: a caller's earlier copy never hides a later lock or
        invalidation."""
        current = self._runs.get((realm, run.tenant_id, run.run_id), run)
        return next((o for o in current.outcomes if same(o.binding.ref, outcome.binding.ref)),
                    outcome)  # fmt: skip

    def _judged_lock(
        self, realm: str, tenant_id: str, run: RunState, outcome: ArmOutcome, now: datetime
    ) -> tuple[list[str], list[str]]:
        """``judge_lock`` of the recorded lock. The first judgment that finds it fallen records
        its end at ``now``, so it never stands again whatever its owners say later; an unknown
        answer, or a ``now`` before the lock or before the authorship that would end it, ends
        nothing (503, ``judge_lock``): ``ended_at`` is never before ``locked_at``. A lapse nobody
        asked about before it healed was never observed and is not recorded (D-EVAL02C-1)."""
        lock = outcome.lock
        if lock is None:
            return [], []
        if lock.ended:
            return list(lock.ended), []
        charter = self._charters[(realm, tenant_id, str(run.charter_ref["id"]))]
        binding = outcome.binding.ref
        fallen, named = judge_lock(
            self.designs, self.artifacts, self.evidence, realm, run, charter, lock, binding, now
        )
        if fallen:
            stored = self._runs.get((realm, tenant_id, run.run_id))
            held = () if stored is None else stored.outcomes
            index = next((i for i, o in enumerate(held) if o is outcome), None)
            if stored is not None and index is not None:
                ended = replace(lock, ended=tuple(fallen), ended_at=now)
                causes = ",".join(f.removeprefix(_INVALIDATED) for f in fallen)
                event = HistoryEvent(
                    f"lock_ended:{causes}", _OWNER, now, "trusted_readout",
                    binding if lock.readout is None else lock.readout.ref,
                    str(binding["id"]), (lock.review.ref,),
                )  # fmt: skip
                self._act_recorded(realm, stored, index, replace(outcome, lock=ended), event)
        return fallen, named

    def _milestone_current(self, realm: str, tenant_id: str, charter: Mapping[str, Any]) -> bool:
        """Whether the charter's milestone protocol, if it binds one, is still its record's head
        (the refusal a new lock gets, ``MilestonePhases``)."""
        cited = charter.get("milestone_protocol_ref")
        return cited is None or self.designs.milestone_head(realm, cited, tenant_id=tenant_id)

    def _promotion_reasons(
        self, realm: str, tenant_id: str, run: RunState, outcome: ArmOutcome, now: datetime
    ) -> list[str]:
        """The promotion predicate's expiry of an eligible readout (REQ-QUALITY-0001): it is
        relied on for less than ``expires_after_seconds`` after it was produced; an undefined
        expiry blocks the promotion (never defaulted)."""
        head = outcome.head_readout
        if head is None or head.body["document"]["current_eligibility"] != "eligible_scoped":
            return []
        bound = self._charter_version(realm, tenant_id, run.charter_ref).body
        policy = self._cited_body(realm, tenant_id, bound["metric_policy_ref"])
        predicate = self._cited_body(realm, tenant_id, policy["promotion_predicate_ref"])
        seconds = predicate["expires_after_seconds"]
        if seconds is None:
            return [PROMOTION_BLOCKED]
        if (now - outcome.binding.at).total_seconds() >= int(seconds):
            return ["invalidated:promotion_expired"]
        return []

    def _cited_body(self, realm: str, tenant_id: str, ref: Mapping[str, Any]) -> dict[str, Any]:
        record = self.designs.record(realm, str(ref["id"]), tenant_id=tenant_id)
        version = None if record is None else record.version(str(ref["version"]))
        if version is None:
            raise RunRefusal("unavailable", "metric_policy_unavailable")
        return version.body()

    def _policy_reasons(self, realm: str, tenant_id: str, run: RunState) -> list[str]:
        """A minimum-sample, confidence or promotion predicate of the charter's metric policy
        revised since the frame was frozen (a changed threshold) ends current reliance."""
        bound = self._charter_version(realm, tenant_id, run.charter_ref).body
        cited = bound["metric_policy_ref"]
        policy = self.designs.record(realm, str(cited["id"]), tenant_id=tenant_id)
        if policy is None:
            raise RunRefusal("unavailable", "metric_policy_unavailable")
        body = policy.head.body()
        current = same(policy.head.ref, cited)
        reasons = [] if current else ["invalidated:threshold_changed:metric_policy_ref"]
        for member in METRIC_POLICY_REFS:
            record = self.designs.record(realm, str(body[member]["id"]), tenant_id=tenant_id)
            if record is None or not same(record.head.ref, body[member]):
                reasons.append(f"invalidated:threshold_changed:{member}")
        return reasons

    # --- current reliance -----------------------------------------------------------------------

    def current_reliance(
        self, realm: str, tenant_id: str, run: RunState, outcome: ArmOutcome, now: datetime
    ) -> list[str]:
        """SP-READ's re-judgment, now, of one served result, protocol-bound or not (ADR-248 §6):
        a superseded, expired or blocked study protocol (exposures recorded before the run was
        admitted only), a superseded milestone protocol, an arm or outside artifact no longer
        current, a changed truth resolution, a revised threshold predicate, an expired promotion
        or a lock that no longer stands (ADR-254) each names ``invalidated:<reason>``; a charter
        revised since is named and ends nothing (ADR-256 §7); unknown authority refuses (503).
        A recorded invalidation is final and ends the judgment. A lock whose readout an earlier rule
        counted is named whatever else stands (``earlier_counts``)."""
        with self._lock:
            return self._consistently(
                realm, run, outcome, lambda o: self._reliance(realm, tenant_id, run, o, now)
            )[1]

    def _consistently[Judgment](
        self, realm: str, run: RunState, outcome: ArmOutcome,
        judge: Callable[[ArmOutcome], Judgment],
    ) -> tuple[ArmOutcome, Judgment]:  # fmt: skip
        """``judge``'s answer on the stored outcome, with that outcome. When the outcome changed
        while it was judged (an owner asked changed it, or a fallen lock was recorded as ended)
        it is judged again, so an answer never mixes two states."""
        for _ in range(_JUDGMENTS):
            stored = self._stored(realm, run, outcome)
            answer = judge(stored)
            if self._stored(realm, run, outcome) is stored:
                return stored, answer
        raise RunRefusal("unavailable", "evaluation_changed")

    def _reliance(
        self, realm: str, tenant_id: str, run: RunState, outcome: ArmOutcome, now: datetime
    ) -> list[str]:
        if outcome.invalidation is not None:
            reasons = [f"{_INVALIDATED}recorded:{outcome.invalidation.control.ref['id']}"]
        else:
            fallen, named = self._judged_lock(realm, tenant_id, run, outcome, now)
            held = self._evaluation_reasons(realm, tenant_id, run, outcome, now)
            reasons = [*fallen, *held, *named]
        return [*reasons, *earlier_counts(self.designs, realm, tenant_id, outcome)]

    def _evaluation_reasons(
        self, realm: str, tenant_id: str, run: RunState, outcome: ArmOutcome, now: datetime
    ) -> list[str]:
        """What stands against the evaluation itself now, whatever its lock."""
        charter_state = self._charters[(realm, tenant_id, str(run.charter_ref["id"]))]
        reasons = self._policy_reasons(realm, tenant_id, run)
        reasons += self._promotion_reasons(realm, tenant_id, run, outcome, now)
        if not same(charter_state.head.ref, run.charter_ref):
            reasons.append("charter_superseded")
        if not self._milestone_current(
            realm, tenant_id, self._charter_version(realm, tenant_id, run.charter_ref).body
        ):
            reasons.append(f"{_INVALIDATED}milestone_protocol_superseded")
        protocol_body: Mapping[str, Any] | None = None
        if outcome.readout is not None:
            protocol_ref = outcome.readout.body["document"]["study_protocol_ref"]
            try:
                self.designs.runnable_protocol(
                    realm, protocol_ref, tenant_id=tenant_id, now=now,
                    exposed_before=run.request.at,
                )  # fmt: skip
            except DesignRefusal as refusal:
                if refusal.kind == "unavailable":
                    raise _refused(refusal) from None
                reasons.append(f"invalidated:{refusal.code}")
            protocol = self.designs.study_protocol(realm, protocol_ref, tenant_id=tenant_id)
            if protocol is None:
                raise RunRefusal("unavailable", "study_protocol_unavailable")
            protocol_body = protocol.body()
        cited = [(f"/arm_refs/{i}", r) for i, r in enumerate(run.request.body["arm_refs"])]
        cited += [(f"/{n}", run.request.body[n]) for n in _OUTSIDE_RUN]
        for pointer, ref in cited:
            if not self._artifact_current(realm, tenant_id, pointer, ref):
                reasons.append(f"invalidated:artifact_not_current:{pointer}")
        charter = self._charter_version(realm, tenant_id, run.charter_ref)
        frozen = self._frozen_frame(realm, tenant_id, run.request.body["frame_ref"])
        by_id = {str(e["opportunity_id"]): e for e in frozen["opportunities"]}
        basis = str(charter.body["truth_basis"])
        for identifier, held in outcome.truth.items():
            if held["bucket"] not in ("correct", "incorrect", "unknown_truth"):
                continue  # not an emitted output: no truth was resolved for it
            observed = self._observed(realm, tenant_id, run.run_id, outcome.arm_ref, identifier)
            name = f"{outcome.arm_ref['id']}/{identifier}"
            if observed is None:
                # The producer says nothing now, which is unknown, never a change (ADR-263 §5).
                raise RunRefusal("unavailable", f"observations_unreported:{name}")
            if observed.status != "emitted":
                reasons.append(f"invalidated:observation_changed:{identifier}")
                continue
            if observed.claim_ref is None:
                raise RunRefusal("unavailable", f"claim_missing:{name}")
            silent = set(held["stated"]) - set(stated_members(observed))
            if silent:
                # The producer leaves out what it told the run: unknown, never a change
                # (ADR-264 §1).
                raise RunRefusal("unavailable", f"observation_incomplete:{min(silent)}:{name}")
            bucket, _, _ = self._truth(
                realm, tenant_id, by_id[identifier], observed, basis, protocol_body, now,
                frozenset({run.request.author_id}),
            )  # fmt: skip
            if bucket != held["bucket"]:
                reasons.append(f"invalidated:truth_changed:{identifier}")
        return reasons

    def current_readout(
        self, realm: str, tenant_id: str, run: RunState, outcome: ArmOutcome, now: datetime
    ) -> tuple[dict[str, Any], list[str]]:
        """SP-READ: the latest stored readout version (its lock and invalidation included) with
        its current eligibility judged now (``current_reliance``) and the reasons it names; no
        stored version ever changes."""
        with self._lock:
            document, reasons = self._consistently(
                realm, run, outcome, lambda o: self._served(realm, tenant_id, run, o, now)
            )[1]
            assert document is not None
            return document, reasons

    def _served(
        self, realm: str, tenant_id: str, run: RunState, outcome: ArmOutcome, now: datetime
    ) -> tuple[dict[str, Any] | None, list[str]]:
        reliance = self._reliance(realm, tenant_id, run, outcome, now)
        head = outcome.head_readout
        if head is None:
            return None, reliance
        stored = head.document()
        document = without_earlier_bounds(stored["document"], reliance)
        if any(r.startswith(_INVALIDATED) for r in reliance):
            document["current_eligibility"] = "invalidated"
        elif PROMOTION_BLOCKED in reliance:
            document["current_eligibility"] = "inconclusive"
        return document, [*stored["omissions"], *reliance]

    def judged(
        self, realm: str, evaluation_id: str, *, tenant_id: str, actor: str, now: datetime
    ) -> JudgedEvaluation:
        """One evaluation (else 404) as it stands now: its record, served readout, reasons and why
        ``actor`` could not lock it, all judged on one unchanged stored state."""
        with self._lock:
            run, index, _ = self._located(realm, tenant_id, evaluation_id)

            def judge(outcome: ArmOutcome) -> tuple[dict[str, Any] | None, list[str], str | None]:
                document, reasons = self._served(realm, tenant_id, run, outcome, now)
                blocker = self.lock_blocker(
                    realm, evaluation_id, tenant_id=tenant_id, actor=actor, now=now
                )
                return document, reasons, blocker

            outcome, (document, reasons, blocker) = self._consistently(
                realm, run, run.outcomes[index], judge
            )
            run = self._located(realm, tenant_id, evaluation_id)[0]
            return JudgedEvaluation(
                copy.deepcopy(run), copy.deepcopy(outcome), document, tuple(reasons), blocker
            )

    # --- internals ------------------------------------------------------------------------------

    def _identifier(self, realm: str, tenant_id: str, prefix: str, command_id: str) -> str:
        """The record ID a command would take (refused when the command was already used)."""
        if (realm, tenant_id, f"{prefix}:{command_id}") in self._commands:
            raise RunRefusal("conflict", "command_reused")
        return f"{prefix}-{content_digest(['evaluation-runs', prefix, tenant_id, command_id])[:24]}"

    def _fresh(self, realm: str, tenant_id: str, prefix: str, command_id: str) -> str:
        """Take the command's record ID (a reused command never overwrites what it recorded)."""
        identifier = self._identifier(realm, tenant_id, prefix, command_id)
        self._commands.add((realm, tenant_id, f"{prefix}:{command_id}"))
        return identifier

    @staticmethod
    def _recorded(
        kind: str, identifier: str, version: str, body: Mapping[str, Any], actor: str,
        now: datetime, command_id: str,
    ) -> Recorded:  # fmt: skip
        digest = digest_of(kind, identifier, version, body)
        ref = {"schema_uri": E201, "kind": kind, "id": identifier, "version": version,
               "digest": digest}  # fmt: skip
        return Recorded(ref, copy.deepcopy(dict(body)), actor, now, command_id)
