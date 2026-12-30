"""The one registry of method comparisons, promotion proposals and bounded investigations.

``MethodComparisons(runs, methods, costs)`` is tenant-private, per realm and in process. It reads
the evaluation run and design registries and two seams it never owns (``records``).

* **Comparisons** are derived, never authored: one per completed run, judged on every read at the
  server's instant from the owners' current words (``EvaluationRuns.judged`` for each arm, its lock,
  invalidation and reliance included). All arms are judged on one unchanged run or not at all. An
  instant before anything recorded of the run refuses (503); so does any owner that cannot answer.
* **Promotion proposals** (``propose``) append one independent, appointed reviewer's exact
  ``ReviewInput`` on one arm. Everything it cites is resolved: the arm's exact binding, the frozen
  frame's rubric, exactly the arms' latest readouts (the whole comparison, never the favourable
  arm), the impact and each obligation by their owner, the charter's admitted budget root. Only
  ``approve`` claims anything, so only it must pass ``claims``; a rejection, an abstention or a
  request for changes is kept whatever the result. A proposal never becomes a promotion here.
* **Investigations** (``record_investigation``) append immutable versions under compare-and-set of
  the head (``investigations``).

Refusals are ``RunRefusal``; a refusal records nothing.
"""

from __future__ import annotations

import copy
import threading
from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Final

from engine.evaluation_design import (
    FRAME_KIND,
    EvaluationDesigns,
    RecordState,
    cell_matches,
    content_digest,
    digest_of,
    same,
)
from engine.evaluation_runs import (
    COMPLETED,
    EvaluationRuns,
    Recorded,
    RunRefusal,
    RunState,
    answered,
    barred_reviewers,
    check_readout,
    ref_key,
    require_evidence,
    reviewer_appointed,
)

from .claims import approval_problem
from .comparison import FrozenFrame, Stratum, compare, comparison_id_of, readout_ref_of
from .costs import arm_costs
from .frames import frame_differences, frame_identity
from .investigations import body_of, check_alternatives, check_draft
from .records import (
    ArmCosts,
    ArmMethods,
    ComparedArm,
    Comparison,
    InvestigationDraft,
    InvestigationState,
    PromotionProposal,
)
from .vocabulary import (
    APPROVE,
    DECISIONS,
    E201,
    EARLY_INSTANT,
    INVESTIGATION_KIND,
    METHODS,
    REVIEW_KIND,
)

# How often a comparison is judged again when its run changed while it was judged.
_JUDGMENTS: Final = 4
_Key = tuple[str, str, str]  # (realm, tenant, record id)


class MethodComparisons:
    """The registry (module docstring; in process, D-EVAL02B-1)."""

    def __init__(
        self,
        runs: EvaluationRuns,
        methods: ArmMethods | None = None,
        costs: ArmCosts | None = None,
    ) -> None:
        self.runs = runs
        self.methods = methods
        self.costs = costs
        self._lock = threading.RLock()
        self._proposals: dict[_Key, PromotionProposal] = {}
        self._investigations: dict[_Key, InvestigationState] = {}
        self._commands: set[_Key] = set()

    @property
    def designs(self) -> EvaluationDesigns:
        return self.runs.designs

    # --- comparisons --------------------------------------------------------------------------

    def comparable_runs(self, realm: str, *, tenant_id: str) -> tuple[RunState, ...]:
        """The tenant's completed runs: each has exactly one comparison (``comparison_id_of``)."""
        return tuple(r for r in self.runs.runs(realm, tenant_id=tenant_id) if r.state == COMPLETED)

    def comparison(
        self, realm: str, comparison_id: str, *, tenant_id: str, actor: str, now: datetime
    ) -> Comparison:
        """One comparison (else 404) as it stands at ``now``."""
        for run in self.comparable_runs(realm, tenant_id=tenant_id):
            if comparison_id_of(run.run_id) == comparison_id:
                return self.compared(realm, run, actor=actor, now=now)
        raise RunRefusal("absent", "comparison_absent")

    def compared(self, realm: str, run: RunState, *, actor: str, now: datetime) -> Comparison:
        """The comparison of ``run`` judged now on one unchanged stored state. Judging can itself
        record an ended lock, and an owner asked can change the run: then it is judged again."""
        tenant = run.tenant_id
        for _ in range(_JUDGMENTS):
            stored = self.runs.run(realm, run.run_id, tenant_id=tenant)
            assert stored is not None
            if any(now < at for at in _relied_instants(stored)):
                raise RunRefusal("unavailable", EARLY_INSTANT)
            judged = [
                self.runs.judged(
                    realm, str(outcome.binding.ref["id"]), tenant_id=tenant, actor=actor, now=now
                )
                for outcome in stored.outcomes
            ]
            charter = self._charter(realm, stored)
            for arm in judged:
                check_readout(stored, arm.outcome)
            found = compare(
                stored, charter, self._frame(realm, stored, charter), judged,
                self._methods(realm, stored),
                arm_costs(self.costs, realm, stored, str(charter["budget_root_id"])),
            )  # fmt: skip
            if self.runs.run(realm, run.run_id, tenant_id=tenant) == stored:
                return found
        raise RunRefusal("unavailable", "evaluation_changed")

    def _charter(self, realm: str, run: RunState) -> Mapping[str, Any]:
        state = self.runs.charter(realm, str(run.charter_ref["id"]), tenant_id=run.tenant_id)
        version = None if state is None else state.version(str(run.charter_ref["version"]))
        if version is None or not same(version.ref, run.charter_ref):
            raise RunRefusal("unavailable", "charter_unavailable")
        return version.body

    def _body(self, realm: str, tenant: str, ref: Mapping[str, Any]) -> dict[str, Any]:
        """The exact recorded design record a frozen frame cites."""
        record = self.designs.record(realm, str(ref["id"]), tenant_id=tenant)
        version = None if record is None else record.version(str(ref["version"]))
        if version is None or not same(version.ref, ref):
            raise RunRefusal("unavailable", "frame_input_unavailable")
        return version.body()

    def _frozen(self, realm: str, run: RunState) -> tuple[RecordState, Mapping[str, Any]]:
        ref = run.request.body["frame_ref"]
        record = self.designs.record(realm, str(ref["id"]), tenant_id=run.tenant_id)
        if (
            record is None
            or record.kind != FRAME_KIND
            or record.frozen is None
            or not same(record.head.ref, ref)
        ):
            raise RunRefusal("unavailable", "frozen_frame_unavailable")
        return record, record.frozen

    def _frame(self, realm: str, run: RunState, charter: Mapping[str, Any]) -> FrozenFrame:
        """The frozen frame, which opportunities each stratum cell holds (the freeze's own cell
        rule, checked against its frozen counts) and what its promotion predicate requires."""
        tenant = run.tenant_id
        record, frozen = self._frozen(realm, run)
        draft = record.head.body()
        manifest = self._body(realm, tenant, draft["opportunity_manifest_ref"])
        cells = {c["cell_id"]: c for c in self._body(realm, tenant, draft["strata_policy_ref"])[
            "cells"]}  # fmt: skip
        policy = self._body(realm, tenant, charter["metric_policy_ref"])
        predicate = self._body(realm, tenant, policy["promotion_predicate_ref"])
        included = {str(o["opportunity_id"]) for o in frozen["opportunities"]
                    if o["disposition"] == "included"}  # fmt: skip
        strata = []
        for counted in frozen["strata"]:
            cell = cells[counted["cell_id"]]
            held = frozenset(
                str(o["opportunity_id"]) for o in manifest["opportunities"]
                if str(o["opportunity_id"]) in included and cell_matches(cell, o)
            )  # fmt: skip
            if len(held) != counted["count"]:
                raise RunRefusal("unavailable", "frozen_stratum_differs")
            strata.append(Stratum(
                cell_id=str(counted["cell_id"]),
                ref=counted["ref"],
                required=(
                    counted["required"] or counted["cell_id"] in predicate["required_strata_ids"]
                ),
                sufficient=counted["state"] == "sufficient",
                opportunity_ids=held,
            ))  # fmt: skip
        return FrozenFrame(
            frozen, tuple(strata), tuple(predicate["required_metric_ids"]),
            self._estimand_metrics(realm, run),
        )  # fmt: skip

    def _estimand_metrics(self, realm: str, run: RunState) -> dict[str, str]:
        """The metric each estimand of the run's exact frozen protocol states it measures (a run
        with no protocol has none)."""
        ref = run.request.body.get("study_protocol_ref")
        if ref is None:
            return {}
        protocol = self.designs.study_protocol(realm, ref, tenant_id=run.tenant_id)
        if protocol is None:
            raise RunRefusal("unavailable", "study_protocol_unavailable")
        return {str(e["estimand_id"]): str(e["metric_id"]) for e in protocol.body()["estimands"]}

    def _methods(self, realm: str, run: RunState) -> list[str]:
        """Each arm's method by its owner's word; anything outside ``METHODS`` is unknown."""
        found = []
        owner = self.methods
        if owner is None:
            raise RunRefusal("unavailable", "arm_method_unknown")
        for outcome in run.outcomes:
            arm, unknown = outcome.arm_ref, f"arm_method_unknown:{outcome.arm_ref['id']}"
            answer: object = answered(
                lambda arm=arm: owner.method(realm, run.tenant_id, arm),  # type: ignore[misc]
                unknown,
            )
            if type(answer) is not str or answer not in METHODS:
                raise RunRefusal("unavailable", unknown)
            found.append(answer)
        return found

    # --- promotion proposals --------------------------------------------------------------------

    def proposals(
        self, realm: str, comparison_id: str, *, tenant_id: str
    ) -> tuple[PromotionProposal, ...]:
        """Every proposal recorded on a comparison, oldest first."""
        with self._lock:
            return copy.deepcopy(tuple(
                p for k, p in self._proposals.items()
                if k[:2] == (realm, tenant_id) and p.comparison_id == comparison_id
            ))  # fmt: skip

    def recorded(self, realm: str, *, tenant_id: str, command_id: str) -> bool:
        """Whether ``command_id`` recorded a proposal (its outcome is then known)."""
        with self._lock:
            return any(
                p.review.command_id == command_id
                for k, p in self._proposals.items()
                if k[:2] == (realm, tenant_id)
            )

    def reviewer_blocker(
        self, realm: str, comparison: Comparison, *, actor: str, now: datetime
    ) -> str | None:
        """Why ``actor`` could propose nothing on this comparison now (``None``: nothing found;
        ``propose`` judges everything again, with the request)."""
        try:
            self._reviewer(realm, comparison, actor, now)
        except RunRefusal as refusal:
            return refusal.code
        return None

    def _reviewer(self, realm: str, comparison: Comparison, actor: str, now: datetime) -> None:
        """An independent reviewer by recorded authorship (the lock's own list: run, charter,
        protocols, frame and its inputs, labels, arms), appointed now to the charter's role."""
        run, tenant = comparison.run, comparison.run.tenant_id
        charter = self.runs.charter(realm, str(run.charter_ref["id"]), tenant_id=tenant)
        assert charter is not None
        if actor in barred_reviewers(self.designs, self.runs.artifacts, realm, run, charter):
            raise RunRefusal("forbidden", "reviewer_not_independent")
        if not reviewer_appointed(
            self.designs, realm, tenant, actor, comparison.charter, comparison.rubric_ref, now
        ):
            raise RunRefusal("forbidden", "reviewer_not_appointed")

    def propose(
        self,
        realm: str,
        review: Mapping[str, Any],
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
        admitted_root: str,
        reason: str,
    ) -> PromotionProposal:
        """Append one immutable proposal (module docstring). Judged at ``now`` before anything is
        recorded; the run must still be the one judged when it is."""
        if "\x00" in reason:
            raise RunRefusal("invalid", "nul_character")
        if review["decision"] not in DECISIONS:
            raise RunRefusal("invalid", "decision_unknown", "/decision")
        run, candidate_id = self._candidate(realm, tenant_id, review["candidate_ref"])
        comparison = self.compared(realm, run, actor=actor, now=now)
        self._not_before(comparison, now)
        self._reviewer(realm, comparison, actor, now)
        if str(comparison.charter["budget_root_id"]) != admitted_root:
            raise RunRefusal("invalid", "budget_root_not_admitted")
        if not same(review["rubric_ref"], comparison.rubric_ref):
            raise RunRefusal("conflict", "rubric_differs", "/rubric_ref")
        self._cited_readouts(realm, tenant_id, comparison, review["readout_refs"])
        arm = next(a for a in comparison.arms if a.outcome.binding.ref["id"] == candidate_id)
        self._evidence(realm, tenant_id, arm, review)
        if review["decision"] == APPROVE:
            problem = approval_problem(comparison, arm)
            if problem is not None:
                raise RunRefusal("invalid", problem, "/decision")
        with self._lock:
            if self.runs.run(realm, run.run_id, tenant_id=tenant_id) != comparison.run:
                raise RunRefusal("conflict", "evaluation_changed")
            for key, held in self._proposals.items():
                if key[:2] == (realm, tenant_id) and self._same_review(held, actor, review):
                    raise RunRefusal("conflict", "proposal_already_recorded")
            identifier = self._fresh(realm, tenant_id, "promotion-proposal", command_id)
            recorded = _recorded(REVIEW_KIND, identifier, "1", review, actor, now, command_id)
            owed = {ref_key(r): r for r in (*review["remaining_obligation_refs"],
                                            *comparison.obligations)}  # fmt: skip
            proposal = PromotionProposal(
                review=recorded, comparison_ref=copy.deepcopy(dict(comparison.ref)),
                comparison_id=comparison.comparison_id, arm_id=arm.arm_id,
                decision=str(review["decision"]), reason=reason,
                eligibility=comparison.eligibility, omissions=comparison.omissions,
                obligations=tuple(copy.deepcopy(dict(r)) for r in owed.values()),
            )  # fmt: skip
            self._proposals[(realm, tenant_id, identifier)] = proposal
            return copy.deepcopy(proposal)

    @staticmethod
    def _not_before(comparison: Comparison, now: datetime) -> None:
        """A new record is never dated before anything it was judged on, a restriction included."""
        if any(now < event.at for event in comparison.run.events):
            raise RunRefusal("unavailable", EARLY_INSTANT)

    def _candidate(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any]
    ) -> tuple[RunState, str]:
        """The completed run holding the exact C202 binding a proposal names (404; another
        version or digest of one is 409)."""
        for run in self.comparable_runs(realm, tenant_id=tenant_id):
            for outcome in run.outcomes:
                binding = outcome.binding.ref
                if binding["id"] == ref["id"]:
                    if not same(ref, binding):
                        raise RunRefusal("conflict", "candidate_differs", "/candidate_ref")
                    return run, str(binding["id"])
        raise RunRefusal("absent", "candidate_unresolved", "/candidate_ref")

    def _cited_readouts(
        self,
        realm: str,
        tenant_id: str,
        comparison: Comparison,
        cited: Sequence[Mapping[str, Any]],
    ) -> None:
        """The proposal cites exactly the arms' latest evidence, each once."""
        exact = {ref_key(arm.readout_ref) for arm in comparison.arms}
        for index, ref in enumerate(cited):
            if ref_key(ref) not in exact:
                raise self._not_compared(realm, tenant_id, comparison, ref, index)
        if len(cited) != len({ref_key(ref) for ref in cited}):
            raise RunRefusal("conflict", "readout_repeated", "/readout_refs")
        if len(cited) != len(exact):
            raise RunRefusal("conflict", "readouts_incomplete", "/readout_refs")

    def _not_compared(
        self,
        realm: str,
        tenant_id: str,
        comparison: Comparison,
        ref: Mapping[str, Any],
        index: int,
    ) -> RunRefusal:
        """Why a cited readout is not this comparison's evidence: an earlier version of an arm's
        (409), another run's, naming what differs in what it measured (409), or nothing (404)."""
        pointer = f"/readout_refs/{index}"
        if any(ref["id"] == arm.readout_ref["id"] for arm in comparison.arms):
            return RunRefusal("conflict", "readout_superseded", pointer)
        for run in self.comparable_runs(realm, tenant_id=tenant_id):
            for outcome in run.outcomes:
                if ref["id"] != readout_ref_of(outcome)["id"]:
                    continue
                ours = frame_identity(
                    comparison.run, comparison.arms[0].outcome, comparison.charter,
                    self._frozen(realm, comparison.run)[1],
                )  # fmt: skip
                theirs = frame_identity(
                    run, outcome, self._charter(realm, run), self._frozen(realm, run)[1]
                )
                differs = ",".join(frame_differences(ours, theirs))
                return RunRefusal("conflict", f"readouts_not_same_frame:{differs}", pointer)
        return RunRefusal("absent", "readout_unresolved", pointer)

    def _evidence(
        self, realm: str, tenant: str, arm: ComparedArm, review: Mapping[str, Any]
    ) -> None:
        """The impact and every remaining obligation is its owner's exact current record."""
        binding, evidence = arm.outcome.binding.ref, self.runs.evidence
        require_evidence(
            evidence, realm, tenant, "impact", [("/impact_ref", review["impact_ref"])], binding
        )
        owed = [(f"/remaining_obligation_refs/{i}", r)
                for i, r in enumerate(review["remaining_obligation_refs"])]  # fmt: skip
        require_evidence(evidence, realm, tenant, "obligation", owed, binding)

    @staticmethod
    def _same_review(held: PromotionProposal, actor: str, review: Mapping[str, Any]) -> bool:
        """The same reviewer already reviewed this arm on exactly this evidence."""
        body = held.review.body
        return (
            held.review.author_id == actor
            and same(body["candidate_ref"], review["candidate_ref"])
            and {ref_key(r) for r in body["readout_refs"]}
            == {ref_key(r) for r in review["readout_refs"]}
        )

    @staticmethod
    def standing(proposal: PromotionProposal, comparison: Comparison) -> str:
        """How a recorded proposal stands against the comparison judged now: ``superseded`` once an
        arm's evidence has another version, ``unsupported`` once an approval would be refused, else
        ``current``. The record itself never changes."""
        cited = {ref_key(r) for r in proposal.review.body["readout_refs"]}
        if cited != {ref_key(arm.readout_ref) for arm in comparison.arms}:
            return "superseded"
        if proposal.decision == APPROVE:
            arm = next(a for a in comparison.arms if a.arm_id == proposal.arm_id)
            if approval_problem(comparison, arm) is not None:
                return "unsupported"
        return "current"

    # --- bounded investigations -------------------------------------------------------------------

    def investigations(
        self, realm: str, comparison_id: str, *, tenant_id: str
    ) -> tuple[InvestigationState, ...]:
        with self._lock:
            return copy.deepcopy(tuple(
                s for k, s in self._investigations.items()
                if k[:2] == (realm, tenant_id) and s.comparison_id == comparison_id
            ))  # fmt: skip

    def record_investigation(
        self,
        realm: str,
        draft: InvestigationDraft,
        *,
        tenant_id: str,
        actor: str,
        command_id: str,
        now: datetime,
        investigation_id: str | None = None,
        expected: Mapping[str, Any] | None = None,
    ) -> InvestigationState:
        """Append a bounded investigation, or its next version when ``investigation_id`` and its
        exact current head (``expected``, else 412) are given (``investigations``)."""
        check_draft(draft)
        comparison = self.comparison(
            realm, draft.comparison_id, tenant_id=tenant_id, actor=actor, now=now
        )
        self._not_before(comparison, now)
        check_alternatives(draft, comparison)
        self._findings(realm, tenant_id, comparison, draft)
        self._next_action(realm, tenant_id, comparison, draft, actor, now)
        with self._lock:
            state = None
            if investigation_id is not None:
                state = self._investigations.get((realm, tenant_id, investigation_id))
                if state is None or state.comparison_id != comparison.comparison_id:
                    raise RunRefusal("absent", "investigation_absent")
                if not same(expected, state.head.ref):
                    raise RunRefusal("stale", "investigation_head_changed")
                if now < state.head.at:
                    raise RunRefusal("unavailable", EARLY_INSTANT)
            fresh = self._fresh(realm, tenant_id, "investigation", command_id)
            identifier = fresh if investigation_id is None else investigation_id
            versions = () if state is None else state.versions
            recorded = _recorded(
                INVESTIGATION_KIND, identifier, str(len(versions) + 1),
                body_of(draft, comparison.ref), actor, now, command_id,
            )  # fmt: skip
            state = InvestigationState(identifier, comparison.comparison_id, (*versions, recorded))
            self._investigations[(realm, tenant_id, identifier)] = state
            return copy.deepcopy(state)

    def _findings(
        self, realm: str, tenant_id: str, comparison: Comparison, draft: InvestigationDraft
    ) -> None:
        """Each evidence and contrary reference is the comparison's own current evidence or its
        owner's exact current record."""
        own = {ref_key(arm.readout_ref) for arm in comparison.arms}
        own |= {ref_key(arm.outcome.binding.ref) for arm in comparison.arms}
        for member, refs in (("evidence_refs", draft.evidence_refs),
                             ("contrary_refs", draft.contrary_refs)):  # fmt: skip
            outside = [(f"/{member}/{i}", r) for i, r in enumerate(refs) if ref_key(r) not in own]
            require_evidence(
                self.runs.evidence, realm, tenant_id, "basis", outside,
                comparison.arms[0].outcome.binding.ref,
            )  # fmt: skip

    def _next_action(
        self,
        realm: str,
        tenant_id: str,
        comparison: Comparison,
        draft: InvestigationDraft,
        actor: str,
        now: datetime,
    ) -> None:
        if draft.next_study_ref is not None:
            ref = draft.next_study_ref
            if self.designs.study_protocol(realm, ref, tenant_id=tenant_id) is None:
                raise RunRefusal("absent", "study_protocol_unresolved", "/next_study_ref")
            for run in self.runs.runs(realm, tenant_id=tenant_id):
                if same(run.request.body.get("study_protocol_ref"), ref):
                    # A study some run has already looked at proves nothing prospective.
                    raise RunRefusal("conflict", "study_not_prospective", "/next_study_ref")
        if draft.candidate_ref is None:
            return
        chosen = next(
            (a for a in comparison.arms if same(a.outcome.binding.ref, draft.candidate_ref)), None
        )
        if chosen is None:
            raise RunRefusal("conflict", "candidate_not_compared", "/candidate_ref")
        if draft.action == "reject" and same(chosen.outcome.arm_ref, draft.baseline_ref):
            raise RunRefusal("invalid", "baseline_not_rejectable", "/candidate_ref")
        if draft.proposal_ref is None:
            return
        proposal = next(
            (p for p in self.proposals(realm, comparison.comparison_id, tenant_id=tenant_id)
             if same(p.review.ref, draft.proposal_ref)), None,
        )  # fmt: skip
        if proposal is None:
            raise RunRefusal("absent", "proposal_unresolved", "/proposal_ref")
        if now < proposal.review.at:
            raise RunRefusal("unavailable", EARLY_INSTANT)
        if proposal.review.author_id == actor:
            raise RunRefusal("forbidden", "adoption_not_independent", "/proposal_ref")
        approving = proposal.decision == APPROVE and proposal.arm_id == chosen.arm_id
        if not approving or self.standing(proposal, comparison) != "current":
            raise RunRefusal("invalid", "adoption_unsupported", "/proposal_ref")

    # --- internals ------------------------------------------------------------------------------

    def _fresh(self, realm: str, tenant_id: str, prefix: str, command_id: str) -> str:
        """Take the command's record ID (a reused command never overwrites what it recorded)."""
        key = (realm, tenant_id, f"{prefix}:{command_id}")
        if key in self._commands:
            raise RunRefusal("conflict", "command_reused")
        self._commands.add(key)
        return f"{prefix}-{content_digest(['method-comparison', *key])[:24]}"


def _relied_instants(run: RunState) -> list[datetime]:
    """When what a comparison relies on was recorded: the run, its results and each standing lock.
    A judgement dated before any of it would judge what did not exist yet (ADR-257 §1). A recorded
    invalidation or ended lock only restricts, so it is served whatever the reader's clock says."""
    found = [run.request.at]
    for outcome in run.outcomes:
        found.append(outcome.binding.at)
        if outcome.lock is not None and not outcome.lock.ended:
            found.append(outcome.lock.review.at)
    return found


def _recorded(
    kind: str, identifier: str, version: str, body: Mapping[str, Any], actor: str, now: datetime,
    command_id: str,
) -> Recorded:  # fmt: skip
    digest = digest_of(kind, identifier, version, body)
    ref = {"schema_uri": E201, "kind": kind, "id": identifier, "version": version,
           "digest": digest}  # fmt: skip
    return Recorded(ref, copy.deepcopy(dict(body)), actor, now, command_id)
