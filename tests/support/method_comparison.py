"""Test support for ``engine.method_comparison`` (synthetic data only, never evaluation truth).

``ComparisonWorld`` puts ``MethodComparisons`` over an evaluation ``RunWorld`` with a fixture owner
of the arm methods (``METHOD_OF``: the packet's three arms) and of each arm's actual cost readouts
(one 2 USD line per arm). ``reviewed`` is a completed run with its independent reviewer appointed;
``proposal_body``, ``propose``, ``draft`` and ``investigate`` build the exact valid acts whose
``changes`` name the one member a test alters.

``claimable_world`` is the only world in which an approval could be recorded: an exact-binomial
study whose two untouched outputs are supported, all three arms locked by the reviewer, a study that
estimates the metric the promotion predicate requires, and a run owner declared to have decided
under an adopted threshold policy (``adopt_threshold``). No such owner exists in production, where
every result is ``inconclusive``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Final

import pytest

from engine.evaluation_design import digest_of
from engine.evaluation_runs import EvaluationRuns, Recorded, RunRefusal, RunState
from engine.method_comparison import (
    METHODS,
    Comparison,
    InvestigationDraft,
    InvestigationState,
    MethodComparisons,
    PromotionProposal,
)

from .economics import actual_body, receipted_line
from .evaluation_design import binomial_protocol, ext_ref, http_protocol, plain_ref
from .evaluation_runs import REVIEWER, ROOT, RunWorld, run_world

Doc = dict[str, Any]
READER: Final = "principal-comparison-reader"
METHOD_OF: Final = dict(zip(("arm-baseline", "arm-fixed", "arm-agent"), METHODS, strict=True))
IMPACT: Final = ext_ref("ImpactAssessment", "impact-1")
SUPPORTED: Final = {"u1": "supported", "u2": "supported"}


def cost_pair(name: str, cash: Any = 2, root: str = ROOT, **changes: Any) -> tuple[Doc, Doc]:
    """One actual ``CostReadout`` and its exact ref."""
    body = actual_body(
        [receipted_line(f"line-{name}", cash)], [{"currency": "USD", "amount": cash}],
        root_refs=[ext_ref("G4.BudgetLedger", root)],
    ) | changes  # fmt: skip
    identifier = f"cost-{name}"
    digest = digest_of("CostReadout", identifier, "1", body)
    return {"schema_uri": "urn:enargeia:phase2:E201:contracts:1", "kind": "CostReadout",
            "id": identifier, "version": "1", "digest": digest}, body  # fmt: skip


@dataclass
class FixtureMethods:
    methods: dict[str, Any] = field(default_factory=lambda: dict(METHOD_OF))
    fails: bool = False

    def method(self, realm: str, tenant_id: str, arm_ref: Mapping[str, Any]) -> Any:
        if self.fails:
            raise ConnectionError("synthetic: the arm method owner is unreachable")
        return self.methods.get(str(arm_ref["id"]))


@dataclass
class FixtureCosts:
    """``answers[arm id]`` overrides the arm's one 2 USD readout."""

    answers: dict[str, Any] = field(default_factory=dict)
    fails: bool = False

    def readouts(
        self, realm: str, tenant_id: str, run_ref: Mapping[str, Any], arm_ref: Mapping[str, Any]
    ) -> Any:
        if self.fails:
            raise ConnectionError("synthetic: the cost owner is unreachable")
        arm = str(arm_ref["id"])
        return self.answers.get(arm, [cost_pair(arm)])


@dataclass
class ComparisonWorld:
    base: RunWorld
    comparisons: MethodComparisons
    methods: FixtureMethods
    costs: FixtureCosts

    @property
    def realm(self) -> str:
        return self.base.design.realm

    @property
    def tenant(self) -> str:
        return self.base.design.tenant

    def reviewed(self, outcomes: Mapping[str, str] | None = None) -> RunState:
        return self.base.reviewed(outcomes)

    def lock_all(self, run: RunState) -> RunState:
        """Every arm's readout locked by the appointed independent reviewer."""
        for index in range(len(run.outcomes)):
            run, _ = self.base.lock(run, index=index)
        return run

    def compared(self, run: RunState, at: datetime | None = None,
                 actor: str = READER) -> Comparison:  # fmt: skip
        return self.comparisons.compared(
            self.realm, run, actor=actor, now=at or self.base.design.tick()
        )

    def proposal_body(self, run: RunState, index: int = 0, **changes: Any) -> Doc:
        """A complete ``ReviewInput`` of one arm (a rejection, which claims nothing)."""
        stored = self.comparisons.runs.run(self.realm, run.run_id, tenant_id=run.tenant_id)
        assert stored is not None
        cited = [o.binding.ref if o.head_readout is None else o.head_readout.ref
                 for o in stored.outcomes]  # fmt: skip
        body: Doc = {
            "candidate_ref": plain_ref(stored.outcomes[index].binding.ref),
            "decision": "reject",
            "rubric_ref": self.base.design.refs["rubric"],
            "readout_refs": [plain_ref(r) for r in cited],
            "impact_ref": IMPACT,
            "remaining_obligation_refs": [],
        }
        return body | changes

    def propose(
        self, run: RunState, index: int = 0, *, actor: str = REVIEWER, tenant: str | None = None,
        at: datetime | None = None, root: str = ROOT, command: str | None = None,
        reason: str = "synthetic: judged", **changes: Any,
    ) -> PromotionProposal:  # fmt: skip
        return self.comparisons.propose(
            self.realm, self.proposal_body(run, index, **changes),
            tenant_id=tenant or self.tenant, actor=actor,
            command_id=command or self.base.design.command(), now=at or self.base.design.tick(),
            admitted_root=root, reason=reason,
        )  # fmt: skip

    def draft(self, run: RunState, **changes: Any) -> InvestigationDraft:
        """A complete investigation that gives up the bounded adaptive arm."""
        comparison = self.compared(run)
        base, fixed, agent = comparison.arms
        members: Doc = {
            "comparison_id": comparison.comparison_id,
            "question": "Does a bounded adaptive proposal raise the useful yield?",
            "failure": "two independent groups give no interval",
            "hypothesis": "the interval becomes defined with ten groups",
            "owner": "semantic discovery owner",
            "executor": "C202",
            "baseline_ref": base.outcome.arm_ref,
            "alternative_refs": (fixed.outcome.arm_ref, agent.outcome.arm_ref),
            "evidence_refs": tuple(a.readout_ref for a in comparison.arms),
            "contrary_refs": (),
            "contrary_search": "both pinned studies; none contradicts",
            "effort_limit": 2,
            "effort_unit": "engineer days",
            "stop_rule": "stop at the planned units or the effort limit",
            "action": "reject",
            "rationale": "no gain over the least autonomous arm was shown",
            "candidate_ref": agent.outcome.binding.ref,
        }
        return InvestigationDraft(**(members | changes))

    def investigate(
        self, draft: InvestigationDraft, *, actor: str = READER, tenant: str | None = None,
        at: datetime | None = None, command: str | None = None, **target: Any,
    ) -> InvestigationState:  # fmt: skip
        return self.comparisons.record_investigation(
            self.realm, draft, tenant_id=tenant or self.tenant, actor=actor,
            command_id=command or self.base.design.command(),
            now=at or self.base.design.tick(), **target,
        )  # fmt: skip


def over(base: RunWorld) -> ComparisonWorld:
    methods, costs = FixtureMethods(), FixtureCosts()
    return ComparisonWorld(base, MethodComparisons(base.runs, methods, costs), methods, costs)


def comparison_world(study: str | None = "A", **changes: Any) -> ComparisonWorld:
    return over(run_world(study, **changes))


def measuring_precision(protocol: Doc) -> Doc:
    """``protocol`` with its one estimand named by the metric the predicate requires."""
    renamed: Doc = json.loads(json.dumps(protocol).replace('"accuracy"', '"precision"'))
    return renamed


def adopt_threshold(monkeypatch: pytest.MonkeyPatch, *failing: str) -> None:
    """Declare that the run owner decided under an adopted threshold policy: ``pass`` for every arm
    but the ``failing`` ones (no adoption owner exists in production, ADR-248 §3)."""
    decide = EvaluationRuns._binding

    def decided(self: EvaluationRuns, *args: Any) -> Recorded:
        found = decide(self, *args)
        arm = str(args[4]["id"])
        body = dict(found.body) | {"result": "fail" if arm in failing else "pass"}
        digest = digest_of(str(found.ref["kind"]), str(found.ref["id"]), "1", body)
        body["artifact"] = dict(body["artifact"]) | {"digest": digest}
        return Recorded(dict(found.ref) | {"digest": digest}, body, found.author_id, found.at,
                        found.command_id)  # fmt: skip

    monkeypatch.setattr(EvaluationRuns, "_binding", decided)


def claimable_world(monkeypatch: pytest.MonkeyPatch, *failing: str) -> ComparisonWorld:
    """See the module docstring."""
    adopt_threshold(monkeypatch, *failing)
    return comparison_world(
        protocol=lambda refs: measuring_precision(binomial_protocol(http_protocol(refs))),
        promotion_expires=86_400,
    )


def refused(kind: str, code: str) -> Any:
    """The next act is refused with exactly this kind and code."""
    return _Refused(kind, code)


class _Refused:
    def __init__(self, kind: str, code: str) -> None:
        self.expected = (kind, code)

    def __enter__(self) -> None:
        return None

    def __exit__(self, kind: Any, value: BaseException | None, trace: Any) -> bool:
        if value is None:
            pytest.fail(f"not refused; expected {self.expected}")
        if not isinstance(value, RunRefusal):
            return False
        assert (value.kind, value.code) == self.expected
        return True
