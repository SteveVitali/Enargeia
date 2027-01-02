"""The one registry of method comparisons, promotion proposals and bounded investigations.

``MethodComparisons(runs, methods, costs)`` is tenant-private, per realm and in process. It reads
the evaluation run and design registries and two seams it never owns (``records``).

* **Comparisons** are derived, never authored: one per completed run, judged on every read at the
  server's instant from the owners' current words (``EvaluationRuns.judged`` for each arm, its lock,
  invalidation and reliance included). All arms are judged on one unchanged ``EvaluatedState`` (the
  run, its charter and everything the design registry holds) or not at all. An instant before
  anything recorded of the run refuses (503); so does any owner that cannot answer.
* **Promotion proposals** (``propose``) append one independent, appointed reviewer's exact
  ``ReviewInput`` on one arm. Everything it cites is resolved: the arm's exact binding, the frozen
  frame's rubric, exactly the arms' latest readouts (the whole comparison, never the favourable
  arm), the impact and each obligation by their owner, the charter's admitted budget root. Only
  ``approve`` claims anything, so only it must pass ``claims``; a rejection, an abstention or a
  request for changes is kept whatever the result. A proposal never becomes a promotion here, and
  its ``standing`` is judged again on every read: its author, its citations, its evidence. The
  first judgement that finds it fallen records that beside it, for good (ADR-262 §4).
* **Investigations** (``record_investigation``) append immutable versions under compare-and-set of
  the head (``investigations``). Who authored what is compared decides nothing about it: such an
  actor may only add evidence. A version resolves only the references it adds; what the head holds
  stays as recorded, and ``basis_changes`` says which of it is no longer current (ADR-262 §1).

The state judged is the state recorded: each act is judged twice, the second time after every owner
answered the first, and is written with both registries held still on exactly the state judged. Any
difference is 409 ``evaluation_changed``. Refusals are ``RunRefusal``; a refusal records nothing
but the observed fall of an earlier proposal, and burns no command.
"""

from __future__ import annotations

import copy
import threading
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from datetime import datetime
from typing import Any, Final

from engine.evaluation_design import (
    FRAME_KIND,
    DesignRefusal,
    EvaluationDesigns,
    RecordState,
    cell_matches,
    content_digest,
    digest_of,
    same,
)
from engine.evaluation_runs import (
    COMPLETED,
    CharterState,
    EvaluationRuns,
    Recorded,
    RunRefusal,
    RunState,
    answered,
    barred_reviewers,
    check_readout,
    independent_groups,
    ref_key,
    require_evidence,
    reviewed_authorship,
    reviewer_appointed,
)

from .claims import COST_UNKNOWN, approval_problem
from .comparison import (
    FrozenFrame,
    Stratum,
    compare,
    comparison_id_of,
    evidence_basis,
    readout_ref_of,
)
from .costs import arm_costs
from .frames import frame_differences, frame_identity
from .investigations import (
    added_refs,
    body_of,
    check_alternatives,
    check_choice,
    check_draft,
    check_revision,
    encodable,
    only_evidence,
)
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
    CHANGED,
    CHARTER_SUPERSEDED,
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
        record an ended lock, and an owner asked can change the run, its charter or a label, policy
        or protocol: then it is judged again, so an answer never mixes two states."""
        tenant = run.tenant_id
        for _ in range(_JUDGMENTS):
            state = self.runs.evaluated_state(realm, run.run_id, tenant_id=tenant)
            assert state is not None
            stored = state.run
            if any(now < at for at in _relied_instants(stored)):
                raise RunRefusal("unavailable", EARLY_INSTANT)
            judged = [
                self.runs.judged(
                    realm, str(outcome.binding.ref["id"]), tenant_id=tenant, actor=actor, now=now
                )
                for outcome in stored.outcomes
            ]
            charter = _bound(stored, state.charter)
            for arm in judged:
                check_readout(self.designs, realm, stored, arm.outcome)
            found = compare(
                state, charter, self._frame(realm, stored, charter), judged,
                self._methods(realm, stored),
                arm_costs(self.costs, realm, stored, str(charter["budget_root_id"])), now,
                self._recorded_on(realm, tenant, comparison_id_of(run.run_id)),
            )  # fmt: skip
            if self.runs.evaluated_state(realm, run.run_id, tenant_id=tenant) == state:
                return found
        raise RunRefusal("unavailable", CHANGED)

    def _recorded_on(
        self, realm: str, tenant_id: str, comparison_id: str
    ) -> list[Mapping[str, Any]]:
        """The exact ref of every proposal and investigation head recorded on a comparison."""
        held = [p.review.ref for p in self.proposals(realm, comparison_id, tenant_id=tenant_id)]
        found = self.investigations(realm, comparison_id, tenant_id=tenant_id)
        return [*held, *(state.head.ref for state in found)]

    def _charter(self, realm: str, run: RunState) -> Mapping[str, Any]:
        state = self.runs.charter(realm, str(run.charter_ref["id"]), tenant_id=run.tenant_id)
        return _bound(run, state)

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
        rule, checked against its frozen counts), how many independent groups of untouched evidence
        the run's protocol gives it, and what its promotion predicate requires. A frozen cell's
        ``count`` and ``state`` count opportunities of every role, so neither says the cell is
        sufficient for a claim."""
        tenant = run.tenant_id
        record, frozen = self._frozen(realm, run)
        draft = record.head.body()
        manifest = self._body(realm, tenant, draft["opportunity_manifest_ref"])
        cells = {c["cell_id"]: c for c in self._body(realm, tenant, draft["strata_policy_ref"])[
            "cells"]}  # fmt: skip
        policy = self._body(realm, tenant, charter["metric_policy_ref"])
        predicate = self._body(realm, tenant, policy["promotion_predicate_ref"])
        opportunities = {str(o["opportunity_id"]): o for o in manifest["opportunities"]}
        # Whole groups first, over the whole frame; a cell then counts those that reach it.
        ref = run.request.body.get("study_protocol_ref")
        untouched = (
            () if ref is None else independent_groups(self.designs, realm, tenant, ref).untouched
        )
        protocol = self._protocol(realm, run)
        included = {str(o["opportunity_id"]) for o in frozen["opportunities"]
                    if o["disposition"] == "included"}  # fmt: skip
        strata = []
        for counted in frozen["strata"]:
            cell = cells[counted["cell_id"]]
            held = frozenset(
                name for name, o in opportunities.items()
                if name in included and cell_matches(cell, o)
            )  # fmt: skip
            if len(held) != counted["count"]:
                raise RunRefusal("unavailable", "frozen_stratum_differs")
            strata.append(Stratum(
                cell_id=str(counted["cell_id"]),
                ref=counted["ref"],
                required=(
                    counted["required"] or counted["cell_id"] in predicate["required_strata_ids"]
                ),
                groups=sum(1 for group in untouched if group & held),
                minimum=int(counted["minimum_count"]),
                opportunity_ids=held,
            ))  # fmt: skip
        return FrozenFrame(
            frozen, tuple(strata), tuple(predicate["required_metric_ids"]),
            {} if protocol is None else {
                str(e["estimand_id"]): str(e["metric_id"]) for e in protocol["estimands"]
            },
            predicate["max_scope"],
        )  # fmt: skip

    def _protocol(self, realm: str, run: RunState) -> dict[str, Any] | None:
        """The run's exact frozen study protocol (``None``: a run with no protocol)."""
        ref = run.request.body.get("study_protocol_ref")
        if ref is None:
            return None
        protocol = self.designs.study_protocol(realm, ref, tenant_id=run.tenant_id)
        if protocol is None:
            raise RunRefusal("unavailable", "study_protocol_unavailable")
        return protocol.body()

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
        if self.runs.evidence is None:
            return "impact_authority_unknown"  # nobody can resolve the impact every one cites
        try:
            self._reviewer(realm, comparison, actor, now)
        except RunRefusal as refusal:
            return refusal.code
        return None

    def _authored(self, realm: str, comparison: Comparison, actor: str) -> bool:
        """Whether ``actor`` authored anything the comparison rests on, by the one recorded list
        (the lock's own: run, charter, protocols, frame and its inputs, labels, arms)."""
        state = comparison.state
        return actor in barred_reviewers(
            self.designs, self.runs.artifacts, realm, state.run, state.charter
        )

    def _reviewer(self, realm: str, comparison: Comparison, actor: str, now: datetime) -> None:
        """An independent reviewer by recorded authorship, appointed now to the charter's role."""
        if self._authored(realm, comparison, actor):
            raise RunRefusal("forbidden", "reviewer_not_independent")
        if not reviewer_appointed(
            self.designs, realm, comparison.run.tenant_id, actor, comparison.charter,
            comparison.rubric_ref, now,
        ):  # fmt: skip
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
        """Append one immutable proposal (module docstring), dated and judged at ``now``."""
        if not encodable(reason):
            raise RunRefusal("invalid", "nul_character" if "\x00" in reason else "lone_surrogate")
        if review["decision"] not in DECISIONS:
            raise RunRefusal("invalid", "decision_unknown", "/decision")

        def judge() -> tuple[Comparison, ComparedArm]:
            return self._judged_proposal(realm, tenant_id, review, actor, now, admitted_root)

        comparison, arm = _judged_twice(judge, lambda judged: judged[0])
        basis = evidence_basis(comparison.arms)
        with self._lock, self.runs.still(realm, comparison.state) as unchanged:
            if not unchanged:
                raise RunRefusal("conflict", CHANGED)
            for held in self.proposals(realm, comparison.comparison_id, tenant_id=tenant_id):
                # The same reviewer already reviewed this arm on exactly this evidence, and that
                # review has not fallen: a fallen one never stands again, so it is replaced.
                if held.fallen is None and self._same_review(held, actor, arm, basis):
                    raise RunRefusal("conflict", "proposal_already_recorded")
            key, identifier = self._fresh(realm, tenant_id, "promotion-proposal", command_id)
            recorded = _recorded(REVIEW_KIND, identifier, "1", review, actor, now, command_id)
            owed = {ref_key(r): r for r in (*review["remaining_obligation_refs"],
                                            *comparison.obligations)}  # fmt: skip
            proposal = PromotionProposal(
                review=recorded, comparison_ref=copy.deepcopy(dict(comparison.ref)),
                comparison_id=comparison.comparison_id, arm_id=arm.arm_id,
                decision=str(review["decision"]), reason=reason,
                eligibility=comparison.eligibility, omissions=comparison.omissions,
                obligations=tuple(copy.deepcopy(dict(r)) for r in owed.values()), basis=basis,
            )  # fmt: skip
            self._commands.add(key)
            self._proposals[(realm, tenant_id, identifier)] = proposal
            return copy.deepcopy(proposal)

    @staticmethod
    def _same_review(
        held: PromotionProposal, actor: str, arm: ComparedArm, basis: tuple[Any, ...]
    ) -> bool:
        return (held.review.author_id, held.arm_id, held.basis) == (actor, arm.arm_id, basis)

    def _judged_proposal(
        self, realm: str, tenant_id: str, review: Mapping[str, Any], actor: str, now: datetime,
        admitted_root: str,
    ) -> tuple[Comparison, ComparedArm]:  # fmt: skip
        """Everything a proposal must satisfy, judged now; the comparison and the arm it is on."""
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
        basis = evidence_basis(comparison.arms)
        for held in self.proposals(realm, comparison.comparison_id, tenant_id=tenant_id):
            if self._same_review(held, actor, arm, basis):
                self.standing(realm, held, comparison, now)  # records a fall nobody read yet
        if review["decision"] == APPROVE:
            problem = approval_problem(comparison, arm)
            if problem == CHARTER_SUPERSEDED:
                raise RunRefusal("conflict", problem)
            if problem is not None:
                raise RunRefusal("invalid", problem, "/decision")
        return comparison, arm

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

    def standing(
        self, realm: str, proposal: PromotionProposal, comparison: Comparison, now: datetime
    ) -> str:
        """How a recorded proposal stands against the comparison judged now: ``superseded`` once
        an arm has other evidence, another lock or an invalidation; ``unsupported`` once an
        approval would be refused; the refusal its reviewer or a citation would get now (authored
        something since, no longer appointed, an impact or obligation no longer current);
        ``unknown`` when an owner cannot answer or the judgement is dated before the proposal;
        else ``current``.

        The review itself never changes. The first judgement that finds it fallen records the fall
        and its instant beside it, as a lock's end is recorded: it never stands again, and an
        answer nobody had is no fall (ADR-262 §4). Superseded evidence cannot come back, so that
        needs no record."""
        key = (realm, comparison.run.tenant_id, str(proposal.review.ref["id"]))
        with self._lock:
            stored = self._proposals.get(key, proposal)
        if stored.fallen is not None:
            return stored.fallen
        if min(now, comparison.at) < proposal.review.at:
            return "unknown"
        if proposal.basis != evidence_basis(comparison.arms):
            return "superseded"
        found = self._judged_standing(realm, proposal, comparison, now)
        if found in ("current", "unknown"):
            return found
        with self._lock:
            stored = self._proposals.get(key, proposal)
            if stored.fallen is None and key in self._proposals:
                stored = replace(stored, fallen=found, fallen_at=now)
                self._proposals[key] = stored
        return stored.fallen or found

    def _judged_standing(
        self, realm: str, proposal: PromotionProposal, comparison: Comparison, now: datetime
    ) -> str:
        """``standing`` of a proposal whose arms have the evidence it was made on."""
        arm = next(a for a in comparison.arms if a.arm_id == proposal.arm_id)
        problem = approval_problem(comparison, arm) if proposal.decision == APPROVE else None
        if problem is not None:
            # With no cost owner connected nobody said the cost is unknown.
            return "unknown" if self.costs is None and problem in COST_UNKNOWN else "unsupported"
        reviewer = proposal.review.author_id
        try:
            if self._authored_later(realm, comparison, reviewer, now):
                return "unknown"
            self._reviewer(realm, comparison, reviewer, now)
            self._evidence(realm, comparison.run.tenant_id, arm, proposal.review.body)
        except RunRefusal as refusal:
            return "unknown" if refusal.kind == "unavailable" else refusal.code
        return "current"

    def _authored_later(
        self, realm: str, comparison: Comparison, reviewer: str, now: datetime
    ) -> bool:
        """Whether all the reviewer authored was recorded after ``now``: a clock that far behind
        cannot say what ended (ADR-257 §1)."""
        state = comparison.state
        made = reviewed_authorship(
            self.designs, self.runs.artifacts, realm, state.run, state.charter
        )
        at = [when for author, when in made if author == reviewer]
        return bool(at) and all(when is not None and now < when for when in at)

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
        exact current head (``expected``, else 412) are given (``investigations``). Only its
        recorder or its named owner revises one, and only someone who authored nothing compared
        decides; anyone else in the tenant may add evidence to it and change nothing more."""
        check_draft(draft)

        def judge() -> tuple[Comparison, dict[str, Any], bool]:
            return self._judged_investigation(
                realm, tenant_id, draft, actor, now, investigation_id, expected
            )

        comparison, body, decides = _judged_twice(judge, lambda judged: judged[0])
        with self._lock, self.runs.still(realm, comparison.state) as unchanged:
            if not unchanged:
                raise RunRefusal("conflict", CHANGED)
            held = self._revised(realm, tenant_id, comparison, investigation_id, expected, now)
            if decides and self._already_bound(realm, tenant_id, draft.next_study_ref):
                # Another run bound it since it was judged, which the judged state does not show.
                raise RunRefusal("conflict", "study_not_prospective", "/next_study_ref")
            key, fresh = self._fresh(realm, tenant_id, "investigation", command_id)
            identifier = fresh if investigation_id is None else investigation_id
            versions = () if held is None else held.versions
            version = str(len(versions) + 1)
            if decides:
                body |= {"decided_by": actor, "decided_in": version}
            recorded = _recorded(
                INVESTIGATION_KIND, identifier, version, body, actor, now, command_id
            )
            state = InvestigationState(identifier, comparison.comparison_id, (*versions, recorded))
            self._commands.add(key)
            self._investigations[(realm, tenant_id, identifier)] = state
            return copy.deepcopy(state)

    def _revised(
        self, realm: str, tenant_id: str, comparison: Comparison, investigation_id: str | None,
        expected: Mapping[str, Any] | None, now: datetime,
    ) -> InvestigationState | None:  # fmt: skip
        """The investigation a version is appended to (``None``: a new one), at exactly the head
        the caller read."""
        if investigation_id is None:
            return None
        with self._lock:
            state = self._investigations.get((realm, tenant_id, investigation_id))
        if state is None or state.comparison_id != comparison.comparison_id:
            raise RunRefusal("absent", "investigation_absent")
        if not same(expected, state.head.ref):
            raise RunRefusal("stale", "investigation_head_changed")
        if now < state.head.at:
            raise RunRefusal("unavailable", EARLY_INSTANT)
        return state

    def _judged_investigation(
        self, realm: str, tenant_id: str, draft: InvestigationDraft, actor: str, now: datetime,
        investigation_id: str | None, expected: Mapping[str, Any] | None,
    ) -> tuple[Comparison, dict[str, Any], bool]:  # fmt: skip
        """The comparison, the body to record and whether it decides anything, judged now. What a
        decision rests on is judged as it stands: the arms, the rejected arm's own evidence, the
        next study, the adopted proposal. A version that decides nothing changes none of it, so
        nothing that happened to it since keeps its new evidence out."""
        comparison = self.comparison(
            realm, draft.comparison_id, tenant_id=tenant_id, actor=actor, now=now
        )
        self._not_before(comparison, now)
        held = self._revised(realm, tenant_id, comparison, investigation_id, expected, now)
        body = body_of(draft, comparison.ref)
        decides = held is None or not only_evidence(held.head.body, body)
        arm_id = None
        if decides:
            check_alternatives(draft, comparison)
            arm_id = check_choice(draft, comparison)
        if held is not None:
            check_revision(held.head.body, body)
            body |= {name: held.head.body[name] for name in ("decided_by", "decided_in")}
            if decides and actor not in (held.versions[0].author_id, held.head.body["owner"]):
                raise RunRefusal("forbidden", "investigation_not_owned")
        for member, index, ref in added_refs(None if held is None else held.head.body, draft):
            self._basis(realm, comparison, member, f"/{member}/{index}", ref)
        if decides:
            if self._authored(realm, comparison, actor):
                raise RunRefusal("forbidden", "decision_not_independent")
            self._next_action(realm, tenant_id, comparison, draft, arm_id, actor, now)
        return comparison, body, decides

    def _basis(
        self, realm: str, comparison: Comparison, member: str, pointer: str, ref: Mapping[str, Any]
    ) -> None:
        """Refuse a cited reference that is not current: evidence for or against is an arm's own
        current evidence or its owner's current record; what acceptance rests on is the head of a
        recorded design (a metric policy, a promotion predicate, a protocol) or its owner's current
        record. An earlier version of either is 409."""
        tenant = comparison.run.tenant_id
        if member == "acceptance_refs":
            record = self.designs.record(realm, str(ref["id"]), tenant_id=tenant)
            if record is not None:
                if not same(record.head.ref, ref):
                    raise RunRefusal("conflict", "acceptance_not_current", pointer)
                return
        else:
            own = [held for arm in comparison.arms
                   for held in (arm.readout_ref, arm.outcome.binding.ref)]  # fmt: skip
            if ref_key(ref) in {ref_key(held) for held in own}:
                return
            if any((ref["kind"], ref["id"]) == (held["kind"], held["id"]) for held in own):
                raise RunRefusal("conflict", "basis_superseded", pointer)
        require_evidence(
            self.runs.evidence, realm, tenant, "basis", [(pointer, ref)],
            comparison.arms[0].outcome.binding.ref,
        )  # fmt: skip

    def basis_changes(
        self, realm: str, state: InvestigationState, comparison: Comparison
    ) -> tuple[str, ...]:
        """What an investigation's head holds that is not current any more, each with how it stands
        (``superseded``, ``absent``, or ``unknown`` when its owner cannot answer). It stays held:
        this only tells a reader what the record's evidence is worth now."""
        found = []
        for member in ("evidence_refs", "contrary_refs", "acceptance_refs"):
            for ref in state.head.body[member]:
                try:
                    self._basis(realm, comparison, member, f"/{member}", ref)
                except RunRefusal as refusal:
                    standing = {"unavailable": "unknown", "conflict": "superseded"}.get(
                        refusal.kind, "absent"
                    )
                    found.append(f"{member}:{standing}:{ref['kind']}:{ref['id']}@{ref['version']}")
        return tuple(found)

    def _already_bound(self, realm: str, tenant_id: str, ref: Mapping[str, Any] | None) -> bool:
        """Whether some run of the tenant binds exactly this study protocol."""
        return ref is not None and any(
            same(run.request.body.get("study_protocol_ref"), ref)
            for run in self.runs.runs(realm, tenant_id=tenant_id)
        )

    def _next_study_problem(
        self, realm: str, tenant_id: str, ref: Mapping[str, Any], now: datetime
    ) -> RunRefusal | None:
        """Why a run could not bind the study now, by its owner's own word (``runnable_protocol``:
        absent, superseded, expired, blocked, its untouched rows exposed), or some run already
        did: a study that was looked at proves nothing prospective."""
        if self._already_bound(realm, tenant_id, ref):
            return RunRefusal("conflict", "study_not_prospective", "/next_study_ref")
        try:
            self.designs.runnable_protocol(realm, ref, tenant_id=tenant_id, now=now)
        except DesignRefusal as refusal:
            return RunRefusal(refusal.kind, refusal.code, "/next_study_ref")
        return None

    def next_action_blocker(
        self, realm: str, state: InvestigationState, comparison: Comparison, now: datetime
    ) -> str | None:
        """Why an investigation's recorded next action no longer stands now (``None``: it does): a
        study that stopped being runnable, or an adopted proposal that no longer stands."""
        body, tenant = state.head.body, comparison.run.tenant_id
        if body["next_study_ref"] is not None:
            problem = self._next_study_problem(realm, tenant, body["next_study_ref"], now)
            return None if problem is None else f"next_study_not_runnable:{problem.code}"
        if body["proposal_ref"] is not None:
            for proposal in self.proposals(realm, state.comparison_id, tenant_id=tenant):
                if same(proposal.review.ref, body["proposal_ref"]):
                    found = self.standing(realm, proposal, comparison, now)
                    return None if found == "current" else f"adoption_not_current:{found}"
        return None

    def _next_action(
        self,
        realm: str,
        tenant_id: str,
        comparison: Comparison,
        draft: InvestigationDraft,
        arm_id: str | None,
        actor: str,
        now: datetime,
    ) -> None:
        """The one next action rests on what stands now: a study a run could bind, or an
        independent approval of the same arm that would still be given."""
        if draft.next_study_ref is not None:
            problem = self._next_study_problem(realm, tenant_id, draft.next_study_ref, now)
            if problem is not None:
                raise problem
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
        approving = proposal.decision == APPROVE and proposal.arm_id == arm_id
        standing = self.standing(realm, proposal, comparison, now) if approving else "not_approving"
        if standing == "unknown":
            raise RunRefusal("unavailable", "proposal_standing_unknown", "/proposal_ref")
        if standing != "current":
            raise RunRefusal("invalid", "adoption_unsupported", "/proposal_ref")

    # --- internals ------------------------------------------------------------------------------

    def _fresh(self, realm: str, tenant_id: str, prefix: str, command_id: str) -> tuple[_Key, str]:
        """The command's key and record ID (a reused command never overwrites what it recorded).
        The caller takes the key only with the record, so a failure before it burns no command."""
        key = (realm, tenant_id, f"{prefix}:{command_id}")
        if key in self._commands:
            raise RunRefusal("conflict", "command_reused")
        return key, f"{prefix}-{content_digest(['method-comparison', *key])[:24]}"


def _judged_twice[Judged](
    judge: Callable[[], Judged], comparison_of: Callable[[Judged], Comparison]
) -> Judged:
    """``judge``'s second answer, when it equals the first: whatever changed while the owners were
    asked once is seen by asking them all again (409 ``evaluation_changed``; an owner that can no
    longer answer stays 503). Another member's proposal in between changes only the version."""
    first = judge()
    try:
        second = judge()
    except RunRefusal as refusal:
        # Something recorded after ``now`` that the first pass did not see is a change too.
        if refusal.kind == "unavailable" and refusal.code not in (EARLY_INSTANT, CHANGED):
            raise
        raise RunRefusal("conflict", CHANGED) from None
    before, after = comparison_of(first), comparison_of(second)
    if replace(before, ref=after.ref) != after:
        raise RunRefusal("conflict", CHANGED)
    return second


def _bound(run: RunState, charter: CharterState | None) -> Mapping[str, Any]:
    """The exact charter version a run bound."""
    version = None if charter is None else charter.version(str(run.charter_ref["version"]))
    if version is None or not same(version.ref, run.charter_ref):
        raise RunRefusal("unavailable", "charter_unavailable")
    return version.body


def _relied_instants(run: RunState) -> list[datetime]:
    """When what a comparison relies on was recorded: the run and its results. A judgement dated
    before any of it would judge what did not exist yet (ADR-257 §1); one dated before a standing
    lock is refused by the lock's own judgement. A recorded invalidation or ended lock only
    restricts, so it is served whatever the reader's clock says."""
    return [run.request.at, *(outcome.binding.at for outcome in run.outcomes)]


def _recorded(
    kind: str, identifier: str, version: str, body: Mapping[str, Any], actor: str, now: datetime,
    command_id: str,
) -> Recorded:  # fmt: skip
    digest = digest_of(kind, identifier, version, body)
    ref = {"schema_uri": E201, "kind": kind, "id": identifier, "version": version,
           "digest": digest}  # fmt: skip
    return Recorded(ref, copy.deepcopy(dict(body)), actor, now, command_id)
