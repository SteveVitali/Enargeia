"""One guard removed at a time, run on a ``git archive`` copy only, never on a checkout.

    python3 mutants.py <checkout or copy> check
    python3 mutants.py <copy> offline|pg[:<number>[,<number>...]] <runner> [argument ...]

``check`` runs nothing: it says whether each mutant still finds its guard exactly once.
``<runner> [argument ...]`` runs pytest over the paths appended to it, in the copy. The unchanged
code must pass first. A run that the runner refuses (75, 76, 99) is no result and stops the script;
``offline:12`` goes on from mutant 12, ``offline:3,7`` (or ``3,``) runs those alone. Exit 1 when a
mutant survives. ``pg`` needs a database: the runner decides.
"""

from __future__ import annotations

import ast
import pathlib
import subprocess
import sys

LIB, WEB = "engine/repair_runs/", "engine/workbench/"
ACTING, ROWS = LIB + "acting.py", LIB + "rows.py"
WRITER, PLANS, DUTIES = LIB + "writer.py", LIB + "plans.py", LIB + "obligations.py"
OWN = WEB + "repairs/"
OWNER, STORE, SHOWN = OWN + "owner.py", OWN + "store.py", OWN + "projection.py"
HELD, COMMITS = WEB + "held_records.py", WEB + "commits/owner.py"
HANDLES, BATCHES = WEB + "native_handles/owner.py", WEB + "native_acceptance/owner.py"
INTAKE = WEB + "semantic_intake/owner.py"
REPAIRS = ("tests/engine/workbench/repairs", "tests/engine/repair_runs")
READERS = (
    "tests/engine/workbench/test_held_records.py",
    "tests/engine/workbench/commits",
    "tests/engine/workbench/native_handles",
    "tests/engine/workbench/native_acceptance",
    "tests/engine/semantic_intake/test_native_batch_ready_pg.py",
)
T = (*REPAIRS, *READERS, "tests/engine/execution/test_disabled_kernel.py")

OFFLINE = [
    # who acts
    ("act: another tenant's command", ACTING, '        raise refuse("tenant_required", "forbidden", "the command is of another tenant")\n', "        pass\n"),
    ("act: the same command again", ACTING, "    if before is not None:\n", "    if False:\n"),
    ("act: the same command after its root ended", ACTING, "    before = _done_before(conn, context, command)\n", "    root = root_standing(conn, context, command.root_id)\n    if root is None or root.over:\n        raise refuse('repair_root_over', 'conflict', '')\n    before = _done_before(conn, context, command)\n"),
    ("act: what was done is told under lost control", ACTING, "        return None\n    require_current(conn, context)\n", "        return None\n"),
    ("act: a job that did not end well", ACTING, '        raise refuse("repair_job_unfinished", "unavailable", ended)\n', "        pass\n"),
    ("act: no such root", ACTING, '        raise refuse("repair_root_absent", "absent", "no such budget root of the scope")\n', "        return\n"),
    ("act: a root that is over", ACTING, '        raise refuse("repair_root_over", "conflict", "no job can act under it any more")\n', "        pass\n"),
    ("act: limits that expired", ACTING, "min(held.limits.expires_at, held.wall_ends_at, job.deadline)", "max(held.wall_ends_at, job.deadline) if held.limits.expires_at <= now else min(held.wall_ends_at, job.deadline)"),
    ("act: wall time that ran out", ACTING, "min(held.limits.expires_at, held.wall_ends_at, job.deadline)", "min(held.limits.expires_at, job.deadline)"),
    ("act: a deadline that passed", ACTING, "min(held.limits.expires_at, held.wall_ends_at, job.deadline)", "min(held.limits.expires_at, held.wall_ends_at)"),
    ("act: a root being cancelled, not over yet", ACTING, " or job.cancellation.cancelled or ", " or "),
    ("act: a root that pays no more is no root that is over", ACTING, "not over and not _pays(held, now)", "False"),
    ("act: who asked", ACTING, '"actor_ref": self.actor_ref,\n', "\n"),
    ("act: under which root", ACTING, '"root_id": self.root_id, "said"', '"said"'),
    ("act: one lease for each run", ACTING, 'lease_key=scoped_ref("repair-run", command.tenant_id, command.run_id)', "lease_key=command.job_id"),
    ("act: no longer than its root", ACTING, "deadline_at=min(limits.expires_at, root.job.deadline)", "deadline_at=limits.expires_at"),
    # what was asked
    ("ask: a grant of no tenant", OWNER, '        raise CommandRefusal("forbidden", 403, "platform_scope_required")\n', '        return "nobody"\n'),
    ("ask: a reference that is not exact", OWNER, '        raise refused("invalid_semantics", 422, "reference_not_exact")\n', '        return VersionRef(ref.kind, ref.id, ref.version or "1", ref.digest or "a" * 64)\n'),
    ("ask: two of one kind", OWNER, "    if len(of_kind) > 1:\n", "    if False:\n"),
    ("ask: a checkpoint that nothing uses", OWNER, "    if asked.checkpoint_ref is not None:\n", "    if False:\n"),
    ("ask: a NUL", OWNER, '        raise refused("invalid_request", 400, "nul_character")\n', "        return\n"),
    ("ask: another target than the path's", OWNER, '        raise refused("invalid_semantics", 422, "target_differs")\n', "        pass\n"),
    ("ask: an older revision", OWNER, '        raise refused("stale_version", 412, "repair_head_differs")\n', "        pass\n"),
    ("ask: a plan under another root", OWNER, '        if not isinstance(bound, Mapping) or bound.get("id") != root:\n', "        if False:\n"),
    ("ask: the authority that was named is part of what was said", OWNER, '        "authority": [ref.wire() for ref in context.guard.authority_refs],\n', ""),
    ("ask: policy records that were replaced", OWNER, "                first=lambda: self.store.require_standing(conn, self.standing),\n", ""),
    ("ask: what is asked of a new command", ACTING, "    before = _done_before(conn, context, command)\n", "    if first is not None:\n        first()\n    before = _done_before(conn, context, command)\n"),
    ("ask: who asked for it first is named", OWNER, '            if refusal.guard == "effect_conflict":\n', "            if False:\n"),
    ("plan: another record than the one that was named", OWNER, '        if not isinstance(record, Mapping) or record.get("artifact") != ref.to_json():\n', "        if False:\n"),
    ("plan: a planner that raises", OWNER, "        found = answered(None if planner is None else lambda: ask(planner), kind, code)\n", "        found: Any = None if planner is None else ask(planner)\n"),
    # what each command may do
    ("pause: there is none", OWNER, '        """``res_c09_5``: refused. Nobody is admitted to one either (``target_head``)."""\n        raise', "        return None\n        raise"),
    ("pause: nobody is admitted to one", OWNER, "            if operation_id == PAUSE:\n", "            if False:\n"),
    ("resume: a repair at work", OWNER, '                raise refused("conflict", 409, "repair_not_interrupted")\n', "                pass\n"),
    ("resume: a decided one goes on", OWNER, 'to = "contained" if run.decided is None else "propagating"', 'to = "contained"'),
    ("cancel: who takes over as it was seen", OWNER, '                    raise refused("stale_version", 412, "replacement_head_differs")\n', "                    pass\n"),
    ("dispose: what is settled", OWNER, '            if held["state"] in SETTLED:\n', "            if False:\n"),
    ("dispose: who is no member", OWNER, "            if not self.store.is_member(conn, asked.owner_id, tenant):\n", "            if False:\n"),
    ("dispose: a time that has passed", OWNER, "            if asked.next_due_at <= invocation.now:\n", "            if False:\n"),
    ("dispose: a time that has passed since", OWNER, "        def step(conn: Connection, actor: Actor, evidence: list[Any]) -> tuple[None, str]:\n", "        if asked.next_due_at <= invocation.now:\n            raise refused(\"invalid_semantics\", 422, \"next_due_at_past\")\n\n        def step(conn: Connection, actor: Actor, evidence: list[Any]) -> tuple[None, str]:\n"),
    ("dispose: children", OWNER, "        if asked.remaining_children:\n", "        if False:\n"),
    ("dispose: what was evidence", OWNER, '"evidence_refs": kept + [one for one in evidence if one not in kept]', '"evidence_refs": list(evidence)'),
    ("dispose: what runs is running", OWNER, '    if state == "pending" and held["state"] == "running":\n', "    if False:\n"),
    ("dispose: who asked is no evidence of it", OWNER, "lambda actor: step(conn, actor, evidence)", "lambda actor: step(conn, actor, [*evidence, command.ref.to_json()])"),
    # what a command says that it did
    ("told: the step of this command", OWNER, "            return run, run_ref(run), _transition(conn, context, run, done.result_ref)\n", '            return run, run_ref(run), exact(run.last.body["artifact"])\n'),
    ("told: the obligation as it left it", OWNER, '            result = Ref(D202.uri, "RepairObligation", identifier, version, digest)\n', "            result = obligation_ref(identifier, detail.run, detail.actions[key])\n"),
    # what is told
    ("told: a record that disagrees", OWNER, "                said.add(RUN_UNREAD)\n", ""),
    ("told: an obligation that contradicts itself", OWNER, "            said.add(OBLIGATION_UNREAD)\n", "            pass\n"),
    ("told: another run's obligation", OWNER, "if i == only and run_id in (None, name[0])", "if i == only"),
    ("told: a history that is not kept", OWNER, 'rows, [PRESENT_ONLY], "RepairObligationHistory"', 'rows, [], "RepairObligationHistory"'),
    ("told: a query that no read has", OWNER, '                raise CommandRefusal("invalid_request", 400, "query_parameters")\n', "                pass\n"),
    ("told: an epoch that is past", OWNER, "    if again.policy_epoch != grant.policy_epoch:", "    if False:"),
    ("ask: a step names its command", OWNER, "step(conn, actor, [_command(invocation, run_id, said).ref.to_json(), *evidence])", "step(conn, actor, list(evidence))"),
    ("told: one that does not fit", OWNER, "            if fits(body):\n", "            if True:\n"),
    ("shown: a person's own ID", SHOWN, 'return scoped_ref("principal", tenant_id, principal_id)', "return principal_id"),
    ("shown: one person of two tenants is not one name", SHOWN, 'return scoped_ref("principal", tenant_id, principal_id)', 'return scoped_ref("principal", principal_id)'),
    ("shown: a root that is over", SHOWN, '        return "its_budget_root_is_over"\n', "        return None\n"),
    ("shown: a root that pays no more", SHOWN, 'return "its_budget_root_pays_for_nothing_more" if root.spent else None', "return None"),
    ("shown: a repair that is over", SHOWN, "    if run.state in TERMINAL:\n        return dict(found)\n", ""),
    ("shown: a change that was accepted", SHOWN, '"an_accepted_change_has_to_be_recorded" if accepted else None', "None"),
    ("shown: a decided repair", SHOWN, '"a_decided_repair_goes_on" if run.decided is not None else None', "None"),
    ("shown: an obligation of a root that is over", SHOWN, "else settled or _unpaid(root)", "else settled"),
    ("shown: what is still withheld", SHOWN, "        said += [STILL_WITHHELD] if holds else []\n", ""),
    ("shown: that its obligations are elsewhere", SHOWN, "        said.append(IN_PAGES)\n", "        pass\n"),
    ("shown: which item is which", SHOWN, 'f"item {number}: {identifier}"', 'f"item {number + 1}: {identifier}"'),
    ("words: places of what takes over", OWN + "refusals.py", 'of_plan or refusal.code == "replacement_unfit"', "of_plan"),
    ("words: where a place of a plan is", OWN + "refusals.py", '"/input" if of_plan else ""', '""'),
    # what may be asked for, and what takes over
    ("people: a plan that nobody could open", ACTING, "    require_tellable(plan)\n", ""),
    ("people: a repair that they ask for", OWNER, "            return require_within_limits(conn, actor.context, run, added=True)\n", "            return run\n"),
    ("people: a new plan", OWNER, "            return require_within_limits(conn, actor.context, run, added=False)\n", "            return run\n"),
    ("people: a new plan adds no repair", OWNER, "            return require_within_limits(conn, actor.context, run, added=False)\n", "            return require_within_limits(conn, actor.context, run, added=True)\n"),
    ("workers: as many as there are", WRITER, "            return self._record(conn, actor, authority, None, coming, now)\n", "            from .acting import require_within_limits\n            made = self._record(conn, actor, authority, None, coming, now)\n            return require_within_limits(conn, context, made, added=True)\n"),
    ("workers: a plan of any size", WRITER, "        plan = checked_plan(asked.plan)\n", "        plan = checked_plan(asked.plan)\n        from .plans import require_tellable\n        require_tellable(plan)\n"),
    ("people: room in the plan", PLANS, '    require(not full, "action_evidence_full", "invalid", str(full[:3]))\n', ""),
    ("plan: its actions count", PLANS, "    fits = body + actions + RUN_ROOM <= TOLD_MAX and ", "    fits = "),
    ("open: as many as are read", ACTING, '        require(len(others) < most, "too_many_open_repairs", "conflict", f"at most {HOLDS_MAX}")\n', ""),
    ("open: the last place is for an heir", ACTING, 'HOLDS_MAX if plan.body["trigger_ref"] in others else HOLDS_MAX - 1', "HOLDS_MAX"),
    ("open: an heir has the last place", ACTING, 'HOLDS_MAX if plan.body["trigger_ref"] in others else HOLDS_MAX - 1', "HOLDS_MAX - 1"),
    ("owed: room for what settles it", DUTIES, "    most = EVIDENCE_MAX - (SETTLING_ROOM if open_still else 0)\n", "    most = EVIDENCE_MAX\n"),
    ("owed: octets for what settles it", DUTIES, "    octets = ACTION_OCTETS - (SETTLING_OCTETS if open_still else 0)\n", "    octets = ACTION_OCTETS\n"),
    ("rows: what is damaged is nobody's mistake", ROWS, '        if refusal.disposition != "invalid":\n            raise\n', "        raise\n"),
    # what an open repair holds
    ("held: nobody knows", HELD, "    if now is None:\n        raise _unknown()\n", ""),
    ("held: an answer that is no truth value", HELD, "        if any(type(v) is not bool for v in verdicts):\n            raise _unknown()\n", ""),
    ("held: nothing that is no truth value", HELD, "        if type(found) is not bool:\n            raise _unknown()\n", ""),
    ("held: each scope", HELD, "for node in nodes for scope in scopes]", "for node in nodes for scope in scopes[:1]]"),
    ("held: nothing is asked where nothing is held", HELD, "        if self.nothing:\n            return False, 0\n", ""),
    ("held: what a handle names", HELD, '((OBSERVATION, "observation_refs"), (BATCH, "accepted_batch_refs"))', '((OBSERVATION, "observation_refs"),)'),
    ("held: a damaged handle by its own name", HELD, '        named = [(HANDLE, name, "")]\n', "        named = []\n"),
    ("commits: a held group is told of nowhere", COMMITS, "                told += [] if is_held else [group]\n", "                told += [group]\n"),
    ("commits: a held group is no cursor", COMMITS, "            if _told(conn, held, tenant, cursor) is None:\n", "            if read_group(conn, tenant, cursor) is None:\n"),
    ("commits: a page looks at so many groups", COMMITS, "enough = looked >= LOOKED_MAX or weighed >= WEIGHED_MAX", "enough = weighed >= WEIGHED_MAX"),
    ("commits: a page asks about so many records", COMMITS, "enough = looked >= LOOKED_MAX or weighed >= WEIGHED_MAX", "enough = looked >= LOOKED_MAX"),
    ("commits: a place is not the name of what is held", COMMITS, "after if at_told else self.places.keep(grant, only, after)", "after"),
    ("commits: a place is its caller's", COMMITS, "return grant.principal_id, grant.tenant_id, grant.realm", "return ()"),
    ("commits: a place is of its filter", COMMITS, "        if filtered != only:\n", "        if False:\n"),
    ("commits: a forgotten place", COMMITS, "            if len(mine) > PLACES_EACH:\n", "            if False:\n"),
    ("commits: so many callers", COMMITS, "            if len(self._of) > CALLERS_MAX:\n", "            if False:\n"),
    ("commits: who was heard of last stays", COMMITS, "            self._of.move_to_end(_caller(grant))\n", ""),
    ("owed: one without room is worked on", DUTIES, " or not leaves_room(held)", ""),
]  # fmt: skip

PG = [
    ("store: the receipt before the COMMIT", STORE, "                require_owner_result(result)\n", "                pass\n"),
    ("rows: what the group registered", ROWS, "return group_nodes(conn, group_id) | {(str(kind), str(name), \"\") for kind, name in rows}", "return group_nodes(conn, group_id)"),
    ("commits: a held group", COMMITS, "return None if found is None or held.group(found) else found", "return found"),
    ("commits: lineage that names it", COMMITS, "None if edges is None or _names_held(held, found, edges) else edges", "edges"),
    ("handles: a held one", HANDLES, "return None if held.handle(identifier, names, found.scope_id) else found", "return found"),
    ("batches: a held one", BATCHES, "return None if found is None or held.batch(found.document, found.scope_id) else found", "return found"),
    ("batches: one of its observations", HELD, '[(BATCH, str(batch["id"]), ""), *members]', '[(BATCH, str(batch["id"]), "")]'),
    ("batches: one that an intake reads", INTAKE, "            if found is None or held.batch(found.document, found.scope_id):\n", "            if found is None:\n"),
    ("open: the SQL counts the open ones only", ROWS, "r.state NOT IN ('completed', 'cancelled') LIMIT %s\"", "true LIMIT %s\""),
]  # fmt: skip


def near(path: str) -> tuple[str, ...]:
    """The tests beside a file."""
    return REPAIRS if path.startswith((LIB, OWN)) else READERS


def check(root: pathlib.Path) -> int:
    lost = []
    for name, path, old, new in (*OFFLINE, *PG):
        whole = (root / path).read_text("utf-8")
        try:
            ast.parse(whole.replace(old, new))
        except SyntaxError as error:
            raise SystemExit(f"{name}: a mutant that is no Python proves nothing") from error
        lost += [] if whole.count(old) == 1 else [(name, path)]
    print(f"{len(OFFLINE)} offline, {len(PG)} pg, {len(lost)} without their guard: {lost}")
    return 1 if lost else 0


def main(copy: pathlib.Path, group: str, runner: list[str]) -> int:
    if group == "check":
        return check(copy)
    if (copy / ".git").exists():
        raise SystemExit("a checkout, not a copy")
    survived = []
    first = subprocess.run([*runner, *T], capture_output=True, text=True, check=False)
    if first.returncode:
        raise SystemExit(f"the unchanged code does not pass: {first.returncode}")
    chosen, _, which = group.partition(":")
    only = {int(n) for n in which.split(",") if n} if "," in which else None
    start = 0 if only else int(which or 0)
    for number, (name, path, old, new) in enumerate({"offline": OFFLINE, "pg": PG}[chosen]):
        if number < start or (only and number not in only):
            continue
        file = copy / path
        whole = file.read_text("utf-8")
        if whole.count(old) != 1:
            raise SystemExit(f"{number} {name}: found {whole.count(old)} times")
        file.write_text(whole.replace(old, new), "utf-8")
        try:
            for tests in (near(path), T):  # all of them only when the nearest see nothing
                run = subprocess.run([*runner, *tests], capture_output=True, text=True, check=False)
                if run.returncode:
                    break
        finally:
            file.write_text(whole, "utf-8")
        if run.returncode in (75, 76, 99) or not run.stdout:
            raise SystemExit(f"{number} {name}: refused {run.returncode}: no result")
        seen = "killed  " if run.returncode == 1 else "SURVIVED"
        print(seen, number, name, *run.stdout.split("\n")[-2:-1], flush=True)
        survived += [name] if run.returncode != 1 else []
    print(f"{len(survived)} survived: {survived}")
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main(pathlib.Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3:]))
