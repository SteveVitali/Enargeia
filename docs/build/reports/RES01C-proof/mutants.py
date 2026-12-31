# ruff: noqa: E501
"""Removal mutants of ``engine.reconciliation`` and its reads: each takes one guard away, and a test
must fail.

    python mutants.py <copy of the repository> offline|pg[:which] <runner command...>

Works on a throwaway copy only (``git archive``), never on a checkout. The runner is the shared
test runner's command line up to the test paths. A refused run (75, 76, 99) stops the script: it
is no result. The unchanged code must pass first.
``:12`` starts at the mutant of that number, to go on after a refusal; ``:3,12,`` runs only those."""

import pathlib
import subprocess
import sys

T = ("tests/engine/reconciliation", "tests/engine/workbench/reconciliation",
     "tests/engine/semantic_acceptance/test_act.py")  # fmt: skip
JUDGE, VALUES, DEP, POLICY, ATT, ROWS, READS, STORED = (
    f"engine/reconciliation/{n}.py"
    for n in ("judgement", "values", "dependence", "policy", "attachments", "attachment_rows",
              "reads", "stored_questions")
)  # fmt: skip
OWNER, PROJ = (f"engine/workbench/reconciliation/{n}.py" for n in ("owner", "projection"))
SHARED = "engine/workbench/released_reads.py"
ACT, LOGIC = "engine/semantic_acceptance/act.py", "engine/interpreter/logic.py"
_VECTOR = '        require(coherent is True, "inconsistent_knowledge_vector", "invalid")\n'
_LOOKUP = """        question = self._questions.get(question_id) or self.records.question(
            conn, tenant_id, question_id
        )
        if question is None:
            raise refuse(ABSENT, "absent")
"""
OFFLINE = [
    # what is said together
    ("judge: a missing side", JUDGE, "    if missing:\n        return \"unavailable\", reasons\n", ""),
    ("judge: conflict before missing", JUDGE, "    if conflicts:\n        return \"conflict\", reasons\n    if missing:\n        return \"unavailable\", reasons\n", "    if missing:\n        return \"unavailable\", reasons\n    if conflicts:\n        return \"conflict\", reasons\n"),
    ("judge: undecided", JUDGE, "if undecided or not found.values:", "if not found.values:"),
    ("judge: nothing asserted", JUDGE, "if undecided or not found.values:", "if undecided:"),
    ("judge: set or single", JUDGE, '"supported_set" if facts.multiplicity == "many" else "supported_single"', '"supported_single"'),
    ("judge: unknown policy", JUDGE, 'if policy is None or (authority is not None and not said and not unread):', 'if authority is not None and not said and not unread:'),
    ("judge: silent authority", JUDGE, 'if policy is None or (authority is not None and not said and not unread):', 'if policy is None:'),
    ("judge: silent beside an unread one", JUDGE, ' and not said and not unread):', ' and not said):'),
    ("judge: an unread source is no dissent", JUDGE, 'unread = [s for s in ordered if authority is not None and s.resources is None]', 'unread = []'),
    ("judge: an unread source is missing", JUDGE, 'missing=missing or bool(unread)', 'missing=missing'),
    ("judge: a strategy nobody has", JUDGE, '    require(known, "reconciliation_policy_unsupported", "invalid")\n', ''),
    ("judge: authority applies", JUDGE, "if authority is not None and not _applies(authority, question, facts):", "if False:"),
    ("judge: authority's period", JUDGE, "return period and authority.predicate", "return authority.predicate"),
    ("judge: authority's subject", JUDGE, " and authority.subject_type == facts.subject_type", ""),
    ("judge: authority's predicate", JUDGE, "authority.predicate == named and ", ""),
    ("judge: every source named", JUDGE, "bool(statement.resources) and statement.resources <= authority.resources", "bool(statement.resources & authority.resources if statement.resources else False)"),
    ("judge: other extents", JUDGE, "    if any(_may_contradict(found, s, facts) for s in _distinct(beside.other_extents)):\n        undecided.append(\"other_valid_extent_undecided\")\n", ""),
    ("judge: one that says the same", JUDGE, "found.setdefault(s.saying or s.ref, s)", 'found.setdefault("", s)'),
    ("judge: dissent", JUDGE, '    if others.statements:\n        notes.append("dissent_kept")\n', ''),
    ("judge: every dissent", JUDGE, 'dissent=(*others.alternatives(found), *others.others()),', 'dissent=others.alternatives(found),'),
    ("judge: too many dissenting values", JUDGE, '    if others.uncounted:\n        notes.append("too_many_values")\n', ''),
    ("judge: a dissenter's denial is contrary", JUDGE, '            against += [s for s in beside.denials if _compared(value[0], s) == "same"]\n', ''),
    ("judge: a dissenting denial is one", JUDGE, 'elif s.ref in denies:', 'elif False:'),
    ("judge: a dissenting value is asserted", JUDGE, 'if s.ref in uncounted:', 'if False:'),
    ("judge: other version", JUDGE, '    if beside.other_version:\n        notes.append("other_predicate_version")\n', ""),
    ("judge: independence", JUDGE, '    if len(groups) > 1:\n        notes.append("independence_unknown")\n', ""),
    ("judge: not assessed", JUDGE, 'if assignments is None or any(s.origins is None for s in ordered):', 'if any(s.origins is None for s in ordered):'),
    ("judge: a capture nobody knows", JUDGE, 'if assignments is None or any(s.origins is None for s in ordered):', 'if assignments is None:'),
    ("judge: what the caller knows", JUDGE, '    notes += also\n', ''),
    ("judge: undated values", JUDGE, "        if not self.dated:\n            return []\n", ""),
    ("judge: denied value", JUDGE, '        if "same" in self.denied.values():\n            found.append("value_denied")\n', ""),
    ("judge: one value holds", JUDGE, 'if one and "different" in self.pairs.values():', 'if "different" in self.pairs.values():'),
    ("judge: too many values", JUDGE, '            "too_many_values": bool(self.uncounted) or len(self.denials) > ALTERNATIVES_MAX,\n', ''),
    ("judge: a denial nobody can compare", JUDGE, '\n            or "undecided" in self.denied.values(),', ','),
    ("judge: a retraction states nothing", JUDGE, 's.body["operation"] != "retract" and _present(s)', '_present(s)'),
    ("judge: a denial over another extent", JUDGE, 'return any(c != "different" for c in against)', 'return "same" in against'),
    ("judge: multiplicity over another extent", JUDGE, 'facts.multiplicity != "many" and', 'facts.multiplicity == "one" and'),
    ("judge: not comparable", JUDGE, '(one and "undecided" in self.pairs.values())\n            or ', ""),
    ("judge: unknown multiplicity", JUDGE, '            "multiplicity_unknown": several and self.facts.multiplicity == "unknown",\n', ""),
    ("judge: unknown polarity", JUDGE, '            "polarity_unknown": any(b["polarity"] == "unknown" for b in bodies),\n', ""),
    ("judge: contrary evidence", JUDGE, '            "contrary_evidence_undecided": any(b["contrary"] for b in bodies),\n', ""),
    ("judge: corrected evidence", JUDGE, '            "evidence_corrected": any(s.corrected for s in self.statements),\n', ""),
    ("judge: accepted conflict", JUDGE, '            "conflict_stated": any(b["conflict_group"] is not None for b in bodies),\n', ""),
    ("judge: retraction", JUDGE, '            "retraction_not_applied": any(b["operation"] == "retract" for b in bodies),\n', ""),
    ("judge: identity", JUDGE, '            "identity_not_decided_here": self.facts.relation_semantics in IDENTITY,\n', ""),
    # what compares
    ("values: one mapping", VALUES, '    if plain(left["mapping_ref"]) != plain(right["mapping_ref"]):\n        return "undecided"\n', ""),
    ("values: two entities", VALUES, '    if left["object"] is not None:\n        return "same" if _alike(a, b) else "undecided"', '    if left["object"] is not None:\n        return "same" if _alike(a, b) else "different"'),
    ("values: unknown times", VALUES, 'return "same" if known else "undecided"', 'return "same"'),
    ("values: concept revision", VALUES, 'return "different" if left["id"] != right["id"] else "undecided"', 'return "different"'),
    ("values: unparsed quantity", VALUES, 'if a["parse_state"] != "valid" or not _alike(a, b):', 'if not _alike(a, b):'),
    ("values: unknowns of a typed value", VALUES, '    if a.get("unknowns") or b.get("unknowns"):\n        return "undecided"\n', ''),
    ("values: two kinds of value", VALUES, '    if a["kind"] != b["kind"]:\n        return "undecided"\n', ''),
    ("values: two kinds of native value", VALUES, '    if left["kind"] != right["kind"]:\n        return "undecided"\n', ''),
    ("values: a documented code", VALUES, 'a["meaning_state"] == "documented" and _alike(a, b)', '_alike(a, b)'),
    ("values: a code of one mapping", VALUES, 'a["meaning_state"] == "documented" and _alike(a, b)', 'a["meaning_state"] == "documented"'),
    ("time: a moment", VALUES, '        return is_moment(extent)\n', '        return True\n'),
    ("time: a state", VALUES, 'extent["shape"] != "state_interval" or not', 'not'),
    ("time: both ends", VALUES, 'not set(states) <= {"known", "unbounded"}', 'set(states) == {"unknown"}'),
    ("time: ends apart", VALUES, 'return compare("lt", lower, upper) == "true"', 'return True'),
    ("time: an unbounded end", VALUES, '    if "unbounded" in states:\n        return True\n', '    if "unbounded" in states:\n        return False\n'),
    ("time: the precision of a moment", LOGIC, 'key is not None and key[0] == "instant"', 'key is not None'),
    # what shares an origin
    ("dependence: evidenced", DEP, "return ends and evidenced and named", "return ends and named"),
    ("dependence: relation", DEP, " and value.relation in RELATIONS", ""),
    ("dependence: known by the cut", DEP, 'if a.known[1] <= cut.get(a.known[0], -1))', 'if a.known[0] in cut)'),
    ("dependence: a scope the cut does not name", DEP, 'return known, all(a.known[0] in cut for a in answer)', 'return known, True'),
    ("dependence: the original capture", DEP, 'str(observation["origin_observation_id"] or observation["id"])', 'str(observation["id"])'),
    ("dependence: attached later", DEP, 'return own + [(capture, member) for capture in sorted(statement.later) for member in selectors]', 'return own'),
    ("dependence: asked of what is attached", DEP, '(*(s.origins or {}).values(), *s.later)', '(s.origins or {}).values()'),
    ("dependence: member read", DEP, "(a.selectors is None or selector in a.selectors) and ", ""),
    ("dependence: cycles", DEP, " and step not in seen", " and (len(seen) < 99 or step not in seen)"),
    ("dependence: an owner that fails", DEP, "    except Exception:\n        return None", "    except ZeroDivisionError:\n        return None"),
    ("dependence: retried", DEP, "    except RETRYABLE:\n        raise\n", ""),
    ("policy: known by the cut", POLICY, "            and (cut is None or found.known[1] <= cut.get(found.known[0], -1))\n", ""),
    ("policy: evidence", POLICY, "bool(found.resources and found.evidence)", "bool(found.resources)"),
    ("policy: an owner that fails", POLICY, "    except Exception:\n        return None", "    except ZeroDivisionError:\n        return None"),
    # attachments
    ("attach: dependency", ATT, 'require(plain(body["dependency_manifest_ref"]) == lineage,', "require(True,"),
    ("attach: produced", ATT, 'require(produced <= instant_of(context.now), "attachment_not_produced", "invalid")', "pass"),
    ("attach: retraction", ATT, 'require(proposal["operation"] != "retract", "attachment_to_retraction", "invalid")', "pass"),
    ("attach: closed", ATT, 'require(not is_closed(conn, found), "assertion_closed", "stale")', "pass"),
    ("attach: base", ATT, 'require(found.sequence <= base.get(found.scope_id, 0), "assertion_not_in_base", "stale")', "pass"),
    ("attach: scope", ATT, "require(found.scope_id in context.proposal.owning_scopes,", "require(True,"),
    ("attach: kind", ATT, 'require(exact, "attachment_observation_kind", "unavailable", "not a V2 observation")', "pass"),
    ("attach: cited already", ATT, 'require(capture not in cited, "observation_already_cited", "conflict", name)', 'pass'),
    ("attach: the capture is cited", ATT, 'capture = capture_of(stored[1])', 'capture = name'),
    ("attach: what is cited cannot be read", ATT, '            raise refuse("observation_unavailable", "unavailable", "one that is cited already")\n', '            continue\n'),
    ("attach: contrary evidence is cited", ATT, '(*proposal["support"], *proposal["contrary"])}', 'proposal["support"]}'),
    ("attach: a clock of another record", ATT, '(*proposal["support"], *proposal["contrary"], *proposal["observation_clocks"])', '(*proposal["support"], *proposal["contrary"])'),
    ("attach: the assertion's own evidence", ATT, 'require(not read_corrections(conn, context.tenant_id, own), "assertion_evidence_corrected",', 'require(True, "assertion_evidence_corrected",'),
    ("attach: cited in the change", ATT, '            cited.add(capture)\n', ''),
    ("attach: entity", ATT, 'require(subject["kind"] == _SOURCE_RECORD,', "require(True,"),
    ("attach: another record", ATT, 'require(set(names) <= ofthis, "observation_of_another_record", "invalid")', "pass"),
    ("attach: corrected", ATT, 'require(not read_corrections(conn, tenant, names), "observation_corrected", "stale")', "pass"),
    ("attach: readable", ATT, "if stored is None or stored[0] not in readable:", "if stored is None:"),
    ("attach: covered", ATT, "require(any(covers(use, stored[1]) for use in uses),", "require(True,"),
    ("attach: derive use", ATT, '        if binding["gate_act"] == "derive"\n', ""),
    ("attach: restated unknown", ATT, 'require(type(answer) is bool, "restatement_unknown", "unavailable")', "pass"),
    ("attach: exact assertion", ATT, "if found is None or found.ref.to_json() != ref:", "if found is None:"),
    ("attach: a join or a model", ATT, "if not alone or len(used) != 1:", "if len(used) != 1:"),
    ("attach: one observation", ATT, "if not alone or len(used) != 1:", "if not alone:"),
    ("attach: resolved at the base", ATT, "            if a.sequence <= base.get(a.scope_id, 0)\n", ""),
    ("attached: exact", ROWS, 'require(exact, "attachment_body_differs", "unavailable", str(name))', "pass"),
    ("attached: rows", ROWS, 'require(same, "attachment_rows_differ", "unavailable", str(name))', 'pass'),
    ("attached: exact version", ROWS, 'named = {a.identity: a for a in assertions}', "named = {AssertionIdentity(a.identity.assertion_id, '1'): a for a in assertions}"),
    ("attached: its assertion and scope", ROWS, '        require(same, "attachment_rows_differ", "unavailable", attached.ref.id)\n', ''),
    ("attached: another tenant's", ROWS, '        if groups[group]:', '        if True:'),
    ("attached: a group that is not whole", ROWS, '        if isinstance(group, CommitRefusal):\n            raise group\n', ''),
    # the act that writes them
    ("act: unowned content", ACT, '        require(not unowned, "content_rows_unowned", "unavailable", ", ".join(unowned))\n', '        if not accepted.replayed:\n            require(not unowned, "content_rows_unowned", "unavailable", ", ".join(unowned))\n'),
    ("act: activations of every item", ACT, ' and len(found) == len(items)', ''),
    ("act: activations are a list", ACT, 'isinstance(found, (list, tuple)) and', ''),
    ("act: activations are references", ACT, 'exact and all(isinstance(ref, Mapping) for ref in found)', 'exact'),
    # who may be told
    ("read: withheld", READS, "        if not self._stands(row):\n            return None\n", ""),
    ("read: absent or unknown", READS, 'raise refuse(UNKNOWN, "unavailable") if unknown else refuse(ABSENT, "absent")', 'raise refuse(ABSENT, "absent")'),
    ("read: unreadable is unknown", READS, "[None if self._stands(r) else self._stands(r) for r in withheld]", "[self._stands(r) for r in withheld]"),
    ("read: missing", READS, "missing=beyond or any(not r.closed(at) for r in lost),", "missing=beyond,"),
    ("read: closed is not missing", READS, "missing=beyond or any(not r.closed(at) for r in lost),", "missing=beyond or bool(lost),"),
    ("read: too many", READS, "missing=beyond or any(", "missing=any("),
    ("read: a scope the cut does not name", READS, 'self._accepted(r) if r.scope_id in named else None', 'self._accepted(r)'),
    ("read: another version in such a scope", READS, ' and r.scope_id in named and self._stands(r)', ' and self._stands(r)'),
    ("read: the uses before the facts", READS, '        if not mine:  # one', '        if self.records.facts(conn, question) is None:\n            raise refuse(UNKNOWN, "unavailable")\n        if not mine:  # one'),
    ("read: a broken attachment is said", READS, '            "evidence_unavailable": bool(self.unread),\n', ''),
    ("read: corrected support is said", READS, '            "support_corrected": any(s.corrected for s in current),\n', ''),
    ("read: corrected support of what counts", READS, 'any(s.corrected for s in current)', 'any(s.corrected for s in support)'),
    ("read: corrected support is not current", READS, ' for s in current if not s.corrected)', ' for s in current)'),
    ("read: corrected support joins nothing", READS, '        if not s.corrected:\n', '        if True:\n'),
    ("read: an owner's own scope is said", READS, 'not self.all_assigned\n            or any(', 'any('),
    ("read: an attached capture nobody knows", READS, '\n            or any(s.captures is None for s in current)', ''),
    ("read: dependence asked of what is attached", READS, '_with_later(counted, support), cut', 'counted, cut'),
    ("read: attachment's use", READS, 'told = [a for a in found if self._verdicts.told(a)]', 'told = list(found)'),
    ("read: attachment without a use", READS, "return every(verdicts) is True", "return every(verdicts) is not False"),
    ("read: what is attached has its own bound", READS, 'self._read(name, self._attached)', 'self._attached[name] = self._read(name, self._observations)'),
    ("read: other version", READS, ' and r.scope_id in named and self._stands(r)', ' and r.scope_id in named'),
    ("read: exact version", READS, "same = [r for r in rows if r.predicate_version == version]", "same = list(rows)"),
    ("read: coherent cut", READS, 'require(coherent is True, "inconsistent_knowledge_vector", "invalid")', "pass"),
    ("read: a cut nobody can judge", READS, 'require(coherent is not None, "knowledge_vector_unavailable", "unavailable")', "pass"),
    ("read: closed", READS, '_with_later([s for r, s in mine if not r.closed(self.cut)], self.support)', '_with_later([s for r, s in mine], self.support)'),
    ("read: dependence asked of what counts", READS, 'if r.question_id == question_id and not r.closed(at)]', 'if r.question_id == question_id]'),
    ("read: closed by the cut", READS, "            if row.closed(self.cut) and row.closed_at is not None:", "            if row.closed_at is not None:"),
    ("read: a cut of told scopes", READS, 'scopes = {row.scope_id for row, _ in self.told}', 'scopes = set(self.cut)'),
    ("read: a cut of told commits", READS, '        if self.stated:\n', '        if True:\n'),
    ("read: the caller's cut", READS, '        if self.stated:\n', '        if False:\n'),
    ("read: a closure is in the cut", READS, '(row.sequence, row.closed_at or 0)', '(row.sequence, 0)'),
    ("read: an attachment is in the cut", READS, '(*commits, *((a.scope_id, a.sequence) for a in attached))', 'commits'),
    ("read: the scopes that are asked", READS, 'high_water(conn, {r.scope_id for r in same})', 'high_water(conn, {r.scope_id for r in rows})'),
    ("read: budget of a pass", READS, '            require(self.left > 0, UNKNOWN, "unavailable")\n', ""),
    ("read: read once", READS, "        if key not in self._rows:", "        if True:"),
    ("read: observations", READS, ' and len(among) < OBSERVATIONS_MAX', ''),
    ("read: whole origins", READS, "whole = bool(known) and len(known) == len(read)", "whole = True"),
    ("read: two questions", READS, 'require(len(questions) == 1, "assertion_questions_differ", "conflict")', "pass"),
    ("list: unknown", READS, "            unknown = unknown or (verdict is None and row.closed_at is None)\n", ""),
    ("release: judged again", READS, "told = tuple(t for t, stands in zip(found.told, verdicts, strict=True) if stands)", "told = found.told"),
    ("release: missing", READS, "missing=found.missing or any(not row.closed(found.cut) for row in lost),", "missing=found.missing,"),
    ("release: attachments", READS, 'tuple(s for s in found.support if uses.told(s.attached))', 'found.support'),
    ("release: broken attachments", READS, 'tuple(u for u in found.unread if uses.told(u))', 'found.unread'),
    ("release: other versions", READS, "others = tuple(r for r in found.other_versions if uses.stands(r))", "others = found.other_versions"),
    ("release: asked for by", READS, "and found.assertion_id in (None, row.identity.assertion_id)", "and True"),
    ("release: every scope", READS, "last_pass(uses, (row.scope_id for f in found for row in f.rows))", "last_pass(uses, ())"),
    ("release: witnessed", READS, "clock(conn), True, scopes)", "clock(conn), False, scopes)"),
    # the routes
    ("route: tenant", OWNER, "        if grant.tenant_id is None:\n            raise CommandRefusal(\"forbidden\", 403, \"platform_scope_required\")\n", ""),
    ("route: nul", OWNER, '        if any("\\x00" in text for text in (identifier, *query.values())):\n            raise CommandRefusal("invalid_request", 400, "nul_character")\n', ""),
    ("route: query of an inspection", OWNER, "if operation_id in (INSPECT, OF_ASSERTION) and query:", "if False:"),
    ("route: identifier", OWNER, "if operation_id != LIST and not 1 <= len(identifier) <= _ID_MAX:", "if False:"),
    ("route: unknown page", OWNER, 'return page | {"completeness": "unknown"}', 'return page'),
    ("route: absent is not said", OWNER, 'set() if found.disposition == "absent" else {UNREAD}', "{UNREAD}"),
    ("route: unservable item", OWNER, "    except CommandRefusal:\n        return None, {UNREAD}", "    except ZeroDivisionError:\n        return None, {UNREAD}"),
    ("route: history not whole", OWNER, '[*ALWAYS, *withheld(answer)]', '[*ALWAYS]'),
    ("route: a list says what it is of", OWNER, '{COVERS, *ALWAYS} | (', '{COVERS} | ('),
    ("route: a history says what it is of", OWNER, '[*ALWAYS, *withheld(answer)]', '[*withheld(answer)]'),
    ("route: complete in its frame", OWNER, 'if whole else page', 'if False else page'),
    ("route: epoch", OWNER, "    if (again.policy_epoch, again.tenant_id) != (grant.policy_epoch, grant.tenant_id):\n        raise CommandRefusal(\"stale_version\", 412, \"policy_epoch_changed\")\n", ""),
    ("route: another query's cursor", OWNER, "        asked = ListQuery(LIST, grant, \"\", only, cursor, limit)\n        self.cursors.verify(asked)\n", "        asked = ListQuery(LIST, grant, \"\", only, cursor, limit)\n"),
    ("wire: identifier never cut", PROJ, '        raise unservable("identifier_too_long")', "        name = name[:_ID_MAX]"),
    ("wire: not whole", PROJ, '"available" if found.whole else "partial"', '"available"'),
    ("wire: what is missing is said", PROJ, '[*ALWAYS, *withheld(found)]', '[*ALWAYS]'),
    ("wire: an answer says what it is of", PROJ, '[*ALWAYS, *withheld(found)]', '[*withheld(found)]'),
    ("shared: run again", SHARED, "with contextlib.suppress(*AGAIN):", "if True:"),
    ("shared: a transaction of its own", SHARED, "                conn.rollback()\n                _begin(conn, COMMITTED, tenant_id)\n", ""),
    # repair round 2: the owners' cut, the list, and what the re-review took away unseen (ADR-292)
    ("read: the policy owner's cut", READS, 'question, cut),', 'question, at),'),
    ("read: the dependence owner's cut", READS, '_with_later(counted, support), cut', '_with_later(counted, support), at'),
    ("dependence: the latest state", DEP, '    if cut is None:\n        return answer, True\n', '    cut = cut or {}\n'),
    ("policy: the latest state", POLICY, '(cut is None or found.known[1] <= cut.get(found.known[0], -1))', '(cut is not None and found.known[1] <= cut.get(found.known[0], -1))'),
    ("list: a closed one beside a told one", READS, 'verdict is None and row.closed_at is None)', 'verdict is None)'),
    ("list: a closed one alone", READS, 'unknown or not closed <= told.keys()', 'unknown'),
    ("judge: unread without an authority", JUDGE, 'if authority is not None and s.resources is None]', 'if s.resources is None]'),
    ("time: ends in reverse", VALUES, 'compare("lt", lower, upper)', 'compare("ne", lower, upper)'),
    ("attach: each own observation", ATT, 'for e in proposal["support"]})\n        require(not read_corr', 'for e in proposal["support"][:1]})\n        require(not read_corr'),
    ("rows: the assertion's record", ROWS, '(of.ref, of.scope_id) == (attached.assertion, attached.scope_id)', 'of.scope_id == attached.scope_id'),
    ("store: a vector nobody can judge", STORED, 'None if result == "unavailable" else result == "coherent"', 'result == "coherent"'),
    ("store: the corrected one", STORED, '{corrected for _, corrected in found}', '{later for later, _ in found}'),
    ("read: support of a withheld one", READS, 'support = [s for s in self.support if s.attached.assertion in named]', 'support = list(self.support)'),
    ("read: the vector first", READS, _VECTOR + _LOOKUP, _LOOKUP + _VECTOR),
    ("reply: the etag covers the document", PROJ, 'digest_of([found.judgement.state, shown])', 'digest_of([found.judgement.state])'),
]  # fmt: skip
# What only PostgreSQL can show: the SQL text.
PG = [
    ("sql: tenant", STORED, '" WHERE " + visible_group("%(tenant)s") + " AND "', '" WHERE %(tenant)s::text IS NOT NULL AND "'),
    ("sql: subject", STORED, " AND v.proposal_body->'subject' = %(subject)s::jsonb", " AND %(subject)s::jsonb IS NOT NULL"),
    ("sql: cut", STORED, 'coalesce(v.known_from <= (%(cut)s::jsonb->>v.scope_id)::bigint, true)', 'true'),
    ("sql: a scope the cut does not name", STORED, 'coalesce(v.known_from <= (%(cut)s::jsonb->>v.scope_id)::bigint, true)', '(%(cut)s::jsonb IS NULL OR v.known_from <= (%(cut)s::jsonb->>v.scope_id)::bigint)'),
    ("sql: extent", STORED, "v.proposal_body->'predicate', v.proposal_body->'valid_extent')::text", "v.proposal_body->'predicate')::text"),
    ("sql: support at the cut", ROWS, ' AND c.knowledge_sequence <= k.cut', ''),
    ("sql: found by its body", ROWS, '    b" OR (a.body->\'assertion_ref\'->>\'id\' = w.id"\n    b" AND a.body->\'assertion_ref\'->>\'version\' = w.version))"\n', '    b")"\n'),
    ("sql: attachment's own uses", ROWS, ' ? (@.gate_act == "derive")', ""),
    ("rows: written exactly", ROWS, 'require(exact and commit, "attachment_rows_differ", "unavailable", ref["id"])', "pass"),
]  # fmt: skip


def main(copy: pathlib.Path, group: str, runner: list[str]) -> int:
    if (copy / ".git").exists():
        raise SystemExit("a checkout, not a copy")
    survived = []
    if (
        first := subprocess.run([*runner, *T], capture_output=True, text=True, check=False)
    ).returncode:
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
            raise SystemExit(f"{name}: found {whole.count(old)} times")
        file.write_text(whole.replace(old, new), "utf-8")
        try:
            run = subprocess.run([*runner, *T], capture_output=True, text=True, check=False)
        finally:
            file.write_text(whole, "utf-8")
        if run.returncode in (75, 76, 99):
            raise SystemExit(f"{number} {name}: refused {run.returncode}: no result")
        print("killed  " if run.returncode == 1 else "SURVIVED", name, run.stdout.split("\n")[-2])
        survived += [name] if run.returncode != 1 else []
    print(f"{len(survived)} survived: {survived}")
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main(pathlib.Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3:]))
