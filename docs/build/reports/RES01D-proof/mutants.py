"""One guard removed at a time, run on a ``git archive`` copy only, never on a checkout.

    python3 mutants.py <copy> offline|pg[:<number>[,<number>...]] <runner> [argument ...]

``<runner> [argument ...]`` runs pytest over the paths appended to it, in the copy. The unchanged
code must pass first. A run that the runner refuses (75, 76, 99) is no result and stops the script;
``offline:12`` goes on from mutant 12, ``offline:3,7`` (or ``3,``) runs those alone. Exit 1 when a
mutant survives. ``pg`` needs a database: the runner decides.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys

CHECKS = "engine/relation_planning/checks.py"
PLANS = "engine/relation_planning/plans.py"
SAID = "engine/relation_planning/statements.py"
APPLY = "engine/relation_planning/applying.py"
TOLD = "engine/relation_planning/telling.py"
CONTENT = "engine/relation_planning/content.py"
READS = "engine/content_inspection/reads.py"
OWNER = "engine/workbench/relation_planning/owner.py"
RECORDS = "engine/relation_planning/records.py"
QUESTIONS = "engine/relation_planning/questions.py"
REFUSALS = "engine/canonical_commits/refusals.py"
ACCEPT = "engine/canonical_commits/acceptance.py"
PROJ = "engine/workbench/relation_planning/projection.py"
T = (
    "tests/engine/relation_planning",
    "tests/engine/workbench/relation_planning",
    "tests/engine/content_inspection/test_relation_plans.py",
)

OFFLINE = [
    # the checks and the decision
    ("check: an approximate key", CHECKS, '    if "approximate" in bases:\n', '    if "approximate!" in bases:\n'),
    ("check: a key that is used again", CHECKS, '    if "reused" in bases:\n', '    if "reused!" in bases:\n'),
    ("check: a key nobody vouches for", CHECKS, '    if "unknown" in bases:\n', '    if "unknown!" in bases:\n'),
    ("check: another issuer", CHECKS, 'if "key_authority_differs" in refused:', "if False:"),
    ("check: a missing key", CHECKS, 'if "null_key_equality" in refused:', "if False:"),
    ("check: keys that differ", CHECKS, 'if "key_value_differs" in refused:', "if False:"),
    ("check: keys that differ and do not identify", CHECKS, "        if identifies:\n", "        if True:\n"),
    ("check: the grain", CHECKS, 'grains == (contract["left_grain"], contract["right_grain"])', "True"),
    ("check: the whole frame", CHECKS, "facts.complete or None", "True"),
    ("check: the conditions", CHECKS, "_stated(facts.conditions,", "_stated(True,"),
    ("check: a frame that abstains", CHECKS, "    if outcome.abstained:\n", "    if False:\n"),
    ("check: more matches than one", CHECKS, '        return "fail", "a subject matches more', '        return "pass", "a subject matches more'),
    ("check: an observation of another pair", CHECKS, "    if not named <= left | right:\n", "    if False:\n"),
    ("check: evidence of both sides", CHECKS, "    if not (named & left and named & right):\n", "    if False:\n"),
    ("check: times apart", CHECKS, 'if "time_not_compatible" in refused:', "if False:"),
    ("check: an unknown time", CHECKS, 'if "time_unknown" in refused:', "if False:"),
    ("check: a time the contract never reviewed", CHECKS, "    if not _reviewed(rule, shape):\n", "    if False:\n"),
    ("check: a time of another shape", CHECKS, "if predicate is None or shape != predicate.predicate.temporal_mode:", "if predicate is None:"),
    ("check: a predicate that is not active", CHECKS, "_stated(predicate.active,", "_stated(True,"),
    ("check: the subject type", CHECKS, "if not endpoint_admits(predicate, subject, left.type_id, left.type_version, types):", "if False:"),
    ("check: the object type", CHECKS, "if not endpoint_admits(predicate, target, right.type_id, right.type_version, types):", "if False:"),
    ("check: a source record is no entity", CHECKS, 'if plan["right"]["kind"] != "entity":', "if False:"),
    ("check: the contract's types", CHECKS, 'if "endpoint_type_not_allowed" in refused:', "if False:"),
    ("check: facts about another pair", CHECKS, "        if not exact:\n", "        if False:\n"),
    ("decide: what speaks against it", CHECKS, "if failed & AGAINST:", "if False:"),
    ("decide: any failure", CHECKS, "    if failed:\n", "    if False:\n"),
    ("decide: unknown is no pass", CHECKS, 'if set(verdicts.values()) == {"pass"}', 'if "fail" not in verdicts.values()'),
    # the statement
    ("said: a relation as evidence", SAID, '_require(ref["kind"] not in _RELATIONS, COMPOSED, at)', "pass"),
    ("said: an inference", SAID, '_require(effect["origin"] != "inference", COMPOSED, "/effect/origin")', "pass"),
    ("said: evidence twice", SAID, '_require(ref["id"] not in seen, "evidence_repeated", at)', "pass"),
    ("said: too many", SAID, '_require(not isinstance(held, list) or len(held) <= most, "too_many", f"/{member}")', "pass"),
    ("said: another predicate", SAID, '_require(same_one, "predicate_not_of_the_contract", "/predicate")', "pass"),
    ("said: related to itself", SAID, '_require(body["left"] != body["right"], "subject_related_to_itself", "/right")', "pass"),
    ("said: an edge and nothing else", SAID, '_require(plain_edge == ("assert", "asserts", []), "effect_not_an_edge", "/effect/operation")', "pass"),
    ("said: the evidence of the effect", SAID, '_require(cited == named, "effect_evidence_differs", "/effect/support")', "pass"),
    ("said: an effect with support", SAID, '_require(bool(effect["support"]), "effect_without_support", "/effect/support")', "pass"),
    # what is recorded
    ("plan: what may not be used", PLANS, "if may_use(facts.uses, _nodes(body)) is not True:", "if False:"),
    ("plan: an effect of a supported one only", PLANS, 'body["effect"] if supported else None', 'body["effect"]'),
    ("plan: the signature", PLANS, "        if supported and not self._signed(realm, body, contract):\n", "        if False:\n"),
    ("plan: the later takes its place", PLANS, "            if earlier:\n", "            if False:\n"),
    ("plan: an applied one stays", PLANS, "        done = earlier.state.lifecycle in (APPLIED, SUPERSEDED)\n", "        done = earlier.state.lifecycle == SUPERSEDED\n"),
    ("plan: checked again", PLANS, 'if again.decision != "supported" or not', "if not"),
    ("plan: one that stands", PLANS, '            if lifecycle != "supported":\n', "            if False:\n"),
    ("plan: exactly this reference", PLANS, "found if found is not None and same(found.ref, ref) else None", "found"),
    ("plan: the contract's head", PLANS, 'if state is None or not same(state.head.ref, ref):', "if state is None:"),
    ("plan: the contract now", PLANS, "            self.contracts.current_use(realm, tenant_id, state, now)\n", "            pass\n"),
    ("plan: an answer of another shape", PLANS, "if said is not None and _exact(said):", "if said is not None:"),
    ("plan: the bound of the frame", PLANS, "len(said.lefts) + len(said.rights) <= FRAME_MAX", "True"),
    ("plan: facts under no use", PLANS, "1 <= len(said.uses) <= USES_MAX", "len(said.uses) <= USES_MAX"),
    # who may be told
    ("told: the contract", TOLD, "every([contract, _stands(", "every([True, _stands("),
    ("told: every use", TOLD, "*(uses.current(u.binding, u.scope_id) for u in named), ", ""),
    ("told: every record", TOLD, ", *map(uses.free, nodes)", ""),
    # the apply
    ("apply: who may be told", APPLY, '        _require(verdict is not False, "absent", "plan_absent")\n', ""),
    ("apply: who may not be told for sure", APPLY, '        _require(verdict is True, "unavailable", "plan_unknown")\n', ""),
    ("apply: one at a time", PLANS, "            if question.applying is None:\n", "            if True:\n"),
    ("apply: judged now", APPLY, "        body = self.plans.require_current(realm, plan, now, lambda uses, nodes:\n            self.release.may_use(conn, tenant_id, uses, nodes, self.clock))  # fmt: skip\n", "        body = plan.body()\n"),
    ("apply: the activation", APPLY, '        _require(exact, "invalid", "activation_not_of_the_plan", "/activation_binding_ref")\n', ""),
    ("apply: the evidence", APPLY, "            self._require_evidence(member, refs, body, tenant_id, now)\n", "            pass\n"),
    ("apply: evidence nobody states", APPLY, '        _require(type(said) is bool, "unavailable", f"{member}_unknown", f"/{member}")\n', ""),
    ("apply: evidence that does not hold", APPLY, '        _require(said is True, "stale", f"{member}_does_not_hold", f"/{member}")\n', ""),
    ("apply: the expected heads", APPLY, '_set(heads) == _set(request.expected_heads)', "True"),
    ("apply: this plan and nothing else", APPLY, '        _require(whole, "unavailable", "change_is_another")\n', ""),
    ("apply: no effect", APPLY, "        if effect is None:\n", "        if False:\n"),
    ("apply: the same change again", APPLY, "found = sent or self._staged(", "found = self._staged("),
    ("apply: was it accepted after all", APPLY, "            if receipt is not None:\n", "            if False:\n"),
    ("apply: a refusal that settles nothing", APPLY, "            if sent is None or looked:\n", "            if True:\n"),
    # accepted content
    ("content: a recorded plan", CONTENT, "if found is None or found.body() != body:", "if found is None:"),
    ("content: a plan that was never recorded", CONTENT, "            self._require_recorded(conn, context, body, owner)\n", ""),
    ("content: an effect", CONTENT, '            _require(effect is not None, "plan_without_effect", "invalid", name)\n', ""),
    ("content: the effect of the change", CONTENT, '            _require(effects.get(effect_id) == effect, "plan_effect_differs", "invalid", name)\n', ""),
    ("content: the owner of the predicate", CONTENT, "            if owner is None:\n", "            if False:\n"),
    # the routes
    ("route: the tenant", OWNER, "    if tenant_id is None:\n", "    if False:\n"),
    ("route: the plan of the path", OWNER, "plan_schema == (D202.uri, identifier)", "plan_schema[0] == D202.uri"),
    ("route: judged before it is found", OWNER, "            _require_told(store.release.seen(conn, realm, tenant, [plan], store.now(conn)), plan)\n", ""),
    ("route: judged once more", OWNER, "            _require_told(verdicts, plan)\n", ""),
    ("route: a listed plan judged once more", OWNER, "p.body() if last[p.plan_id] else None", "p.body()"),
    ("route: a listed plan judged first", OWNER, "if said[p.plan_id] and (only", "if (only"),
    ("route: a list that lacks an answer", OWNER, "unknown = unknown or None in last.values()", "unknown = False"),
    ("route: the grant again", OWNER, "if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):", "if False:"),
    ("route: a later plan is not named", PROJ, "            after = None\n", '            after = dict(event.after or {})\n'),
    ("route: why it cannot be applied", APPLY, 'None if self.connected else "apply_not_connected"', "None"),
    ("route: what moves the entity tag", PROJ, "said = [dict(plan.ref), lifecycle(plan, unsettled), len(plan.state.events)]", "said = [dict(plan.ref)]"),
    # the plans of a change that is read
    ("read: a plan that was not accepted", READS, "    judged = judged and plans <= set(change.plans)\n", ""),
    ("read: a plan of another edge", READS, "judged = effects | edges <= change.effects", "judged = effects <= change.effects"),
    ("read: the plans are counted", READS, " + [(_PLANS, node) for node in change.plans]", ""),
    # repair round 1 (ADR-314)
    ("repair: a rollback that raises", APPLY, "    with contextlib.suppress(Exception):\n        conn.rollback()\n", "    conn.rollback()\n"),
    ("repair: a question that is open", QUESTIONS, "return UNSETTLED if self._held() - {plan_id} else None", "return None"),
    ("repair: a question that is accepted", QUESTIONS, "        if self.accepted:\n", "        if False:\n"),
    ("repair: an open plan keeps its place", PLANS, " or question.open(earlier.plan_id)", ""),
    ("repair: a refused one makes way", PLANS, "            self._of[plan.plan_id].applying = None\n            self._make_way(realm, self._now(realm, plan.plan_id, plan.state.tenant_id))\n", "            self._of[plan.plan_id].applying = None\n"),
    ("repair: the words of an extent", RECORDS, ' if k != "uncertainty_reason"', ""),
    ("repair: the apply that is asked first", APPLY, "        if busy is not None:\n", "        if False:\n"),
    ("repair: settled before it is told", APPLY, "receipt, read = (None, True) if busy else self._settled(conn, realm, plan)", "receipt, read = None, True"),
    ("repair: an outcome that cannot be read", APPLY, '        _require(read, "unavailable", "earlier_outcome_unread")\n', ""),
    ("repair: who sent it", APPLY, "by = sent.actor if sent is not None and accepted.acceptance.replayed else actor", "by = actor"),
    ("repair: the heads that were sent first", APPLY, 'code = "expected_heads_differ" if sent is None else "expected_heads_not_as_first_sent"', 'code = "expected_heads_differ"'),
    ("repair: identities that are none", APPLY, "exact = all(type(k) is str and type(v) is AssertionIdentity for k, v in names.items())", "exact = True"),
    ("repair: the registered cardinality", CHECKS, "    if one and pair is not None and pair.rights_for_left > 1:\n", "    if False:\n"),
    ("repair: contrary evidence", CHECKS, '    if effect is not None and effect["contrary"]:\n', "    if False:\n"),
    ("repair: the cells of the contract", CHECKS, "    if effect is not None and not all(_located(effect, rule, sides) for rule in selectors):\n", "    if False:\n"),
    ("repair: a time nobody gives", CHECKS, "    if facts.extent is None:\n        return", "    if False:\n        return"),
    ("repair: another time than the rule's", CHECKS, 'if extent_bounds(facts.extent) != extent_bounds(plan["valid_extent"]):', "if False:"),
    ("repair: a point and a span", CHECKS, "(not fields or kind in ((POINT,) if fields == 1 else SPANS))", "True"),
    ("repair: a type its subject denies", CHECKS, "            and _typed(operand)\n", ""),
    ("repair: a type nobody registered", CHECKS, "        if types(*named) is None and named not in predicate.pinned_types:\n", "        if False:\n"),
    ("repair: a signature that changed", PLANS, " or not self._signed(realm, body, contract):\n", ":\n"),
    ("repair: the uses of fresh facts", PLANS, "        if may_use(uses, plan.nodes) is not True:\n", "        if False:\n"),
    ("repair: a use that is no binding", PLANS, '        and conforms(plain(u.binding), C201, "F2_PolicyBinding")\n', ""),
    ("repair: half a character", PLANS, 'type(value) is str and not any("\\ud800" <= c <= "\\udfff" for c in value)', "type(value) is str"),
    ("repair: a time of no shape", PLANS, 'if said.extent is not None and not conforms(plain(said.extent), D201, "Extent"):', "if False:"),
    ("repair: an accepted plan in the rows", CONTENT, '            _require(held is None, ACCEPTED, "conflict", name)\n', ""),
    ("repair: the act's own use once", CONTENT, " if (u.scope_id, plain(u.binding)) != own]", "]"),
    ("repair: uses inside the transaction", TOLD, "        return every([*(last.current(u.binding, u.scope_id) for u in uses),\n                      *map(last.free, nodes)])  # fmt: skip\n", "        return True\n"),
    ("repair: repairs inside the transaction", TOLD, "for u in uses),\n                      *map(last.free, nodes)])  # fmt: skip", "for u in uses)] or [True])"),
    ("repair: a withheld plan takes no place", OWNER, "[:JUDGE_MAX]", "[:READ_MAX]"),
    ("repair: a later plan that is withheld", OWNER, "later=later)", "later=True)"),
    ("repair: the schema of the activation", OWNER, "(asked.activation_binding_ref.schema_uri == C202.uri, ", "(True, "),
    ("repair: the schema of the plan", OWNER, "plan_schema == (D202.uri, identifier)", "plan_schema[1] == identifier"),
    ("repair: the schema that is handed on", OWNER, '        "schema_uri": ref.schema_uri,\n', ""),
    ("repair: an apply under way", PLANS, "            if self._of[plan.plan_id].applying == plan.plan_id:\n                return BUSY\n", ""),
]  # fmt: skip
# What only PostgreSQL can show.
PG = [
    ("rows: the plan is kept", CONTENT, "exact = row is not None and (", "exact = row is None or ("),
    ("rows: the commit", CONTENT, 'plain(item.body), ref["digest"], commits.get(item.scope_id)', 'plain(item.body), ref["digest"], 0'),
    ("rows: the scope", CONTENT, "WHERE c.scope_id = %s AND c.kind = %s AND c.artifact_id", "WHERE c.scope_id <> %s AND c.kind = %s AND c.artifact_id"),
    ("kernel: the effect was looked up", REFUSALS, "        refusal.effect_absent = True\n", "        pass\n"),
    ("kernel: a replay is not absent", ACCEPT, "with finding_no_effect() if reserved is None else nullcontext():", "with finding_no_effect():"),
    ("rows: the accepted question", QUESTIONS, "(a.body -> 'valid_extent') - 'uncertainty_reason')", "a.body -> 'valid_extent')"),
]  # fmt: skip


def near(path: str) -> tuple[str, ...]:
    """The tests beside a file."""
    return T[1:2] if "workbench" in path else T[2:3] if path == READS else T[:1]


def main(copy: pathlib.Path, group: str, runner: list[str]) -> int:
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
