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
PARTS = "engine/canonical_commits/use_parts.py"
T = (
    "tests/engine/canonical_segments",
    "tests/engine/canonical_commits/test_producer_seals.py",
    "tests/engine/execution/test_disabled_kernel.py",
    "tests/engine/generation_releases/test_references.py",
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
    ("file: unreadable octets", FILES, '        octets = _decoded_octets(reader.metadata)\n    except _unreadable() as error:\n', '        octets = _decoded_octets(reader.metadata)\n    except ZeroDivisionError as error:\n'),
    ("file: a page that cannot be decoded", FILES, "            columns = [column.to_pylist() for column in table.columns]\n        except _unreadable() as error:\n", "            columns = [column.to_pylist() for column in table.columns]\n        except ZeroDivisionError as error:\n"),
    ("file: other columns", FILES, "    if found != expected:\n", "    if False:\n"),
    ("file: field IDs", FILES, "str(c.field_id).encode()) for c in layout.columns\n", "found[c.field_id - 1][5]) for c in layout.columns\n"),
    ("file: another number of rows", FILES, "    if footer.num_rows != records:\n", "    if False:\n"),
    ("file: another compression", FILES, "            if chunk.compression not in _READ:\n", "            if False:\n"),
    ("file: the size that is claimed", FILES, '    if octets > decoded_max:\n', '    if False:\n'),
    ("file: a group without a row", FILES, '    if footer.num_row_groups > max(records, 1):\n', '    if False:\n'),
    # the store
    ("store: one octet more", STORES, 'self.store.get(location, version, most + 1, left)', 'self.store.get(location, version, most, left)'),
    ("store: one that raises", STORES, '        except Exception:\n            raise _unavailable("a read', '        except ZeroDivisionError:\n            raise _unavailable("a read'),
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
    ("now: the epoch of the caller", NOW, '    if epochs | {authority.policy_epoch} != {epoch}:\n', '    if epochs != {epoch}:\n'),
    ("now: the job", NOW, "    require_effect_authority(conn, authority.job_id, authority.fence, context)\n", ""),
    ("use: no gate", NOW, "    if gates.use is None:\n", "    if False:\n"),
    ("use: its shape", NOW, '    if not conforms(use, C201, "F2_PolicyBinding"):\n', "    if False:\n"),
    ("use: its act", NOW, 'use["f1_evaluation"]["request_scope"]["act"]) != ("store", "store")', '"store") != ("store", "store")'),
    ("use: the act of its gate", NOW, '(use["gate_act"], use', '("store", use'),
    ("use: another policy", NOW, '    if retention is None or (kept["id"], kept["version"]) != (\n        retention.policy_id, retention.version,\n    ):', "    if retention is None:"),
    ("use: no policy", NOW, "    if retention is None or (", "    if retention is not None and ("),
    ("use: a copy is judged", NOW, 'gates.use.judge(copy.deepcopy(dict(use)), ', 'gates.use.judge(dict(use), '),
    ("use: one that raises", NOW, "    except Exception:\n        said = None\n", "    except ZeroDivisionError:\n        said = None\n"),
    ("use: a truthy answer", NOW, "    if type(said) is not bool:\n", "    if said is None:\n"),
    ("use: denied", NOW, '    if not said:\n', '    if False:\n'),
    ("use: its epoch", NOW, '    if epochs | {authority.policy_epoch} != {epoch}:\n', '    if authority.policy_epoch != epoch:\n'),
    # the attempts
    ("plan: other records", STAGING, '(same_layouts and before["content"] != meant):', 'False:'),
    ("plan: another policy", STAGING, '        if last.retention != retention or (', '        if ('),
    ("plan: what it stands on", STAGING, '        if not damaged and all(before[name] == value for name, value in standing.items()):\n', '        if not damaged:\n'),
    ("plan: a fresh one", STAGING, '        if not damaged and all(', '        if all('),
    ("plan: attempts end", STAGING, '    if faults >= FAULTS_MAX:\n', '    if False:\n'),
    ("stage: what is there already", STAGING, '    except LocationTaken:\n        staged_bytes(calls, planned, file)\n', '    except LocationTaken:\n        pass\n'),
    ("stage: a store that stops", STORES, '        except Exception:\n            raise _unavailable("a write', '        except ZeroDivisionError:\n            raise _unavailable("a write'),
    ("stage: other octets", STAGING, "    if found.data != file.data:\n", "    if False:\n"),
    ("stage: too large to be read", STAGING, '        if len(file.data) > bounds.file_octets:\n', '        if False:\n'),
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
    ("open: an object that may not be read", LOOKUP, '                if not file.available or file.store_id != self.store.store_id:\n', '                if file.store_id != self.store.store_id:\n'),
    ("open: another store", LOOKUP, '                if not file.available or file.store_id != self.store.store_id:\n', '                if not file.available:\n'),
    ("open: a large file", SEAL, '    if segment.byte_length > bounds.file_octets:\n', '    if False:\n'),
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
    ("range: a group without its change", ACCEPTED, '            if policies is None:\n', '            if False:\n'),
    ("cohort: where the policy changes", ACCEPTED, "        if last is not None and commit.retention in (None, last.retention):\n", "        if last is not None:\n"),
    ("kinds: the plan is this owner's", KINDS, '        "SegmentSetPlan": "canonical segments",\n', ""),
    # repair round 1 (ADR-340)
    ("use: what it is of", NOW, '    require_parts_covered([parts], authority.uses)\n', ''),
    ("use: none at all", NOW, '    if not authority.uses:\n', '    if False:\n'),
    ("use: every one is judged", NOW, '    for use in authority.uses:\n', '    for use in authority.uses[:1]:\n'),
    ("use: coverage before the epoch", NOW, '    require_parts_covered([parts], authority.uses)\n    epochs = {use["current_policy_epoch_at_gate"] for use in authority.uses}\n    if epochs | {authority.policy_epoch} != {epoch}:\n        raise CommitRefusal("policy_epoch_changed", "stale", scope_id)\n', '    epochs = {use["current_policy_epoch_at_gate"] for use in authority.uses}\n    if epochs | {authority.policy_epoch} != {epoch}:\n        raise CommitRefusal("policy_epoch_changed", "stale", scope_id)\n    require_parts_covered([parts], authority.uses)\n'),
    ("parts: field policies too", PARTS, '("resource_versions", "field_policy_versions")', '("resource_versions",)'),
    ("parts: resources too", PARTS, '("resource_versions", "field_policy_versions")', '("field_policy_versions",)'),
    ("parts: all the uses together", PARTS, '    named = frozenset(part for use in uses for part in parts_of(use))\n', '    named = parts_of(next(iter(uses)))\n'),
    ("parts: a record without a use", ACCEPTED, '        if not resources or not policies:\n', '        if not resources and not policies:\n'),
    ("now: a job without an end", NOW, '    if job is None or job.lease.lease_until is None:', '    if job is None:'),
    ("now: the lease ends", NOW, '    ends = min(job.lease.lease_until, job.deadline)\n', '    ends = job.deadline\n'),
    ("now: the deadline ends", NOW, '    ends = min(job.lease.lease_until, job.deadline)\n', '    ends = job.lease.lease_until\n'),
    ("store: no time is left", STORES, '        if left <= 0:\n', '        if False:\n'),
    ("store: a late write", STORES, '            raise _unavailable("a write without an answer") from None\n        self._left()\n', '            raise _unavailable("a write without an answer") from None\n'),
    ("store: a late read", STORES, '            raise _unavailable("another version")\n        self._left()\n', '            raise _unavailable("another version")\n'),
    ("store: a name that is none", STORES, '        if found.version is not None and not storable_id(found.version):\n', '        if False:\n'),
    ("store: another version", STORES, '        if version is not None and found.version != version:\n', '        if False:\n'),
    ("store: octets are counted before the write", STORES, '        self.traffic.octets_sent += len(data)\n        try:\n            self.store.put(location, data, left)\n', '        try:\n            self.store.put(location, data, left)\n            self.traffic.octets_sent += len(data)\n'),
    ("store: octets that came are counted", STORES, '        self.traffic.octets_received += len(found.data)\n', ''),
    ("plan: another library", STAGING, '        "library": library(),\n', ''),
    ("plan: another layout is not compared", STAGING, '(same_layouts and before["content"] != meant)', '(before["content"] != meant)'),
    ("plan: plans end", STAGING, '    if plans > PLANS_MAX:\n', '    if False:\n'),
    ("plan: only other octets are a fault", STAGING, 'before["faults"] + damaged, ', 'before["faults"] + 1, '),
    ("plan: nothing to set aside", STAGING, '        if decision is not None:\n            raise', '        if False:\n            raise'),
    ("plan: a decision begins anew", STAGING, '        replaces = _replaced(last, "set_aside", decision)\n', '        replaces = _replaced(last, "set_aside", decision)\n        faults = last.body()["faults"]\n'),
    ("stage: too large once it is decoded", STAGING, '        open_file(layout, file.data, records=len(own), decoded_max=bounds.decoded_octets)\n', ''),
    ("proof: one open version", PROOF, '    versions = _require_one_open(union)\n', '    versions = 4\n'),
    ("proof: a closed version is not open", PROOF, 'and key[1:] not in closed)', 'and True)'),
    ("before: the rows are what was sealed", PROOF, '        if (len(rows), semantic_digest(layout, rows)) != (sealed.records, sealed.semantic_digest):\n', '        if False:\n'),
    ("before: the digest and not the count alone", PROOF, '        if (len(rows), semantic_digest(layout, rows)) != (sealed.records, sealed.semantic_digest):\n', '        if len(rows) != sealed.records:\n'),
    ("sealed: what the reader reads", SEAL, '            if rows[file.kind] != file.rows:\n', '            if False:\n'),
    ("sealed: the indexes are followed", SEAL, '        return stored, require_index_followed(opened, rows, names)\n', '        return stored, {"index_entries_followed": 6}\n'),
    ("open: too large once it is decoded", SEAL, 'records=segment.records, decoded_max=bounds.decoded_octets\n', 'records=segment.records\n'),
    ("sets: a tenant without a set", SETS, '    if not manifests and not validations:\n        return ()\n', ''),
    ("sets: the schema of its validation", SETS, 'schema["id"], schema["version"], facts["object_id"],', '"urn:of-the-document", "1", facts["object_id"],'),
    ("sets: the files of the validation", SETS, '        if named[1]["segments"] != body["segments"]:\n', '        if False:\n'),
    ("sets: the chain", SETS, '    _require_chain(scope_id, found)\n', ''),
    ("sets: members that no manifest names", SETS, '    if members or len(validations) != len(manifests):', '    if False:'),
    ("sets: another format", SETS, '    if (body["format"], body["layouts"]) != (FORMAT, LAYOUT_DIGEST):\n', '    if False:\n'),
    ("read: a closure of another beginning", LOOKUP, '        if closed[1]["known_from"] != row["known_from"]:\n', '        if False:\n'),
    ("accepted: an assertion that no group gave", ACCEPTED, '    if len(assertions) != _counted(conn, asked):', '    if False:'),
    ("accepted: the limits of the validator", ACCEPTED, 'read_accepted(conn, tenant_id, group_id, limits)', 'read_accepted(conn, tenant_id, group_id)'),
    ("accepted: an attachment is one", ACCEPTED, '            found[str(kind)] = max(int(count), found.get(str(kind), 0))\n', '            found[str(kind)] = int(count) + found.get(str(kind), 0)\n'),
]  # fmt: skip
# What only PostgreSQL can show.
PG = [
    ("range: too many groups", ACCEPTED, "    if len(groups) > bounds.groups:\n", "    if False:\n"),
    ("range: too many octets", ACCEPTED, "    if row is None or int(row[0]) > bounds.octets:\n", "    if False:\n"),
    ("range: too many assertions", ACCEPTED, "    if _counted(conn, asked) > bounds.assertions:\n", "    if False:\n"),
    ("range: too many edges", ACCEPTED, '            if edges is not None and len(lineage) > edges:\n', '            if False:\n'),
    ("range: an entity of no group", ACCEPTED, "    if not {row[1] for row in entities} | {row[3] for row in closures} <= made:\n", "    if False:\n"),
    ("seal: the lock of the sets", NOW, "    conn.execute(_LOCK, (scope_id,))\n", "    pass\n"),
    ("seal: the plan as it is recorded", SEAL, '        if recorded is None or recorded.ref != plan.ref or recorded.body() != body:\n', '        if recorded is None:\n'),
    ("seal: the code of the plan", SEAL, '"producer": self.producer.to_json(),\n            "store_id"', '"producer": body["producer"],\n            "store_id"'),
    ("seal: the store of the plan", SEAL, '            "store_id": self.store.store_id, "library": library(),\n', '            "library": library(),\n'),
    ("seal: the records of the plan", SEAL, '        if work.retention != plan.retention or meant != {\n', '        if False and meant != {\n'),
    ("seal: the octets again", SEAL, '            found = staged_bytes(calls, planned[file.kind], file)\n', '            found = StoredBytes(file.data)\n'),
    ("seal: who may, again", SEAL, '        now = self._require_writable(conn, tenant_id, asked, authority, work).at\n        return self._record(', '        now = permitted.at\n        return self._record('),
    ("seal: a new attempt", SEAL, 'differing=prepared.plan.ref\n', 'differing=None\n'),
    ("seal: a range that is taken", SEAL, "    if asked.after < at:\n", "    if False:\n"),
    ("seal: a gap", SEAL, "    if asked.after > at:\n", "    if False:\n"),
    ("sets: members and manifest", SETS, '    if len(rows) != len(listed) or {row[:-1] for row in rows} != written:\n', '    if len(rows) != len(listed):\n'),
    ("sets: the copies", SETS, "        if where != expected:\n", "        if False:\n"),
    ("sets: the states", SETS, '            states[s["segment_id"]] == state == AVAILABLE,\n', "            True,\n"),
    ("sets: a record that is not its digest", RECORDS, '    if not is_sealed(body, digest):\n', '    if False:\n'),
    ("sets: more than the bound", RECORDS, "    if len(rows) > most:\n", "    if False:\n"),
    # repair round 1 (ADR-340)
    ("use: the store uses of an entity's change", ACCEPTED, '    + _IN_RANGE.format(at="created_sequence")\n    + " UNION SELECT known_to', '    + _IN_RANGE.format(at="created_sequence") + " AND false"\n    + " UNION SELECT known_to'),
    ("use: the store uses of a closure's change", ACCEPTED, '    + _IN_RANGE.format(at="known_to")\n    + ")) b"\n', '    + _IN_RANGE.format(at="known_to") + " AND false"\n    + ")) b"\n'),
    ("range: one commit has its own limits", ACCEPTED, '    together = len(groups) > 1\n', '    together = True\n'),
    ("range: the scopes that it stands on", ACCEPTED, '    if len(vector) > bounds.frontier:\n', '    if False:\n'),
    ("plan: files that no set of the tenant names", SEAL, '        if not base and has_members(conn, scope):', '        if False:'),
    ("plan: sets of the scope", SEAL, '            if len(base) >= self.bounds.sets:\n', '            if False:\n'),
    ("plan: keys of the scope", SEAL, '            if sum(one.segments[KEY_INDEX].records for one in base) > self.bounds.base_keys:\n', '            if False:\n'),
    ("plan: proved before a byte is stored", SEAL, '        self._proved(conn, asked, work, files)\n', ''),
    ("seal: proved again", SEAL, '        checked = self._proved(conn, asked, work, expected) | followed | {\n', '        checked = dict.fromkeys(CHECKS, 1) | followed | {\n'),
    ("stage: the last plan, before each file", SEAL, '            with conn.transaction():\n                self._require_last(conn, tenant_id, plan, authority)\n', '            with conn.transaction():\n'),
    ("stage: who may, before each file", SEAL, '                permitted = require_writable(\n                    conn, self.gates, tenant_id, plan.asked.scope_id, authority, plan.retention,\n                    prepared.parts,\n                )  # fmt: skip\n', '                permitted = Permitted(datetime.now().astimezone(), 60.0)\n'),
    ("stage: a plan that is committed", SEAL, '            return\n        _require_idle(conn)\n', '            return\n'),
    ("aside: a set that is sealed", SEAL, '        if prepared.sealed is not None:\n            raise CommitRefusal("segment_range_taken"', '        if False:\n            raise CommitRefusal("segment_range_taken"'),
    ("orphan: a range that was taken", STAGING, '            and plan.asked.after == end\n', ''),
    ("orphan: another epoch", STAGING, '            and plan.body()["policy_epoch"] == epoch\n', ''),
    ("proof: a parent of another scope, by the rows", PROOF, '        if missing := [name for name in named if name not in found]:\n', '        if missing := []:\n'),
    # repair round 2 (ADR-341)
    ("plan: who may, before it is recorded", SEAL, '        now = self._require_writable(conn, tenant_id, asked, authority, work).at\n        plan = record_attempt(', '        now = datetime.now().astimezone()\n        plan = record_attempt('),
    ("long work: the locks are given back", SEAL, '        with conn.transaction(force_rollback=True):\n            return self._require_writable(', '        with conn.transaction():\n            return self._require_writable('),
    ("plan: one that could not be listed", SEAL, '(conn, asked.scope_id, PLAN, tenant_id) >= self.bounds.plans\n', '(conn, asked.scope_id, PLAN, tenant_id) < 0\n'),
    ("plan: what was found, for who takes each step", SEAL, 'self._plan(conn, tenant_id, asked, authority, differing=differing)', 'self._plan(conn, tenant_id, asked, authority)'),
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
