"""Builders of a repair in the canonical transaction's starting state, and the fixture owners that
answer for barriers, receipts, impact and layers.

The plans' bodies are the pinned ``repair-plan-control`` of E201 with their own containment record,
sealed here: its published digest does not verify (D-DATA00F1-3). Every fixture owner answers what
the test tells it to; none is a real receipt, barrier or cleanup."""

from __future__ import annotations

import copy
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

from engine.canonical_commits import accept_change
from engine.causal_lineage import TRIGGERS, Classified, ContainmentPlan, Node, Unclassified
from engine.codec import VersionRef
from engine.repair_runs import (
    CHANGE_KIND,
    CONTAINMENT_KIND,
    PLAN_KIND,
    ActionUpdate,
    Actor,
    ComparisonReceipt,
    ControlReceipt,
    CurrentBarrier,
    CurrentImpact,
    LayerAnswer,
    NewPlan,
    Owners,
    Receipt,
    RepairRuns,
    Replan,
    Request,
    RunView,
    Step,
    change_ref,
    containment_record,
    seal,
)

from .canonical_commits import (
    RETENTION,
    TENANT,
    CommitWorld,
    _e201,
    accepted_proposal,
    context,
    decoded,
    gates,
    validators,
)

DETECTED = datetime(2026, 11, 12, 12, 0, tzinfo=UTC)
ROOT_NODE: Node = ("AssertionVersion", "withdrawn", "1")
FREE: Node = ("AssertionVersion", "free", "1")
SEEN = {"kind": "ControlMutation", "id": "policy-withdrawn", "version": "1", "digest": "c" * 64}
CLEANED = {"kind": "CleanupRecord", "id": "cleanup-1", "version": "1", "digest": "d" * 64}
BARRIER = VersionRef("ServingBarrier", "barrier-1", "1", "b" * 64)
CONTROL = VersionRef("ControlReceipt", "receipt-1", "1", "e" * 64)
SAME = VersionRef("ComparisonReceipt", "comparison-1", "1", "f" * 64)
RUN, EFFECT = "policy-repair", "policy-withdrawal-1"


def node_plan(
    trigger: str | None = "policy_withdrawal", *, held: Sequence[Node] = (ROOT_NODE,),
    known: Sequence[Node] = (ROOT_NODE,), complete: bool = False,
    base: Mapping[str, int] | None = None,
    scopes: Sequence[str] = (), scope_of: Mapping[Node, str] | None = None,
    domains: Sequence[str] = (),
) -> ContainmentPlan:  # fmt: skip
    """A containment as ``engine.causal_lineage`` states it. By default it holds everything."""
    cause = Unclassified("fixture") if trigger is None else Classified(TRIGGERS[trigger])
    return ContainmentPlan(
        cause=cause, base=dict({"A": 1} if base is None else base), held=frozenset(held),
        scopes=frozenset(scopes), scope_of=dict(scope_of or {}), known=frozenset(known),
        closed_domains=tuple(domains), batches=(), oversize=(), impact_complete=complete,
        selective_proof=complete,
    )  # fmt: skip


def new_plan(
    containment: ContainmentPlan | None = None, *, version: str = "1", name: str = "policy-plan",
    change: Callable[[dict[str, Any]], None] | None = None, roots: Sequence[Node] = (ROOT_NODE,),
) -> NewPlan:  # fmt: skip
    """A whole plan over ``containment``: one pending action for each layer."""
    held = containment or node_plan()
    record = seal(containment_record(held, roots, detected_at=DETECTED), CONTAINMENT_KIND,
                  f"{name}:containment", version)  # fmt: skip
    body = copy.deepcopy(_e201()["records"][174]["body"])
    body["affected_scope_ref"] = dict(record["artifact"])
    body["base_snapshot"] = [{"scope_id": s, "sequence": n} for s, n in sorted(held.base.items())]
    body["impact_complete"] = held.impact_complete
    if held.trigger is not None:
        body["cause"] = held.trigger.cause
    for action in body["obligations"]:
        action |= {"scope_ref": dict(record["artifact"]), "state": "pending", "evidence_refs": [],
                   "basis_ref": None, "completed_at": None, "next_action": "do the work",
                   "target_refs": []}  # fmt: skip
    if change is not None:
        change(body)
    return NewPlan(seal(body, PLAN_KIND, name, version), record)


@dataclass
class FixtureOwners:
    """Every owner in one. A member that is an exception is raised instead of answered."""

    barrier: Any = field(default_factory=lambda: CurrentBarrier(BARRIER))
    control: Any = field(default_factory=lambda: ControlReceipt(CONTROL, EFFECT, BARRIER))
    same: Any = None
    impact: Any = True
    reached: Any = field(default_factory=lambda: CurrentImpact(True, frozenset()))
    never: Any = frozenset()  # the roots that nothing accepted ever had the name of
    layer: Any = None  # ``None``: whatever the action says, by a notice where one is needed
    asked: list[str] = field(default_factory=list)

    def _said(self, name: str, answer: Any) -> Any:
        self.asked.append(name)
        if isinstance(answer, BaseException):
            raise answer
        return answer

    def current(self, conn: Any, tenant: str, scope: str, ref: Any, held: Any) -> Any:
        return self._said("barrier", self.barrier)

    def complete(self, conn: Any, tenant: str, plan: Any, held: Any) -> Any:
        return self._said("impact", self.impact)

    def now(self, conn: Any, tenant: str, held: Any) -> Any:
        return self._said("impact now", self.reached)

    def never_accepted(self, conn: Any, tenant: str, roots: Any) -> Any:
        return self._said("never accepted", self.never)

    def control_receipt(self, conn: Any, tenant: str, scope: str, ref: Any) -> Any:
        return self._said("control", self.control)

    def comparison(self, conn: Any, tenant: str, scope: str, ref: Any) -> Any:
        return self._said("comparison", self.same)

    def answer(self, conn: Any, tenant: str, action: Any, barrier: Any) -> Any:
        by = "notice" if action["layer"] == "P08" else "disposition"
        agreed = LayerAnswer(action["state"], by)  # type: ignore[arg-type]
        return self._said("layer", agreed if self.layer is None else self.layer)

    def owners(self, **changes: Any) -> Owners:
        return replace(Owners(self, self, self, self, self), **changes)


def settled(action: Mapping[str, Any], state: str = "completed") -> dict[str, Any]:
    done = "2026-11-12T12:30:00Z" if state == "completed" else None
    evidence = [*action["evidence_refs"], dict(CLEANED)]
    return dict(action) | {
        "state": state, "evidence_refs": evidence, "completed_at": done, "next_action": None,
    }  # fmt: skip


@dataclass
class RepairWorld:
    """A repair over the two-scope starting state, in one open transaction."""

    commits: CommitWorld
    fixture: FixtureOwners = field(default_factory=FixtureOwners)
    tenant: str = TENANT

    @property
    def conn(self) -> Any:
        return self.commits.conn

    @property
    def runs(self) -> RepairRuns:
        return RepairRuns(self.fixture.owners())

    def actor(self, job: str = "job-A", scope: str = "A", **changes: Any) -> Actor:
        producer = VersionRef("SoftwareVersion", "repair-worker", "1", "a" * 64)
        actor = Actor(context(scope, self.tenant), job, self.commits.claims[job].fence,
                      "fixture-control-owner", producer, RETENTION)  # fmt: skip
        return replace(actor, **changes)

    def request(self, plan: NewPlan | None = None, *, run: str = RUN, effect: str = EFFECT,
                actor: Actor | None = None) -> RunView:  # fmt: skip
        asked = Request(run, effect, plan or new_plan(), [SEEN], "fixture-control-owner")
        return self.runs.request(self.conn, actor or self.actor(), asked)

    def step(self, run: RunView, to: str, **members: Any) -> Step:
        members = {"evidence": [SEEN], "owner": "fixture-control-owner"} | members
        if to in ("blocked_authority", "blocked_evidence", "deferred_budget", "stale", "failed",
                  "cancelled"):  # fmt: skip
            members = {"next_action": "say what has to happen"} | members
        return Step(run.run_id, run.revision, to, **members)

    def go(self, run: RunView, *states: str, actor: Actor | None = None, **last: Any) -> RunView:
        """Step through ``states``; ``last`` are the members of the last step. The first step to
        ``contained`` names the fixture barrier."""
        for n, to in enumerate(states, 1):
            members = dict(last) if n == len(states) else {}
            if to == "contained" and run.body["barrier_ref"] is None:
                members = {"barrier": BARRIER} | members
            run = self.runs.advance(self.conn, actor or self.actor(), self.step(run, to, **members))
        return run

    def ready(self, run: RunView | None = None, **last: Any) -> RunView:
        path = ("contained", "planning", "planned", "staging", "ready")
        return self.go(run or self.request(), *path, **last)

    def propagating(self) -> RunView:
        """A repair by control that holds everything and says that it knows what is reached."""
        run = self.ready(self.request(new_plan(node_plan(complete=True))))
        return self.go(run, "propagating", receipt=Receipt("control_only", CONTROL))

    def another_job(self, job: str = "job-A2") -> Actor:
        """A claimed job of the same scope under the same root."""
        self.commits.child(job)
        self.commits.claim(job, scope="A")
        return self.actor(job)

    def outcomes(self) -> dict[str, tuple[str, Any]]:
        """What became of each repair effect that ended."""
        rows = self.conn.execute(
            b"SELECT effect_key, outcome_id, outcome_ref FROM engine_p2.operation_effect_outcome"
            b" WHERE operation_kind = 'repair'"
        ).fetchall()
        assert len({key for key, _, _ in rows}) == len(rows)
        return {key: (outcome, ref) for key, outcome, ref in rows}

    def settle(self, run: RunView, but: Sequence[str] = ()) -> None:
        for layer, _name, body in self.commits.conn.execute(
            b"SELECT layer, action_id, body FROM engine_p2.repair_action WHERE run_id = %s",
            (run.run_id,),
        ).fetchall():
            if layer not in but and body["state"] != "completed":
                self.act(run, body, settled(body))

    def act(self, run: RunView, was: Mapping[str, Any], new: Mapping[str, Any]) -> dict[str, Any]:
        update = ActionUpdate(run.run_id, run.revision, was["state"], new)
        return self.runs.record_action(self.conn, self.actor(run.job_id), update)

    def actions(self, run: str = RUN) -> dict[str, dict[str, Any]]:
        rows = self.conn.execute(
            b"SELECT layer, body FROM engine_p2.repair_action WHERE run_id = %s", (run,)
        ).fetchall()
        return {layer: body for layer, body in rows}

    def accept(self) -> tuple[VersionRef, Any]:
        """The accepted two-scope change of the journey, by the kernel itself."""
        proposal = decoded(accepted_proposal())
        done = accept_change(self.conn, proposal, tenant_id=TENANT, validators=validators(),
                             gates=gates(), retention_ref=RETENTION)  # fmt: skip
        return the_change(), done

    def written(self) -> dict[str, int]:
        return {t: self.commits.count(f"engine_p2.{t}") for t in (
            "repair_run", "repair_transition", "repair_action", "repair_outbox",
            "operation_effect", "operation_effect_outcome", "artifact_version")}  # fmt: skip


def the_change() -> VersionRef:
    proposal = decoded(accepted_proposal())
    return change_ref(proposal.effect_key, proposal.fingerprint)


__all__ = [
    "BARRIER",
    "CHANGE_KIND",
    "CLEANED",
    "CONTROL",
    "EFFECT",
    "FREE",
    "ROOT_NODE",
    "RUN",
    "SAME",
    "SEEN",
    "ComparisonReceipt",
    "FixtureOwners",
    "RepairWorld",
    "Replan",
    "new_plan",
    "node_plan",
    "settled",
    "the_change",
]
