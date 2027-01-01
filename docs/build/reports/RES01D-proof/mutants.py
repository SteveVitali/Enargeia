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
    ("check: an observation of another pair", CHECKS, "if not named <= facts.left.evidence | facts.right.evidence:", "if False:"),
    ("check: evidence of both sides", CHECKS, "bool(both)", "True"),
    ("check: times apart", CHECKS, 'if "time_not_compatible" in refused:', "if False:"),
    ("check: an unknown time", CHECKS, 'if "time_unknown" in refused:', "if False:"),
    ("check: a time the contract never reviewed", CHECKS, 'if policies["extent"]["mode"] == NO_EXTENT and shape != NO_EXTENT:', "if False:"),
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
    ("plan: the signature", PLANS, "if self.signatures.conforms(realm, effect, contract[\"scope\"]) is not True:", "if False:"),
    ("plan: the later takes its place", PLANS, "            self._supersede(realm, tenant_id, question, version)\n", ""),
    ("plan: an applied one stays", PLANS, "if earlier is None or earlier.state.lifecycle == APPLIED:", "if earlier is None:"),
    ("plan: checked again", PLANS, '        if again.decision != "supported":\n', "        if False:\n"),
    ("plan: one that stands", PLANS, '        if plan.state.lifecycle != "supported":\n', "        if False:\n"),
    ("plan: exactly this reference", PLANS, "found if found is not None and same(found.ref, ref) else None", "found"),
    ("plan: the contract's head", PLANS, 'if state is None or not same(state.head.ref, ref):', "if state is None:"),
    ("plan: the contract now", PLANS, "            self.contracts.current_use(realm, tenant_id, state, now)\n", "            pass\n"),
    ("plan: an answer of another shape", PLANS, "        if not _exact(said):\n", "        if said is None:\n"),
    ("plan: the bound of the frame", PLANS, "len(said.lefts) + len(said.rights) <= FRAME_MAX", "True"),
    ("plan: facts under no use", PLANS, "1 <= len(said.uses) <= USES_MAX", "len(said.uses) <= USES_MAX"),
    # who may be told
    ("told: the contract", TOLD, "every([contract, _stands(", "every([True, _stands("),
    ("told: every use", TOLD, "*(uses.current(u.binding, u.scope_id) for u in named), ", ""),
    ("told: every record", TOLD, ", *map(uses.free, nodes)", ""),
    # the apply
    ("apply: who may be told", APPLY, '        _require(verdict is not False, "absent", "plan_absent")\n', ""),
    ("apply: who may not be told for sure", APPLY, '        _require(verdict is True, "unavailable", "plan_unknown")\n', ""),
    ("apply: one at a time", APPLY, '_require(plan.plan_id not in self._applying, "conflict", "plan_being_applied")', "pass"),
    ("apply: judged now", APPLY, "body = self.plans.require_current(realm, plan, now)", "body = plan.body()"),
    ("apply: the activation", APPLY, '        _require(exact, "invalid", "activation_not_of_the_plan", "/activation_binding_ref")\n', ""),
    ("apply: the evidence", APPLY, "            self._require_evidence(member, refs, body, tenant_id, now)\n", "            pass\n"),
    ("apply: evidence nobody states", APPLY, '        _require(type(said) is bool, "unavailable", f"{member}_unknown", f"/{member}")\n', ""),
    ("apply: evidence that does not hold", APPLY, '        _require(said is True, "stale", f"{member}_does_not_hold", f"/{member}")\n', ""),
    ("apply: the expected heads", APPLY, '_set(heads) == _set(request.expected_heads)', "True"),
    ("apply: this plan and nothing else", APPLY, '        _require(whole, "unavailable", "change_is_another")\n', ""),
    ("apply: no effect", APPLY, "        if effect is None:\n", "        if False:\n"),
    ("apply: the same change again", APPLY, "found = sent or self._staged(", "found = self._staged("),
    ("apply: was it accepted after all", APPLY, "            if receipt is not None:\n", "            if False:\n"),
    ("apply: a refusal that settles nothing", APPLY, "            if sent is None or settled:\n", "            if True:\n"),
    # accepted content
    ("content: a recorded plan", CONTENT, "if found is None or found.body() != body:", "if found is None:"),
    ("content: a plan that was never recorded", CONTENT, "            self._require_recorded(context, body)\n", ""),
    ("content: an effect", CONTENT, '            _require(effect is not None, "plan_without_effect", "invalid", name)\n', ""),
    ("content: the effect of the change", CONTENT, '            _require(effects.get(effect_id) == effect, "plan_effect_differs", "invalid", name)\n', ""),
    ("content: one plan for an effect", CONTENT, '            _require(effect_id not in taken, "plan_effect_repeated", "invalid", name)\n', ""),
    ("content: the owner of the predicate", CONTENT, "            if owner is None:\n", "            if False:\n"),
    # the routes
    ("route: the tenant", OWNER, "    if tenant_id is None:\n", "    if False:\n"),
    ("route: the plan of the path", OWNER, "if asked.plan_ref.id != identifier:", "if False:"),
    ("route: judged before it is found", OWNER, "            _require_told(store.release.seen(conn, realm, tenant, [plan], store.now(conn)), plan)\n", ""),
    ("route: judged once more", OWNER, "            _require_told(verdicts, plan)\n", ""),
    ("route: a listed plan judged once more", OWNER, "p.body() if last[p.plan_id] else None", "p.body()"),
    ("route: a listed plan judged first", OWNER, "if said[p.plan_id] and (only", "if (only"),
    ("route: a list that lacks an answer", OWNER, "unknown = unknown or None in last.values()", "unknown = False"),
    ("route: the grant again", OWNER, "if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):", "if False:"),
    ("route: a later plan is not named", PROJ, "            after = None\n", '            after = dict(event.after or {})\n'),
    ("route: why it cannot be applied", PROJ, 'return None if connected else "apply_not_connected"', "return None"),
    ("route: what moves the entity tag", PROJ, "said = [dict(plan.ref), lifecycle(plan, unsettled), len(plan.state.events)]", "said = [dict(plan.ref)]"),
    # the plans of a change that is read
    ("read: a plan that was not accepted", READS, "    judged = judged and plans <= set(change.plans)\n", ""),
    ("read: a plan of another edge", READS, "judged = effects | edges <= change.effects", "judged = effects <= change.effects"),
    ("read: the plans are counted", READS, " + [(_PLANS, node) for node in change.plans]", ""),
]  # fmt: skip
# What only PostgreSQL can show.
PG = [
    ("rows: the plan is kept", CONTENT, "exact = row is not None and (", "exact = row is None or ("),
    ("rows: the commit", CONTENT, 'plain(item.body), ref["digest"], commits.get(item.scope_id)', 'plain(item.body), ref["digest"], 0'),
    ("rows: the scope", CONTENT, "WHERE c.scope_id = %s", "WHERE c.scope_id <> %s"),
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
