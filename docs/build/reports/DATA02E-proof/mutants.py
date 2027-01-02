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

READS = "engine/content_inspection/reads.py"
RECORDS = "engine/content_inspection/records.py"
STORED = "engine/content_inspection/stored.py"
UNION = "engine/canonical_content/union.py"
USES = "engine/normalization/current_use.py"
OWNER = "engine/workbench/content_inspection/owner.py"
PROJ = "engine/workbench/content_inspection/projection.py"
NAMES = "engine/workbench/path_names.py"
HELD = "engine/repair_runs/containment.py"
HOLDS = "engine/repair_runs/holds.py"
T = (
    "tests/engine/content_inspection",
    "tests/engine/workbench/content_inspection",
    "tests/engine/canonical_content/test_single_partitions.py",
    "tests/engine/workbench/causal_lineage/test_artifact_reads.py",
    "tests/engine/repair_runs/test_plans_and_actions.py",
    "tests/engine/repair_runs/test_stored_holds.py",
    "tests/engine/normalization/test_kept_runs.py",
)

OFFLINE = [
    # who may be told
    ("told: a withheld change", READS, '    if verdict is False:\n        raise refuse(ABSENT, "absent")\n', ""),
    ("told: a change nobody can judge", READS, "    require(verdict is True, UNKNOWN)\n", ""),
    ("told: a use that is not stated", READS, "None if one.use is None else uses", "True if one.use is None else uses"),
    ("told: every record", READS, "verdicts += map(uses.free, records)", "verdicts += map(uses.free, [*records][:1])"),
    ("told: every use", READS, "    for one in under:\n", "    for one in under[:1]:\n"),
    ("told: under no use at all", READS, "[] if under else [None]", "[]"),
    ("told: what names the content", READS, "*(uses.unnamed(node, scope) for scope, node in content)", ""),
    ("told: judged before it is read", READS, "        require_told(self.uses, change.under, change.content)\n        self.judged", "        self.judged"),
    ("told: judged again", READS, "        require_told(last, change.under, change.content)\n", ""),
    ("told: the scopes in order first", READS, "(under.scope_id for under in change.under))", "())"),
    ("told: half a change says no", READS, "told(self.uses, change.under, change.artifacts) is False", "False"),
    ("told: half a change never says yes", READS, "refuse(ABSENT, \"absent\") if no else refuse(UNKNOWN, \"unavailable\")", "refuse(ABSENT, \"absent\")"),
    ("told: a database error stays itself", READS, "except (CommitRefusal, psycopg.Error):", "except CommitRefusal:"),
    ("told: an answer of another shape", READS, "    require(found is None or type(found) in kinds, UNKNOWN)\n", ""),
    ("content: the receipt", RECORDS, "            *((scope, signed) for scope in members))", "            *((scope, signed) for scope in ()))"),
    ("content: what else it accepted", RECORDS, "(*((scope, node) for node, (scope, _) in artifacts.items()),", "(*((scope, node) for node, (scope, _) in {}.items()),"),
    ("told: judged last by the witness", READS, "clock(conn), True, scopes)", "clock(conn), False, scopes)"),
    ("told: no change", READS, '        if change is None:\n            raise refuse(ABSENT, "absent")\n', '        if change is None:\n            raise refuse(UNKNOWN, "unavailable")\n'),
    ("told: rows that do not say who", READS, "            except CommitRefusal:  # rows", "            except ZeroDivisionError:  # rows"),
    ("use: of no scope nobody can say it", USES, "every([*verdicts, self._free(node)]) if verdicts else None", "every([*verdicts, self._free(node)])"),
    ("use: the use itself", USES, "every([*verdicts, self._free(node)])", "self._free(node)"),
    ("use: an answer that is no bool", USES, "return not said if type(said) is bool else None", "return not said"),
    ("use: who knows of no repair", USES, "_not(None if held is None else held.names(node, scope_id))", "_not(held is not None and held.names(node, scope_id))"),
    ("repairs: a root is named", HELD, "or named in self.roots ", ""),
    ("repairs: what the graph reached is named", HELD, "or named in self.held ", ""),
    ("repairs: its scope is held whole", HELD, " or scope_id in self.scopes", ""),
    ("repairs: all is held", HELD, "            self.whole or named in", "            named in"),
    ("repairs: one that is over", HELD, "return self.effective and (\n            self.whole", "return True and (\n            self.whole"),
    ("repairs: every plan", HOLDS, "any(plan.names(node, scope_id) for plan in self.plans)", "any(plan.names(node, scope_id) for plan in self.plans[:1])"),
    ("repairs: a plan that could not be read", HOLDS, "return self.whole or any(plan.names", "return any(plan.names"),
    # the exact bodies
    ("exact: kept", READS, '    require(stored.body is not None, "content_not_kept", stored.ref.id)\n', ""),
    ("exact: a known digest", READS, '    require(stored.profile == _PROFILE, "content_digest_unknown", stored.ref.id)\n', ""),
    ("exact: the digest", READS, "same = digest == stored.ref.digest and body", "same = body"),
    ("exact: the name", READS, ' and body.get("artifact") == stored.ref.to_json()', ""),
    ("exact: what has no digest", READS, "except (CodecError, SubjectError):", "except ZeroDivisionError:"),
    ("manifest: as many as were judged", READS, '        require(counts == judged, "accepted_rows_differ", change.group_id)\n', ""),
    ("manifest: a category nobody owns", READS, "                require(counts[COUNT_NAMES[category]] == 0, UNSTATED, category)\n", "                pass\n"),
    ("manifest: inline records", READS, "            _require_judged(change, body)\n        else:  # an entry", "            pass\n        else:  # an entry"),
    ("manifest: the names in an entry", READS, '            require(named <= _keys(change), "accepted_rows_differ", change.group_id)\n', ""),
    ("manifest: both ends of an entry", READS, "(\"first_effect_key\", \"last_effect_key\")", "(\"first_effect_key\",)"),
    ("partition: its entry", READS, '            verify_partition(whole, stored.ref, lambda _: Resolved("", body), ContentLimits())\n', ""),
    ("partition: its records", READS, "            _require_judged(change, decode_partition(body))\n", ""),
    ("partition: its attachments", READS, "effects <= change.effects and support <= change.attachments", "effects <= change.effects"),
    ("partition: a partition alone", READS, '        if node[0] != PARTITION_KIND:\n            raise refuse(ABSENT, "absent")\n', ""),
    ("artifact: three kinds", READS, '        if node[0] not in KINDS:\n            raise refuse(ABSENT, "absent")\n', ""),
    ("attachment: its schema", READS, '            require(conforms(dict(body), D202, ATTACHMENT), "attachment_body_differs", node[1])\n', ""),
    ("attachment: its records", READS, "            _require_judged(change, {_SUPPORT: [body]})\n", ""),
    ("commit: partitions of this one", READS, "            require(own, \"partition_of_another_commit\", change.group_id)\n", ""),
    ("commit: the inspection of this manifest", READS, "found is None or found.manifest != manifest", "found is None"),
    ("commit: as many partitions", READS, "len(found.partitions) == len(entries) and all(", "all("),
    ("commit: each in its scope and sequence", READS, "parts.get(node) == change.artifacts[node]", "node in parts"),
    ("commit: another refusal than missing", READS, "        require(found.structural == _MISSING, found.structural, manifest.id)\n", ""),
    ("commit: the two readings agree", READS, "        require(not all(kept), UNKNOWN, manifest.id)  # the two readings disagree\n", ""),
    # one partition of a manifest (the content owner)
    ("content: bounds before any partition", UNION, "    _require_bounded(entries, limits)\n    refs =", "    refs ="),
    ("content: pinned once at its ordinal", UNION, '    if len(named) != 1 or entries[named[0]]["ordinal"] != named[0]:\n        raise refuse("partition_unpinned", "the manifest does not pin it once at its ordinal")\n', ""),
    ("content: one that is gone", UNION, "    if found is None:\n        raise refuse(\"partition_unavailable\", f\"partition {named[0]}\", \"unavailable\")\n", ""),
    ("content: complete", UNION, "    if manifest[\"complete\"] is not True:\n        raise refuse(\"content_incomplete\", \"the manifest is not complete\")\n    refs", "    refs"),
    ("content: each once", UNION, "    if len({(ref.kind, ref.id, ref.version) for ref in refs}) != len(refs):\n        raise refuse(\"partition_repeated\", \"a partition is pinned twice\")\n    if manifest[", "    if manifest["),
    ("content: as many as stated", UNION, "manifest[\"partition_count\"] != len(refs):\n        raise refuse(\"partition_count\", \"partition_count is not the number of partitions\")\n    for index, (one", "False:\n        pass\n    for index, (one"),
    ("content: ranges that ascend", UNION, "if not _byte_order(one[\"last_effect_key\"]) < _byte_order(later[\"first_effect_key\"]):", "if False:"),
    ("content: one alone, listed", UNION, "    _require_listed(body, entries)\n    found", "    found"),
    ("content: one alone, its total", UNION, "    _require_total(body, entries)\n    return found", "    return found"),
    ("content: some kept, their total", UNION, "    _require_total(body, entries)\n    return kept", "    return kept"),
    ("content: one that is too large", UNION, '    if entry["byte_count"] > limits.max_partition_bytes:\n        raise _oversize(f"partition {index} exceeds the admitted partition bound")\n    found = resolve(ref)\n    if found is None or', "    found = resolve(ref)\n    if found is None or"),
    # the routes
    ("route: a tenant", OWNER, '        if grant.tenant_id is None:\n            raise CommandRefusal("forbidden", 403, "platform_scope_required")\n', ""),
    ("route: known parameters", OWNER, '        if set(query) - _PARAMETERS[operation_id]:\n            raise CommandRefusal("invalid_request", 400, "query_parameters")\n', ""),
    ("route: a parameter's length", OWNER, 'if not 1 <= len(value) <= ID_MAX or "\\x00" in value:', "if False:"),
    ("route: an identifier's length", OWNER, 'if not 1 <= len(identifier) <= ID_MAX or "\\x00" in identifier:', "if False:"),
    ("route: kind is required", OWNER, '        if kind is None:\n            raise CommandRefusal("invalid_request", 400, "kind_parameter")\n', ""),
    ("route: another kind", OWNER, "if kind not in KINDS:", "if False:"),
    ("route: version is required", OWNER, "        if version is None:\n", "        version = version or \"1\"\n        if False:\n"),
    ("route: a partition's name by its spelling", OWNER, "            raise CommandRefusal(\"invalid_request\", 400, \"identifier\")\n        found, now", "            raise CommandRefusal(\"absent\", 404, \"identifier\")\n        found, now"),
    ("route: a page's cursor is of one kind, ID and version", OWNER, "\"\\x00\".join(node), None, query.get(\"cursor\")", "identifier, None, query.get(\"cursor\")"),
    ("route: a commit's cursor is of one group", OWNER, "ListQuery(COMMIT, grant, group_id, None", "ListQuery(COMMIT, grant, \"\", None"),
    ("name: its exact spelling", NAMES, " or _spelled((kind, name, version)) != identifier:", ":"),
    ("name: no NUL", NAMES, "\"\\x00\" in kind + name + version or ", ""),
    ("name: none that is too long", NAMES, "    if len(name) > ID_MAX:\n        raise CommandRefusal", "    if False:\n        raise CommandRefusal"),
    ("route: a commit's cursor is checked first", OWNER, "        asked = ListQuery(COMMIT, grant, group_id, None, cursor, PARTITIONS_MAX)\n        self.cursors.verify(asked)\n", "        asked = ListQuery(COMMIT, grant, group_id, None, cursor, PARTITIONS_MAX)\n"),
    ("route: a page's cursor is checked first", OWNER, 'query.get("cursor"), CHUNK_BYTES)\n        self.cursors.verify(asked)\n', 'query.get("cursor"), CHUNK_BYTES)\n'),
    ("route: a cursor of this content", OWNER, "[_exact(found.ref)]", '[""]'),
    ("route: a cursor of what was there", OWNER, "[found.manifest.digest, kept]", "[found.manifest.digest]"),
    ("route: the last page", OWNER, "if after < size else None", "if after <= size else None"),
    ("route: a refusal is released", OWNER, "                return reading.judged, refusal\n", "                raise\n"),
    ("route: a refusal nobody was judged for", OWNER, "                if reading.judged is None:\n                    raise\n", ""),
    ("route: the epoch again", OWNER, "if again.policy_epoch != grant.policy_epoch:", "if False:"),
    ("route: a refusal is judged again", OWNER, "            at = self.reader.released(conn, tenant, change, self.now)\n            if isinstance(found, CommitRefusal):\n                raise found\n", "            if isinstance(found, CommitRefusal):\n                raise found\n            at = self.reader.released(conn, tenant, change, self.now)\n"),
    ("route: nothing connected", OWNER, '    if owner is None:\n        raise CommandRefusal("dependency_unavailable", 503, "content_inspection_unavailable")\n', ""),
    ("route: absent is 404", OWNER, '    if refusal.disposition == "absent":\n        return CommandRefusal("absent", 404, refusal.code)\n', ""),
    ("route: nobody can say", OWNER, "if refusal.code in (UNKNOWN, UNSTATED):", "if refusal.code == UNSTATED:"),
    ("route: a record that no owner answers for", OWNER, "if refusal.code in (UNKNOWN, UNSTATED):", "if refusal.code == UNKNOWN:"),
    ("route: and why", OWNER, "NOBODY_SAYS if refusal.code == UNSTATED else None", "None"),
    ("route: its own words", OWNER, "_DETAIL.get(refusal.code, NOT_EXACT)", "NOT_EXACT"),
    ("route: the clock", OWNER, '            raise CommandRefusal("dependency_unavailable", 503, "content_clock") from None\n', "            raise\n"),
    # the documents
    ("wire: a missing partition is not named", PROJ, " if kept]", "]"),
    ("wire: how many are missing", PROJ, '"missing_partition_count": found.kept.count(False)', '"missing_partition_count": 0'),
    ("wire: what was not compared", PROJ, "[] if found.whole else [MISSING, NOT_COMPARED]", "[]"),
    ("wire: a name no path can carry is said", PROJ, "[UNLINKED] * (len(linked) < len(links))", "[]"),
    ("wire: a name that is too long", PROJ, "    except CommandRefusal:\n        return \"\"\n", "    except ZeroDivisionError:\n        return \"\"\n"),
    ("wire: a link longer than an identifier", PROJ, "if len(name) > ID_MAX or not", "if not"),
    ("wire: a link that no route takes", PROJ, " or not addressable(path, name):", ":"),
    ("wire: one of several members", PROJ, "[SEVERAL] * (len(change.members) > 1)", "[]"),
    ("wire: what is still owed", PROJ, "[OWED] * change.owed", "[]"),
    ("wire: a note takes nothing away", PROJ, "\"partial\" if omissions else", "\"partial\" if [*omissions, *notes, *unlinked] else"),
    ("wire: room for the state", PROJ, "RESPONSE_BYTES - ENVELOPE_BYTES", "RESPONSE_BYTES"),
    ("wire: what fits without the manifest", PROJ, "        _require_fits([document, links])\n", ""),
    ("wire: the digest of the whole body", PROJ, "selected_bytes_digest([found.data]).hex", "selected_bytes_digest([found.data[start : start + CHUNK_BYTES]]).hex"),
    ("wire: a manifest beyond an answer", PROJ, "    if not _fits([document, links]):\n", "    if False:\n"),
    ("wire: a partition beyond an answer", PROJ, "    _require_fits(found.body)\n", ""),
    ("wire: where to read it", PROJ, "next_operation_ids=(PAGES,)", "next_operation_ids=()"),
    ("wire: ASCII bytes", PROJ, "len(json.dumps(body))", "len(json.dumps(body, ensure_ascii=False))"),
    ("wire: one page", PROJ, "found.data[start : start + CHUNK_BYTES]", "found.data[start:]"),
    ("wire: one page's offset", PROJ, '"byte_offset": start', '"byte_offset": 0'),
    ("wire: the partitions of this page", PROJ, "found.kept[start:]", "found.kept"),
    ("wire: a tag of what was there", PROJ, "[found.manifest.to_json(), list(found.kept)]", "[found.manifest.to_json()]"),
    ("wire: a long name is never cut", PROJ, "if max(len(ref.id), len(ref.version)) > ID_MAX:", "if False:"),
    # what is made of the rows
    ("rows: one manifest", STORED, "len(named) != 1 or records", "records"),
    ("rows: a registration has no content", STORED, "        if len(named) == 1 and named[0][1] != MANIFEST_KIND:\n            return None  # a registration of native handles has no content\n", ""),
    ("rows: equal uses are one", STORED, "under = _once((*self._own(conn, group_id, kept), *assertions, *supported))", "under = (*self._own(conn, group_id, kept), *assertions, *supported)"),
    ("rows: no more records", STORED, " or records > RECORDS_MAX", ""),
    ("rows: no more uses", STORED, " or len(under) > USES_MAX", ""),
    ("rows: no more artifacts", STORED, "            or len(artifacts) > ARTIFACTS_MAX\n", ""),
    ("rows: as many records as the bound", STORED, "records > RECORDS_MAX", "records >= RECORDS_MAX"),
    ("rows: as many uses as the bound", STORED, "len(under) > USES_MAX", "len(under) >= USES_MAX"),
    ("rows: as many artifacts as the bound", STORED, "len(artifacts) > ARTIFACTS_MAX", "len(artifacts) >= ARTIFACTS_MAX"),
    ("rows: attachments are records too", STORED, "sum(len(u.nodes) for u in assertions) + len(attached)", "sum(len(u.nodes) for u in assertions)"),
    ("rows: what an attachment supports", STORED, "                nodes[ASSERTION, str(assertion), str(its_version)] = None\n", ""),
    ("rows: the scope of what it supports", STORED, "Under(str(its_scope or columns[0][0]), use", "Under(str(columns[0][0]), use"),
    ("rows: the change's own attachments", STORED, "tuple(kept.get(str(scope), ()))", "()"),
    # repair round 2, at the end: the numbers above stay
    ("told: the scope of what a repair names", READS, "uses.unnamed(node, scope) for", 'uses.unnamed(node, "") for'),
    ("told: each record once", READS, "    records = dict[Node, None]()\n    for one in under:\n        verdicts.append(None if one.use is None else uses.current(one.use, one.scope_id))\n        records.update(dict.fromkeys(one.nodes))\n", "    records = list[Node]()\n    for one in under:\n        verdicts.append(None if one.use is None else uses.current(one.use, one.scope_id))\n        records += one.nodes\n"),
    ("content: the receipt in each member's scope", RECORDS, "for scope in members))", "for scope in list(members)[:1]))"),
    ("rows: a use in each of its scopes", STORED, "key = one.scope_id, repr(one.use)", 'key = "", repr(one.use)'),
    ("rows: the content of what is half read", STORED, "Partly(under, content_of(artifacts, view.receipt_ref, members))", "Partly(under, ())"),
    ("rows: what is still owed", STORED, 'any(state != "done" for _, state in view.outboxes)', "False"),
    ("rows: what is no longer owed", STORED, 'any(state != "done" for _, state in view.outboxes)', "bool(view.outboxes)"),
]  # fmt: skip
# What only PostgreSQL can show: the SQL text and the reading of its rows.
PG = [
    ("sql: the derive use", USES, "@.gate_act == \"derive\"", "@.gate_act != \"derive\""),
    ("sql: the use of the same scope", USES, "(@.scope_id == $scope)", "(@.scope_id != $scope)"),
    ("sql: a member without a use", STORED, 'b" LEFT JOIN LATERAL jsonb_path_query(', 'b" JOIN LATERAL jsonb_path_query('),
    ("sql: the assertions of this commit", STORED, 'v.known_from = m.knowledge_sequence WHERE', "v.known_from <= m.knowledge_sequence WHERE"),
    ("sql: each assertion's own use", STORED, "group_id = %s LIMIT %s) r\"\n    b\" GROUP BY 1, 2 LIMIT %s\"\n)\n# The", "group_id = %s LIMIT %s) r\"\n    b\" GROUP BY 1, 2 LIMIT least(%s, 1)\"\n)\n# The"),
    ("sql: a name stays with its version", STORED, "array_agg(r.version ORDER BY r.id COLLATE \"C\", r.version COLLATE \"C\"), array_agg(r.effect)", "array_agg(r.version ORDER BY r.version COLLATE \"C\"), array_agg(r.effect)"),
    ("sql: what this commit accepted", STORED, "c.knowledge_sequence = m.knowledge_sequence\"\n    b\" WHERE m.group_id = %s AND c.kind <>", "c.knowledge_sequence <= m.knowledge_sequence\"\n    b\" WHERE m.group_id = %s AND c.kind <>"),
    ("sql: a body in its scopes", STORED, " AND scope_id = ANY(%s)", " AND scope_id <> ALL(%s)"),
    ("sql: the attachments of this commit", STORED, "c.knowledge_sequence = m.knowledge_sequence\"\n    b\" AND c.kind", "c.knowledge_sequence <= m.knowledge_sequence\"\n    b\" AND c.kind"),
    ("sql: the commit of an artifact", STORED, "AND m.knowledge_sequence = c.knowledge_sequence\"\n    b\" WHERE c.kind", "AND m.knowledge_sequence >= 1\"\n    b\" WHERE c.kind"),
    ("sql: the exact version", STORED, "WHERE c.kind = %s AND c.artifact_id = %s AND c.version = %s", "WHERE c.kind = %s AND c.artifact_id = %s AND c.version <> %s"),
    ("sql: the tenant", STORED, "        view = read_group(conn, tenant_id, group_id)\n", '        view = read_group(conn, "t1", group_id)\n'),
]  # fmt: skip


def near(path: str) -> tuple[str, ...]:
    """The tests beside a file."""
    if path in (HELD, HOLDS):
        return T[4:6]
    return T[1:2] if "workbench" in path else T[2:3] if path == UNION else T[:1] + T[6:] if path == USES else T[:1]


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
