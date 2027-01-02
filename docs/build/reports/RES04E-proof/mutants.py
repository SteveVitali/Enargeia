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
OWN = WEB + "repairs/"
OWNER, STORE, SHOWN = OWN + "owner.py", OWN + "store.py", OWN + "projection.py"
HELD, COMMITS = WEB + "held_records.py", WEB + "commits/owner.py"
HANDLES, BATCHES = WEB + "native_handles/owner.py", WEB + "native_acceptance/owner.py"
REPAIRS = ("tests/engine/workbench/repairs", "tests/engine/repair_runs/test_acting.py")
READERS = (
    "tests/engine/workbench/test_held_records.py",
    "tests/engine/workbench/commits",
    "tests/engine/workbench/native_handles",
    "tests/engine/workbench/native_acceptance",
)
T = (*REPAIRS, *READERS, "tests/engine/execution/test_disabled_kernel.py")

OFFLINE = [
    # who acts
    ("act: another tenant's command", ACTING, '        raise refuse("tenant_required", "forbidden", "the command is of another tenant")\n', "        pass\n"),
    ("act: the same command again", ACTING, "            return None\n        job_id", "            pass\n        job_id"),
    ("act: a job that did not end well", ACTING, '        raise refuse("repair_job_unfinished", "unavailable", ended)\n', "        pass\n"),
    ("act: no such root", ACTING, '        raise refuse("repair_root_absent", "absent", "no such budget root of the scope")\n', "        pass\n"),
    ("act: a root that is over", ACTING, '        raise refuse("repair_root_over", "conflict", "no job can act under it any more")\n', "        pass\n"),
    ("act: who asked", ACTING, '"actor_ref": self.actor_ref,\n', "\n"),
    ("act: under which root", ACTING, '"root_id": self.root_id, "said"', '"said"'),
    # what was asked
    ("ask: a grant of no tenant", OWNER, '        raise CommandRefusal("forbidden", 403, "platform_scope_required")\n', '        return "nobody"\n'),
    ("ask: a reference that is not exact", OWNER, '        raise CommandRefusal("invalid_semantics", 422, "reference_not_exact")\n', "        pass\n"),
    ("ask: two of one kind", OWNER, "    if len(of_kind) > 1:\n", "    if False:\n"),
    ("ask: a checkpoint that nothing uses", OWNER, "    if asked.checkpoint_ref is not None:\n", "    if False:\n"),
    ("ask: another target than the path's", OWNER, '        raise CommandRefusal("invalid_semantics", 422, "target_differs")\n', "        pass\n"),
    ("ask: an older revision", OWNER, '        raise CommandRefusal("stale_version", 412, "repair_head_differs")\n', "        pass\n"),
    ("ask: a plan under another root", OWNER, '        if not isinstance(bound, Mapping) or bound.get("id") != root:\n', "        if False:\n"),
    ("ask: a containment that nobody has", OWNER, "            if held is None:\n                raise CommandRefusal(", "            if False:\n                raise CommandRefusal("),
    ("ask: the plan is one repair of its root", OWNER, '"root": root, "plan": ref.to_json()', '"plan": ref.to_json()'),
    # what each command may do
    ("pause: there is none", OWNER, '        raise CommandRefusal("invalid_semantics", 422, NO_PAUSE,', "        return None\n        raise CommandRefusal(\"invalid_semantics\", 422, NO_PAUSE,"),
    ("resume: a repair at work", OWNER, '                raise CommandRefusal("conflict", 409, "repair_not_interrupted")\n', "                pass\n"),
    ("resume: a decided one goes on", OWNER, 'to = "contained" if run.decided is None else "propagating"', 'to = "contained"'),
    ("cancel: who takes over as it was seen", OWNER, '                    raise CommandRefusal("stale_version", 412, "replacement_head_differs")\n', "                    pass\n"),
    ("dispose: what is settled", OWNER, '            if held["state"] in SETTLED:\n', "            if False:\n"),
    ("dispose: who is no member", OWNER, "            if not self.store.is_member(conn, asked.owner_id, tenant):\n", "            if False:\n"),
    ("dispose: completed by word alone", OWNER, '            raise CommandRefusal("invalid_semantics", 422, "completion_without_receipt")\n', "            pass\n"),
    ("dispose: a time that has passed", OWNER, '            raise CommandRefusal("invalid_semantics", 422, "next_due_at_past")\n', "            pass\n"),
    ("dispose: children", OWNER, '            raise CommandRefusal("invalid_semantics", 422, "obligation_has_no_children")\n', "            pass\n"),
    ("dispose: what was evidence", OWNER, '"evidence_refs": kept + [one for one in evidence if one not in kept]', '"evidence_refs": list(evidence)'),
    # what is told
    ("told: a record that disagrees", OWNER, "                said.add(RUN_UNREAD)\n", ""),
    ("told: an obligation that contradicts itself", OWNER, "            said.add(OBLIGATION_UNREAD)\n", "            pass\n"),
    ("told: another run's obligation", OWNER, "if i == only and run_id in (None, name[0])", "if i == only"),
    ("told: a history that is not kept", OWNER, 'rows, [PRESENT_ONLY], "RepairObligationHistory"', 'rows, [], "RepairObligationHistory"'),
    ("told: a query that no read has", OWNER, '                raise CommandRefusal("invalid_request", 400, "query_parameters")\n', "                pass\n"),
    ("told: an epoch that is past", OWNER, '        raise CommandRefusal("stale_version", 412, "policy_epoch_changed")\n', "        pass\n"),
    ("shown: a person's own ID", SHOWN, 'return scoped_ref("principal", tenant_id, principal_id)', "return principal_id"),
    ("shown: a root that is over", SHOWN, "    if root_over:  #", "    if False:  #"),
    ("shown: a repair that is over", SHOWN, 'return dict.fromkeys(found, "the_repair_is_over") if over else found', "return found"),
    ("shown: what is still withheld", SHOWN, "        said += [STILL_WITHHELD] if detail.plan.held.effective else []\n", ""),
    # what an open repair holds
    ("held: nobody knows", HELD, "    if now is None:\n        raise _unknown()\n", ""),
    ("held: an answer that is no truth value", HELD, "        if any(type(v) is not bool for v in verdicts):\n            raise _unknown()\n", ""),
    ("held: each scope", HELD, "for node in nodes for scope in scopes]", "for node in nodes for scope in scopes[:1]]"),
    ("commits: a page is filled", COMMITS, "            told += [g for g in groups if not held.group(g)]\n", "            told += groups\n"),
    ("commits: a held group is no cursor", COMMITS, "if cursor is not None and _told(conn, held, tenant, cursor) is None:", "if cursor is not None and read_group(conn, tenant, cursor) is None:"),
    ("commits: a list without end", COMMITS, "            if looked > LOOKED_MAX:\n", "            if False:\n"),
]  # fmt: skip

PG = [
    ("store: the receipt before the COMMIT", STORE, "                require_owner_result(result)\n", "                pass\n"),
    ("rows: what the group registered", ROWS, "return group_nodes(conn, group_id) | {(str(kind), str(name), \"\") for kind, name in rows}", "return group_nodes(conn, group_id)"),
    ("commits: a held group", COMMITS, "return None if found is None or held.group(found) else found", "return found"),
    ("commits: lineage that names it", COMMITS, "None if edges is None or _names_held(held, found, edges) else edges", "edges"),
    ("handles: a held one", HANDLES, "            return None if named else found\n", "            return found\n"),
    ("batches: a held one", BATCHES, "        return None if held.any_of(nodes, [found.scope_id]) else found\n", "        return found\n"),
    ("batches: one of its observations", BATCHES, '*((OBSERVATION, str(m), "") for m in members)', "*()"),
]  # fmt: skip


def near(path: str) -> tuple[str, ...]:
    """The tests beside a file."""
    return REPAIRS if path.startswith((LIB, OWN)) and path != ROWS else READERS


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
