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

ROWS = "engine/semantic_acceptance/index_rows.py"
SAID = "engine/semantic_acceptance/projection.py"
KINDS = "engine/canonical_projections/kinds.py"
COVER = "engine/canonical_projections/coverage.py"
PARTS = "engine/canonical_projections/components.py"
ENTRIES = "engine/semantic_acceptance/registry_entries.py"
PAID = "engine/canonical_projections/accounts.py"
KEPT = "engine/canonical_projections/record_store.py"
STORED = "engine/canonical_projections/stored.py"
MADE = "engine/canonical_projections/generations.py"
RUNS = "engine/canonical_projections/operations.py"
STATE = "engine/canonical_projections/inspection.py"
OWNER = "engine/workbench/indexes/owner.py"
SHAPES = "engine/workbench/indexes/projection.py"
T = (
    "tests/engine/canonical_projections",
    "tests/engine/workbench/indexes",
    "tests/engine/semantic_acceptance/test_index_rows.py",
    "tests/engine/semantic_acceptance/test_rows.py",
    "tests/engine/semantic_acceptance/test_reading.py",
)

OFFLINE = [
    # what an index row may say of a body, and the receipt over it
    ("row: the mirrored columns", ROWS, 'or row["mirrored"] is not True:', "or False:"),
    ("row: the receipt", ROWS, '        and row["projection_receipt_ref"] == _receipt_named(row, digest, found, extent)\n', ""),
    ("row: the value columns", ROWS, "        and all(row[c] == wanted.get(c) for c in VALUE_COLUMNS)\n", ""),
    ("row: the state of the value", ROWS, '        and row["value_state"] == most.value_state\n', ""),
    ("row: the link's row", ROWS, '        and row["linked"] is (True if linked else None)\n', ""),
    ("row: the link's target", ROWS, '        and _same(row, "", _LINK, found.held if linked else {})\n', ""),
    ("row: the valid extent", ROWS, '        and _same(row, "extent_", _EXTENT, extent or {})\n', ""),
    ("row: the identifier", ROWS, '        and _same(row, "identifier_", _IDENTIFIER,\n                  found.held if found.table == IDENTIFIER_TABLE else {})\n', ""),
    ("row: an older version covers nothing", ROWS, 'if row["projection_version"] != VERSION or not indexed', "if not indexed"),
    ("row: a row that is not the body's", ROWS, 'if row["projection_version"] != VERSION or not indexed(row, body, digest):', 'if row["projection_version"] != VERSION:'),
    ("row: a link is held in its own table", ROWS, 'if row["projection_status"] == "lossless" or row["linked"] is True:', 'if row["projection_status"] == "lossless":'),
    ("receipt: what it was made of", ROWS, '            "columns": {c: v for c, v in found.columns.items() if v is not None},\n', ""),
    ("operators: a value that is not held", ROWS, '    if found.status == "lossless" or found.table == LINK_TABLE:\n', "    if True:\n"),
    ("operators: a sum without its scope", ROWS, '        if found.columns.get("quantity_scope") is not None:\n', "        if True:\n"),
    ("link: a target of the range", ROWS, '        _require_endpoint(conn, b"engine_p2.predicate_range", body["predicate"], kind,\n                          "/value/value/target")  # fmt: skip\n', ""),
    ("link: another representation", SAID, "        require(links_record(native) or _states_nothing(native), ", "        require(True, "),
    ("link: only under its own kind", SAID, "if value_kind == SOURCE_LINK and version", "if version"),
    ("identifier: no issuer", SAID, 'if row["issuer"] is None or row["namespace"] is None:', "if False:"),
    ("identifier: too long for the index", SAID, "> IDENTIFIER_OCTETS or not all(", "> IDENTIFIER_OCTETS * 9 or not all("),
    ("temporal: an end that is stated", SAID, '    if extent["lower"] is not None or extent["upper"] is not None:\n        return None\n', ""),
    ("value: never without its time", ROWS, "        found = without_extent(found, body[\"valid_extent\"])\n", "        pass\n"),
    # coverage
    ("coverage: one body takes the operator away", COVER, "operators.get(name, mine) & mine", "operators.get(name, mine) | mine"),
    ("coverage: unknown is not complete", COVER, "        if self.unknown is not None:\n            return None\n", ""),
    ("coverage: unknown is not projected", COVER, "self.unknown is None and not self.counts[NOT_PROJECTED]", "not self.counts[NOT_PROJECTED]"),
    ("coverage: a body that is not projected", COVER, "self.unknown is None and not self.counts[NOT_PROJECTED]", "self.unknown is None"),
    ("coverage: what a missing row can answer", STORED, "() if missing else index_row_operators(got, body)", "index_row_operators(got, body)"),
    # components
    ("canonical: the closure", PARTS, "row.digest, row.known_to, row.cause]", "row.digest]"),
    ("serving: the receipt", PARTS, '[*_name(row), row.state, row.columns["projection_receipt_ref"]]', "[*_name(row), row.state]"),
    ("keys: a value that is not held", PARTS, "    if row.state == HELD:\n", "    if True:\n"),
    ("keys: the link", PARTS, '            keys.append(["source_link", held["target_record_id"]])\n', "            pass\n"),
    ("keys: the whole identifier", PARTS, '("issuer", "namespace", "program", "epoch", "literal")', '("issuer", "namespace", "literal")'),
    ("contents: any order", PARTS, 'parts = sorted(encode(line) + b"\\n" for line in lines)', 'parts = [encode(line) + b"\\n" for line in lines]'),
    # what may be asked for
    ("kinds: an unregistered capability", KINDS, "    if not asked or unknown:\n", "    if not asked:\n"),
    ("kinds: no capability", KINDS, "    if not asked or unknown:\n", "    if unknown:\n"),
    ("kinds: one that nobody can build", KINDS, "        if kind in UNBUILT:\n", "        if False:\n"),
    ("kinds: the serving rows are required", KINDS, '"row-query/1": frozenset({CANONICAL, KEYS, LINEAGE, SERVING}),', '"row-query/1": frozenset({CANONICAL, KEYS, LINEAGE}),'),
    # a generation
    ("generation: what its name is made of", MADE, '"projection_version": VERSION, "query_compiler": COMPILER,\n            "required"', '"query_compiler": COMPILER,\n            "required"'),
    ("generation: whose work it is", MADE, '"id": tenant_id, "version": "1"}', '"id": "any", "version": "1"}'),
    ("generation: a repeat that differs", MADE, "    if differing := Comparison(held, digests, coverage).differing:\n", "    if differing := ():\n"),
    ("generation: a body that cannot be projected", MADE, "    if refused:\n", "    if False:\n"),
    ("generation: the caller may stop it", MADE, "    for row in due:\n        beat()\n", "    for row in due:\n"),
    ("compare: what cannot be read proves nothing", MADE, '        if refusal.code == "projection_exceeds_bound":\n            raise\n', "        raise\n"),
    ("compare: beyond the bounds is no finding", MADE, '        if refusal.code == "projection_exceeds_bound":\n            raise\n', ""),
    # the state of an index
    ("state: nobody can build it", STATE, "    if kind in UNBUILT:\n", "    if False:\n"),
    ("state: an open operation", STATE, "    if at.open:\n", "    if False:\n"),
    ("state: a failure", STATE, "if last is not None and last.failure is not None and _after(last, at.generation):", "if False:"),
    ("state: a failure that was answered", STATE, "last.failure is not None and _after(last, at.generation)", "last.failure is not None"),
    ("state: behind the last commit", STATE, "            and found.vector == self.vector\n", ""),
    ("state: an older projection", STATE, "            and found.projection_version == VERSION\n", ""),
    ("state: a generation without the component", STATE, "if not at.current or component is None:", "if not at.current:"),
    ("state: a validation is no rebuild", STATE, '(o for o in at.operations if o.plan["action"] == "rebuild")', "(o for o in at.operations)"),
    ("state: a job that died", RUNS, 'return self.state in OPEN and self.job_state in ALIVE', "return self.state in OPEN"),
    ("lineage: a generation without it", STATE, "        if mine is None:\n            return None\n", ""),
    # one attempt
    ("run: a payload of another owner", RUNS, "        if tenant is None or name != job.job_id:\n", "        if tenant is None:\n"),
    ("run: not a second time", RUNS, "            if held.outcome is None:\n                outcome", "            if True:\n                outcome"),
    ("run: a refused build is undone", RUNS, "            conn.rollback()\n            self._lock", "            self._lock"),
    ("run: a lost commit is unknown", RUNS, "            conn.commit()  # what this raises", "            pass  # what this raises"),
    ("run: what a refusal means", RUNS, '"stale_fence": "stale_fence", "lease_expired": "stale_fence"', '"stale_fence": "stale_fence"'),
    # the routes
    ("route: the tenant", OWNER, "    if tenant_id is None:\n", "    if False:\n"),
    ("route: an index nobody knows", OWNER, "        if operation_id not in COMMANDS or index not in INDEXES:\n", "        if operation_id not in COMMANDS:\n"),
    ("route: one that nobody can build", OWNER, "            require_index(index)\n", "            pass\n"),
    ("route: the index of the path", OWNER, '(_plain(asked.target_ref) == (E201, "Index", index), ', "(True, "),
    ("route: a checkpoint", OWNER, "(asked.checkpoint_ref is None, ", "(True, "),
    ("route: a basis", OWNER, "(not asked.basis_refs, ", "(True, "),
    ("route: the expected generation", OWNER, "index, _expected(asked.target_ref),", "index, None,"),
    ("route: what a deeper owner said", OWNER, "    detail = _DETAILS.get(refusal.code)\n", "    detail = str(refusal)\n"),
    ("route: a cut-off history", OWNER, '"complete_in_frame" if whole else "partial"', '"complete_in_frame"'),
    ("route: the filter of a history", OWNER, "if only is None or only in names:", "if True:"),
    ("route: the grant again", OWNER, "if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):", "if False:"),
    ("route: a NUL", OWNER, '        if any("\\x00" in text for text in (identifier, *query.values())):\n', "        if False:\n"),
    ("shape: who asked", SHAPES, 'actor_display(plan["actor_ref"], grant, key)', 'str(plan["actor_ref"])'),
    ("shape: an open operation blocks", SHAPES, '        blocked = "index_operation_open"\n', "        pass\n"),
    ("shape: nothing to validate", SHAPES, 'None if found.generation is not None else "generation_absent"', "None"),
    ("shape: the last operation moves the tag", SHAPES, "None if last is None else [last.operation_id, last.state, last.open]", "None"),
    ("shape: the constant words", SHAPES, '"omissions": [*reasons, *ALWAYS]', '"omissions": reasons'),
    ("shape: a validation is evidence", SHAPES, "for ref in (*receipts, *checked[:1])", "for ref in receipts"),
    # --- repair round 1 (ADR-321) ---
    ("vector: no scope", STORED, "    if not vector:\n", "    if False:\n"),
    ("vector: too wide", STORED, "    if len(vector) > bounds.scopes:\n", "    if False:\n"),
    ("rows: moved while they were read", STORED, "    if len(found) != count:", "    if False:"),
    ("rows: the change an index row names", STORED, '    if got["index_lineage"] != got["lineage_id"]:', "    if False:"),
    ("rows: a long reading beats", STORED, "        if len(found) % BEAT_ROWS == 0:\n            beat()\n", ""),
    ("coverage: a closed assertion answers nothing", COVER, "        if row.known_to is not None:\n            continue\n", ""),
    ("registry: what was absent", ROWS, '    if RegistryEntry(RECORD, target) in absent:\n        return link_kept_out(ABSENT[RECORD])\n', ""),
    ("registry: a concept that was absent", SAID, "        found = None\n        if entry not in absent:\n", "        found = None\n        if True:\n"),
    ("registry: a unit that was absent", SAID, "        row = None\n        if entry not in absent:\n", "        row = None\n        if True:\n"),
    ("registry: a refusal before it was asked", SAID, "return None if first.startswith(_NEEDS) else first == ABSENT[entry.table]", "return first == ABSENT[entry.table]"),
    ("registry: a row made with another answer", MADE, "    return row.absent is not None and row.absent is not (row.asked in pinned_absent(registry))\n", "    return False\n"),
    ("registry: pinned beside the generation", MADE, "if held_registry(conn, one.ref) == registry), None)", "if True), None)"),
    ("registry: what a restore is given", MADE, "    pinned = None if wanted is None else held_registry(conn, wanted.ref)\n", "    pinned = None\n"),
    ("account: its digest", PAID, "    if not is_sealed(body, digest) or body.get", "    if body.get"),
    ("account: whose it is", PAID, ' or body.get("generation_ref") != generation.to_json():', ":"),
    ("account: a predicate's definition", PAID, "    asked = {RegistryEntry(PREDICATE, *row.predicate) for row in rows}\n", "    asked: set[RegistryEntry] = set()\n"),
    ("revision: each has its own name", MADE, 'return work if revision == 1 else f"{work}-{revision}"', "return work"),
    ("revision: only one that stands", MADE, "        if found is not None and found.state in LIVE:\n            yield found", "        if found is not None:\n            yield found"),
    ("receipt: its own digest", MADE, "        and all(is_sealed(row[-1], row[-2]) for row in rows[3])\n", ""),
    ("manifest: the vector's digest", MADE, '        and _vector_digest(found.vector) == body["semantic_vector_digest"]\n', ""),
    ("record: larger than the database takes", KEPT, "        if record_octets(sealed) > RECORD_OCTETS:", "        if False:"),
    ("record: no artifact at all", KEPT, "    except ValueError:  # the codec's refusals\n", "    except KeyError:\n"),
    ("link: another type than the registered one", ROWS, "    if reason is not None:\n        return link_kept_out(reason)\n", ""),
    ("link: what its table does not hold", SAID, 'omits, held["target_type"] = ("relation_scope",), native["target_type"]', 'omits, held["target_type"] = (), native["target_type"]'),
    ("link: a cell that states nothing", SAID, "links_record(native) or _states_nothing(native)", "links_record(native)"),
    ("link: a body accepted before", SAID, "    elif predicate.value_kind == SOURCE_LINK and not accepted:\n", "    elif predicate.value_kind == SOURCE_LINK:\n"),
    ("admit: the tenant's lock is taken", RUNS, "    if not free or has_open_operation(conn, tenant):\n", "    if has_open_operation(conn, tenant):\n"),
    ("admit: a validation is of the generation's own vector", RUNS, "        vector = current.vector\n", "        pass\n"),
    ("admit: a job ends before its root", RUNS, "deadline_at=min(limits.expires_at, now + WINDOW)", "deadline_at=now + WINDOW"),
    ("run: a plan of an older projection", RUNS, '        if plan["projection_version"] != VERSION:\n', "        if False:\n"),
    ("operation: its row beside its plan", RUNS, '        or (KINDS.get(plan["action"]), wanted) != (kind, expected)\n', ""),
    ("operation: its plan's digest", RUNS, "        or not is_sealed(plan, digest)\n", ""),
    ("operation: its outcome's digest", RUNS, "        or (outcome is not None and not is_sealed(outcome, outcome_digest))\n", ""),
    ("run: what an attempt cannot read", RUNS, '            return AttemptOutcome(claim.attempt_id, "known_no_effect", "transient", used)\n        else:', "            raise\n        else:"),
    ("recorded: what cannot be read is unknown", RUNS, '        except Exception:\n            return "unknown"\n', "        except ZeroDivisionError:\n            return \"unknown\"\n"),
    ("run: the exact code is the attempt's result", RUNS, 'result = name if code is None else f"{name}:{code}"', "result = name"),
    ("name: an operation fits a route", RUNS, 'command_id).replace(":", "-")', "command_id)"),
    ("name: a generation fits a route", MADE, 'return f"generation-{', 'return f"generation:{'),
    ("history: a page outlives one operation", STATE, "first = 1 + HISTORY_STEP * -(-over // HISTORY_STEP) if over > 0 else 1", "first = 1 + over if over > 0 else 1"),
    ("history: a job that ended without an outcome", SHAPES, "        if one.ended_at is None:\n", "        if one.outcome is None:\n"),
    ("told: a failure that depends on the assertions", SHAPES, "return code if code is None or code in OPEN_CODES else REFUSED", "return code"),
    ("told: no digest over a number", SHAPES, "    return Ref(D201.uri, ref.kind, ref.id)\n", "    return exact(ref)\n"),
    ("told: no number under a receipt", MADE, '             "component_digest": content.digest,\n', '             "component_digest": content.digest, "rows": content.rows,\n'),
    ("run: a fault that no refusal foresaw is reported", RUNS, "                self._on_fault(fault)\n", "                pass\n"),
    ("read: a NUL in a name that reached the owner", OWNER, "(identifier, *query.values())", "query.values()"),
]  # fmt: skip
# What only PostgreSQL can show.
PG = [
    ("rows: whose they are", STORED, '" WHERE" + visible_group("%(tenant)s")\n    + " AND v.known_from', '" WHERE true"\n    + " AND v.known_from'),
    ("rows: by the cut", STORED, '+ " AND v.known_from <= (%(cut)s::jsonb->>v.scope_id)::bigint"', '+ " AND %(cut)s::jsonb IS NOT NULL"'),
    ("rows: the digest beside the body", STORED, "    if semantic_digest(identity, body) != digest:\n", "    if False:\n"),
    ("rows: too many", STORED, "count > bounds.assertions or ", ""),
    ("rows: too large", STORED, "octets > bounds.octets or ", ""),
    ("rows: too many groups", STORED, " or groups > bounds.groups", ""),
    ("vector: a scope that is left out", STORED, "    if owned - {scope for scope, _ in vector}:\n", "    if False:\n"),
    ("vector: not coherent", STORED, '    if result != "coherent":\n', "    if False:\n"),
    ("vector: the last commit itself", STORED, 'return tuple((str(scope), int(last)) for scope, last in rows)', "return tuple((str(scope), int(last) + 1) for scope, last in rows)"),
    ("rebuild: the rows again", ROWS, "            erase_rows(conn, at.identity, digest)\n", "            pass\n"),
    ("generation: read back against its rows", MADE, "is_sealed(row[4], found.digest) and _mirrored(found, row[5:])", "is_sealed(row[4], found.digest)"),
    ("generation: its manifest's digest", MADE, "is_sealed(row[4], found.digest) and _mirrored(found, row[5:])", "_mirrored(found, row[5:])"),
    ("generation: whose it is", MADE, "b\" WHERE a.body->>'tenant_id' = %s AND \"", "b\" WHERE %s::text IS NOT NULL AND \""),
    ("generation: every group read whole", MADE, "        read |= {a.identity for a in records.group(conn, tenant_id, group_id).assertions}\n", "        read |= {r.accepted.identity for r in rows if r.group_id == group_id}\n"),
    ("generation: too many predicates", MADE, "    if len(coverage.predicates) > bounds.predicates:", "    if False:"),
    ("admit: the same command again", RUNS, "        if not same:\n", "        if False:\n"),
    ("admit: one at a time", RUNS, "    if not free or has_open_operation(conn, tenant):\n", "    if not free:\n"),
    ("admit: the generation it was given for", RUNS, "    if (None if current is None else current.ref) != request.expected:\n", "    if False:\n"),
    ("admit: nothing to validate", RUNS, '    if request.action == "validate" and current is None:\n', "    if False:\n"),
    ("admit: the root that pays", RUNS, "    if ledger is None or root is None:\n", "    if root is None and ledger is not None:\n"),
    ("run: may it still act", RUNS, "        require_effect_authority(conn, held.job_id, fence, context)\n", ""),
    ("run: the generation is another now", RUNS, "        _require_unchanged(tenant, plan, vector, current_generation(conn, tenant, vector))\n", ""),
    ("run: a validation that differs failed", RUNS, '"state": "failed" if found.differing else "completed",', '"state": "completed",'),
    # --- repair round 1 (ADR-321) ---
    ("rows: a closure after the cut", STORED, '"known_to": "CASE WHEN c.known_to <= (%(cut)s::jsonb->>v.scope_id)::bigint"\n                " THEN c.known_to END",', '"known_to": "c.known_to",'),
    ("vector: what the last commits stand on", STORED, '" AND r.knowledge_sequence = last.sequence) cuts"', '" AND false) cuts"'),
    ("generation: the newest one", MADE, "ORDER BY g.created_at DESC,", "ORDER BY g.created_at ASC,"),
    ("generation: the one at the last commits", MADE, "        if found is not None:\n            return found\n    return read_generation(conn, tenant_id, None)", "    return read_generation(conn, tenant_id, None)"),
    ("generation: one tenant's builds one at a time", MADE, "    lock_tenant(conn, tenant_id)\n    require_vector(conn, vector, bounds)\n    require_schema_revision(conn)\n", "    require_vector(conn, vector, bounds)\n    require_schema_revision(conn)\n"),
    ("generation: nobody rewrites what is compared", MADE, "    lock_tenant(conn, tenant_id)\n    require_vector(conn, vector, bounds)\n    rows = read_rows", "    require_vector(conn, vector, bounds)\n    rows = read_rows"),
    ("generation: a recorded vector is complete for ever", MADE, "    bounds, vector = bounds or Bounds(), generation.vector\n", "    bounds, vector = bounds or Bounds(), generation.vector\n    from .stored import require_every_scope\n    require_every_scope(conn, tenant_id, vector)\n"),
    ("operation: a job that ended is not open", RUNS, 'b" AND m.state = ANY(%s::text[]) AND j.state = ANY(%s::text[]))"', 'b" AND m.state = ANY(%s::text[]) AND %s::text[] IS NOT NULL)"'),
]  # fmt: skip


def near(path: str) -> tuple[str, ...]:
    """The tests beside a file."""
    return T[1:2] if "workbench" in path else T[2:] if "semantic_acceptance" in path else T[:1]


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
