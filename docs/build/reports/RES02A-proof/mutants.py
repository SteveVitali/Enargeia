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

LIB, OWN = "engine/resolution_candidates/", "engine/workbench/resolution_candidates/"
DECLARED, SEARCH, ACCOUNT = LIB + "declared.py", LIB + "passes.py", LIB + "accounting.py"
RUNS, ATTEMPT, INPUTS = LIB + "runs.py", LIB + "attempts.py", LIB + "inputs.py"
RECORDS, OWNER, SHOWN = LIB + "record_store.py", OWN + "owner.py", OWN + "projection.py"
T = (
    "tests/engine/resolution_candidates",
    "tests/engine/workbench/resolution_candidates",
    "tests/engine/canonical_commits/test_producer_seals.py",
    "tests/engine/execution/test_disabled_kernel.py",
)

OFFLINE = [
    # what is declared
    ("policy: a family that is none", DECLARED, '        shape.need(family in FAMILIES, f"{here}/family")\n', ""),
    ("policy: a qualifier of another family", DECLARED, '        shape.need(not qualifiers or family == IDENTIFIER, f"{here}/qualifiers")\n', ""),
    ("policy: a pass without its predicate", DECLARED, '        shape.need(predicate is not None or family in UNAVAILABLE, f"{here}/predicate")\n', ""),
    ("policy: one pass ID twice", DECLARED, '    shape.need(len({p.pass_id for p in found}) == len(found), "/passes")\n', ""),
    ("policy: too many partitions", DECLARED, '    shape.need(sum(p.partitions + 1 for p in found) <= ROWS_MAX, "/passes")\n', ""),
    ("task: a part of valid time", DECLARED, '        raise refuse("valid_scope_unsupported", "invalid", "/valid_scope")\n', "        pass\n"),
    ("task: one scope twice", DECLARED, '    shape.need(len({scope for scope, _ in vector}) == len(vector), "/base_snapshot")\n', ""),
    ("task: a time without its zone", DECLARED, "found is not None and found.utcoffset() is not None", "found is not None"),
    # keys
    ("key: a null joins", SEARCH, "    if any(part is None for part in parts):\n", "    if False:\n"),
    ("key: an unknown joins", SEARCH, ' or found["unknown_reason"] is not None:\n', ":\n"),
    ("key: the issuer", SEARCH, '("issuer", "namespace", *declared.qualifiers, "literal")', '("namespace", *declared.qualifiers, "literal")'),
    ("key: the qualifiers", SEARCH, '"namespace", *declared.qualifiers, "literal")', '"namespace", "literal")'),
    ("key: another predicate", SEARCH, "        if one.predicate != declared.predicate or not one.asserts or (\n", "        if not one.asserts or (\n"),
    ("key: a denial", SEARCH, " or not one.asserts or (\n", " or (\n"),
    ("key: another population", SEARCH, "            one.entity_id not in populations.all\n", "            False\n"),
    ("key: a value that is not held is no missing one", SEARCH, "        elif one.stated and not one.held:\n", "        elif False:\n"),
    # pairs
    ("pairs: a record with itself", SEARCH, " for b in sorted(right) if a != b]", " for b in sorted(right)]"),
    ("pairs: a record with itself is counted", SEARCH, "len(left) * len(right) - len(left & right)", "len(left) * len(right)"),
    ("pairs: both orders of an identity", SEARCH, "for b in ids[at + 1 :]]", "for b in ids if a != b]"),
    ("pairs: all inputs are kept", SEARCH, "            found.setdefault(pair, set()).update(group[pair[0]] + group[pair[1]])\n", "            found.setdefault(pair, set(group[pair[0]] + group[pair[1]]))\n"),
    # limits and partitions
    ("limit: a common key", SEARCH, "            len(group) > declared.max_key_records\n            or ", "            "),
    ("limit: the pairs of a pass", SEARCH, "            or made + generated + count > declared.max_pairs\n", ""),
    ("limit: the pairs of the partitions before", SEARCH, "made + generated + count > declared", "generated + count > declared"),
    ("limit: the pairs of a run", SEARCH, "            or new + count > room.pairs\n", ""),
    ("limit: octets", SEARCH, "        if cost > octets:\n", "        if False:\n"),
    ("limit: what is left is counted", SEARCH, "            left_out += count\n            continue\n        pairs", "            continue\n        pairs"),
    ("account: a duplicate", SEARCH, "generated, generated - len(found), 0,", "generated, 0, 0,"),
    ("account: an unseen value is no zero", SEARCH, "None if unseen else 0,", "0,"),
    ("account: an unseen value leaves it open", SEARCH, '"partial" if unseen else "complete",', '"complete",'),
    ("account: an overflow", SEARCH, '"overflow" if left_out else "complete",', '"complete",'),
    ("account: nobody counted", SEARCH, "0, 0, 0, None, status,", "0, 0, 0, 0, status,"),
    ("account: a pass that cannot be run", SEARCH, '        status = "unavailable"\n', "        pass\n"),
    ("account: no population", SEARCH, 'if rest == "blocked" or not populations.all else', 'if rest == "blocked" else'),
    ("account: who waits does not continue", SEARCH, ' and rest == "deferred")', ")"),
    # the run
    ("run: complete", ACCOUNT, 'a.status == "complete" and a.unsearched == 0 for a', "a.unsearched == 0 for a"),
    ("run: none found in an open search", ACCOUNT, "DEFERRED if pairs and any(", "DEFERRED if any("),
    ("run: the budget ended", ACCOUNT, "DEFERRED if pairs and any(a.resumes for a in accounts) else INCOMPLETE", "INCOMPLETE"),
    ("run: all passes of a pair", ACCOUNT, "                passes.append(block.account.pass_id)\n", "                passes[:] = [block.account.pass_id]\n"),
    ("run: a pair is named without its run", ACCOUNT, '    return scoped_ref("candidate-pair", *relation, *pair)\n', '    return scoped_ref("candidate-pair", *pair)\n'),
    ("check 3: the count", ACCOUNT, 'run["candidate_count"] == len(pairs) == len(ends)', "len(pairs) == len(ends)"),
    ("check 3: a pair twice", ACCOUNT, "== len(pairs) == len(ends) == len({p[\"id\"] for p in pairs})", "== len(pairs)"),
    ("check 3: itself", ACCOUNT, "            all(left != right for left, right in ends),\n", "            True,\n"),
    ("check 3: a pass of nowhere", ACCOUNT, '            all(set(p["generating_pass_ids"]) <= declared for p in pairs),\n', "            True,\n"),
    ("check 3: a partition twice", ACCOUNT, "            len({(p[\"pass_id\"], p[\"partition_id\"]) for p in passes}) == len(passes),\n", "            True,\n"),
    ("check 3: complete", ACCOUNT, "not complete or whole,", "True,"),
    ("check 3: an empty open frame", ACCOUNT, "            complete or bool(pairs) or outcome == INCOMPLETE,\n", "            True,\n"),
    ("check 3: recall", ACCOUNT, '            run["true_link_recall_claim"] is None,\n', "            True,\n"),
    # what a task has to fit
    ("fit: an identity has one population", RUNS, '        raise CommitRefusal("identity_has_one_population", "invalid", "/relation")\n', "        pass\n"),
    ("fit: the ends of the relation", RUNS, '            raise CommitRefusal("relation_endpoint_differs", "invalid", "/relation")\n', "            pass\n"),
    ("fit: a registered relation", RUNS, '        raise CommitRefusal("relation_unregistered", "invalid", relation[0])\n', "        pass\n"),
    ("frame: its generation", RUNS, "found is not None and found.ref == frame.generation", "found is not None"),
    ("frame: a generation that is gone", RUNS, "found is not None and found.ref == frame.generation", "found is None or found.ref == frame.generation"),
    # what the owner tells
    ("told: when it is found", OWNER, "            _require_told(self.records.told(conn, tenant, [(run, frame)], witnessed=False), run)\n", ""),
    ("told: when it is released", OWNER, "            _require_told(self.records.told(conn, tenant, pair, witnessed=True), found.run)\n", ""),
    ("told: nobody can say", OWNER, '        raise CommandRefusal("current_authority_unknown", 503, UNREAD)\n', '        raise CommandRefusal("absent", 404, "candidate_run_absent")\n'),
    ("list: when it is found", OWNER, " if said[run.run_id] is True\n", "\n"),
    ("list: when it is released", OWNER, " if last[one.run.run_id] is True else None for one", " for one"),
    ("list: nobody can say", OWNER, "        unknown = unknown or None in last.values()\n", ""),
    ("list: nobody can say, found", OWNER, "None in said.values()\n", "False\n"),
    ("tenant: none", OWNER, '        raise CommandRefusal("forbidden", 403, "platform_scope_required")\n', '        return ""\n'),
    ("read: a NUL", OWNER, '        if any("\\x00" in text for text in (identifier, *query.values())):\n', "        if False:\n"),
    ("read: records that disagree", OWNER, "        except CommitRefusal:  # records", "        except ZeroDivisionError:  # records"),
    ("read: the epoch moved", OWNER, "    if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):\n", "    if False:\n"),
    ("refusal: what a deeper owner said", OWNER, "detail=_DETAILS.get(refusal.code)", "detail=refusal.detail"),
    ("reconcile: an unknown is not counted", OWNER, 'None if finding == "unknown" else ', ""),
    ("words: no population", SHOWN, "        said.append(NO_POPULATION)\n", "        pass\n"),
    ("words: a pass that cannot be run", SHOWN, "        if one.unavailable is not None:\n", "        if False:\n"),
    ("words: partitions are left", SHOWN, "    said += [LEFT] if any(", "    said += [] if any("),
    ("words: blocked", SHOWN, "    said += [BLOCKED] if any(", "    said += [] if any("),
    ("words: too common", SHOWN, "    said += [TOO_COMMON] if any(", "    said += [] if any("),
    ("words: unseen and waiting", SHOWN, "UNSEEN if ended else WAITING", "WAITING"),
    ("words: always", SHOWN, "ended=run.outcome is not None), *ALWAYS]", "ended=run.outcome is not None)]"),
]  # fmt: skip

PG = [
    ("population: what may not be used", INPUTS, "            found += [name] if verdict is True else []\n", "            found += [name]\n"),
    ("population: nobody can say", INPUTS, '        if unknown:\n            raise CommitRefusal("current_use_unknown", "unavailable")\n', ""),
    ("population: a repair holds it", INPUTS, "every([use, uses.free((ASSERTION, *name))])", "every([use])"),
    ("admit: the same command", RUNS, "    if held is not None:\n        if held.plan", "    if False:\n        if held.plan"),
    ("admit: another root", RUNS, '        raise CommitRefusal("root_budget_differs", "invalid", "/root_budget_id")\n', "        pass\n"),
    ("admit: too late", RUNS, '        raise CommitRefusal("task_expired", "invalid", "/limits/expires_at")\n', "        pass\n"),
    ("admit: a population that may not be used", RUNS, "    if population is None or told is not True:", "    if population is None:"),
    ("admit: the policy stands", RUNS, '        raise CommitRefusal("resolution_policy_not_active", "unavailable", "/policy_ref")\n', "        pass\n"),
    ("admit: a truthy answer", RUNS, "    return said is True\n", "    return bool(said)\n"),
    ("admit: no owner", RUNS, "    if policies is None:\n        return False\n", "    if policies is None:\n        return True\n"),
    ("admit: another task", RUNS, '            raise CommitRefusal("task_differs", "conflict", "/task_id")\n', "            pass\n"),
    ("admit: a run is open", RUNS, '        if last and last[0].open:\n            raise CommitRefusal("task_run_open", "conflict")\n', ""),
    ("admit: all is searched", RUNS, '            raise CommitRefusal("task_already_searched", "conflict")\n', "            pass\n"),
    ("admit: another relation", RUNS, '        raise CommitRefusal("relation_differs", "invalid", "/relation")\n', "        pass\n"),
    ("admit: another cut", RUNS, '        raise CommitRefusal("base_snapshot_differs", "invalid", "/base_snapshot")\n', "        pass\n"),
    ("admit: too many inputs", RUNS, '        raise CommitRefusal("input_limit_exceeded", "invalid", "/limits/max_input_records")\n', "        pass\n"),
    ("policy: a predicate of another kind", RUNS, " or row[0] != RUNNABLE[one.family]:\n", ":\n"),
    ("read: another tenant's run", RUNS, ' WHERE j.tenant_id = %s"\n', ' WHERE %s::text IS NOT NULL"\n'),
    ("record: another tenant's", RECORDS, '    b" AND body->>\'tenant_id\' = %s"\n', '    b" AND %s::text IS NOT NULL"\n'),
    ("record: exactly the one that is named", RECORDS, "None if found is None or found[0] != ref else found[1]", "None if found is None else found[1]"),
    ("admit: an effect that is taken", RUNS, '        raise CommitRefusal("effect_key_taken", "conflict", "/effect_key")\n', "        pass\n"),
    ("attempt: what is there is taken", ATTEMPT, "            if (declared.pass_id, partition_id) in blocks:\n", "            if False:\n"),
    ("attempt: its time", ATTEMPT, "            if (self._elapsed() - began) * 1000 >= frame.task.max_elapsed_ms:\n", "            if False:\n"),
    ("attempt: the frame stands", ATTEMPT, "            if not self._stands(conn, tenant, frame):\n", "            if False:\n"),
    ("attempt: each partition is kept", ATTEMPT, "            conn.commit()\n            room.take(found)\n", "            room.take(found)\n"),
    ("told: the uses", OWNER, "                verdicts[run.run_id] = self.judge.all_stand(\n                    conn, tenant_id, (), database_now, [own]\n                )\n", "                verdicts[run.run_id] = True\n"),
]  # fmt: skip


def near(path: str) -> tuple[str, ...]:
    """The tests beside a file."""
    return T[1:2] if path.startswith(OWN) else T[:1]


def check(root: pathlib.Path) -> int:
    lost = []
    for name, path, old, new in (*OFFLINE, *PG):
        whole = (root / path).read_text("utf-8")
        ast.parse(whole.replace(old, new))  # a mutant that is no Python proves nothing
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
