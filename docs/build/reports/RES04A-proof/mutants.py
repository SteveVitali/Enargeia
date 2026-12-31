# ruff: noqa: E501
"""Removal mutants of RES04A: each takes one guard away, and a test must fail.

    python mutants.py <copy of the repository> offline|pg[:which] <runner command...>

Works on a throwaway copy only (``git archive``), never on a checkout. The runner is the shared
test runner's command line up to the test paths. A refused run (75, 76, 99) stops the script: it
is no result. The unchanged code must pass first.
``:12`` starts at the mutant of that number, to go on after a refusal; ``:3,12,`` runs only those."""

import pathlib
import subprocess
import sys

T = ("tests/engine/causal_lineage", "tests/engine/workbench/causal_lineage",
     "tests/engine/workbench/operations/test_barrier_impact.py",
     "tests/engine/semantic_acceptance/test_dependencies.py",
     "tests/engine/semantic_acceptance/test_act.py",
     "tests/engine/semantic_acceptance/test_reading.py")  # fmt: skip
CAUSES, HOLD, COVER, GRAPH, IMPACT, PROGRAMS, READS, SEMANTIC, STORED = (
    f"engine/causal_lineage/{n}.py"
    for n in ("causes", "containment", "coverage", "graph", "impact", "programs", "reads",
              "semantic_impact", "stored")
)  # fmt: skip
DEP, ACT, CONTENT, ENV = (f"engine/semantic_acceptance/{n}.py" for n in ("dependencies", "act", "accepted_content", "envelopes"))
OWNER, PROJ = (f"engine/workbench/causal_lineage/{n}.py" for n in ("owner", "projection"))
OPS, OPSP = (f"engine/workbench/operations/{n}.py" for n in ("owner", "projection"))
OFFLINE = [
    # what an assertion rests on
    ("dep: a kind refines its role", DEP, 'return None if edge["role"] in REFINES[kind] else "dependency_kind_role_differs"', "return None"),
    ("dep: other_registered", DEP, '    if kind == "other_registered":\n        return "dependency_rule_unregistered"\n', ""),
    ("dep: contrary evidence keeps its role", DEP, '("contrary", "contrary_evidence")', '("contrary", "value")'),
    ("dep: the object", DEP, '    if body["object"] is not None:\n        yield from _subject(body["object"], "/object")\n', ""),
    ("dep: the model", DEP, '    if body["rule_model_ref"] is not None:\n        yield key_of(body["rule_model_ref"]), "model", "calibration", "/rule_model_ref"\n', ""),
    ("dep: the activation", DEP, '    yield key_of(body["activation_ref"]), "control", "policy", "/activation_ref"\n', ""),
    ("dep: the use", DEP, '    yield from _use(body["current_policy_binding"])\n', ""),
    ("dep: clocks", DEP, '    for clock in body["observation_clocks"]:\n        yield key_of(clock["observation_ref"]), "value", "evidence", "/observation_clocks"\n', ""),
    ("dep: each part of a location", DEP, '("observation_ref", "batch_ref", "locator_ref")', '("observation_ref",)'),
    ("dep: a policy of a cell", DEP, "        if policy is not None:\n", "        if False:\n"),
    ("dep: a cycle", DEP, 'require(not has_cycle(pairs), "dependency_cycle", "invalid", "the lineage manifest")', "pass"),
    ("dep: an undeclared root", DEP, 'require(not undeclared_parents(manifest), "dependency_root_undeclared", "invalid",\n            "the lineage manifest")  # fmt: skip', "pass"),
    ("dep: one scope a parent", DEP, 'require(scopes.setdefault(parent, scope) == scope, "dependency_scope_differs", "invalid",\n                name)  # fmt: skip', "scopes.setdefault(parent, scope)"),
    ("dep: one kind an influence", DEP, 'require(kinds.setdefault((parent, role, str(selector)), kind) == kind,\n                "dependency_kind_differs", "invalid", name)  # fmt: skip', "kinds.setdefault((parent, role, str(selector)), kind)"),
    ("dep: a bound", DEP, 'require(len(kinds) <= DEPENDENCIES_MAX, "dependencies_exhausted", "unavailable", name)', "pass"),
    ("dep: the parent's scope", DEP, "scopes.get(parent, scope_id)", "scope_id"),
    ("dep: accepted by the base", DEP, "if at <= base.get(str(scope), 0)}", "}"),
    ("dep: accepted at all", DEP, 'require(not missing, "dependency_not_accepted", "invalid", "; ".join(i for i, _ in missing[:3]))', "pass"),
    ("dep: one of the same change", DEP, "asked = sorted(named - own)", "asked = sorted(named)"),
    ("act: sound", ACT, "    require_sound(lineage)\n", ""),
    ("act: accepted parents", ACT, "    require_accepted_parents(conn, stated, dict(proposal.input_vector), proposal.readable_scopes)\n", ""),
    ("act: the rows", ACT, "            write_dependencies(conn, stated)\n", ""),
    ("read: the rows agree", ENV, 'require(same and stored.keys() <= stated.keys(), "accepted_dependencies_differ", "unavailable",\n            group_id)  # fmt: skip', "pass"),
    ("read: a manifest that is not kept", CONTENT, "    if held is None or held.body is None:\n        raise refuse(\"lineage_unavailable\", \"unavailable\", \"not retained inline\")\n", ""),
    # causes
    ("cause: one at a time", CAUSES, "    if sum(stated) != 1:\n", "    if not any(stated):\n"),
    ("cause: an unknown artifact", CAUSES, "    if found is None:\n        return Unclassified(unknown)\n", '    found = found or "mapping_change"\n'),
    ("cause: whose it is", CAUSES, "Classified(TRIGGERS[found], evidence.tenant_id)", "Classified(TRIGGERS[found], None)"),
    ("cause: a limited absence", CAUSES, 'return "view_absence" if seen.absent_in == "complete" else "limited_absence"', 'return "view_absence"'),
    ("cause: a first look", CAUSES, '    if seen.first_look is not False:\n        return None if seen.first_look is None else "baseline"\n', ""),
    ("cause: a first look nobody knows", CAUSES, 'return None if seen.first_look is None else "baseline"', 'return "baseline"'),
    ("cause: not compared", CAUSES, "    if seen.same_signature is None or seen.conflicts is None:\n        return None\n", ""),
    ("cause: order unknown", CAUSES, "    if seen.precedes_known is None:\n        return None\n", ""),
    ("cause: a conflict", CAUSES, '    if seen.conflicts:\n        return "conflict"\n', ""),
    # containment
    ("hold: unclassified is held first", HOLD, 'return self.trigger is None or self.trigger.containment == "barrier_first"', 'return self.trigger is not None and self.trigger.containment == "barrier_first"'),
    ("hold: unclassified is effective", HOLD, 'return self.trigger is None or self.trigger.containment != "not_required"', 'return self.trigger is not None and self.trigger.containment != "not_required"'),
    ("hold: a node nobody read", HOLD, "            or named not in self.known\n", ""),
    ("hold: a scope nobody came to", HOLD, "            or self.scope_of.get(named) in self.scopes\n", ""),
    ("hold: a domain nobody answered for", HOLD, "            or domain in self.closed_domains\n", ""),
    ("hold: the roots", HOLD, "held=impact.held | frozenset(impact.roots)", "held=impact.held"),
    ("hold: oversize apart", HOLD, "small = [c for c in impact.components if len(c) <= component_max]", "small = list(impact.components)"),
    ("hold: a batch's bound", HOLD, "if not batches or len(batches[-1]) + len(one) > most:", "if not batches:"),
    ("hold: only the affected scopes", HOLD, "impact_complete=False, selective_proof=False,", "impact_complete=True, selective_proof=True,"),
    ("hold: owed records where they belong", HOLD, "if layer.layer_id in _SEMANTIC else []", "if True else []"),
    # coverage
    ("cover: a codec", COVER, '    if coverage.codec != CODEC:\n        found.append("index_codec_differs")\n', ""),
    ("cover: complete", COVER, '    if coverage.complete is not True:\n        found.append("index_incomplete")\n', ""),
    ("cover: every scope", COVER, '    if not asked <= coverage.parent_scopes:\n        found.append("index_scope_uncovered")\n', ""),
    ("cover: the cut", COVER, "coverage.knowledge.get(s, 0) != cut.get(s, 0)", "False"),
    ("cover: the checksum", COVER, 'return () if edges_checksum(edges) == coverage.checksum else ("index_checksum_differs",)', "return ()"),
    ("cover: a value of another type", COVER, '    if type(coverage) is not IndexCoverage:\n        return ("index_coverage_unproved",)\n', '    if coverage is None:\n        return ("index_coverage_unproved",)\n'),
    # the graph
    ("graph: an owner that raises proves nothing", GRAPH, "        except Exception:  # whatever an owner raises, it proved nothing\n            coverage = None\n", "        except ZeroDivisionError:\n            coverage = None\n"),
    ("graph: an index beyond the bound", GRAPH, '        if len(rows) > limits.edges:\n            return None, ("index_exceeds_bound",)\n', ""),
    ("graph: every child in the index", GRAPH, '            return None, ("index_children_differ",)\n', "            pass\n"),
    ("graph: what the index has not", GRAPH, "uncovered=(ATTACHMENT, MANIFEST, *DOMAINS), counts", "uncovered=DOMAINS, counts"),
    ("graph: a vector that is not coherent", GRAPH, '        if coherent is not True:\n            raise refuse("inconsistent_knowledge_vector", "invalid")\n', ""),
    ("graph: a vector nobody can judge", GRAPH, '        if coherent is None:\n            raise refuse("knowledge_vector_unavailable", "unavailable")\n', ""),
    ("graph: scopes left", GRAPH, "scopes=frozenset(left | records.elsewhere(conn, tenant_id, base)),", "scopes=frozenset(records.elsewhere(conn, tenant_id, base)),"),
    ("graph: scopes the cut leaves out", GRAPH, "scopes=frozenset(left | records.elsewhere(conn, tenant_id, base)),", "scopes=frozenset(left),"),
    ("graph: rows that differ", GRAPH, "            if {node_of(a.identity) for a in found} != listed:\n                raise refuse(\"accepted_rows_differ\", \"unavailable\", group_id)\n", ""),
    ("graph: an unread group", GRAPH, "            run.unread |= dict.fromkeys(listed, refusal.code)\n", ""),
    ("graph: the manifest's own edges", GRAPH, "            edges |= {e for one in group.edges for e in _of_manifest(one)}\n", ""),
    ("graph: attachments", GRAPH, "                run.edges |= _of_attachment(one)\n", ""),
    ("graph: an unread attachment", GRAPH, '                run.unread[ATTACHMENT, one.name, ""] = one.code\n', "                pass\n"),
    ("graph: too many attachments", GRAPH, '            run.unread[ATTACHMENT, group_id, ""] = "support_attachments_exhausted"\n', "            pass\n"),
    ("graph: an unread program", GRAPH, '                run.unread[node] = "program_not_read"\n', "                pass\n"),
    ("graph: programs", GRAPH, "        self._programs(conn, held, run)\n        done", "        done"),
    ("graph: a domain that raises", GRAPH, "        except Exception:  # whatever an owner raises, it did not say what rests on them\n", "        except ZeroDivisionError:\n"),
    ("graph: an edge nobody asked for", GRAPH, "type(e) is Edge and e.parent in asked", "type(e) is Edge"),
    ("graph: more than the bound of a domain", GRAPH, "isinstance(found, (list, tuple)) and len(found) <= most", "isinstance(found, (list, tuple))"),
    ("graph: rounds that never end", GRAPH, "            lost += [name for name in self.domains if name not in lost]\n", "            pass\n"),
    ("graph: a domain nobody has", GRAPH, '            raise ValueError(f"no such consumer domain: {sorted(unknown)}")\n', "            pass\n"),
    ("graph: nodes", GRAPH, '"nodes": self.accepted + self.unknown + len(rows) > limits.nodes', '"nodes": False'),
    ("graph: octets", GRAPH, '"octets": octets > limits.octets', '"octets": False'),
    ("graph: groups", GRAPH, '"groups": self.groups >= limits.groups', '"groups": False'),
    ("graph: edges", GRAPH, '"edges": len(self.edges) >= limits.edges', '"edges": False'),
    ("graph: seconds", GRAPH, '"seconds": self.clock() >= self.ends', '"seconds": False'),
    # impact
    ("impact: uncertain is not complete", IMPACT, "not (self.uncertain or self.scopes", "not (self.scopes"),
    ("impact: scopes are not complete", IMPACT, "self.uncertain or self.scopes or self.uncovered", "self.uncertain or self.uncovered"),
    ("impact: domains are not complete", IMPACT, "self.scopes or self.uncovered or self.stopped", "self.scopes or self.stopped"),
    ("impact: a bound is not complete", IMPACT, "self.uncovered or self.stopped)", "self.uncovered)"),
    ("impact: none only if complete", IMPACT, "return self.complete and not self.affected", "return not self.affected"),
    ("impact: a parent nobody read", IMPACT, '            found[edge.parent] = "parent_not_read"\n', "            pass\n"),
    ("impact: below the doubtful", IMPACT, "for node in {*first, *_down(children, first)}:", "for node in first:"),
    ("impact: differing causes", IMPACT, '        yield "causes"\n', "        pass\n"),
    ("impact: differing uncertainty", IMPACT, '        yield "uncertainty"\n', "        pass\n"),
    ("impact: differing components", IMPACT, '        yield "components"\n', "        pass\n"),
    ("semantic: only assertions", SEMANTIC, "held = sorted(node for node in found.held if node[0] == ASSERTION)", "held = sorted(found.held)"),
    ("semantic: complete by the graph", SEMANTIC, "            found.complete, tuple(", "            True, tuple("),
    # who may be told
    ("read: the artifact", READS, "        self.verdicts.require(found[0])\n", ""),
    ("read: unknown is not absent", READS, 'raise refuse(UNKNOWN, "unavailable") if unknown else refuse(ABSENT, "absent")', 'raise refuse(ABSENT, "absent")'),
    ("read: beside it", READS, "            for r in rows if self.verdicts.of(r)\n", "            for r in rows\n"),
    ("read: beside it at the release", READS, "beside = tuple((row, parent) for row, parent in one.beside if self.of(row))", "beside = one.beside"),
    ("read: the list", READS, "tuple(r for r, v in told if v)", "tuple(r for r, v in told)"),
    ("read: the list knows of none", READS, "any(v is None for _, v in told)", "False"),
    ("ask: never narrowed", READS, '            raise refuse("impact_not_narrowed", "invalid")  # what is left out rests on it too\n', "            pass\n"),
    ("ask: its own roots", READS, "if root.node not in question.roots or not set(question.roots) <= allowed:", "if False:"),
    ("ask: the artifact is a root", READS, "if root.node not in question.roots or not set", "if not set"),
    ("ask: a base before it", READS, "if root.row.sequence > cut.get(root.row.scope_id, 0):", "if False:"),
    ("ask: a cut that is told", READS, "if not told or self._group(receipt.id).receipt != receipt:", "if self._group(receipt.id).receipt != receipt:"),
    ("ask: the exact cut", READS, "if not told or self._group(receipt.id).receipt != receipt:", "if not told:"),
    ("ask: what may be told of", READS, "        rows = [row for row in rows if self.verdicts.of(row)]\n", ""),
    ("ask: more than the nodes below", READS, "        if len(rows) > most:\n            raise refuse(TOO_MUCH, \"invalid\")\n", ""),
    ("ask: more than the nodes above", READS, "            if len(found) + len(above) > question.nodes:\n                raise refuse(TOO_MUCH, \"invalid\")\n", ""),
    ("ask: a record measured once", READS, "below = {c for n in level for c in children.get(n, ()) if c not in found}", "below = [c for n in level for c in children.get(n, ()) if c not in found]"),
    ("tell: the root", READS, "    verdicts.require(found.root.row)\n", ""),
    ("tell: below", READS, "if verdicts.of(one.row) and one.node != root.node]", "if one.node != root.node]"),
    ("tell: above", READS, "known = {one.node: one for one in ancestors if verdicts.of(one.row)}", "known = {one.node: one for one in ancestors}"),
    ("tell: nodes", READS, "        len(kept) + len(above) <= asked.nodes\n        and ", "        "),
    ("tell: edges", READS, "        and len({(e.child, e.parent) for e in edges}) <= asked.edges\n", ""),
    ("tell: depth", READS, "        and max(depths.values(), default=0) <= asked.depth\n", ""),
    ("tell: a role", READS, "return not asked.roles or bool(parent.roles & asked.roles)", "return True"),
    # the routes
    ("route: tenant", OWNER, '    if tenant_id is None:\n        raise CommandRefusal("forbidden", 403, "platform_scope_required")\n', '    tenant_id = tenant_id or ""\n'),
    ("route: inbound impact", OWNER, '            raise CommandRefusal("invalid_semantics", 422, "impact_is_outbound")\n', "            pass\n"),
    ("route: a role nobody has", OWNER, '            raise CommandRefusal("invalid_semantics", 422, "edge_kind_unknown")\n', "            pass\n"),
    ("route: exact roots", OWNER, '        raise CommandRefusal("invalid_semantics", 422, "root_not_of_the_artifact")\n', "        pass\n"),
    ("route: a cut's kind", OWNER, "if cut != exact or cut.version is None or cut.digest is None:", "if cut.version is None or cut.digest is None:"),
    ("route: always partial", OWNER, 'producer_state="partial",', 'producer_state="succeeded",'),
    ("route: no total", OWNER, "Progress(len(refs), None, _UNITS[operation]", "Progress(len(refs), len(refs), _UNITS[operation]"),
    ("route: a kept receipt", OWNER, "                self._told(tenant, artifact_id((KIND, ref.id, ref.version or \"\")))\n", "                pass\n"),
    ("route: nul", OWNER, '            raise CommandRefusal("invalid_request", 400, "nul_character")\n', "            pass\n"),
    ("route: query of an inspection", OWNER, '            raise CommandRefusal("invalid_request", 400, "query_parameters")\n', "            pass\n"),
    ("route: judged at the release", OWNER, "            verdicts.require(one.row)\n", ""),
    ("route: epoch", OWNER, '        raise CommandRefusal("stale_version", 412, "policy_epoch_changed")\n', "        pass\n"),
    ("route: an unknown page", OWNER, '    if said & {USE_UNKNOWN, UNREAD}:\n        return "unknown"\n', ""),
    ("route: what a list is of", OWNER, "codes = {COVERS, *ALWAYS} |", "codes = {COVERS} |"),
    ("route: another query's cursor", OWNER, "        asked = ListQuery(LIST, grant, \"\", only, cursor, limit)\n        self.cursors.verify(asked)\n", "        asked = ListQuery(LIST, grant, \"\", only, cursor, limit)\n"),
    ("wire: one name an artifact", PROJ, "exact = kind == ASSERTION and artifact_id((kind, name, version)) == identifier", "exact = kind == ASSERTION"),
    ("wire: another kind", PROJ, "exact = kind == ASSERTION and artifact_id", "exact = artifact_id"),
    ("wire: a version without a digest", PROJ, "exact = bool(version) and digest is not None", "exact = bool(version)"),
    ("wire: never whole", PROJ, '"availability": "partial",', '"availability": "available",'),
    ("wire: the etag covers the closing", PROJ, "digest_of([ref.wire(), lifecycle(one.row), ", "digest_of([ref.wire(), "),
    # barrier impact
    ("barrier: narrowed", OPS, '            raise CommandRefusal("invalid_semantics", 422, "impact_not_narrowed")\n', "            pass\n"),
    ("barrier: its root", OPS, '            raise CommandRefusal("invalid_semantics", 422, "root_not_of_the_barrier")\n', "            pass\n"),
    ("barrier: its last control", OPS, '            raise CommandRefusal("conflict", 409, "control_head_differs")\n', "            pass\n"),
    ("barrier: hidden", OPS, "        if scope is None:\n            raise CommandRefusal(\"absent\", 404, \"barrier_absent\")\n        if scope.retired", "        if scope.retired"),
    ("barrier: retired", OPS, '            raise CommandRefusal("conflict", 409, "scope_retired")\n', "            pass\n"),
    ("barrier: an owner that raises", OPS, "        except Exception:\n            plan = None\n", "        except ZeroDivisionError:\n            plan = None\n"),
    ("barrier: the whole scope", OPS, "plan.effective and plan.scopes == {scope_id} and plan.closed_domains", "plan.closed_domains"),
    ("barrier: an answer that claims every domain", OPS, "plan.effective and plan.scopes == {scope_id} and plan.closed_domains", "plan.effective and plan.scopes == {scope_id}"),
    ("barrier: always partial", OPS, 'producer_state="partial",', 'producer_state="succeeded",'),
    ("barrier: owed with no evidence", OPSP, "if not (connected and scope.barrier_installed and not scope.retired and events):", "if not events:"),
    ("barrier: what is not known is said", OPSP, '        found.append("required_obligations_unavailable")\n', "        pass\n"),
    ("barrier: reopening", OPSP, '        return "impact_incomplete" if connected else "impact_provider_unavailable"\n', "        return None\n"),
]  # fmt: skip
# What only PostgreSQL can show: the SQL text.
PG = [
    ("sql: tenant", STORED, '" WHERE" + visible_group("%(tenant)s") + " AND (%(cut)s::jsonb IS NULL"', '" WHERE %(tenant)s::text IS NOT NULL AND (%(cut)s::jsonb IS NULL"'),
    ("sql: cut", STORED, "v.known_from <= (%(cut)s::jsonb->>v.scope_id)::bigint", "true"),
    ("sql: elsewhere", STORED, " AND NOT v.scope_id = ANY(%(scopes)s)", " AND %(scopes)s::text[] IS NOT NULL"),
    ("sql: the latest first", STORED, "ORDER BY g.accepted_at DESC", "ORDER BY g.accepted_at"),
    ("sql: the exact version", STORED, "(v.assertion_id, v.version) IN", "(v.assertion_id, '1') IN"),
    ("sql: an artifact of a readable scope", STORED, "AND a.scope_id = ANY(%s)", "AND %s::text[] IS NOT NULL"),
    ("store: a vector nobody can judge", STORED, 'None if result == "unavailable" else result == "coherent"', 'result == "coherent"'),
    ("rows: a parent of a readable scope", DEP, "WHERE v.scope_id = ANY(%s)", "WHERE %s::text[] IS NOT NULL"),
    ("rows: one assertion's rows", DEP, "(%s::text IS NULL OR v.assertion_id = %s)", "(%s::text IS NULL OR %s::text IS NOT NULL)"),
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
        if run.returncode in (75, 76, 99) or not run.stdout:
            raise SystemExit(f"{number} {name}: refused {run.returncode}: no result")
        print("killed  " if run.returncode == 1 else "SURVIVED", name, *run.stdout.split("\n")[-2:-1])
        survived += [name] if run.returncode != 1 else []
    print(f"{len(survived)} survived: {survived}")
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main(pathlib.Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3:]))
