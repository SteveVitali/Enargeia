# ruff: noqa: E501
"""Removal mutants of RES04B: each takes one guard away, and a test must fail.

    python mutants.py <copy of the repository> offline|pg[:which] <runner command...>

Works on a throwaway copy only (``git archive``), never on a checkout. The runner is the shared
test runner's command line up to the test paths. A refused run (75, 76, 99) stops the script: it
is no result. The unchanged code must pass first. The offline cases run the writer over rows in
memory (``tests/support/repair_rows.py``), so only what SQL itself decides is left for ``pg``.
``:12`` starts at the mutant of that number, to go on after a refusal; ``:3,12,`` runs only those."""

import pathlib
import subprocess
import sys

TESTS = ("tests/engine/repair_runs", "tests/engine/normalization/test_kept_runs.py")
ADAPT, HOLD, HELD, OBL, PLANS, PORTS, READS, ROWS, RUNNER, STEPS, PAIRS, WRITER = (
    f"engine/repair_runs/{n}.py"
    for n in ("adapters", "containment", "holds", "obligations", "plans", "ports", "reads",
              "rows", "runner", "steps", "transitions", "writer")
)  # fmt: skip
USES = "engine/normalization/current_use.py"
QUESTIONS = "engine/reconciliation/reads.py"
KEPT = "engine/normalization/kept.py"
LINEAGE = "engine/causal_lineage/reads.py"
OFFLINE = [
    # the table
    ("pair: a stale run needs a new plan", PAIRS, '*(("new_plan",) if stale else ())', "*()"),
    (
        "pair: containment first",
        PAIRS,
        'Pair("normal", "undecided", ("containment",))',
        'Pair("normal", "undecided")',
    ),
    ("pair: settled", PAIRS, '("containment", "impact", "settled")', '("containment", "impact")'),
    (
        "pair: a cancellation loses nothing",
        PAIRS,
        'needs = ("next_action", "nothing_lost")',
        'needs = ("next_action",)',
    ),
    (
        "pair: an accepted group",
        PAIRS,
        '("ready", "committed"): Pair("normal", "undecided", ("accepted_group",))',
        '("ready", "committed"): Pair("normal", "undecided")',
    ),
    # the containment
    (
        "hold: what is not clear",
        HOLD,
        "as_stored(node) not in self.clear or",
        "as_stored(node) in self.held or",
    ),
    ("hold: a closed domain", HOLD, " or domain in self.closed_domains", ""),
    ("hold: a bound makes it coarse", HOLD, "len(plan.held) + len(clear) > NODES_MAX or ", ""),
    (
        "hold: every member",
        HOLD,
        'set(body) != _MEMBERS or body["contract_type"] != CONTAINMENT_KIND',
        "False",
    ),
    (
        "hold: the trigger's own containment",
        HOLD,
        "word in _WORDS and word == stated and",
        "word in _WORDS and",
    ),
    (
        "hold: nothing both held and clear",
        HOLD,
        "            and not found.clear & (found.held | frozenset(found.roots))\n",
        "",
    ),
    ("hold: flags are flags", HOLD, " and all(type(f) is bool for f in flags)", ""),
    # the actions
    ("act: evidence", OBL, '        return _WHY["evidence"]\n', "        pass\n"),
    ("act: a next action", OBL, '        return _WHY["next"]\n', "        pass\n"),
    ("act: a basis", OBL, '        return _WHY["basis"]\n', "        pass\n"),
    ("act: an end", OBL, '        return _WHY["end"]\n', "        pass\n"),
    ("act: a controlled copy", OBL, '        return _WHY["control"]\n', "        pass\n"),
    (
        "act: the bound before the schema",
        OBL,
        'require(isinstance(listed, list) and len(listed) <= EVIDENCE_MAX, "action_too_large",\n                "invalid", member)  # fmt: skip',
        "pass",
    ),
    (
        "plan: every layer",
        OBL,
        'require(not missing, "layer_without_action", "invalid", ", ".join(missing))',
        "pass",
    ),
    (
        "plan: no action twice",
        OBL,
        'require(len(actions) == len(listed), "action_repeated", "invalid", "obligations")',
        "pass",
    ),
    (
        "plan: its count",
        OBL,
        'require(plan["required_effect_count"] == len(actions), "effect_count_differs", "invalid",\n            "/required_effect_count")  # fmt: skip',
        "pass",
    ),
    (
        "plan: claims no work",
        OBL,
        'require(not claimed, "plan_claims_work", "invalid", str(claimed[:3]))',
        "pass",
    ),
    (
        "plan: its bound",
        OBL,
        'require(len(listed) <= ACTIONS_MAX, "plan_too_large", "invalid", "obligations")',
        "pass",
    ),
    (
        "carry: an action dropped",
        OBL,
        'require(not lost, "action_dropped_by_plan", "conflict", str(lost[:3]))',
        "pass",
    ),
    (
        "carry: a target dropped",
        OBL,
        'require(_within(old["target_refs"], new["target_refs"]), "action_dropped_by_plan",\n                "conflict", str(key))  # fmt: skip',
        "pass",
    ),
    ("carry: a wider duty opens again", OBL, "        if same:\n", "        if True:\n"),
    ("carry: the evidence stays", OBL, 'evidence = [*old["evidence_refs"]]', "evidence = []"),
    # the plan
    (
        "plan: its own containment",
        PLANS,
        'require(reference(plan["affected_scope_ref"]) == held_ref, "plan_containment_differs",\n            "invalid", "/affected_scope_ref")  # fmt: skip',
        "pass",
    ),
    (
        "plan: its cause",
        PLANS,
        'require(plan["cause"] == cause, "plan_cause_differs", "invalid", "/cause")',
        "pass",
    ),
    (
        "plan: nothing changed",
        PLANS,
        'require(cause is not None, "nothing_to_repair", "invalid", held.trigger)',
        "pass",
    ),
    (
        "plan: its base",
        PLANS,
        'require(base == held.base or (held.whole and not held.base), "plan_base_differs", "invalid",\n            "/base_snapshot")  # fmt: skip',
        "pass",
    ),
    (
        "plan: its impact",
        PLANS,
        'require(held.impact_complete or not plan["impact_complete"], "impact_overstated", "invalid",\n            "/impact_complete")  # fmt: skip',
        "pass",
    ),
    (
        "plan: each layer over the whole scope",
        PLANS,
        'require(not bare, "layer_scope_uncovered", "invalid", ", ".join(bare))',
        "pass",
    ),
    (
        "plan: sealed",
        PLANS,
        "ref.kind == kind and digest_of(record) == ref.digest",
        "ref.kind == kind",
    ),
    # the steps
    (
        "step: a member elsewhere",
        STEPS,
        'require(not misplaced, "step_member_misplaced", "invalid", f"{member}: {step.to_state}")',
        "pass",
    ),
    (
        "step: the change under its own member",
        STEPS,
        'require(ref.kind != CHANGE_KIND, "evidence_malformed", "invalid", "name the change itself")',
        "pass",
    ),
    ("step: some evidence", STEPS, "1 <= len(value) <= STATED_MAX", "len(value) <= STATED_MAX"),
    (
        "step: a next action",
        STEPS,
        'require(note(step.next_action) is not None or step.to_state not in INTERRUPTED,\n            "next_action_missing", "invalid", step.to_state)  # fmt: skip',
        "note(step.next_action)",
    ),
    (
        "step: a revision",
        STEPS,
        "type(step.expected) is int and step.expected >= 0",
        "step.expected >= 0",
    ),
    # the runner
    (
        "run: an idle connection",
        RUNNER,
        'require(idle, "connection_busy", "unavailable", "the connection is not idle")',
        "pass",
    ),
    (
        "run: a lost answer is not sent again",
        RUNNER,
        'raise RepairOutcomeUnknown("the COMMIT did not answer: the effect was not looked up") \\\n                from error  # fmt: skip',
        "continue",
    ),
    (
        "run: a lost connection is no refusal",
        RUNNER,
        "error.sqlstate is not None and not isinstance(error, psycopg.OperationalError)",
        "True",
    ),
    # the landed owners
    ("f6: the tenant's barrier", ADAPT, " or found.tenant_id != tenant_id", ""),
    ("f6: exactly this barrier", ADAPT, "stands != ref or ", ""),
    ("f6: at serve", ADAPT, ' or FRONTING_GATE not in found.record["enforcement_gates"]', ""),
    (
        "f6: every node named",
        ADAPT,
        "return CurrentBarrier(ref) if nodes <= named else None",
        "return CurrentBarrier(ref)",
    ),
    ("f6: a part for the whole", ADAPT, " or held.whole or held.scopes", ""),
    (
        "f6: exactly this run",
        ADAPT,
        "return run if stands.to_json() == dict(named) else None",
        "return run",
    ),
    (
        "f6: behind this barrier",
        ADAPT,
        'if run.record["barrier_ref"]["id"] != barrier.id:',
        "if False:",
    ),
    (
        "f6: the targets worked on",
        ADAPT,
        "        if not asked <= worked:\n            return None\n",
        "",
    ),
    (
        "f6: kept though to be deleted",
        ADAPT,
        '        if kept and "delete" in run.record["directive"]["actions"]:\n',
        "        if False:\n",
    ),
    (
        "graph: what is clear",
        ADAPT,
        "found.complete and not (found.held & held.clear)",
        "found.complete",
    ),
    (
        "graph: complete",
        ADAPT,
        "found.complete and not (found.held & held.clear)",
        "not (found.held & held.clear)",
    ),
    # the release
    (
        "use: what is held",
        USES,
        "return every([*verdicts, self._free(node)]) if verdicts else None",
        "return every(verdicts) if verdicts else None",
    ),
    (
        "use: an owner that does not say",
        USES,
        "blocked = None if held is None else held.blocks(node)",
        "blocked = False if held is None else held.blocks(node)",
    ),
    (
        "use: a truth value",
        USES,
        "return not blocked if type(blocked) is bool else None",
        "return not blocked",
    ),
    (
        "questions: the node",
        QUESTIONS,
        "node = (ASSERTION, row.identity.assertion_id, row.identity.version)",
        'node = ("Question", row.identity.assertion_id, row.identity.version)',
    ),
    # the writer, over rows in memory
    (
        "w: current authority",
        WRITER,
        "            authority = _authority(conn, actor)\n            run = _locked(conn, actor, step.run_id)\n",
        "            authority = EffectAuthority(actor.job_id, actor.fence, '', '', 3)\n            run = _locked(conn, actor, step.run_id)\n",
    ),
    (
        "w: the revision",
        WRITER,
        'require(run.revision == step.expected, "repair_revision_stale", "stale",\n                    f"the run is at revision {run.revision}")  # fmt: skip\n            coming',
        "coming",
    ),
    (
        "w: the root",
        WRITER,
        'require(own, "repair_root_differs", "forbidden", "the job is of another budget root")',
        "pass",
    ),
    (
        "w: a reserved effect",
        WRITER,
        'require(same, "effect_conflict", "conflict", asked.effect_key)',
        "pass",
    ),
    (
        "w: a decided run goes on",
        WRITER,
        'require(pair.phase != "undecided", "decided_repair_goes_on", "conflict", decided)',
        "pass",
    ),
    (
        "w: an accepted change is recorded",
        WRITER,
        'require(not accepted, "change_was_accepted", "conflict",\n                "record the accepted group: nothing is accepted twice")  # fmt: skip',
        "pass",
    ),
    (
        "w: the change was named",
        WRITER,
        'require(step.change.to_json() in named, "change_not_named", "conflict",\n                    "the run was never ready with it")  # fmt: skip',
        "pass",
    ),
    (
        "w: a control receipt settles no meaning",
        WRITER,
        'plan.held.trigger is not None and plan.body["cause"] in CONTROL_CAUSES',
        "plan.held.trigger is not None",
    ),
    (
        "w: nor a change nobody could tell",
        WRITER,
        'plan.held.trigger is not None and plan.body["cause"] in CONTROL_CAUSES',
        'plan.body["cause"] in CONTROL_CAUSES',
    ),
    (
        "w: this repair's comparison",
        WRITER,
        'require((same.ref, same.effect_key, same.plan) == (ref, run.effect_key, run.plan_ref),\n                "receipt_is_anothers", "conflict", ref.id)  # fmt: skip',
        "pass",
    ),
    (
        "w: an equal comparison",
        WRITER,
        'require(same.equal is True, "comparison_differs", "conflict", "something would change")',
        "pass",
    ),
    (
        "w: a barrier",
        WRITER,
        'raise refuse("barrier_missing", "conflict", "containment comes before planning")',
        "return",
    ),
    (
        "w: another barrier",
        WRITER,
        'require(found.ref == ref, "barrier_not_current", "unavailable", "another barrier stands")',
        "pass",
    ),
    (
        "w: the plan's own impact",
        WRITER,
        'require(plan.body["impact_complete"] is True, "impact_incomplete", "conflict",\n                "the plan itself says so")  # fmt: skip',
        "pass",
    ),
    (
        "w: the owner's impact",
        WRITER,
        'require(complete is True, "impact_incomplete", "conflict", "its owner says so")',
        "pass",
    ),
    (
        "w: the layer's owner",
        WRITER,
        'require(found.state == action["state"], "layer_says_otherwise", "conflict", where)',
        "pass",
    ),
    (
        "w: a recipient reached",
        WRITER,
        'require(reached or found.by in ("notice", "repair"), "recipient_not_reached", "conflict",\n                where)  # fmt: skip',
        "pass",
    ),
    (
        "w: nothing owed",
        WRITER,
        'require(not owed, "obligations_open", "conflict",\n                f"{len(owed)}: " + ", ".join(f"{la} {name}" for la, name in owed[:3]))  # fmt: skip',
        "pass",
    ),
    (
        "w: asked again at the end",
        WRITER,
        '        for action in coming.actions.values():\n            self._confirm(conn, actor, coming.body["barrier_ref"], action)\n',
        "",
    ),
    (
        "w: outboxes done",
        WRITER,
        'require(not owed, "outbox_owed", "conflict", f"{len(owed)} not done")',
        "pass",
    ),
    (
        "w: a newer version",
        WRITER,
        'require(new.ref.id == old.ref.id and counted and int(versions[0]) < int(versions[1]),\n                "plan_version_not_newer", "conflict", new.ref.id)  # fmt: skip',
        "pass",
    ),
    (
        "w: the same change",
        WRITER,
        'require(same and new.held.trigger == old.held.trigger, "plan_trigger_differs", "conflict",\n                "another change is another repair")  # fmt: skip',
        "pass",
    ),
    (
        "w: a new effect",
        WRITER,
        'require(key != run.effect_key and reserved is None, "effect_conflict", "conflict", key)',
        "pass",
    ),
    ("w: letting go is proven", WRITER, "        if looser:\n", "        if False:\n"),
    (
        "w: a cancellation owes nothing",
        WRITER,
        'require(not owed and not plan.held.effective, "repair_still_owed", "conflict",\n                    "name the run that takes over")  # fmt: skip',
        "pass",
    ),
    (
        "w: a fit replacement",
        WRITER,
        'require(stands and same and holds, "replacement_unfit", "conflict", other.run_id)',
        "pass",
    ),
    (
        "w: ready to be accepted",
        WRITER,
        'require(ready, "repair_not_ready", "stale", f"{run.state} at revision {run.revision}")',
        "pass",
    ),
    (
        "w: a dead action",
        WRITER,
        'require(held["state"] == update.was, "action_state_stale", "stale", held["state"])',
        "pass",
    ),
    (
        "w: settled by its owner",
        WRITER,
        '            if new["state"] in SETTLED:\n',
        "            if False:\n",
    ),
    ("rows: columns and body agree", ROWS, "stated != held or ", ""),
    ("rows: a transition and its artifact", ROWS, "body == kept and ", ""),
    (
        "rows: the group is this change's",
        ROWS,
        'require(row[1] == change.digest, "change_is_another", "conflict", change.id)',
        "pass",
    ),
    (
        "holds: too many",
        HELD,
        "            return Held((), whole=True)\n",
        "            found = found[:HOLDS_MAX]\n",
    ),
    (
        "reads: the policy epoch",
        READS,
        'require(epoch == context.policy_epoch, "policy_epoch_changed", "stale", context.scope_id)',
        "pass",
    ),
    (
        "w: this repair's control receipt",
        WRITER,
        'require(of == (ref, run.effect_key, barrier), "receipt_is_anothers", "conflict", ref.id)',
        "pass",
    ),
    (
        "w: a control receipt of exactly this barrier",
        WRITER,
        "of = (found.ref, found.effect_key, found.barrier.to_json())",
        'of = (found.ref, found.effect_key, {**barrier, "id": found.barrier.id})',
    ),
    (
        "holds: a run is over by its row and its body",
        HELD,
        " OR r.body ->> 'state' IS DISTINCT FROM r.state) LIMIT",
        ") LIMIT",
    ),
    (
        "holds: a record that cannot be believed",
        HELD,
        '        raise ValueError("a containment record differs from its reference")\n',
        "        pass\n",
    ),
    # repair round 1: the guards of its items, and of the mutants that survived the first round
    (
        "end: the impact now",
        WRITER,
        "                self._require_nothing_new(conn, actor, plan, always=meaning)\n",
        "                pass\n",
    ),
    (
        "end: only a containment that holds nothing",
        WRITER,
        "        if not plan.held.effective and not always:\n            return\n",
        "        if (not plan.held.effective or plan.held.whole) and not always:\n            return\n",
    ),
    (
        "end: no_change rests on its impact",
        WRITER,
        'decided in ("semantic_commit", "no_change")',
        'decided in ("semantic_commit",)',
    ),
    (
        "end: the plan's own word",
        WRITER,
        'require(plan.body["impact_complete"] is True, "impact_incomplete", "conflict",\n                "the plan itself does not say what it reaches")  # fmt: skip',
        "pass",
    ),
    (
        "end: its owner's word",
        WRITER,
        'require(found.complete, "impact_incomplete", "conflict", "its owner says so now")',
        "pass",
    ),
    (
        "end: nothing new",
        WRITER,
        'require(not new, "impact_grew", "conflict", f"{len(new)} that the plan does not hold")',
        "pass",
    ),
    (
        "end: held by scope",
        WRITER,
        "if n not in named and scope not in held.scopes]",
        "if n not in named]",
    ),
    (
        "end: the scopes stay as they are",
        WRITER,
        "                rows.hold_scopes(conn, actor.context.tenant_id)\n",
        "                pass\n",
    ),
    (
        "impact: everything held and a meaning changed",
        WRITER,
        "if plan.held.whole and not always:",
        "if plan.held.whole:",
    ),
    (
        "change: accepted before",
        WRITER,
        'require(not accepted, "change_already_accepted", "conflict", change.id)',
        "pass",
    ),
    (
        "change: of another run",
        WRITER,
        'require(not theirs, "change_is_anothers", "conflict", "another run named it")',
        "pass",
    ),
    (
        "change: a group of another run",
        WRITER,
        'require(not theirs, "group_is_anothers", "conflict", "another run has recorded it")',
        "pass",
    ),
    (
        "change: accepted with this content",
        ROWS,
        '        " AND g.fingerprint = n.fingerprint WHERE',
        '        " WHERE',
    ),
    ("change: the one that was recorded", WRITER, ' and (one["id"], one["digest"]) == content', ""),
    (
        "change: outstanding",
        WRITER,
        'require(not outstanding, "change_outstanding", "conflict", "the run is ready with a change")',
        "pass",
    ),
    (
        "change: ready to be accepted with exactly it",
        WRITER,
        'run.state == "ready" and run.last.evidence[0] == change.to_json()',
        'run.state == "ready"',
    ),
    (
        "group: the same as recorded",
        WRITER,
        "require(same and owned and kept.group_id == run.group_id,",
        "require(True,",
    ),
    (
        "restoration: no control receipt",
        WRITER,
        'require(plan.body["cause"] != RESTORATION, "restoration_names_no_barrier", "conflict",\n                    "a control-only completion is of a barrier")  # fmt: skip',
        "pass",
    ),
    (
        "replan: a closed domain let go",
        WRITER,
        "            or bool(old.held.closed_domains - new.held.closed_domains)\n",
        "",
    ),
    (
        "replan: the checkpoint of another plan",
        WRITER,
        'None if new is not None else body["frontier_ref"]',
        'body["frontier_ref"]',
    ),
    (
        "step: the checkpoint stays",
        WRITER,
        'None if new is not None else body["frontier_ref"]',
        "None",
    ),
    (
        "step: one attempt more",
        WRITER,
        'body["attempt"] = 1 if new is not None else body["attempt"] + 1',
        "pass",
    ),
    (
        "step: an end has room",
        WRITER,
        'require(has_room(run.revision + 1, step.to_state), "repair_history_full", "conflict",\n                run.run_id)  # fmt: skip',
        "pass",
    ),
    (
        "step: a decided run has room",
        PAIRS,
        "        (s for s in INTERRUPTED if s not in TERMINAL), 2)",
        "        (s for s in INTERRUPTED if s not in TERMINAL), 1)",
    ),
    (
        "step: room behind any other state",
        PAIRS,
        "_STILL.get(to_state, 3)",
        "_STILL.get(to_state, 1)",
    ),
    (
        "heir: a closed domain let go",
        WRITER,
        "            and plan.held.closed_domains <= theirs.held.closed_domains\n",
        "",
    ),
    (
        "heir: contained",
        WRITER,
        'other.state not in TERMINAL and other.body["containment"] != "pending"',
        "other.state not in TERMINAL",
    ),
    (
        "heir: not over",
        WRITER,
        'other.state not in TERMINAL and other.body["containment"] != "pending"',
        'other.body["containment"] != "pending"',
    ),
    ("heir: the same trigger", WRITER, "theirs.held.trigger == plan.held.trigger and all(", "all("),
    (
        "heir: another job",
        WRITER,
        'require(other.job_id != run.job_id, "replacement_unfit", "conflict", "the same job")',
        "pass",
    ),
    (
        "heir: every action",
        WRITER,
        'require(lacks is None, "replacement_unfit", "conflict", str(lacks))',
        "pass",
    ),
    (
        "heir: an owed action stays owed",
        OBL,
        '            return "it calls an owed action not applicable"\n',
        "            continue\n",
    ),
    (
        "heir: the evidence of a failure",
        OBL,
        '            return "it drops the evidence of an owed action"\n',
        "            continue\n",
    ),
    (
        "heir: not the run itself",
        WRITER,
        'require(named != run.run_id, "replacement_unfit", "invalid", "the run itself")',
        "pass",
    ),
    (
        "act: the run's row is written too",
        WRITER,
        "            rows.touch_run(conn, run.run_id, run.revision)\n",
        "",
    ),
    (
        "effect: what became of the superseded one",
        WRITER,
        '            rows.end_effect(conn, root, run.effect_key, "superseded", shown, now)\n',
        "            pass\n",
    ),
    (
        "effect: what became of the last one",
        WRITER,
        '            rows.end_effect(conn, root, body["effect_key"], body["state"], of, now)\n',
        "            pass\n",
    ),
    (
        "effect: a completion's own receipt",
        WRITER,
        'of = body["completion_receipt_ref"] if body["state"] == "completed" else shown',
        "of = shown",
    ),
    (
        "request: room for its last transition",
        STEPS,
        '    identifier("run_id", transition_id(run_id, HISTORY_MAX - 1))\n',
        "",
    ),
    (
        "request: its owner and next action",
        STEPS,
        'said = {"owner": asked.owner, "next_action": asked.next_action}',
        "said = {}",
    ),
    (
        "step: a change is under its own member",
        STEPS,
        '        require(ref is None or ref.kind != CHANGE_KIND, "reference_malformed", "invalid")\n',
        "        pass\n",
    ),
    (
        "replay: the actor",
        STEPS,
        '(last.to_state, last.body["actor_ref"]) == (step.to_state, actor_ref)',
        "last.to_state == step.to_state",
    ),
    (
        "replay: the replan's key",
        STEPS,
        "        and (step.replan is None or step.replan.effect_key == run.effect_key)\n",
        "",
    ),
    ("replay: what it rested on", STEPS, "        and recorded == [*own, *evidence]\n", ""),
    ("rows: a gap in the history", ROWS, "if one.revision != n or stated != prior:", "if False:"),
    (
        "rows: the receipt and its column",
        ROWS,
        'if decided is None or stated != (receipt if decided == "control_only" else None):',
        "if decided is None:",
    ),
    (
        "rows: how it was completed",
        ROWS,
        'if body["completion_kind"] not in (None, decided):',
        "if False:",
    ),
    (
        "rows: the actions are the plan's",
        WRITER,
        'require(declared, "repair_rows_differ", "unavailable", "actions and plan")',
        "pass",
    ),
    ("holds: the row and the body of a run", HELD, "    if state != stated:\n", "    if False:\n"),
    ("holds: the plan of the run", HELD, 'ref == exact == plan["artifact"] and ', ""),
    ("holds: the digest of the plan", HELD, " and plan_digest == digest_of(plan)", ""),
    ("holds: more than can be read", HELD, "return self.whole or any(", "return any("),
    ("plan: bounded before it is copied", PLANS, "    _bounded(new)\n", ""),
    (
        "plan: bounded before it is judged",
        PLANS,
        '        require(fits, "repair_record_too_large", "invalid", kind)\n',
        "        pass\n",
    ),
    (
        "hold: a base names a scope once",
        HOLD,
        '            and len(base) == len(body["base"])\n',
        "",
    ),
    (
        "hold: a node of a held scope is not clear",
        HOLD,
        "if not plan.blocks(n)]",
        "if n not in plan.held]",
    ),
    (
        "run: a transaction that is still its own",
        RUNNER,
        'require(not left, "transaction_left", "invalid", "the work ended or aborted it")',
        "pass",
    ),
    ("ports: exactly the asked type", PORTS, "if type(found) is not kind:", "if found is None:"),
    (
        "ports: every member",
        PORTS,
        'raise refuse(code, "unavailable", "its owner\'s answer is not whole")',
        "pass",
    ),
    ("ports: a lost transaction is no answer", PORTS, "    except RETRIED:\n        raise\n", ""),
    (
        "pair: a resume asks for the barrier again",
        PAIRS,
        '"resume_targets", "decided", ("containment",),',
        '"resume_targets", "decided", (),',
    ),
    (
        "pair: stale is no word of a decided run",
        PAIRS,
        '("blocked_authority", "blocked_evidence", "deferred_budget", "failed"):',
        '("blocked_authority", "blocked_evidence", "deferred_budget", "failed", "stale"):',
    ),
    ("f6: an effective barrier", ADAPT, "not found.effective or ", ""),
    ("f6: the roots are covered too", ADAPT, "(*held.held, *held.roots)", "(*held.held,)"),
    (
        "f6: the run's tenant",
        ADAPT,
        'if run.record["impact_scope"]["tenant_id"] != tenant_id:',
        "if False:",
    ),
    (
        "f6: the run's own impact",
        ADAPT,
        'if run.record["impact_state"] != IMPACT_COMPLETE:',
        "if False:",
    ),
    ("f6: an action without a target", ADAPT, ' or not action["target_refs"]', ""),
    (
        "f6: two runs that differ",
        ADAPT,
        "return found.pop() if len(found) == 1 else None",
        "return found.pop() if found else None",
    ),
    (
        "f6: every recipient duty",
        ADAPT,
        'set(duties) == {"fulfilled_to_defined_extent"}',
        '"fulfilled_to_defined_extent" in duties',
    ),
    (
        "graph: a base and its roots",
        ADAPT,
        "if not held.base or not held.roots:",
        "if not held.roots:",
    ),
    (
        "graph: now is not the base",
        ADAPT,
        "graph = self.graph.graph(conn, tenant_id, held.roots)",
        "graph = self.graph.graph(conn, tenant_id, held.roots, dict(held.base))",
    ),
    (
        "graph: complete now",
        ADAPT,
        "return CurrentImpact(found.complete, reached)",
        "return CurrentImpact(True, reached)",
    ),
    (
        "lineage: its own node",
        LINEAGE,
        "row.use, [row.scope_id], node_of(row.identity)",
        'row.use, [row.scope_id], ("Assertion", row.identity.assertion_id, row.identity.version)',
    ),
    (
        "questions: an attachment's own node",
        QUESTIONS,
        "node = (attached.ref.kind, attached.ref.id, attached.ref.version)",
        "node = (ASSERTION, attached.assertion.assertion_id, attached.assertion.version)",
    ),
    (
        "kept: a node that no graph has",
        KEPT,
        'node = (RUN_NODE, record.result_digest, "1")',
        'node = ("AssertionVersion", record.result_digest, "1")',
    ),
]
PG = [
    (
        "rows: the tenant and the scope",
        ROWS,
        " WHERE j.tenant_id = %s AND j.scope_id = %s AND r.plan_scope = %s",
        " WHERE (j.tenant_id, j.scope_id, r.plan_scope) IS DISTINCT FROM (%s::text, %s::text, %s::text)",
    ),
    ("rows: by bytes", ROWS, ' ORDER BY r.run_id COLLATE "C"\'', " ORDER BY r.run_id'"),
    ("holds: the tenant", HELD, "WHERE j.tenant_id = %s", "WHERE %s::text IS NOT NULL"),
    (
        "rows: a change named by another run",
        ROWS,
        " AND t.evidence_refs -> 0 ->> 'id' = %s\"",
        " AND t.evidence_refs -> 0 ->> 'id' <> %s\"",
    ),
    ("rows: the scopes of a completion are kept", ROWS, " FOR SHARE OF c'", "'"),
    (
        "act: a completion waits for it",
        WRITER,
        "            rows.touch_run(conn, run.run_id, run.revision)\n",
        "",
    ),
    (
        "run: a swallowed error",
        RUNNER,
        'require(not left, "transaction_left", "invalid", "the work ended or aborted it")',
        "pass",
    ),
]


def run(command: list[str], copy: pathlib.Path, layer: str) -> int:
    marked = ["-m", "not pg"] if layer == "offline" else ["-m", "pg"]
    return subprocess.run([*command, "-x", *marked, TESTS], cwd=copy).returncode


def main() -> int:
    copy, layer, command = pathlib.Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3:]
    if (copy / ".git").exists():
        raise SystemExit("a throwaway copy, never a checkout")
    layer, _, which = layer.partition(":")
    mutants = {"offline": OFFLINE, "pg": PG}[layer]
    chosen = range(len(mutants))
    if "," in which:
        chosen = [int(n) for n in which.split(",") if n]
    elif which:
        chosen = range(int(which), len(mutants))
    for name, path, old, _ in mutants:  # every text is there exactly as named, before any run
        if (copy / path).read_text(encoding="utf-8").count(old) < 1:
            raise SystemExit(f"not found: {name}")
    if run(command, copy, layer) != 0:
        raise SystemExit("the unchanged code does not pass, or the run was refused")
    survived = []
    for n in chosen:
        name, path, old, new = mutants[n]
        target = copy / path
        source = target.read_text(encoding="utf-8")
        try:
            target.write_text(source.replace(old, new, 1), encoding="utf-8")
            code = run(command, copy, layer)
        finally:
            target.write_text(source, encoding="utf-8")
        if code in (75, 76, 99):
            raise SystemExit(f"refused at {n} ({name}): exit {code}")
        print(f"{'killed' if code == 1 else f'EXIT {code}'}  {n} {name}", flush=True)
        if code != 1:
            survived.append(name)
    print(f"{len(chosen) - len(survived)} of {len(chosen)} killed; not killed: {survived}")
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
