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
T = (
    "tests/engine/content_inspection",
    "tests/engine/workbench/content_inspection",
    "tests/engine/canonical_content/test_single_partitions.py",
)

OFFLINE = [
    # who may be told
    ("told: a withheld change", READS, '    if verdict is False:\n        raise refuse(ABSENT, "absent")\n', ""),
    ("told: a change nobody can judge", READS, "    require(verdict is True, UNKNOWN)\n", ""),
    ("told: a use that is not stated", READS, "None if under.use is None else uses", "True if under.use is None else uses"),
    ("told: every record", READS, "uses.all_stand(under.use, [under.scope_id], under.nodes)", "uses.all_stand(under.use, [under.scope_id], under.nodes[:1])"),
    ("told: every use", READS, "        for under in change.under\n    ])", "        for under in change.under[:1]\n    ])"),
    ("told: judged before it is read", READS, "        require_told(self.uses, change)\n        self.judged", "        self.judged"),
    ("told: judged again", READS, "        require_told(last, change)\n", ""),
    ("told: judged last by the witness", READS, "clock(conn), True, scopes)", "clock(conn), False, scopes)"),
    ("told: no change", READS, '        if change is None:\n            raise refuse(ABSENT, "absent")\n', '        if change is None:\n            raise refuse(UNKNOWN, "unavailable")\n'),
    ("told: rows that do not say who", READS, "            except CommitRefusal:  # rows", "            except ZeroDivisionError:  # rows"),
    ("use: each record asked of the repairs", USES, "*map(self._free, nodes)", "*map(self._free, nodes[:1])"),
    ("use: of nothing nobody can say it", USES, "if not verdicts or not nodes:", "if not verdicts:"),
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
    ("partition: its entry", READS, '            verify_partition(whole, stored.ref, lambda _: Resolved("", body), ContentLimits())\n', ""),
    ("partition: its records", READS, "            _require_judged(change, decode_partition(body))\n", ""),
    ("partition: a partition alone", READS, '        if node[0] != PARTITION_KIND:\n            raise refuse(ABSENT, "absent")\n', ""),
    ("artifact: three kinds", READS, '        if node[0] not in KINDS:\n            raise refuse(ABSENT, "absent")\n', ""),
    ("attachment: its schema", READS, '            require(conforms(dict(body), D202, ATTACHMENT), "attachment_body_differs", node[1])\n', ""),
    ("attachment: its records", READS, "            _require_judged(change, {_SUPPORT: [body]})\n", ""),
    ("commit: partitions of this one", READS, '            require(inside, "partition_of_another_commit", manifest.id)\n', ""),
    ("commit: another refusal than missing", READS, "        require(state == _MISSING, state or UNKNOWN, manifest.id)\n", ""),
    ("commit: the two readings agree", READS, "        require(not all(kept), UNKNOWN, manifest.id)  # the two readings disagree\n", ""),
    # one partition of a manifest (the content owner)
    ("content: bounds before any partition", UNION, "    _require_bounded(entries, limits)\n    refs =", "    refs ="),
    ("content: pinned once at its ordinal", UNION, '    if len(named) != 1 or entries[named[0]]["ordinal"] != named[0]:\n        raise refuse("partition_unpinned", "the manifest does not pin it once at its ordinal")\n', ""),
    ("content: one that is gone", UNION, '    if found is None:\n        raise refuse("partition_unavailable", f"partition {named[0]}", "unavailable")\n    return found\n', "    return found\n"),
    ("content: one that is too large", UNION, '    if entry["byte_count"] > limits.max_partition_bytes:\n        raise _oversize(f"partition {index} exceeds the admitted partition bound")\n    found = resolve(ref)\n    if found is None or', "    found = resolve(ref)\n    if found is None or"),
    # the routes
    ("route: a tenant", OWNER, '        if grant.tenant_id is None:\n            raise CommandRefusal("forbidden", 403, "platform_scope_required")\n', ""),
    ("route: known parameters", OWNER, '        if set(query) - _PARAMETERS[operation_id]:\n            raise CommandRefusal("invalid_request", 400, "query_parameters")\n', ""),
    ("route: a parameter's length", OWNER, 'if not 1 <= len(value) <= ID_MAX or "\\x00" in value:', "if False:"),
    ("route: an identifier's length", OWNER, 'if not 1 <= len(identifier) <= ID_MAX or "\\x00" in identifier:', "if False:"),
    ("route: kind is required", OWNER, '        if kind is None:\n            raise CommandRefusal("invalid_request", 400, "kind_parameter")\n', ""),
    ("route: another kind", OWNER, "if kind not in KINDS:", "if False:"),
    ("route: the parameters name it", OWNER, 'if node[0] != kind or query.get("version", node[2]) != node[2]:', "if False:"),
    ("route: a commit's cursor is checked first", OWNER, "        asked = ListQuery(COMMIT, grant, group_id, None, cursor, PARTITIONS_MAX)\n        self.cursors.verify(asked)\n", "        asked = ListQuery(COMMIT, grant, group_id, None, cursor, PARTITIONS_MAX)\n"),
    ("route: a page's cursor is checked first", OWNER, 'query.get("cursor"), CHUNK_BYTES)\n        self.cursors.verify(asked)\n', 'query.get("cursor"), CHUNK_BYTES)\n'),
    ("route: a cursor of this content", OWNER, "[_exact(found.ref)]", '[""]'),
    ("route: a cursor of what was there", OWNER, "[found.manifest.digest, kept]", "[found.manifest.digest]"),
    ("route: the last page", OWNER, "if after < size else None", "if after <= size else None"),
    ("route: a refusal is released", OWNER, "                return reading.judged, refusal\n", "                raise\n"),
    ("route: a refusal nobody was judged for", OWNER, "                if reading.judged is None:\n                    raise\n", ""),
    ("route: the epoch again", OWNER, "if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):", "if False:"),
    ("route: nothing connected", OWNER, '    if owner is None:\n        raise CommandRefusal("dependency_unavailable", 503, "content_inspection_unavailable")\n', ""),
    ("route: absent is 404", OWNER, '    if refusal.disposition == "absent":\n        return CommandRefusal("absent", 404, refusal.code)\n', ""),
    ("route: nobody can say", OWNER, '    if refusal.code == UNKNOWN:\n        return CommandRefusal("current_authority_unknown", 503, refusal.code)\n', ""),
    ("route: its own words", OWNER, "_DETAIL.get(refusal.code, NOT_EXACT)", "NOT_EXACT"),
    ("route: the clock", OWNER, '            raise CommandRefusal("dependency_unavailable", 503, "content_clock") from None\n', "            raise\n"),
    # the documents
    ("wire: a missing partition is not named", PROJ, " if kept]", "]"),
    ("wire: how many are missing", PROJ, '"missing_partition_count": found.kept.count(False)', '"missing_partition_count": 0'),
    ("wire: what was not compared", PROJ, "([] if found.whole else [MISSING, NOT_COMPARED])", "[]"),
    ("wire: a name no path can carry", PROJ, "            unnamed = True\n", "            pass\n"),
    ("wire: a manifest beyond an answer", PROJ, "    if not _fits([document, links]):\n", "    if False:\n"),
    ("wire: a partition beyond an answer", PROJ, "    _require_fits(found.body)\n", ""),
    ("wire: where to read it", PROJ, "next_operation_ids=(PAGES,)", "next_operation_ids=()"),
    ("wire: ASCII bytes", PROJ, "len(json.dumps(body))", "len(json.dumps(body, ensure_ascii=False))"),
    ("wire: one page", PROJ, "found.data[start : start + CHUNK_BYTES]", "found.data[start:]"),
    ("wire: one page's offset", PROJ, '"byte_offset": start', '"byte_offset": 0'),
    ("wire: the partitions of this page", PROJ, "found.kept[start:]", "found.kept"),
    ("wire: a tag of what was there", PROJ, "[found.manifest.to_json(), list(found.kept)]", "[found.manifest.to_json()]"),
    ("wire: a long name is never cut", PROJ, "if max(len(ref.id), len(ref.version)) > ID_MAX:", "if False:"),
]  # fmt: skip
# What only PostgreSQL can show: the SQL text and the reading of its rows.
PG = [
    ("sql: one manifest", STORED, 'require(len(named) == 1, "accepted_rows_differ", group_id)', "pass"),
    ("sql: a registration has no content", STORED, "        if kind != MANIFEST_KIND:\n            return None  # a registration of native handles has no content\n", ""),
    ("sql: the derive use", STORED, '@.gate_act == "derive"', '@.gate_act != "derive"'),
    ("sql: the use of the same scope", STORED, "? (@.scope_id == $scope).", "? (@.scope_id != $scope)."),
    ("sql: a member without a use", STORED, 'b" LEFT JOIN LATERAL jsonb_path_query(', 'b" JOIN LATERAL jsonb_path_query('),
    ("sql: the assertions of this commit", STORED, 'v.known_from = m.knowledge_sequence WHERE', "v.known_from <= m.knowledge_sequence WHERE"),
    ("sql: each assertion's own use", STORED, "b\" array_agg(v.proposal_effect_id::text)\" + _OF_GROUP + b\" GROUP BY 1, 2 LIMIT %s\"", "b\" array_agg(v.proposal_effect_id::text)\" + _OF_GROUP + b\" GROUP BY 1, 2 ORDER BY 2 LIMIT least(%s, 1)\""),
    ("sql: the attachments of this commit", STORED, "c.knowledge_sequence = m.knowledge_sequence\"\n    b\" AND c.kind", "c.knowledge_sequence <= m.knowledge_sequence\"\n    b\" AND c.kind"),
    ("sql: what an attachment supports", STORED, "            beside.append(((str(scope), (ATTACHMENT, str(name), str(version))), named))\n", ""),
    ("sql: the commit of an artifact", STORED, "AND m.knowledge_sequence = c.knowledge_sequence\"\n    b\" WHERE c.kind", "AND m.knowledge_sequence >= 1\"\n    b\" WHERE c.kind"),
    ("sql: the exact version", STORED, "WHERE c.kind = %s AND c.artifact_id = %s AND c.version = %s", "WHERE c.kind = %s AND c.artifact_id = %s AND c.version <> %s"),
    ("sql: the tenant", STORED, "        view = read_group(conn, tenant_id, group_id)\n", '        view = read_group(conn, "t1", group_id)\n'),
]  # fmt: skip


def near(path: str) -> tuple[str, ...]:
    """The tests beside a file."""
    return T[1:2] if "workbench" in path else T[2:] if path == UNION else T[:1]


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
