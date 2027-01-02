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
    # what is read
    ("read: a body that is not its digest", INPUTS, '        raise CommitRefusal("accepted_digest_differs", "unavailable", name)\n', "        pass\n"),
    ("read: a row that the index lost", INPUTS, '        raise CommitRefusal("accepted_index_differs", "unavailable", name)\n', "        pass\n"),
    ("read: a name that is not there", INPUTS, '    if [one.source[:2] for one in found] != wanted:\n        raise CommitRefusal("accepted_rows_differ", "unavailable")\n', ""),
    ("read: a use that is not there", INPUTS, '    if sorted(n for one in found for n in one.names) != sorted(names):\n        raise CommitRefusal("accepted_rows_differ", "unavailable")\n', ""),
    ("read: the lease is renewed", INPUTS, "        beat()\n", ""),
    ("read: too many assertions", INPUTS, "assertions > bounds.assertions or ", ""),
    ("read: too many octets", INPUTS, " or octets > bounds.octets:", ":"),
    ("unseen: what is denied", INPUTS, '    if polarity == "denies":\n        return False\n', ""),
    ("unseen: nobody knows whether it holds", INPUTS, '    if polarity != "asserts":\n        return True\n', ""),
    ("unseen: a true absence", INPUTS, "value_state not in ABSENT and not (held", "not (held"),
    ("unseen: a state that is no absence", INPUTS, 'not (held and value_state == "present")', "not held"),
    ("unseen: a value that is not held", INPUTS, 'not (held and value_state == "present")', 'not (value_state == "present")'),
    # keys
    ("key: a null joins", SEARCH, "return None if not all(parts) else tuple", "return tuple"),
    ("key: the issuer", SEARCH, '("issuer", "namespace", *declared.qualifiers, "literal")', '("namespace", *declared.qualifiers, "literal")'),
    ("key: the qualifiers", SEARCH, '"namespace", *declared.qualifiers, "literal")', '"namespace", "literal")'),
    ("key: another predicate", SEARCH, "one.predicate != declared.predicate or ", ""),
    ("key: another population", SEARCH, " or one.entity_id not in populations.all:", ":"),
    ("key: an unseen value is no missing one", SEARCH, "        elif one.unseen or one.identifier is not None:", "        elif one.identifier is not None:"),
    ("key: a part of it that is lacking", SEARCH, "one.unseen or one.identifier is not None:", "one.unseen:"),
    ("key: one without a key is not in a complete pass", SEARCH, "keyless=keyless - keys.unseen", "keyless=frozenset()"),
    ("key: another pass looks at it", SEARCH, "keyless=keyless - keys.unseen", "keyless=keys.without - keys.unseen"),
    # pairs
    ("pairs: a record with itself", SEARCH, " for b in sorted(right) if a != b]", " for b in sorted(right)]"),
    ("pairs: a record with itself is counted", SEARCH, "len(left) * len(right) - len(left & right)", "len(left) * len(right)"),
    ("pairs: both orders of an identity", SEARCH, "for b in ids[at + 1 :]]", "for b in ids if a != b]"),
    ("pairs: all inputs are kept", SEARCH, "            found.setdefault(pair, set()).update(group[pair[0]] + group[pair[1]])\n", "            found.setdefault(pair, set(group[pair[0]] + group[pair[1]]))\n"),
    ("pairs: how many there are", SEARCH, "return both_ways if self.ordered else both_ways // 2", "return both_ways"),
    ("pairs: how many there are across", SEARCH, "return self.left * self.right", "return self.left * (self.right - 1)"),
    # limits and partitions
    ("limit: a common key", SEARCH, "len(group) > declared.max_key_records or ", ""),
    ("limit: the pairs of a pass", SEARCH, " or made + generated + count > declared.max_pairs:", ":"),
    ("limit: the pairs of the partitions before", SEARCH, "made + generated + count > declared", "generated + count > declared"),
    ("limit: the pairs of a run", SEARCH, "        if new + fresh > room.pairs or cost > octets:", "        if cost > octets:"),
    ("limit: octets", SEARCH, "new + fresh > room.pairs or cost > octets:", "new + fresh > room.pairs:"),
    ("limit: a pair that is there takes no room", SEARCH, "sum(pair not in found and pair not in room.held for pair in pairs)", "len(pairs)"),
    ("limit: a pair of another partition takes no room", SEARCH, "pair not in found and pair not in room.held", "pair not in found"),
    ("limit: what is left is counted", SEARCH, "            left_out += count\n            continue\n        pairs", "            continue\n        pairs"),
    ("limit: whose it was", SEARCH, "spent = spent or new + fresh > room.pairs or room.own_octets", "spent = True"),
    ("limit: the task's own", SEARCH, "            spent = spent or new + fresh > room.pairs or room.own_octets\n", ""),
    ("limit: the task's own octets", SEARCH, "new + fresh > room.pairs or room.own_octets", "new + fresh > room.pairs"),
    ("account: a duplicate", SEARCH, "generated, generated - len(found), 0,", "generated, 0, 0,"),
    ("account: an unseen value is no zero", SEARCH, "None if keys.unseen else left_out,", "left_out,"),
    ("account: an unseen value leaves it open", SEARCH, '"partial" if keys.unseen else "complete"', '"complete"'),
    ("account: an overflow", SEARCH, '"overflow" if left_out else "partial"', '"partial"'),
    ("account: an unseen one without a key", SEARCH, "0, 0,\n        len(keys.without - keys.unseen), None if keys.unseen else left,", "0, 0,\n        len(keys.without - keys.unseen), left,"),
    ("account: all without a key are looked at", SEARCH, "len(keys.without | keys.unseen)", "len(keys.without)"),
    ("account: one without a key in any pass", SEARCH, "    if keys.unseen or keys.keyless:", "    if keys.unseen:"),
    ("account: its pairs are an overflow", SEARCH, 'status = "overflow" if keys.keyless and left else "partial"', 'status = "partial"'),
    ("account: nobody counted", SEARCH, "0, 0, 0, None, status,", "0, 0, 0, 0, status,"),
    ("account: a pass that cannot be run", SEARCH, '        status = "unavailable"\n', "        pass\n"),
    ("account: a side without anybody", SEARCH, '"blocked" if rest == "blocked" or lacks else', '"blocked" if rest == "blocked" else'),
    ("account: one of two sides", SEARCH, "not populations.left or not populations.right", "not populations.all"),
    ("account: a side without anybody has one row", SEARCH, "declared.unavailable is not None or not searchable:", "declared.unavailable is not None:"),
    ("account: which side lacks", SEARCH, "for name, count in sides if not count)", "for name, count in sides)"),
    ("account: who waits does not continue", SEARCH, ' and rest == "deferred")', ")"),
    # the run
    ("run: complete", ACCOUNT, 'a.status == "complete" and a.unsearched == 0 for a', "a.unsearched == 0 for a"),
    ("run: none found in an open search", ACCOUNT, "DEFERRED if pairs and stopped", "DEFERRED if stopped"),
    ("run: the budget ended", ACCOUNT, "DEFERRED if pairs and stopped else INCOMPLETE", "INCOMPLETE"),
    ("run: a limit was used up", ACCOUNT, "any(a.resumes or a.spent for a", "any(a.resumes for a"),
    ("run: one without an outcome", ACCOUNT, "outcome_of(len(found), accounts) if recorded else (False, INCOMPLETE)", "outcome_of(len(found), accounts)"),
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
    ("account checked: open and whole", ACCOUNT, "complete or not whole,", "True,"),
    ("account checked: deferred to nowhere", ACCOUNT, '            outcome != DEFERRED or bool(resumed) or any(p["status"] == "overflow" for p in passes),\n', "            True,\n"),
    ("account checked: a continuation of a whole row", ACCOUNT, 'all(p["status"] == "partial" and p["continuation_ref"]', 'all(p["continuation_ref"]'),
    ("account checked: a continuation with another task", ACCOUNT, 'p["status"] == "partial" and p["continuation_ref"] == run["task_ref"]', 'p["status"] == "partial"'),
    ("account checked: complete and unknown", ACCOUNT, '(left == 0 if row["status"] == "complete" else True)', "True"),
    ("account checked: nothing left of an open row", ACCOUNT, '        and not (left == 0 and row["status"] in ("overflow", "blocked", "unavailable"))\n', ""),
    ("account checked: duplicates", ACCOUNT, "        and (again < made or again == made == 0)  # the first of them is no duplicate\n", ""),
    ("account checked: missing", ACCOUNT, '        and row["missing_feature_records"] <= row["eligible_records"]\n', ""),
    ("account checked: pairs that a pass did not make", ACCOUNT, "max(own) <= named <= sum(own)", "max(own) <= named"),
    ("account checked: pairs that are not there", ACCOUNT, "max(own) <= named <= sum(own)", "named <= sum(own)"),
    ("frame checked: another one", RUNS, '            (run["task_ref"], run["frame_ref"]) == (frame.task_ref.to_json(), frame.ref.to_json())\n            and all(', "            all("),
    ("frame checked: another generation", RUNS, '            and all(p["index_generation_ref"] == generation for p in passes),\n', "            and True,\n"),
    ("frame checked: its partitions", RUNS, '            == [(one.pass_id, name) for one, name in rows],\n', "            != [],\n"),
    ("frame checked: more records", RUNS, '            all(p["eligible_records"] <= there.entities for p in passes),\n', "            True,\n"),
    ("frame checked: more pairs", RUNS, "            len(pairs) <= min(there.pairs, limit),\n", "            True,\n"),
    ("frame checked: more pairs of a pass", RUNS, "                <= one.max_pairs for one in frame.policy.passes),\n", "                <= one.max_pairs or True for one in frame.policy.passes),\n"),
    ("frame checked: what cannot be run", RUNS, '            all((p["status"] == "unavailable") is (one.unavailable is not None)\n', '            all(True\n'),
    ("frame checked: a side without anybody", RUNS, '            not there.lacking or all(p["status"] in ("blocked", "unavailable") for p in passes),\n', "            True,\n"),
    ("frame checked: its pairs", RUNS, "            all(_fits(pair, frame, left, right) for pair in pairs),\n", "            True,\n"),
    ("frame checked: no limit was used up", RUNS, '            run["outcome"] != DEFERRED\n            or any(', "            True\n            or any("),
    # what a task has to fit
    ("fit: an identity has one population", RUNS, '        raise CommitRefusal("identity_has_one_population", "invalid", "/relation")\n', "        pass\n"),
    ("fit: the ends of the relation", RUNS, '            raise CommitRefusal("relation_endpoint_differs", "invalid", "/relation")\n', "            pass\n"),
    ("fit: a registered relation", RUNS, '        raise CommitRefusal("relation_unregistered", "invalid", relation[0])\n', "        pass\n"),
    ("frame: its generation", RUNS, "found is not None and found.ref == frame.generation", "found is not None"),
    ("frame: a generation that is gone", RUNS, "found is not None and found.ref == frame.generation", "found is None or found.ref == frame.generation"),
    # what the owner tells
    ("told: when it is found", OWNER, "            _require_told(self.records.told(conn, tenant, [(run, frame)], witnessed=False), run)\n", ""),
    ("told: when it is released", OWNER, "            _require_told(self.records.told(conn, tenant, pair, witnessed=True), one.run)\n", ""),
    ("told: nobody can say", OWNER, '        raise CommandRefusal("current_authority_unknown", 503, UNREAD)\n', '        raise CommandRefusal("absent", 404, "candidate_run_absent")\n'),
    ("list: when it is found", OWNER, " if said[pair[0].run_id] is True]", "]"),
    ("list: when it is released", OWNER, "told is not None and last[one.run.run_id] is True else None", "told is not None else None"),
    ("list: nobody can say", OWNER, "unknown or None in last.values() or any(", "unknown or any("),
    ("list: nobody can say, found", OWNER, "len(whole) < len(runs) or None in said.values()", "len(whole) < len(runs)"),
    ("list: a run that cannot be read", OWNER, "len(whole) < len(runs) or None in said.values()", "None in said.values()"),
    ("list: an account that cannot be read", OWNER, " or any(told is None for _, told in window)", ""),
    ("list: one page is composed", OWNER, "return page, self._stated(conn, tenant, window), unknown", "return page, self._stated(conn, tenant, list(kept.values()))[: len(window)], unknown"),
    ("tenant: none", OWNER, '        raise CommandRefusal("forbidden", 403, "platform_scope_required")\n', '        return ""\n'),
    ("read: a NUL", OWNER, '        if any("\\x00" in text for text in (identifier, *query.values())):\n', "        if False:\n"),
    ("read: records that disagree", OWNER, "        except CommitRefusal:  # records", "        except ZeroDivisionError:  # records"),
    ("read: the epoch moved", OWNER, "    if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):\n", "    if False:\n"),
    ("refusal: what a deeper owner said", OWNER, "detail=_DETAILS.get(refusal.code)", "detail=refusal.detail"),
    ("reconcile: an unknown is not counted", OWNER, 'None if finding == "unknown" else ', ""),
    ("words: how much there was", SHOWN, "eligible pairs: {there.pairs}", "eligible pairs: {there.entities + 1}"),
    ("words: which side has nobody", SHOWN, "    said += [NOBODY[side] for side in there.lacking]\n", ""),
    ("words: a pass that cannot be run", SHOWN, "        if one.unavailable is not None:\n", "        if False:\n"),
    ("words: one same record", SHOWN, "        if one.family == SAME_TARGET:\n", "        if False:\n"),
    ("words: partitions are left", SHOWN, "LEFT: run.outcome is not None and", "LEFT: False and"),
    ("words: no outcome", SHOWN, "NO_OUTCOME: run.outcome is None and not run.open", "NO_OUTCOME: False"),
    ("words: waiting", SHOWN, "WAITING: run.open and unknown", "WAITING: False"),
    ("words: unseen", SHOWN, "UNSEEN: told.unseen", "UNSEEN: False"),
    ("told: a value without a key", RUNS, "_unseen(block.account.body() for block in blocks.values())", "False"),
    ("told: one that was not searched", RUNS, "_unseen(block.account.body() for block in blocks.values())", "_unseen(found[\"passes\"])"),
    ("record: a name that was taken", RECORDS, 'raise CommitRefusal("candidate_record_taken", "conflict", kind) from None', "raise"),
    ("words: blocked", SHOWN, "BLOCKED: not there.lacking and any(", "BLOCKED: False and any("),
    ("words: keys are left", SHOWN, "KEYS_LEFT: any(", "KEYS_LEFT: False and any("),
    ("words: a limit is used up", SHOWN, "SPENT: told.spent", "SPENT: False"),
    ("words: without a key", SHOWN, "KEYLESS: NO_KEY in over or nothing_to_pair", "KEYLESS: nothing_to_pair"),
    ("words: one without a key", SHOWN, "KEYLESS: NO_KEY in over or nothing_to_pair", "KEYLESS: NO_KEY in over"),
    ("words: always", SHOWN, '"omissions": [*said, *ALWAYS],', '"omissions": [*said],'),
]  # fmt: skip

PG = [
    ("population: what may not be used", INPUTS, "            found += [name] if verdict is True else []\n", "            found += [name]\n"),
    ("population: nobody can say", INPUTS, '        if unknown:\n            raise CommitRefusal("current_use_unknown", "unavailable")\n', ""),
    ("population: a repair holds it", INPUTS, "every([use, uses.free((ASSERTION, *name))])", "every([use])"),
    ("population: above its bound", INPUTS, '            raise CommitRefusal("population_exceeds_bound", "unavailable")\n', "            pass\n"),
    ("population: another one of its name", RUNS, '            raise CommitRefusal("population_differs", "conflict", name)\n', "            pass\n"),
    ("population: a row that the index lost", INPUTS, '        raise CommitRefusal("accepted_index_differs", "unavailable", name)\n', "        pass\n"),
    ("policy: another one of its name", RUNS, '            raise CommitRefusal("blocking_policy_differs", "conflict", name)\n', "            pass\n"),
    ("policy: a predicate of another kind", RUNS, " or row[0] != RUNNABLE[one.family]:\n", ":\n"),
    ("admit: the same command", RUNS, "    if held is not None:\n        if held.plan", "    if False:\n        if held.plan"),
    ("admit: another task under the command", RUNS, '            raise CommitRefusal("candidate_run_differs", "conflict", run_id)\n', "            pass\n"),
    ("admit: a replay tells no more than a read", RUNS, '        _require_usable(conn, tenant, read_population(conn, tenant, task.population), judge,\n                        [(builder.scope_id, (RUN_KIND, run_id, "1"))])  # fmt: skip\n', ""),
    ("admit: a replay of a repaired run", RUNS, 'judge,\n                        [(builder.scope_id, (RUN_KIND, run_id, "1"))])', "judge)"),
    ("admit: another root", RUNS, '        raise CommitRefusal("root_budget_differs", "invalid", "/root_budget_id")\n', "        pass\n"),
    ("admit: a root of nobody", RUNS, '    if ledger is None or root is None:\n        raise CommitRefusal("budget_root_differs", "conflict", request.root_id)\n', ""),
    ("admit: too late", RUNS, '        raise CommitRefusal("task_expired", "invalid", "/limits/expires_at")\n', "        pass\n"),
    ("admit: a population that may not be used", RUNS, "    if population is None or told is not True:", "    if population is None:"),
    ("admit: nobody can say", RUNS, '    if told is None:\n        raise CommitRefusal("current_use_unknown", "unavailable")\n', ""),
    ("admit: the policy stands", RUNS, '        raise CommitRefusal("resolution_policy_not_active", "unavailable", "/policy_ref")\n', "        pass\n"),
    ("admit: a truthy answer", RUNS, "    return said if type(said) is bool else None\n", "    return bool(said)\n"),
    ("admit: no owner", RUNS, "    if policies is None:\n        return False\n", "    if policies is None:\n        return True\n"),
    ("admit: another task", RUNS, '            raise CommitRefusal("task_differs", "conflict", "/task_id")\n', "            pass\n"),
    ("admit: a run is open", RUNS, '        if last is not None and last.open:\n            raise CommitRefusal("task_run_open", "conflict")\n', ""),
    ("admit: all is searched", RUNS, '            raise CommitRefusal("task_already_searched", "conflict")\n', "            pass\n"),
    ("admit: an effect that is taken", RUNS, '        raise CommitRefusal("effect_key_taken", "conflict", "/effect_key")\n', "        pass\n"),
    ("admit: a run past its deadline", RUNS, "(w.deadline > clock_timestamp()\"\n    \" OR EXISTS", "(true\"\n    \" OR EXISTS"),
    ("admit: the effect is being recorded", RUNS, '    if free is None or free[0] is not True:\n        raise CommitRefusal("task_run_open", "conflict")\n', ""),
    ("admit: a generation of another cut", RUNS, "generation is None or dict(generation.vector) != dict(population.vector)", "generation is None"),
    ("admit: another relation", RUNS, '        raise CommitRefusal("relation_differs", "invalid", "/relation")\n', "        pass\n"),
    ("admit: another cut", RUNS, '        raise CommitRefusal("base_snapshot_differs", "invalid", "/base_snapshot")\n', "        pass\n"),
    ("admit: too many inputs", RUNS, '        raise CommitRefusal("input_limit_exceeded", "invalid", "/limits/max_input_records")\n', "        pass\n"),
    ("admit: a generation at the cut", RUNS, '        if not generation_stands(conn, tenant, frame):\n            raise CommitRefusal("index_generation_absent", "unavailable", "/base_snapshot")\n', ""),
    ("read: the last run by its number", RUNS, "THEN 0 ELSE (p.body->>'position')::bigint END", "THEN 0 ELSE 0 END"),
    ("read: another tenant's run", RUNS, 'WHERE j.tenant_id = %(tenant)s"\n', 'WHERE %(tenant)s::text IS NOT NULL"\n'),
    ("record: another tenant's", RECORDS, '    b" AND body->>\'tenant_id\' = %s"\n', '    b" AND %s::text IS NOT NULL"\n'),
    ("record: exactly the one that is named", RECORDS, "None if found is None or found[0] != ref else found[1]", "None if found is None else found[1]"),
    ("told: a run keeps what it was", RUNS, "read_blocks(conn, tenant_id, frame, run.position)", "read_blocks(conn, tenant_id, frame)"),
    ("told: the uses", OWNER, "                verdicts[run.run_id] = self.judge.all_stand(\n                    conn, tenant_id, (), database_now, [own]\n                )\n", "                verdicts[run.run_id] = True\n"),
    ("attempt: what is there is taken", ATTEMPT, " if (row[0].pass_id, row[1]) not in blocks]", "]"),
    ("attempt: what is there takes room", ATTEMPT, "        for block in blocks.values():\n            room.take(block)\n", ""),
    ("attempt: its time", ATTEMPT, " and (self._elapsed() - began) * 1000 >= frame.task.max_elapsed_ms:", " and False:"),
    ("attempt: one partition at least", ATTEMPT, "            if at > 1 and (self._elapsed()", "            if (self._elapsed()"),
    ("attempt: the frame stands", ATTEMPT, "            if not self._stands(conn, tenant, frame, under):\n", "            if False:\n"),
    ("attempt: the policy stands", ATTEMPT, "return verdict and policy and generation_stands", "return verdict and generation_stands"),
    ("attempt: the generation stands", ATTEMPT, "return verdict and policy and generation_stands(conn, tenant, frame)", "return verdict and policy"),
    ("attempt: nobody knows the policy", ATTEMPT, '        if policy is None:\n            raise CommitRefusal("current_policy_unknown", "unavailable")\n', ""),
    ("attempt: what may be there later", ATTEMPT, "        later = refusal.code in _LATER\n", "        later = False\n"),
    ("attempt: each partition is kept", ATTEMPT, "            if at < len(left):\n                conn.commit()\n                self._lock(conn, tenant, run.effect_key)  # it ended with the transaction\n", ""),
    ("attempt: the last partition is kept with the run", ATTEMPT, "            if at < len(left):\n", "            if True:\n"),
    ("attempt: it may act", ATTEMPT, "        require_effect_authority(conn, job_id, fence, context)\n", "        pass\n"),
    ("attempt: why it may not", ATTEMPT, '_FAILURES.get(refusal.code, "transient")', '"transient"'),
]  # fmt: skip


def near(path: str) -> tuple[str, ...]:
    """The tests beside a file."""
    return T[1:2] if path.startswith(OWN) else T[:1]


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
