"""The one writer of repair runs, their transitions, actions and outboxes (ADR-301 to ADR-304).

Every write runs in the caller's open transaction, in this order: the current authority of the
acting job (its scope, tenant, control, lease, fence, cancellation and root, all from the execution
kernel), the run's row lock, then either the answer of a step recorded before or the compare and
set at exactly the revision the caller read. A refused step writes nothing. ``transact`` gives a
step a transaction of its own.

The run never says more than was shown. A receipt, a barrier, a proof of impact or the state of a
layer comes from its owner through ``ports.Owners``; an owner that is missing or silent leaves the
run where it was, and what it holds back (``holds``) stays held.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any, Final

import psycopg

from engine.canonical_commits import CommitRefusal, GroupView, require_schema_revision
from engine.codec import CodecError, VersionRef, owner_digest
from engine.execution import EffectAuthority, ExecutionRefusal, require_effect_authority
from engine.schemas import D201, D202
from engine.use_policy import format_time, thaw

from . import rows
from .holds import HOLDS_MAX
from .obligations import (
    RECIPIENTS,
    SETTLED,
    Key,
    as_declared,
    carried,
    changed,
    key_of,
    taken_over,
)
from .plans import TRANSITION_KIND, Plan, checked_plan, require_tellable, seal, store_record
from .ports import (
    ComparisonReceipt,
    ControlReceipt,
    CurrentBarrier,
    CurrentImpact,
    LayerAnswer,
    Owners,
    answered,
)
from .records import (
    OUTBOXES_MAX,
    Actor,
    Completion,
    Connection,
    Doc,
    RunView,
    Transition,
    conforming,
    identifier,
    of_kernel,
    reference,
    refuse,
    require,
)
from .steps import (
    CHANGE_KIND,
    CONTROL_CAUSES,
    RESTORATION,
    ActionUpdate,
    Receipt,
    Replan,
    Request,
    Step,
    evidence_of,
    is_replay,
    note,
    request_ref,
    require_run_id,
    require_step,
    rested_on,
    transition_id,
)
from .transitions import INITIAL, TERMINAL, has_room, pair_of, refusal

OUTBOX_KIND: Final = "Outbox"
_SETTLED_OUTBOX: Final = "done"


@dataclass
class _Next:
    """The run as a step will leave it: its body before the step's own members, what is stored
    beside it, and what the step rests on."""

    body: dict[str, Any]
    evidence: list[dict[str, Any]]
    job_id: str
    group: GroupView | None = None
    group_id: str | None = None
    control: Doc | None = None
    new_plan: Plan | None = None
    actions: Mapping[Key, Doc] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class RepairRuns:
    """The repair writer over its connected ``owners``."""

    owners: Owners = field(default_factory=Owners)

    # --- the public steps ---------------------------------------------------------------------

    def request(self, conn: Connection, actor: Actor, asked: Request) -> RunView:
        """Record a new run at revision 0, its effect reserved under the acting job's root."""
        require_run_id(asked.run_id)
        for name in ("effect_key", "owner"):
            identifier(name, getattr(asked, name))
        note(asked.next_action)
        evidence = [request_ref(asked), *evidence_of(asked.evidence)]
        plan = checked_plan(asked.plan)
        require_tellable(plan)
        with _writing(conn):
            authority = _authority(conn, actor)
            context, now = actor.context, rows.clock(conn)
            root = rows.job_root(conn, actor.job_id, context)
            effect = _fingerprint(asked.effect_key, plan.ref, root)
            found = rows.find_run(conn, context, root, asked.effect_key)
            if found is not None:
                return _requested_before(conn, actor, asked, found, effect, evidence)
            reserved = rows.reserved_effect(conn, root, asked.effect_key)
            require(reserved is None, "effect_conflict", "conflict", asked.effect_key)
            _require_place(conn, context.tenant_id, plan)
            body = {
                "contract_type": "RepairRun", "run_id": asked.run_id,
                "effect_key": asked.effect_key, "plan_ref": plan.ref.to_json(),
                "root_job_id": rows.root_job(conn, root, context.tenant_id),
                "root_budget_id": root, "attempt": 1, "state": INITIAL, "containment": "pending",
                "barrier_ref": None, "frontier_ref": None, "commit": None, "outbox_refs": [],
                "owner": asked.owner, "next_action": asked.next_action, "completion_kind": None,
                "completion_receipt_ref": None, "request_fingerprint": effect,
                "commit_group_receipt_ref": None, "commit_vector": None,
                "supersedes_effect_key": None,
            }  # fmt: skip
            coming = _Next(body, evidence, actor.job_id, new_plan=plan, actions=plan.actions)
            return self._record(conn, actor, authority, None, coming, now)

    def advance(self, conn: Connection, actor: Actor, step: Step) -> RunView:
        """Record one transition, or answer the one that was recorded for exactly this step.

        A completion first keeps every scope of the tenant as it is, so that what is read of the
        impact is still so when it commits."""
        require_step(step)
        evidence = evidence_of(step.evidence)
        new = None if step.replan is None else checked_plan(step.replan.plan)
        if new is not None:
            require_tellable(new)
        with _writing(conn):
            if step.to_state == "completed":  # before the kernel's locks: scopes come first
                rows.hold_scopes(conn, actor.context)
            authority = _authority(conn, actor)
            run = _locked(conn, actor, step.run_id)
            now = rows.clock(conn)
            taking = self._acting(conn, actor, run, step)
            if is_replay(run, step, evidence, actor.actor_ref):
                return replace(run, replayed=True)
            require(run.revision == step.expected, "repair_revision_stale", "stale",
                    f"the run is at revision {run.revision}")  # fmt: skip
            coming = self._judged(conn, actor, run, step, new, taking, now)
            coming.evidence += evidence
            return self._record(conn, actor, authority, run, coming, now)

    def record_action(
        self, conn: Connection, actor: Actor, update: ActionUpdate
    ) -> dict[str, Any]:  # fmt: skip
        """Record what became of one declared action. The run's own counts follow with its next
        transition."""
        with _writing(conn):
            _authority(conn, actor)
            run = _locked(conn, actor, identifier("run_id", update.run_id))
            self._acting(conn, actor, run, None)
            require(run.state not in TERMINAL, "repair_is_over", "conflict", run.state)
            require(run.revision == update.expected, "repair_revision_stale", "stale",
                    f"the run is at revision {run.revision}")  # fmt: skip
            action = update.action
            require(isinstance(action, Mapping) and {"layer", "action_id"} <= set(action),
                    "action_malformed", "invalid")  # fmt: skip
            held = rows.read_actions(conn, run.run_id).get(key_of(action))
            if held is None:
                raise refuse("action_absent", "absent", "the plan declares no such action")
            new = changed(held, action)
            if new == held:
                return new
            require(held["state"] == update.was, "action_state_stale", "stale", held["state"])
            if new["state"] in SETTLED:
                self._confirm(conn, actor, run.body["barrier_ref"], new)
            rows.touch_run(conn, run.run_id, run.revision)
            rows.write_action(conn, run.run_id, new)
            return new

    def require_acceptable(
        self, conn: Connection, actor: Actor, run_id: str, change: VersionRef,
        owning_scopes: Collection[str],
    ) -> RunView:  # fmt: skip
        """The guard of whoever accepts the canonical change of a repair, in the transaction that
        accepts it: the run is ``ready`` with exactly this change, and stays so until that
        transaction ends. It first takes the acting scope and the ``owning_scopes`` of the change,
        as the acceptance will, because after it that transaction has the root ledger, and scopes
        come before it."""
        rows.take_scopes(conn, {actor.context.scope_id, *_named_scopes(owning_scopes)})
        _authority(conn, actor)
        run = _locked(conn, actor, identifier("run_id", run_id))
        self._acting(conn, actor, run, None)
        ready = run.state == "ready" and run.last.evidence[0] == change.to_json()
        require(ready, "repair_not_ready", "stale", f"{run.state} at revision {run.revision}")
        return run

    # --- who acts ------------------------------------------------------------------------------

    def _acting(
        self, conn: Connection, actor: Actor, run: RunView, step: Step | None
    ) -> RunView | None:
        """The run acts under its original root. Only a run that takes over from a cancelled one
        may write that cancellation from its own root, because a cancelled root admits no more
        work. Returns the replacement."""
        other = None
        if step is not None and step.replacement is not None:
            named = identifier("replacement", step.replacement)
            other = rows.read_run(conn, actor.context, named, lock=rows.SHARED)
            if other is None:
                raise refuse("replacement_absent", "absent", named)
        root = rows.job_root(conn, actor.job_id, actor.context)
        own = root == run.root_id or (other is not None and root == other.root_id)
        require(own, "repair_root_differs", "forbidden", "the job is of another budget root")
        return other

    # --- what a step needs ----------------------------------------------------------------------

    def _judged(
        self, conn: Connection, actor: Actor, run: RunView, step: Step, new: Plan | None,
        other: RunView | None, now: datetime,
    ) -> _Next:  # fmt: skip
        pair = pair_of(run.state, step.to_state)
        if pair is None:
            raise refuse(refusal(run.state, step.to_state), "conflict",
                         f"{run.state} to {step.to_state}")  # fmt: skip
        require(has_room(run.revision + 1, step.to_state), "repair_history_full", "conflict",
                run.run_id)  # fmt: skip
        root = rows.job_root(conn, actor.job_id, actor.context)
        coming = _Next(
            dict(run.body), rested_on(step), actor.job_id if root == run.root_id else run.job_id,
            group_id=run.group_id,
            control=run.receipt if run.decided == "control_only" else None,
        )  # fmt: skip
        coming.actions = rows.read_actions(conn, run.run_id)
        plan = rows.read_plan(conn, run.scope_id, run.plan_ref)
        declared = as_declared(plan.actions, coming.actions)
        require(declared, "repair_rows_differ", "unavailable", "actions and plan")
        decided = run.decided
        if decided is None:
            decided = self._decide(conn, actor, run, step, plan, coming)
            given = decided is not None or step.to_state not in ("committed", "propagating")
            require(given, "repair_undecided", "conflict", "no receipt was given")
        else:
            require(pair.phase != "undecided", "decided_repair_goes_on", "conflict", decided)
            require(step.change is None and step.receipt is None, "repair_already_decided",
                    "conflict", decided)  # fmt: skip
        if "new_plan" in pair.needs or new is not None:
            if new is None or step.replan is None:
                raise refuse("stale_plan_needs_new_version", "conflict", run.plan_ref.id)
            self._replan(conn, actor, run, step.replan, plan, new, coming)
            plan = new
        if "containment" in pair.needs:
            self._contain(conn, actor, run, step, plan, coming)
        if step.to_state == "ready" and step.change is not None:
            self._require_free(conn, run, step.change)
        if "settled" in pair.needs:
            self._require_settled(conn, actor, run, plan, coming)
        if "impact" in pair.needs:
            meaning = step.change is not None or decided in ("semantic_commit", "no_change")
            if step.to_state == "ready":
                self._require_impact(conn, actor, plan, always=meaning)
            else:  # a receipt is taken only for a run that could end now
                self._require_nothing_new(conn, actor, run, plan, always=meaning)
        if "nothing_lost" in pair.needs:
            self._require_nothing_lost(conn, actor, run, plan, coming, other)
        body = coming.body
        if step.to_state in ("contained", "propagating") and pair.source == "resume_targets":
            body["attempt"] = 1 if new is not None else body["attempt"] + 1
        # A checkpoint stays until another is given; one of another plan leads nowhere.
        frontier = None if new is not None else body["frontier_ref"]
        if step.frontier is not None:
            frontier = step.frontier.to_json()
        body |= {"state": step.to_state, "owner": step.owner, "next_action": step.next_action,
                 "frontier_ref": frontier}  # fmt: skip
        return coming

    def _decide(
        self, conn: Connection, actor: Actor, run: RunView, step: Step, plan: Plan, coming: _Next
    ) -> Completion | None:
        """What an undecided run is decided by in this step. A change that it named and that was
        accepted, however that came about, leaves one way only: to record it. One whose key was
        accepted with another content was never accepted, and never can be."""
        named = [e for e in rows.named_changes(conn, run.run_id) if e.get("kind") == CHANGE_KIND]
        accepted = bool(named) and rows.accepted_changes(conn, run.root_id, named)
        if step.to_state in ("committed", "propagating") and step.change is not None:
            require(step.change.to_json() in named, "change_not_named", "conflict",
                    "the run was never ready with it")  # fmt: skip
            require(run.state != "ready" or step.to_state == "committed", "repair_state_skipped",
                    "conflict", "an acceptance is recorded as committed")  # fmt: skip
            group = rows.accepted_group(conn, actor.context.tenant_id, run.root_id, step.change)
            if group is None:
                raise refuse("change_not_accepted", "conflict", step.change.id)
            theirs = rows.recorded_elsewhere(conn, run.run_id, group.group_id)
            require(not theirs, "group_is_anothers", "conflict", "another run has recorded it")
            _record_group(coming, group)
            return "semantic_commit"
        require(not accepted, "change_was_accepted", "conflict",
                "record the accepted group: nothing is accepted twice")  # fmt: skip
        if step.receipt is None:
            return None
        require(run.state == "ready", "repair_not_ready", "conflict", run.state)
        outstanding = run.last.evidence[0].get("kind") == CHANGE_KIND
        require(not outstanding, "change_outstanding", "conflict", "the run is ready with a change")
        self._ask_receipt(conn, actor, run, plan, step.receipt, run.body["barrier_ref"])
        if step.receipt.kind == "control_only":
            coming.control = step.receipt.ref.to_json()
        return step.receipt.kind

    def _require_free(self, conn: Connection, run: RunView, change: VersionRef) -> None:
        """The change is this repair's own: nothing accepted before it was ready, and nothing that
        another run ever named."""
        accepted = rows.key_accepted(conn, run.root_id, change.id)
        require(not accepted, "change_already_accepted", "conflict", change.id)
        theirs = rows.named_elsewhere(conn, run.root_id, run.run_id, change)
        require(not theirs, "change_is_anothers", "conflict", "another run named it")

    def _ask_receipt(
        self, conn: Connection, actor: Actor, run: RunView, plan: Plan, receipt: Receipt,
        barrier: Doc | None,
    ) -> None:  # fmt: skip
        """The receipt's own owner says now that it is this repair's."""
        tenant, scope, ref = actor.context.tenant_id, run.scope_id, receipt.ref
        if receipt.kind == "control_only":
            require(plan.body["cause"] != RESTORATION, "restoration_names_no_barrier", "conflict",
                    "a control-only completion is of a barrier")  # fmt: skip
            # A cause that nobody could tell from the evidence may be one of meaning.
            settles = plan.held.trigger is not None and plan.body["cause"] in CONTROL_CAUSES
            require(settles, "control_cannot_settle", "conflict", str(plan.body["cause"]))
            if barrier is None:
                raise refuse("barrier_missing", "conflict", "a control receipt is of a barrier")
            owner = self.owners.control
            found = answered(
                None if owner is None else lambda: owner.control_receipt(conn, tenant, scope, ref),
                ControlReceipt, "control_receipt_unavailable",
            )  # fmt: skip
            of = (found.ref, found.effect_key, found.barrier.to_json())
            require(of == (ref, run.effect_key, barrier), "receipt_is_anothers", "conflict", ref.id)
            return
        comparing = self.owners.comparisons
        same = answered(
            None if comparing is None else lambda: comparing.comparison(conn, tenant, scope, ref),
            ComparisonReceipt, "comparison_unavailable",
        )  # fmt: skip
        require((same.ref, same.effect_key, same.plan) == (ref, run.effect_key, run.plan_ref),
                "receipt_is_anothers", "conflict", ref.id)  # fmt: skip
        require(same.equal is True, "comparison_differs", "conflict", "something would change")

    def _contain(
        self, conn: Connection, actor: Actor, run: RunView, step: Step, plan: Plan, coming: _Next
    ) -> None:
        """What the plan holds is withheld by a barrier that stands now, or nothing has to be."""
        body, held = coming.body, plan.held
        if not held.effective:
            require(step.barrier is None, "barrier_without_containment", "invalid")
            body |= {"containment": "not_required", "barrier_ref": None}
            return
        stated = step.barrier
        if stated is None and body["barrier_ref"] is not None:
            stated = reference(body["barrier_ref"])
        if stated is None:
            raise refuse("barrier_missing", "conflict", "containment comes before planning")
        owner, tenant, ref = self.owners.barriers, actor.context.tenant_id, stated
        found = answered(
            None if owner is None else lambda: owner.current(conn, tenant, run.scope_id, ref, held),
            CurrentBarrier, "barrier_not_current",
        )  # fmt: skip
        require(found.ref == ref, "barrier_not_current", "unavailable", "another barrier stands")
        body |= {"containment": "installed", "barrier_ref": ref.to_json()}

    def _require_impact(self, conn: Connection, actor: Actor, plan: Plan, *, always: bool) -> None:
        """The impact is shown to be complete at the plan's base. Only a repair that holds
        everything back and names no change is ready without one, and never gets a receipt."""
        if plan.held.whole and not always:
            return
        require(plan.body["impact_complete"] is True, "impact_incomplete", "conflict",
                "the plan itself says so")  # fmt: skip
        self._impact_proven(conn, actor, plan)

    def _impact_proven(self, conn: Connection, actor: Actor, plan: Plan) -> None:
        owner, tenant = self.owners.impacts, actor.context.tenant_id
        complete = answered(
            None if owner is None else lambda: owner.complete(conn, tenant, plan.body, plan.held),
            bool, "impact_unproven",
        )  # fmt: skip
        require(complete is True, "impact_incomplete", "conflict", "its owner says so")

    def _require_nothing_new(
        self, conn: Connection, actor: Actor, run: RunView, plan: Plan, *, always: bool
    ) -> None:  # fmt: skip
        """What the change reaches now is what the plan holds by name or by scope, or what the
        run's own recorded group accepted. Whatever is held, however much, is let go only then: a
        completed run holds nothing."""
        if not plan.held.effective and not always:
            return
        require(plan.body["impact_complete"] is True, "impact_incomplete", "conflict",
                "the plan itself does not say what it reaches")  # fmt: skip
        owner, tenant, held = self.owners.impacts, actor.context.tenant_id, plan.held
        found = answered(
            None if owner is None else lambda: owner.now(conn, tenant, held), CurrentImpact,
            "impact_unproven",
        )  # fmt: skip
        require(found.complete, "impact_incomplete", "conflict", "its owner says so now")
        named = held.held | frozenset(held.roots)
        if run.group_id is not None:
            named |= rows.group_nodes(conn, run.group_id)
        new = [n for n, scope in found.reached if n not in named and scope not in held.scopes]
        require(not new, "impact_grew", "conflict", f"{len(new)} that the plan does not hold")

    def _confirm(self, conn: Connection, actor: Actor, stands: Doc | None, action: Doc) -> None:
        """The owner of the action's layer says now what the action says, behind the barrier that
        ``stands``."""
        owner, tenant = self.owners.layers, actor.context.tenant_id
        barrier = None if stands is None else reference(stands)
        found = answered(
            None if owner is None else lambda: owner.answer(conn, tenant, action, barrier),
            LayerAnswer, "layer_unconfirmed",
        )  # fmt: skip
        where = f"{action['layer']} {action['action_id']}"
        require(found.state == action["state"], "layer_says_otherwise", "conflict", where)
        reached = action["layer"] != RECIPIENTS or action["state"] != "completed"
        require(reached or found.by in ("notice", "repair"), "recipient_not_reached", "conflict",
                where)  # fmt: skip

    def _require_settled(
        self, conn: Connection, actor: Actor, run: RunView, plan: Plan, coming: _Next
    ) -> None:
        """The whole completion: the receipt is still its owner's, everything owed is settled and
        every layer's owner still says so."""
        owed = sorted(k for k, a in coming.actions.items() if a["state"] not in SETTLED)
        require(not owed, "obligations_open", "conflict",
                f"{len(owed)}: " + ", ".join(f"{la} {name}" for la, name in owed[:3]))  # fmt: skip
        if run.decided is None or run.receipt is None:
            raise refuse("repair_undecided", "conflict", "no receipt was given")
        if run.decided == "semantic_commit":
            self._require_group(conn, actor, run)
        else:
            receipt = Receipt(run.decided, reference(run.receipt))
            self._ask_receipt(conn, actor, run, plan, receipt, coming.body["barrier_ref"])
        for action in coming.actions.values():
            self._confirm(conn, actor, coming.body["barrier_ref"], action)
        coming.body |= {"completion_kind": run.decided, "completion_receipt_ref": dict(run.receipt)}
        coming.evidence.insert(0, dict(run.receipt))

    def _require_group(self, conn: Connection, actor: Actor, run: RunView) -> None:
        """The accepted group is whole as it was recorded, and each member's outbox is done."""
        content = rows.group_content(conn, run.root_id, str(run.group_id))
        change = next((reference(one) for one in rows.named_changes(conn, run.run_id)
                       if one.get("kind") == CHANGE_KIND and (one["id"], one["digest"]) == content),
                      None)  # fmt: skip
        group = None if change is None else rows.accepted_group(
            conn, actor.context.tenant_id, run.root_id, change
        )  # fmt: skip
        if group is None:
            raise refuse("change_not_accepted", "unavailable", "its group is gone")
        kept = _Next({}, [], run.job_id)
        _record_group(kept, group)
        same = all(run.body[m] == v for m, v in kept.body.items())
        states = rows.read_outboxes(conn, run.run_id)
        owned = set(states) == {o["id"] for o in run.body["outbox_refs"]}
        require(same and owned and kept.group_id == run.group_id, "repair_rows_differ",
                "unavailable", "accepted group")  # fmt: skip
        owed = sorted(name for name, state in states.items() if state != _SETTLED_OUTBOX)
        require(not owed, "outbox_owed", "conflict", f"{len(owed)} not done")

    def _replan(
        self, conn: Connection, actor: Actor, run: RunView, replan: Replan, old: Plan, new: Plan,
        coming: _Next,
    ) -> None:  # fmt: skip
        """The next version of the same plan for the same change, under a new effect."""
        key = identifier("effect_key", replan.effect_key)
        versions = [r.version for r in (old.ref, new.ref)]
        counted = all(v.isascii() and v.isdecimal() and v[0] != "0" for v in versions)
        require(new.ref.id == old.ref.id and counted and int(versions[0]) < int(versions[1]),
                "plan_version_not_newer", "conflict", new.ref.id)  # fmt: skip
        same = all(new.body[m] == old.body[m] for m in ("trigger_ref", "cause"))
        require(same and new.held.trigger == old.held.trigger, "plan_trigger_differs", "conflict",
                "another change is another repair")  # fmt: skip
        asks = self._asks_as_much(conn, actor, new, old)
        require(asks, "plan_drops_roots", "conflict", new.ref.id)
        require(new.reads_as_late_as(old), "plan_base_older", "conflict", new.ref.id)
        # A change that was named may be accepted yet, and then this plan has to come to its end.
        named = rows.named_changes(conn, run.run_id)
        known = new.body["impact_complete"] is True
        require(known or not any(e.get("kind") == CHANGE_KIND for e in named), "impact_incomplete",
                "conflict", "the run named a change")  # fmt: skip
        reserved = rows.reserved_effect(conn, run.root_id, key)
        require(key != run.effect_key and reserved is None, "effect_conflict", "conflict", key)
        # Whatever the old plan held and the new one lets go needs more than a planner's word.
        looser = old.held.effective and (
            not new.held.effective or bool(new.held.clear - old.held.clear)
            or (not new.held.whole and bool(old.held.closed_domains - new.held.closed_domains))
        )  # fmt: skip
        if looser:  # shown at its own base, and not reached by what was accepted since
            self._impact_proven(conn, actor, new)
            self._require_nothing_new(conn, actor, run, new, always=True)
        coming.new_plan, coming.actions = new, carried(coming.actions, new.actions)
        coming.body |= {
            "plan_ref": new.ref.to_json(), "effect_key": key,
            "request_fingerprint": _fingerprint(key, new.ref, run.root_id),
            "supersedes_effect_key": run.effect_key,
        }  # fmt: skip

    def _asks_as_much(self, conn: Connection, actor: Actor, new: Plan, old: Plan) -> bool:
        """Whether ``new`` names every root of ``old``, but for those of which the impact's owner
        shows that nothing ever had the name. A root left out is asked about never again, nor is
        what rests on it. Without an answer it stays, and nobody is told why."""
        left = frozenset(old.held.roots) - frozenset(new.held.roots)
        if not left:
            return True
        owner, tenant = self.owners.impacts, actor.context.tenant_id
        try:
            never = answered(
                None if owner is None else lambda: owner.never_accepted(conn, tenant, left),
                frozenset, "impact_unproven",
            )  # fmt: skip
        except CommitRefusal:
            return False
        return left <= never

    def _require_nothing_lost(
        self, conn: Connection, actor: Actor, run: RunView, plan: Plan, coming: _Next,
        other: RunView | None,
    ) -> None:  # fmt: skip
        """A cancellation drops no owed action and lets nothing go that is held. The run that
        takes over was requested by another job, repairs the same change as it was classified, and
        holds and asks about as much. A refusal names the places where it does not."""
        if other is None:
            owed = any(a["state"] not in SETTLED for a in coming.actions.values())
            require(not owed and not plan.held.effective, "repair_still_owed", "conflict",
                    "name the run that takes over")  # fmt: skip
            return
        theirs = rows.read_plan(conn, other.scope_id, other.plan_ref)
        took = rows.read_actions(conn, other.run_id)
        stands = other.state not in TERMINAL and other.body["containment"] != "pending"
        same = theirs.held.trigger == plan.held.trigger and all(
            theirs.body[m] == plan.body[m] for m in ("trigger_ref", "cause")
        )
        asks = theirs.reads_as_late_as(plan) and self._asks_as_much(conn, actor, theirs, plan)
        holds = not plan.held.effective or (
            other.body["containment"] == "installed" and theirs.held.clear <= plan.held.clear
            and plan.held.closed_domains <= theirs.held.closed_domains
        )  # fmt: skip
        lacks = taken_over(coming.actions, took)
        require(not lacks, "replacement_unfit", "conflict", "\n".join(lacks))
        jobs = [_requested(conn, one).body["job_id"] for one in (run, other)]
        require(jobs[0] != jobs[1], "replacement_unfit", "conflict", "/transitions/0/job_id")
        for fits, place in (
            (stands, "/state"), (same, "/plan_ref/trigger_ref"), (asks, "/plan_ref/base_snapshot"),
            (holds, "/containment"),
        ):  # fmt: skip
            require(fits, "replacement_unfit", "conflict", place)
        coming.evidence.insert(0, dict(other.last.body["artifact"]))

    # --- the write -----------------------------------------------------------------------------

    def _record(
        self, conn: Connection, actor: Actor, authority: EffectAuthority, run: RunView | None,
        coming: _Next, now: datetime,
    ) -> RunView:  # fmt: skip
        """Append the transition and set the run, both or neither."""
        scope, body = actor.context.scope_id, coming.body
        revision = 0 if run is None else run.revision + 1
        settled = sum(a["state"] in SETTLED for a in coming.actions.values())
        transition = seal(
            {
                "contract_type": TRANSITION_KIND, "run_id": body["run_id"], "revision": revision,
                "from_state": None if run is None else run.state, "to_state": body["state"],
                "expected_prior_revision": None if run is None else run.revision,
                "plan_ref": body["plan_ref"], "job_id": actor.job_id, "fence": authority.fence,
                "cancellation_generation": authority.cancellation_generation,
                "root_budget_id": body["root_budget_id"], "evidence_refs": coming.evidence,
                "actual_at": format_time(now), "actor_ref": actor.actor_ref,
                "effect_key": body["effect_key"],
                "request_fingerprint": body["request_fingerprint"],
                "supersedes_effect_key": body["supersedes_effect_key"],
            },
            TRANSITION_KIND, transition_id(body["run_id"], revision),
        )  # fmt: skip
        transition = conforming(transition, TRANSITION_KIND, "transition_malformed")
        body |= {
            "processed_effect_count": settled,
            "remaining_effect_count": len(coming.actions) - settled,
            "state_revision": revision, "last_transition_at": transition["actual_at"],
            "last_transition_ref": transition["artifact"],
        }  # fmt: skip
        body = conforming(thaw(body), "RepairRun", "run_malformed")
        for document in (D201, D202):
            require_schema_revision(conn, document)
        if coming.new_plan is not None:
            new = coming.new_plan
            store_record(conn, actor, scope, new.record, now)
            store_record(conn, actor, scope, new.body, now)
            rows.reserve_effect(conn, scope, body, now)
        store_record(conn, actor, scope, transition, now)
        columns = rows.columns_of(body, job_id=coming.job_id, scope_id=scope,
                                  group_id=coming.group_id, control=coming.control)  # fmt: skip
        if run is None:
            rows.insert_run(conn, body["run_id"], columns)
        rows.append_transition(conn, scope, transition, now)
        if run is not None:
            rows.update_run(conn, run.run_id, run.revision, columns)
        if coming.new_plan is not None:
            for action in coming.actions.values():
                rows.write_action(conn, body["run_id"], action)
        # What became of an effect: a replan ends the one before, and the end of the run its own.
        shown, root = body["last_transition_ref"], body["root_budget_id"]
        if run is not None and body["effect_key"] != run.effect_key:
            rows.end_effect(conn, root, run.effect_key, "superseded", shown, now)
        if body["state"] in TERMINAL:
            of = body["completion_receipt_ref"] if body["state"] == "completed" else shown
            rows.end_effect(conn, root, body["effect_key"], body["state"], of, now)
        if coming.group is not None:
            rows.write_outboxes(conn, body["run_id"], [o for o, _ in coming.group.outboxes])
        written = rows.read_run(conn, actor.context, body["run_id"])
        if written is None:
            raise refuse("repair_rows_differ", "unavailable", "the run just written")
        return written


# --- shared parts -----------------------------------------------------------------------------


class _Writing:
    """The savepoint of one step inside the caller's transaction. A name that is in use is refused
    without a word of whose it is."""

    def __init__(self, conn: Connection) -> None:
        open_now = conn.info.transaction_status == psycopg.pq.TransactionStatus.INTRANS
        require(open_now, "transaction_required", "invalid", "the caller opens and commits it")
        self._point = conn.transaction()

    def __enter__(self) -> None:
        self._point.__enter__()

    def __exit__(self, kind: Any, error: Any, trace: Any) -> None:
        self._point.__exit__(kind, error, trace)
        if isinstance(error, psycopg.errors.UniqueViolation):
            raise rows.unique(error) from error


_writing: Final = _Writing


def _require_place(conn: Connection, tenant_id: str, plan: Plan) -> None:
    """More open runs than ``holds`` reads hold everything of the tenant, so one more is refused.
    The last place is kept for a run that can take over from an open one: without it a tenant whose
    runs all have a dead root could end none of them."""
    now = rows.open_triggers(conn, tenant_id, HOLDS_MAX)
    heir = plan.body["trigger_ref"] in now
    most = HOLDS_MAX if heir else HOLDS_MAX - 1
    require(len(now) < most, "too_many_open_repairs", "conflict", f"at most {HOLDS_MAX}")


def _authority(conn: Connection, actor: Actor) -> EffectAuthority:
    try:
        return require_effect_authority(conn, actor.job_id, actor.fence, actor.context)
    except ExecutionRefusal as refusal_:
        raise of_kernel(refusal_) from None


def _named_scopes(named: object) -> list[str]:
    """The scopes that a caller names: a text alone would be read as its letters."""
    listed = isinstance(named, Collection) and not isinstance(named, str | bytes)
    require(listed, "scopes_malformed", "invalid", "owning_scopes")
    return [identifier("owning_scopes", scope) for scope in named]  # type: ignore[attr-defined]


def _locked(conn: Connection, actor: Actor, run_id: str) -> RunView:
    run = rows.read_run(conn, actor.context, run_id, lock=rows.LOCKED)
    if run is None:
        raise refuse("repair_absent", "absent", "no such run of the scope")
    return run


def _fingerprint(effect_key: str, plan: VersionRef, root_id: str) -> str:
    """The run's request identity: what is repaired, by which plan, under which budget."""
    record: Any = {"effect_key": effect_key, "plan_ref": plan.to_json(), "root_budget_id": root_id}
    try:
        return owner_digest("repair-effect/1", record).hex
    except CodecError:
        raise refuse("identifier_malformed", "invalid", "effect_key") from None


def _requested(conn: Connection, run: RunView) -> Transition:
    """The first transition of a run: who asked for it, and for what."""
    return rows.read_transitions(conn, run, -1, 1)[0][0]


def _requested_before(
    conn: Connection, actor: Actor, asked: Request, found: tuple[str, int], effect: str,
    evidence: list[dict[str, Any]],
) -> RunView:  # fmt: skip
    """The run that this request made, as it is now, or a conflict with the one it is not."""
    run = _locked(conn, actor, found[0])
    first = _requested(conn, run)
    same = (asked.run_id, 0, effect, evidence, actor.actor_ref) == (
        run.run_id, found[1], first.body["request_fingerprint"], first.evidence,
        first.body["actor_ref"],
    )  # fmt: skip
    require(same, "effect_conflict", "conflict", asked.effect_key)
    return replace(run, replayed=True)


def _record_group(coming: _Next, group: GroupView) -> None:
    """The whole accepted group: its receipt, its sorted vector and every member's outbox."""
    require(len(group.outboxes) <= OUTBOXES_MAX, "group_too_large", "unavailable")
    receipt = group.receipt_ref.to_json()
    vector = [{"scope_id": s, "sequence": n} for s, n in sorted(group.members)]
    coming.group, coming.group_id = group, group.group_id
    coming.body |= {
        "commit_group_receipt_ref": receipt, "commit_vector": vector,
        "commit": vector[0] if len(vector) == 1 else None,
        "completion_kind": "semantic_commit", "completion_receipt_ref": receipt,
        # An outbox row has no digest of its own: the receipt that names it vouches for it.
        "outbox_refs": [
            {"kind": OUTBOX_KIND, "id": o, "version": "1", "digest": group.receipt_ref.digest}
            for o in sorted(o for o, _ in group.outboxes)
        ],
    }  # fmt: skip


__all__ = ["OUTBOX_KIND", "RepairRuns"]
