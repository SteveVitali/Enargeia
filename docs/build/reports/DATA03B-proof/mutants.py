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

LIB = "engine/generation_releases/"
MANIFESTS, REFERENCES = LIB + "manifests.py", LIB + "references.py"
VALIDATION, GATES = LIB + "validation.py", LIB + "gates.py"
TXP, RUNS = LIB + "publication.py", LIB + "operations.py"
READING, FIXED = LIB + "reading.py", LIB + "fixed_generation.py"
CONSUMERS, HEAD_OF = LIB + "consumers.py", LIB + "heads.py"
COMPARISONS = LIB + "comparison.py"
CORPUS = "engine/synthetic/corpus/generation_inputs.py"
BUILDS = "engine/canonical_projections/generations.py"
ACCOUNTS = "engine/canonical_projections/accounts.py"
INDEX_RUNS = "engine/canonical_projections/operations.py"
SEALS = "engine/canonical_commits/artifacts.py"
OWNER = "engine/workbench/generation_releases/owner.py"
INPUTS = "engine/workbench/generation_releases/requests.py"
SHAPES = "engine/workbench/generation_releases/projection.py"
STORED = "engine/workbench/generation_releases/records.py"
INDEX_OWNER = "engine/workbench/indexes/owner.py"
T = (
    "tests/engine/generation_releases",
    "tests/engine/workbench/generation_releases",
    "tests/engine/canonical_projections",
    "tests/engine/workbench/indexes",
    "tests/engine/canonical_commits/test_producer_seals.py",
    "tests/engine/synthetic/test_checkout.py",
)

OFFLINE = [
    # one judgement of a manifest
    ("manifest: its shape", MANIFESTS, "    if not conforms(body, D201, MANIFEST):\n", "    if False:\n"),
    ("manifest: its own digest", MANIFESTS, '        if manifest_digest(body) != body["manifest_digest"]:\n', "        if False:\n"),
    ("manifest: its fingerprint", MANIFESTS, '        if effect_fingerprint(body) != body["fingerprint"]:\n', "        if False:\n"),
    ("candidate: of this generation", MANIFESTS, '    if (body["generation_id"], body["storage_mode"]) != (facts.generation_id, facts.storage_mode):\n', "    if False:\n"),
    ("candidate: of this vector", MANIFESTS, "    if cuts != facts.vector or len({scope for scope, _ in cuts}) != len(cuts):\n", "    if False:\n"),
    ("candidate: a proof that is coherent", MANIFESTS, '        proof["result"] != "coherent"\n        or proof', "        proof"),
    ("candidate: the proof it names", MANIFESTS, '        or not same(body["vector_validation_ref"], proof["artifact"])\n', ""),
    ("candidate: every required component", MANIFESTS, "    if set(kinds) != facts.required or len(listed) != len(facts.required):\n", "    if False:\n"),
    ("candidate: the generation's components", MANIFESTS, "    if not same(list(listed), [dict(c) for c in facts.components]):\n", "    if False:\n"),
    ("candidate: what the rows give", MANIFESTS, '    if any(facts.found.get(c["kind"]) != c["digest"] for c in listed):\n', "    if False:\n"),
    ("same: one is not true", MANIFESTS, "        return encode(left) == encode(right)\n", "        return bool(left == right)\n"),
    # who states what nobody recorded
    ("asked: one that raises has said nothing", REFERENCES, "    except Exception:\n        said = None\n    if type(said) is not kind:", "    except ZeroDivisionError:\n        said = None\n    if type(said) is not kind:"),
    ("asked: an answer of another type", REFERENCES, "    if type(said) is not kind:\n", "    if said is None:\n"),
    ("scope: nothing was accepted in it", REFERENCES, "        if not mine:\n", "        if False:\n"),
    ("scope: a reference that nobody states", REFERENCES, "    if any(ref is None for ref in refs):\n", "    if False:\n"),
    ("scope: another owner's batch", REFERENCES, '            if ref["kind"] != BATCH_OWNER:\n', "            if False:\n"),
    ("compiler: another one", REFERENCES, '    if (found.kind, f"{found.id}/{found.version}") != (COMPILER_KIND, name):\n', "    if False:\n"),
    # the gates
    ("gate: current control", GATES, "        if row is None or row[1] is not True:\n", "        if row is None:\n"),
    ("gate: a barrier", GATES, "        if row[2] is not False:\n", "        if False:\n"),
    ("gate: the witness", GATES, "        if not serves(witness, conn, scope) or not is_available(witness, tenant_id, now):\n", "        if False:\n"),
    ("gate: the order of the locks", GATES, "    for scope in sorted(set(scopes)):\n", "    for scope in scopes:\n"),
    ("gate: a reader locks nothing", GATES, 'mode = "" if owned is None else " FOR UPDATE"', 'mode = " FOR UPDATE"'),
    ("gate: no use at all", GATES, "    if not bindings:\n", "    if False:\n"),
    ("gate: another act", GATES, '    if binding["gate_act"] != "serve":\n', "    if False:\n"),
    ("gate: the epoch of the use", GATES, "    late = [binding for binding in bindings if binding[AT] not in known]\n", "    late = []\n"),
    ("gate: a truthy answer", GATES, "    if type(said) is not bool:\n        raise CommitRefusal(\"current_use_unknown\"", "    if said is None:\n        raise CommitRefusal(\"current_use_unknown\""),
    ("gate: a use that is denied", GATES, "            if not judged(gates, tenant_id, binding, scope, now):\n", "            if judged(gates, tenant_id, binding, scope, now) is None:\n"),
    ("gate: nobody says of repairs", GATES, "    if held is None:\n", "    if False:\n"),
    ("gate: too many to ask about", GATES, "    if len(rows) > most:\n", "    if False:\n"),
    ("gate: a held assertion by the cut", GATES, "    if any(accepted <= cut.get(scope, 0) for scope, accepted in held):\n", "    if False:\n"),
    ("gate: one that came after the cut", GATES, "accepted <= cut.get(scope, 0)", "scope in cut"),
    # one attempt
    ("run: whose payload it is", RUNS, "if tenant is None or name != job.job_id or job.scope_id != self.publisher.scope_id:", "if tenant is None:"),
    ("run: another publication scope", RUNS, '            if held is None or held.plan["publication_scope"] != self.publisher.scope_id:\n', "            if held is None:\n"),
    ("run: not a second time", RUNS, "            if outcome is None:\n                outcome = self._worked", "            if True:\n                outcome = self._worked"),
    ("run: a refused act is undone", RUNS, "            at.conn.rollback()\n", "            pass\n"),
    ("run: control that ended is no finding", RUNS, '            if refusal.code == "control_unavailable":\n                raise  # nobody', "            if False:\n                raise  # nobody"),
    ("run: a lost COMMIT is unknown", RUNS, "            conn.commit()  # what this raises", "            pass  # what this raises"),
    ("run: seen after the COMMIT", RUNS, '            if outcome["release_id"] is not None:\n                self._observe', "            if False:\n                self._observe"),
    ("run: that it was not seen changes nothing", RUNS, "        with contextlib.suppress(Exception):\n            observe(", "        with contextlib.suppress(ZeroDivisionError):\n            observe("),
    ("run: a fault that no refusal foresaw", RUNS, "                self._on_fault(fault)\n", "                pass\n"),
    ("recorded: what cannot be read", RUNS, '        except Exception:\n            return "unknown"\n', '        except ZeroDivisionError:\n            return "unknown"\n'),
    ("recorded: no outcome", RUNS, 'return "absent" if held.outcome is None else "completed"', 'return "completed"'),
    ("name: one segment of a route", RUNS, 'command_id).replace(":", "-")', "command_id)"),
    # the fixed generation
    ("fixed: the judgement", FIXED, "    problem = candidate_problem(facts, candidate)\n", "    problem = None\n"),
    ("fixed: its name", FIXED, "    if problem is None and facts.generation_id != name:\n", "    if False:\n"),
    ("fixed: its receipts", FIXED, '        problem = "component_receipts_differ"\n', "        pass\n"),
    ("fixed: current authority", FIXED, "    current.require_authority(candidate)\n", ""),
    # who may write what
    ("seal: the release record", SEALS, '"EngineReleaseManifest": "generation releases"', '"EngineReleaseManifestX": "generation releases"'),
    # the routes
    ("route: the tenant", OWNER, "    if tenant_id is None:\n", "    if False:\n"),
    ("route: two tenants in one scope", OWNER, "        if len(set(self.homes.values())) != len(self.homes):\n", "        if False:\n"),
    ("route: no publication scope", OWNER, "        if home is None:\n", "        if False:\n"),
    ("route: the milestone guard", OWNER, "        self._guard(invocation)\n", ""),
    ("route: a guard that raises", OWNER, '            code = "milestone_authority_unknown"\n', "            return\n"),
    ("route: the whole candidate", OWNER, "        if not same(found.candidate, dict(sent)):\n", "        if False:\n"),
    ("route: a generation by an old digest", OWNER, "            if target.version is not None and target != exact(held.ref):\n", "            if False:\n"),
    ("route: the review is kept", OWNER, "None if sent is None else sent[1],", "None,"),
    ("route: the exact release", OWNER, "                and ref in (_plain(one), exact(one.ref))\n", ""),
    ("route: a withheld release is not compared", OWNER, "            if len(found) != len(refs) or not all(told):\n", "            if len(found) != len(refs):\n"),
    ("route: a kept receipt", OWNER, 'return "available" if all(told) else "restricted"', 'return "available"'),
    ("route: what may be told, in a list", OWNER, "            if may and only in", "            if only in"),
    ("route: what may be told, of a generation", OWNER, "        if found is None or not told[0]:\n            raise _refusal(CommitRefusal(\"candidate_absent\"", "        if found is None:\n            raise _refusal(CommitRefusal(\"candidate_absent\""),
    ("route: what may be told, of a release", OWNER, "return (found, now) if found is not None and told == (True,) else None", "return (found, now) if found is not None else None"),
    ("route: what may be told, in a history", OWNER, "for m, may in zip(named, told, strict=False) if may}", "for m, may in zip(named, told, strict=False)}"),
    ("route: what may be told, of a comparison", OWNER, '            if body["before_ref"]["id"] in shown\n', ""),
    ("route: a NUL", OWNER, '        if any("\\x00" in text for text in (identifier, *query.values())):\n', "        if False:\n"),
    ("route: a cut-off history", OWNER, "    return not operations or operations[-1].position == 1\n", "    return True\n"),
    ("route: the grant again", OWNER, "    if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):\n", "    if False:\n"),
    ("input: a manifest of its own digests", INPUTS, '    require(problem is None, "release_manifest", problem or "")\n', ""),
    ("input: the generation of the path", INPUTS, 'require(manifest["generation_id"] == generation_id,', "require(True,"),
    ("input: the reviewed candidate", INPUTS, "    require(said == exact, ", "    require(True, "),
    ("input: an approval", INPUTS, '    require(review.decision == "approve", ', "    require(True, "),
    ("input: one release head", INPUTS, '    require((head["scope_id"], head["kind"], head["object_id"]) == (home, HEAD_KIND, home),', "    require(True,"),
    ("input: no question", INPUTS, '    require(got["query_ref"] is None, ', "    require(True, "),
    ("input: the one time", INPUTS, '    require(got["temporal_mode"] == AS_PUBLISHED, ', "    require(True, "),
    ("input: a basis of a validation", INPUTS, '    require(not asked.basis_refs, "basis_refs", "basis_refs_unused")\n', ""),
    ("shape: who asked", SHAPES, 'actor_display(one.plan["actor_ref"], grant, key)', 'str(one.plan["actor_ref"])'),
    ("shape: a failure that tells of what is held", SHAPES, "    return REFUSED\n", "    return code\n"),
    ("shape: an open operation blocks", SHAPES, '    blocked = "release_operation_open" if busy else None\n', "    blocked = None\n"),
    ("shape: a release nobody was recorded to see", SHAPES, "*([UNSEEN] if release.observed_at is None else [])", ""),
    ("shape: the constant words", SHAPES, '"omissions": [*omissions, *ALWAYS]', '"omissions": [*omissions]'),
    ("shape: the last operation moves the tag", SHAPES, "None if newest is None else [newest.operation_id, newest.state]", "None"),
    ("index: only a release gives way", INDEX_OWNER, "and [_release(r) is not None for r in asked.basis_refs] == [True]),", "and len(asked.basis_refs) == 1),"),
    ("index: a validation names none", INDEX_OWNER, "                invocation.operation_id == REBUILD\n                and ", "                "),
    ("index: who gives way is passed on", INDEX_OWNER, "_release(asked.basis_refs[0]) if asked.basis_refs else None", "None"),
    # repair round 1 (ADR-330)
    ("gate: a scope without a use at its epoch", GATES, "        stale = stale or not mine\n", ""),
    ("gate: the clock after each lock", GATES, "        row = conn.execute((_SCOPE + mode).encode(), (scope,)).fetchone()\n        now = database_now(conn)\n", "        now = database_now(conn)\n        row = conn.execute((_SCOPE + mode).encode(), (scope,)).fetchone()\n"),
    ("told: a use at the epoch of now", READING, "for one in bindings if one[AT] == epoch)", "for one in bindings)"),
    ("told: a use of every part", READING, "        return mark.parts <= served\n", "        return True\n"),
    ("told: a use of another thing says nothing", READING, " if of & mark.parts]", "]"),
    ("told: what a repair holds", READING, "        if any(accepted <= cut.get(scope, 0) for scope, accepted in self.held):\n", "        if False:\n"),
    ("head: a scope that is missing", HEAD_OF, "mine.get(scope, -1) < sequence", "mine.get(scope, sequence) < sequence"),
    ("head: an earlier commit", HEAD_OF, "mine.get(scope, -1) < sequence", "scope not in mine"),
    ("publish: behind the head", TXP, "    require_ahead(vector, head)\n", ""),
    ("publish: uses that cover the rows", TXP, "    require_covered(rows, bindings)\n", ""),
    ("publish: a coherent vector", TXP, "    if not validate_vector(conn, vector).coherent:\n", "    if False:\n"),
    ("admit: the root of the candidate", RUNS, '        if last.candidate["root_budget_id"] != plan["budget_root_id"]:\n', "        if False:\n"),
    ("store: no sealed artifact for an exact kind", SEALS, "        if ref.kind in EXACT_PROFILES:\n", "        if False:\n"),
    ("store: a kind without a profile", SEALS, "    if profile is None:\n", "    if False:\n"),
    ("input: a digest of nothing", INPUTS, "ref.digest != NO_DIGEST for ref in refs", "True for ref in refs"),
    ("shape: what tells of a head that is withheld", SHAPES, "(head_told and code in OF_THE_HEAD)", "code in OF_THE_HEAD"),
    ("shape: a generation behind the head", SHAPES, '    behind = "generation_superseded" if superseded else None\n', "    behind = None\n"),
    ("shape: a last validation that failed", SHAPES, 'or ("last_validation_failed" if failed else None)', ""),
    ("route: behind a head that is withheld", OWNER, "superseded = head_told and behind(", "superseded = served is not None and behind("),
    ("route: a withheld candidate is none", OWNER, "found = last if self.records.told(conn, tenant, home, marks) == (True,) else None", "found = last"),
    ("route: a list that is not whole", OWNER, "_completeness(count <= MARKS_MAX)", "_completeness(True)"),
    ("route: comparisons that are left out", OWNER, "                     and len(compared) <= COMPARISONS_MAX)", "                     )"),
    ("inputs: the pinned sources", CORPUS, "        return committed_documents()\n    except CorpusSourceError as exc:\n", "        return committed_documents()\n    except ZeroDivisionError as exc:\n"),
    # repair round 2 (ADR-331)
    ("build: a generation that states no epochs", ACCOUNTS, ' and isinstance(found.get("policy_epochs"), Mapping)\n', "\n"),
    ("build: another registry, another revision", ACCOUNTS, "_pinned(found) == registry and ", ""),
]  # fmt: skip
# What only PostgreSQL can show.
PG = [
    ("publish: the rows again", TXP, "    if (problem := candidate_problem(facts, candidate)) is not None:\n", "    if False:\n"),
    ("publish: whose scope it is", TXP, "    if row is None or row[0] is not False:\n", "    if row is None:\n"),
    ("publish: every use now", TXP, "    require_served(gates, tenant_id, bindings, epochs, now)\n", ""),
    ("publish: every open repair", TXP, "    require_free(held_cuts(conn, gates, tenant_id), vector)\n", ""),
    ("publish: the same effect once", TXP, "    if (before := _published(conn, home, candidate)) is not None:\n", "    if (before := None) is not None:\n"),
    ("publish: the prior head", TXP, '    if head.release_id != candidate["expected_prior_release"]:\n', "    if False:\n"),
    ("publish: may it still act", TXP, "    own = authorize(epochs[home])\n", "    own = authorize(None)  # type: ignore[arg-type]\n"),
    ("publish: what was seen first stands", TXP, "AND visibility_observed_at IS NULL", "AND true"),
    ("validate: a live generation", VALIDATION, "    if held.state not in LIVE:\n", "    if False:\n"),
    ("validate: one commit group", VALIDATION, "    if len(groups) != 1:\n", "    if not groups:\n"),
    ("validate: whose it is", VALIDATION, 'body is None or body["tenant_id"] != tenant_id', "body is None"),
    ("validate: a failed one is no candidate", RUNS, """b"UPDATE engine_p2.generation SET state = 'failed' WHERE generation_id = %s\"""", """b"UPDATE engine_p2.generation SET state = state WHERE generation_id = %s\""""),
    ("admit: one at a time", RUNS, "    if not free or has_open_operation(conn, tenant):\n", "    if not free:\n"),
    ("admit: the tenant's lock", RUNS, "    if not free or has_open_operation(conn, tenant):\n", "    if has_open_operation(conn, tenant):\n"),
    ("admit: the same command again", RUNS, "        if not all(same(held.plan[member], value) for member, value in plan.items()):\n", "        if False:\n"),
    ("admit: the root that pays", RUNS, "    if ledger is None or root is None:\n", "    if root is None and ledger is not None:\n"),
    ("admit: the candidate of now", RUNS, '        if last.ref.to_json() != plan["validation_ref"]:\n', "        if False:\n"),
    ("read: whose release it is", READING, 'b" WHERE j.tenant_id = %s AND (%s::text', 'b" WHERE %s::text IS NOT NULL AND (%s::text'),
    ("read: the rows a release had", READING, "if held is None or compare(conn, tenant_id, held, bounds).differing:", "if held is None:"),
    ("graph: by the cut", CONSUMERS, '" AND r.knowledge_sequence >= v.known_from"', '" AND r.knowledge_sequence >= 0"'),
    ("graph: more than were asked for", CONSUMERS, "        if len(rows) > most:\n", "        if False:\n"),
    ("build: the rows of a served release", BUILDS, "    if built.rewritten:\n        _require_served", "    if False:\n        _require_served"),
    ("build: a release that is served", INDEX_RUNS, "    if release not in served_generations(conn, tenant):\n", "    if False:\n"),
    ("create: the scope of now", STORED, "        if cut not in vector:\n", "        if False:\n"),
    ("create: every reference of the scope", STORED, "        if not same(own, dict(sent)):\n", "        if False:\n"),
    ("create: the components of now", STORED, "        if any(not any(same(c, own) for own in held) for c in asked.components):\n", "        if False:\n"),
    ("create: the head of now", STORED, "        if self._served(conn, tenant, wanted.home) != asked.head:\n", "        if False:\n"),
    ("compare: one command, one comparison", STORED, "        if (held := read_comparison(conn, tenant_id, name)) is not None:\n", "        if (held := None) is not None:\n"),
    # repair round 1 (ADR-330)
    ("validate: behind the head", VALIDATION, "    require_ahead(held.vector, head)\n", ""),
    ("validate: the epoch of the build", VALIDATION, "database_now(conn), epochs_at_build(conn, held.ref)", "database_now(conn), scope_epochs(conn, gates, tenant_id, scopes_of(publisher.scope_id, held.vector))"),
    ("publish: another effect under the key", TXP, '    if row[2] != candidate["fingerprint"]:\n', "    if False:\n"),
    ("publish: five deliveries may be tried", TXP, "OUTBOX_ATTEMPTS: Final = 5\n", "OUTBOX_ATTEMPTS: Final = 1\n"),
    ("publish: the receipt of the effect", TXP, "_json(accepted.to_json()), now),", "_json({}), now),"),
    ("record: only a building one becomes failed", RUNS, "b\" AND state = 'building'\"", 'b""'),
    ("read: rows that are not the manifest's", READING, "            and same(said, stored)\n", ""),
    ("compare: the seal of a comparison", COMPARISONS, "        if not is_sealed(body, digest):\n", "        if False:\n"),
    ("create: a head that may not be told", STORED, "(head.release_id, head.revision) if told == (True,) else (None, 0)", "(head.release_id, head.revision)"),
]  # fmt: skip


def near(path: str) -> tuple[str, ...]:
    """The tests beside a file."""
    for part, tests in (("workbench/indexes", T[3:4]), ("workbench", T[1:2]),
                        ("canonical_projections", T[2:3]), ("canonical_commits", T[4:5]),
                        ("synthetic", T[5:])):  # fmt: skip
        if part in path:
            return tests
    return T[:1]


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
