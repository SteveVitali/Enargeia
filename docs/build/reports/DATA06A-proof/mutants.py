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

LIB = "engine/canonical_segments/"
LAYOUT, MEANING, FILES = LIB + "layouts.py", LIB + "content.py", LIB + "files.py"
STORES, ACCEPTED, NOW = LIB + "stores.py", LIB + "accepted.py", LIB + "current.py"
SETS, STAGING, PROOF = LIB + "sets.py", LIB + "staging.py", LIB + "validation.py"
SEAL, LOOKUP, MODE = LIB + "sealing.py", LIB + "lookup.py", LIB + "authority.py"
RECORDS, KINDS = LIB + "record_store.py", "engine/canonical_commits/artifacts.py"
T = (
    "tests/engine/canonical_segments",
    "tests/engine/canonical_commits/test_producer_seals.py",
    "tests/engine/execution/test_disabled_kernel.py",
)

OFFLINE = [
    # what a file means
    ("digest: the layout", MEANING, "    lines = [_line(layout.definition())]\n", "    lines: list[bytes] = []\n"),
    ("digest: an address is no meaning", MEANING, " if name not in layout.address]\n    lines", "]\n    lines"),
    ("digest: an inexact value", MEANING, "    except (CodecError, UnicodeDecodeError) as error:\n", "    except ZeroDivisionError as error:\n"),
    ("order: a key twice", MEANING, "        if before == after:\n", "        if False:\n"),
    ("order: descending", MEANING, "        if before > after:\n", "        if False:\n"),
    ("index: both names of a source record", MEANING, '        parent = as_stored((named["parent_kind"], named["parent_id"], named["parent_version"]))\n', '        parent = named["parent_kind"], named["parent_id"], named["parent_version"]\n'),
    ("index: a closure is known from its end", MEANING, 'named["known_to"] if kind == CLOSURES else named["known_from"]', 'named["known_from"]'),
    # the file
    ("file: exact types", FILES, "        if tuple(map(type, row)) != tuple(_PYTHON[c.type] for c in layout.columns):\n", "        if False:\n"),
    ("file: no statistics", FILES, "write_statistics=False", "write_statistics=True"),
    ("file: no dictionary", FILES, "use_dictionary=False", "use_dictionary=True"),
    ("file: no page index", FILES, "write_page_index=False", "write_page_index=True"),
    ("file: no schema of the writer", FILES, "store_schema=False", "store_schema=True"),
    ("file: no null", FILES, "types[c.type], nullable=False,", "types[c.type], nullable=True,"),
    ("file: unreadable octets", FILES, "        problem = _footer_problem(layout, reader, records, decoded_max)\n    except _unreadable() as error:\n", "        problem = _footer_problem(layout, reader, records, decoded_max)\n    except ZeroDivisionError as error:\n"),
    ("file: a page that cannot be decoded", FILES, "            columns = [column.to_pylist() for column in table.columns]\n        except _unreadable() as error:\n", "            columns = [column.to_pylist() for column in table.columns]\n        except ZeroDivisionError as error:\n"),
    ("file: other columns", FILES, "    if found != expected:\n", "    if False:\n"),
    ("file: field IDs", FILES, "str(c.field_id).encode()) for c in layout.columns\n", "found[c.field_id - 1][5]) for c in layout.columns\n"),
    ("file: another number of rows", FILES, "    if footer.num_rows != records:\n", "    if False:\n"),
    ("file: another compression", FILES, "            if chunk.compression not in _READ:\n", "            if False:\n"),
    ("file: the size that is claimed", FILES, 'if octets > decoded_max else None', "if False else None"),
    ("file: a group that is not there", FILES, "        if not 0 <= group < self._reader.metadata.num_row_groups:\n", "        if False:\n"),
    # the store
    ("store: one octet more", STORES, "store.get(location, version, most + 1)", "store.get(location, version, most)"),
    ("store: one that raises", STORES, "    except Exception:\n", "    except ZeroDivisionError:\n"),
    ("store: nothing there", STORES, "    if found is None:\n", "    if False:\n"),
    ("store: another type", STORES, "    if type(found) is not StoredBytes or type(found.data) is not bytes:\n", "    if type(found) is not StoredBytes:\n"),
    # what is asked now
    ("now: one snapshot", NOW, '    if row is None or row[0] != "read committed":\n', "    if False:\n"),
    ("now: no control", NOW, "    if row is None or row[1] is not True:\n", "    if row is None:\n"),
    ("now: no control row", NOW, "    if row is None or row[1] is not True:\n", "    if row[1] is not True:\n"),
    ("now: a barrier", NOW, "    if row[2] is not False:\n", "    if False:\n"),
    ("now: an unknown barrier", NOW, "    if row[2] is not False:\n", "    if row[2] is True:\n"),
    ("now: a witness that raises", NOW, '    except Exception:\n        raise CommitRefusal("control_unavailable"', '    except ZeroDivisionError:\n        raise CommitRefusal("control_unavailable"'),
    ("now: the witness", NOW, "    if not serves(witness, conn, scope_id) or not is_available(witness, tenant_id, now):\n", "    if False:\n"),
    ("now: a writer locks the scope", NOW, '(" FOR SHARE" if lock else "")', '""'),
    ("now: a reader locks nothing", NOW, '(" FOR SHARE" if lock else "")', '" FOR SHARE"'),
    ("now: the epoch of the caller", NOW, "    if epoch != authority.policy_epoch:\n", "    if False:\n"),
    ("now: the job", NOW, "    require_effect_authority(conn, authority.job_id, authority.fence, context)\n", ""),
    ("use: no gate", NOW, "    if gates.use is None:\n", "    if False:\n"),
    ("use: its shape", NOW, '    if not conforms(use, C201, "F2_PolicyBinding"):\n', "    if False:\n"),
    ("use: its act", NOW, 'use["f1_evaluation"]["request_scope"]["act"]) != ("store", "store")', '"store") != ("store", "store")'),
    ("use: the act of its gate", NOW, '(use["gate_act"], use', '("store", use'),
    ("use: another policy", NOW, '    if retention is None or (kept["id"], kept["version"]) != (\n        retention.policy_id, retention.version,\n    ):', "    if retention is None:"),
    ("use: no policy", NOW, "    if retention is None or (", "    if retention is not None and ("),
    ("use: a copy is judged", NOW, "gates.use.judge(copy.deepcopy(dict(use)), ", "gates.use.judge(dict(use), "),
    ("use: one that raises", NOW, "    except Exception:\n        said = None\n", "    except ZeroDivisionError:\n        said = None\n"),
    ("use: a truthy answer", NOW, "    if type(said) is not bool:\n", "    if said is None:\n"),
    ("use: denied", NOW, "    if not said:  # before", "    if False:  # before"),
    ("use: its epoch", NOW, '    if use["current_policy_epoch_at_gate"] != epoch:\n', "    if False:\n"),
    # the attempts
    ("plan: other records", STAGING, '        if plan.body()["content"] != meant or plan.retention != retention:\n', "        if plan.retention != retention:\n"),
    ("plan: another policy", STAGING, '["content"] != meant or plan.retention != retention:\n', '["content"] != meant:\n'),
    ("plan: what it stands on", STAGING, "        if all(last.body()[name] == value for name, value in standing.items()):\n", "        if True:\n"),
    ("plan: a fresh one", STAGING, "    if earlier and not fresh:\n", "    if earlier:\n"),
    ("plan: attempts end", STAGING, "    if attempt > ATTEMPTS_MAX:\n", "    if False:\n"),
    ("stage: what is there already", STAGING, "    except LocationTaken:\n        staged_bytes(store, planned, file)\n", "    except LocationTaken:\n        pass\n"),
    ("stage: a store that stops", STAGING, '    except Exception:\n        raise CommitRefusal("segment_store_unavailable"', '    except ZeroDivisionError:\n        raise CommitRefusal("segment_store_unavailable"'),
    ("stage: other octets", STAGING, "    if found.data != file.data:\n", "    if False:\n"),
    ("stage: too large to be read", STAGING, "if len(file.data) > bounds.octets]:\n", "if False]:\n"),
    # the proof
    ("proof: order", PROOF, "        require_ordered(LAYOUTS[kind], own)\n", "        pass\n"),
    ("proof: a key of a set before", PROOF, "    if twice := sorted(staged.keys() & base.keys()):\n", "    if twice := []:\n"),
    ("proof: a closure of nothing", PROOF, '        if began is None or began != found["known_from"] or began >= found["known_to"]:\n', '        if began is not None and (began != found["known_from"] or began >= found["known_to"]):\n'),
    ("proof: a closure of another beginning", PROOF, 'began != found["known_from"] or ', ""),
    ("proof: a closure before the beginning", PROOF, ' or began >= found["known_to"]:\n', ":\n"),
    ("proof: an edge of nothing", PROOF, '        if staged.get(child) != found["known_from"]:\n', "        if False:\n"),
    ("proof: a parent that is nowhere", PROOF, '            elsewhere[parent] = min(found["known_from"], elsewhere.get(parent, asked.upto))\n', "            pass\n"),
    ("proof: a parent that came later", PROOF, '        elif union[parent] > found["known_from"]:\n', "        elif False:\n"),
    ("proof: rests on nothing", PROOF, "    if len(resting) != len(rows[ASSERTIONS]):", "    if False:"),
    ("proof: a circle", PROOF, "    if has_cycle(edges):\n", "    if False:\n"),
    ("proof: the cut of the commit", PROOF, "            if int(known) <= frontiers[parents[parent]].get(str(scope), 0):\n", "            if True:\n"),
    ("index: an unknown file", PROOF, "            if kind is None:\n", "            if False:\n"),
    ("index: another record", PROOF, "            if not found or not entry_names(index, entry, kind, found[0]):\n", "            if not found:\n"),
    ("index: a record of another kind", PROOF, "    if (index == REVERSE_INDEX) != (kind == LINEAGE):\n        return False\n", ""),
    ("index: a record without an entry", PROOF, "    if len(reached[KEY_INDEX]) != counted or len(reached[REVERSE_INDEX]) != len(rows[LINEAGE]):\n", "    if False:\n"),
    # a sealed file, and reading
    ("open: an object that may not be read", SEAL, "    if not segment.available or segment.store_id != store.store_id:\n", "    if segment.store_id != store.store_id:\n"),
    ("open: another store", SEAL, "    if not segment.available or segment.store_id != store.store_id:\n", "    if not segment.available:\n"),
    ("open: a large file", SEAL, "    if segment.byte_length > bounds.octets:\n", "    if False:\n"),
    ("open: the digest of the octets", SEAL, "    if len(found.data) != segment.byte_length or sha256_of(found.data) != segment.sha256:\n", "    if len(found.data) != segment.byte_length:\n"),
    ("read: a cut is a commit", LOOKUP, "        if type(cut) is not int or cut < 1:\n", "        if False:\n"),
    ("read: a cut that is not covered", LOOKUP, "        if not sets or sets[-1].asked.upto < cut:\n", "        if not sets:\n"),
    ("read: no set at all", LOOKUP, "        if not sets or sets[-1].asked.upto < cut:\n", "        if sets and sets[-1].asked.upto < cut:\n"),
    ("read: what is known later", LOOKUP, '            if layout.named(rows[at])["known_from"] <= self.cut:\n', "            if True:\n"),
    ("read: an edge that is known later", LOOKUP, '            if entry["known_from"] > view.cut:\n', "            if False:\n"),
    ("read: an index out of order", LOOKUP, "            if any(a >= b for a, b in pairwise(map(key_of, rows))):\n", "            if False:\n"),
    ("read: an unknown file", LOOKUP, "        if kind is None:\n            raise SegmentDamaged(index)\n", ""),
    ("read: another record", LOOKUP, " or not entry_names(index, entry, kind, rows[at]):\n", ":\n"),
    ("read: a key in two sets", LOOKUP, "        if len(found) > 1:\n", "        if False:\n"),
    ("read: the key that was asked", LOOKUP, " or layout.key_of(rows[at]) != key:\n", ":\n"),
    ("read: the digests of the body", LOOKUP, "    _require_exact(view, name, row)\n", ""),
    ("read: control again", LOOKUP, "        if after != before or self._covering(", "        if self._covering("),
    ("read: the sets again", LOOKUP, "        if after != before or self._covering(conn, tenant_id, scope_id, cut) != sets:\n", "        if after != before:\n"),
    ("read: another storage mode", MODE, "    if mode != ROWS:\n", "    if False:\n"),
    # which commits
    ("range: another tenant", ACCEPTED, "        if made_by is not None and group is None:\n", "        if False:\n"),
    ("range: a commit that is missing", ACCEPTED, "    if [commit.sequence for commit in found] != list(range(asked.after + 1, asked.upto + 1)):\n", "    if False:\n"),
    ("range: too many commits", ACCEPTED, "    if asked.upto - asked.after > bounds.commits:\n", "    if False:\n"),
    ("range: two policies", ACCEPTED, "    if len(retained) > 1:\n", "    if False:\n"),
    ("range: is of commits", ACCEPTED, "        if not (type(self.after) is type(self.upto) is int and 0 <= self.after < self.upto):\n", "        if False:\n"),
    ("range: a group without its change", ACCEPTED, "            if participants is None:\n", "            if False:\n"),
    ("cohort: where the policy changes", ACCEPTED, "        if last is not None and commit.retention in (None, last.retention):\n", "        if last is not None:\n"),
    ("kinds: the plan is this owner's", KINDS, '        "SegmentSetPlan": "canonical segments",\n', ""),
]  # fmt: skip
# What only PostgreSQL can show.
PG = [
    ("range: too many groups", ACCEPTED, "    if len(groups) > bounds.groups:\n", "    if False:\n"),
    ("range: too many octets", ACCEPTED, "    if row is None or int(row[0]) > bounds.octets:\n", "    if False:\n"),
    ("range: too many assertions", ACCEPTED, "    if _counted(conn, asked) > bounds.assertions:\n", "    if False:\n"),
    ("range: too many edges", ACCEPTED, "            if len(lineage) > bounds.edges:\n", "            if False:\n"),
    ("range: an entity of no group", ACCEPTED, "    if not {row[1] for row in entities} | {row[3] for row in closures} <= made:\n", "    if False:\n"),
    ("seal: the lock of the sets", NOW, "    conn.execute(_LOCK, (scope_id,))\n", "    pass\n"),
    ("seal: the plan as it is recorded", SEAL, "        if not recorded or recorded[-1].ref != plan.ref or recorded[-1].body() != body:\n", "        if not recorded:\n"),
    ("seal: the code of the plan", SEAL, "            FORMAT, LAYOUT_DIGEST, self.producer.to_json(),\n        ) or body", '            FORMAT, LAYOUT_DIGEST, body["producer"],\n        ) or body'),
    ("seal: the store of the plan", SEAL, ' or body["store_id"] != self.store.store_id:', ":"),
    ("seal: the records of the plan", SEAL, "        if content.retention != plan.retention or meant != {\n", "        if False and meant != {\n"),
    ("seal: the octets again", SEAL, "            found = staged_bytes(self.store, planned[file.kind], file)\n", "            found = StoredBytes(file.data)\n"),
    ("seal: who may, again", SEAL, "        require_union(conn, asked, rows, self._base_keys(base))\n        now = require_writable(\n            conn, self.gates, tenant_id, asked.scope_id, authority, plan.retention\n        )  # fmt: skip\n", "        require_union(conn, asked, rows, self._base_keys(base))\n        now = require_open(conn, self.gates, tenant_id, asked.scope_id)[0] and datetime.now().astimezone()\n"),
    ("seal: a new attempt", SEAL, "        except StagedDiffers:\n            return self._attempt(conn, tenant_id, asked, authority, fresh=True)\n", "        except StagedDiffers:\n            return self._attempt(conn, tenant_id, asked, authority, fresh=False)\n"),
    ("seal: a range that is taken", SEAL, "    if asked.after < at:\n", "    if False:\n"),
    ("seal: a gap", SEAL, "    if asked.after > at:\n", "    if False:\n"),
    ("sets: members and manifest", SETS, "    if {row[:-1] for row in rows} != {_expected(body, s, ref) for s in listed} or len(rows) != len(\n        listed\n    ):\n", "    if len(rows) != len(listed):\n"),
    ("sets: the copies", SETS, "        if where != expected:\n", "        if False:\n"),
    ("sets: the states", SETS, '            states[s["segment_id"]] == state == AVAILABLE,\n', "            True,\n"),
    ("sets: a record that is not its digest", RECORDS, "        if not is_sealed(body, digest):\n", "        if False:\n"),
    ("sets: more than the bound", RECORDS, "    if len(rows) > most:\n", "    if False:\n"),
]  # fmt: skip


def near(path: str) -> tuple[str, ...]:
    """The tests beside a file."""
    return T[1:] if "canonical_commits" in path else T[:1]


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
