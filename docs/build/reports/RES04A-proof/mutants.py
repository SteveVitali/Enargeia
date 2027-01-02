# ruff: noqa: E501
"""Removal mutants of RES04A and its repair round 1: each takes one guard away, and a test must fail.

    python mutants.py <copy of the repository> offline|pg[:which] <runner command...>

Works on a throwaway copy only (``git archive``), never on a checkout. The runner is the shared
test runner's command line up to the test paths. A refused run (75, 76, 99) stops the script: it
is no result. The unchanged code must pass first.
``:12`` starts at the mutant of that number, to go on after a refusal; ``:3,12,`` runs only those."""

import pathlib
import subprocess
import sys

T = ("tests/engine/causal_lineage", "tests/engine/provenance", "tests/engine/workbench/causal_lineage",
     "tests/engine/workbench/operations/test_barrier_impact.py",
     "tests/engine/semantic_acceptance/test_dependencies.py",
     "tests/engine/semantic_acceptance/test_claims.py",
     "tests/engine/semantic_acceptance/test_act.py",
     "tests/engine/semantic_acceptance/test_reading.py")  # fmt: skip
CAUSES, HOLD, COVER, GRAPH, IMPACT, PROGRAMS, READS, SEMANTIC, STORED = (
    f"engine/causal_lineage/{n}.py"
    for n in ("causes", "containment", "coverage", "graph", "impact", "programs", "reads",
              "semantic_impact", "stored")
)  # fmt: skip
DEP, ACT, CONTENT, ENV, CLAIMS = (
    f"engine/semantic_acceptance/{n}.py"
    for n in ("dependencies", "act", "accepted_content", "envelopes", "claims")
)
NODES, F6, SERVICE = (
    "engine/causal_lineage/nodes.py",
    "engine/provenance/authority.py",
    "engine/workbench/commands/service.py",
)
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
    ("dep: clocks", DEP, '    for clock in body["observation_clocks"]:\n        yield key_of(clock["observation_ref"]), "value", "evidence", "/observation_clocks"\n', ""),
    ("dep: each part of a location", DEP, '("observation_ref", "batch_ref", "locator_ref")', '("observation_ref",)'),
    ("dep: a policy of a cell", DEP, "        if policy is not None:\n", "        if False:\n"),
    ("dep: an undeclared root", DEP, 'require(not undeclared_parents(manifest), "dependency_root_undeclared", "invalid",\n            "the lineage manifest")  # fmt: skip', "pass"),
    ("dep: one scope a parent", DEP, 'require(scopes.setdefault(as_stored(parent), scope) == scope,\n                "dependency_scope_differs", "invalid", name)  # fmt: skip', "scopes.setdefault(as_stored(parent), scope)"),
    ("dep: one kind an influence", DEP, 'require(agreed.setdefault((as_stored(parent), role, str(selector)), kind) == kind,\n                "dependency_kind_differs", "invalid", name)  # fmt: skip', "pass"),
    ("dep: a bound", DEP, 'require(len(kinds) <= DEPENDENCIES_MAX, "dependencies_exhausted", "unavailable", name)', "pass"),
    ("dep: the parent's scope", DEP, "scopes.get(as_stored(parent), scope_id)", "scope_id"),
    ("act: the rows", ACT, "            write_dependencies(conn, stated)\n", ""),
    ("read: the rows agree", ENV, 'require(same and stored.keys() <= stated.keys(), "accepted_dependencies_differ", "unavailable",\n            group_id)  # fmt: skip', "pass"),
    ("read: a manifest that is not kept", CONTENT, "    if held is None or held.body is None:\n        raise refuse(\"lineage_unavailable\", \"unavailable\", \"not retained inline\")\n", ""),
    # causes
    ("cause: one at a time", CAUSES, "    if sum(stated) != 1:\n", "    if not any(stated):\n"),
    ("cause: a limited absence", CAUSES, 'return "view_absence" if seen.absent_in == "complete" else "limited_absence"', 'return "view_absence"'),
    # containment
    ("hold: unclassified is held first", HOLD, 'return self.trigger is None or self.trigger.containment == "barrier_first"', 'return self.trigger is not None and self.trigger.containment == "barrier_first"'),
    ("hold: unclassified is effective", HOLD, 'return self.trigger is None or self.trigger.containment != "not_required"', 'return self.trigger is not None and self.trigger.containment != "not_required"'),
    ("hold: a node nobody read", HOLD, "            or named not in self.known\n", ""),
    ("hold: a scope nobody came to", HOLD, "            or self.scope_of.get(named) in self.scopes\n", ""),
    ("hold: a domain nobody answered for", HOLD, "            or domain in self.closed_domains\n", ""),
    ("hold: the roots", HOLD, "held=impact.held | frozenset(impact.roots)", "held=impact.held"),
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
    ("graph: the manifest's own edges", GRAPH, "            edges |= {e for one in group.edges for e in _of_manifest(one)}\n", ""),
    ("graph: an unread program", GRAPH, '                run.unread[node] = "program_not_read"\n', "                pass\n"),
    ("graph: a domain that raises", GRAPH, "        except Exception:  # whatever an owner raises, it did not say what rests on them\n", "        except ZeroDivisionError:\n"),
    ("graph: more than the bound of a domain", GRAPH, "isinstance(found, (list, tuple)) and len(found) <= most", "isinstance(found, (list, tuple))"),
    ("graph: rounds that never end", GRAPH, "            lost += [name for name in self.domains if name not in lost]\n", "            pass\n"),
    ("graph: a domain nobody has", GRAPH, '            raise ValueError(f"no such consumer domain: {sorted(unknown)}")\n', "            pass\n"),
    ("graph: octets", GRAPH, '"octets": octets > limits.octets', '"octets": False'),
    ("graph: groups", GRAPH, '"groups": self.groups >= limits.groups', '"groups": False'),
    ("graph: edges", GRAPH, '"edges": len(self.edges) >= limits.edges', '"edges": False'),
    # impact
    ("impact: scopes are not complete", IMPACT, "self.uncertain or self.scopes or self.uncovered", "self.uncertain or self.uncovered"),
    ("impact: domains are not complete", IMPACT, "self.scopes or self.uncovered or self.stopped", "self.scopes or self.stopped"),
    ("impact: none only if complete", IMPACT, "return self.complete and not self.affected", "return not self.affected"),
    ("impact: a parent nobody read", IMPACT, '            found[edge.parent] = "parent_not_read"\n', "            pass\n"),
    ("impact: below the doubtful", IMPACT, "for node in {*first, *_down(children, first)}:", "for node in first:"),
    ("impact: differing causes", IMPACT, '        yield "causes"\n', "        pass\n"),
    ("impact: differing uncertainty", IMPACT, '        yield "uncertainty"\n', "        pass\n"),
    ("impact: differing components", IMPACT, '        yield "components"\n', "        pass\n"),
    ("semantic: only assertions", SEMANTIC, "held = sorted(node for node in found.held if node[0] == ASSERTION)", "held = sorted(found.held)"),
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
    ("ask: what may be told of", READS, "        rows = [row for row in rows if self.verdicts.of(row)]\n", ""),
    ("ask: a record measured once", READS, "below = {c for n in level for c in children.get(n, ()) if c not in found}", "below = [c for n in level for c in children.get(n, ()) if c not in found]"),
    ("tell: the root", READS, "    verdicts.require(found.root.row)\n", ""),
    ("tell: below", READS, "if verdicts.of(one.row) and one.node != root.node]", "if one.node != root.node]"),
    ("tell: above", READS, "known = {one.node: one for one in ancestors if verdicts.of(one.row)}", "known = {one.node: one for one in ancestors}"),
    ("tell: a role", READS, "return not asked.roles or bool(parent.roles & asked.roles)", "return True"),
    # the routes
    ("route: tenant", OWNER, '    if tenant_id is None:\n        raise CommandRefusal("forbidden", 403, "platform_scope_required")\n', '    tenant_id = tenant_id or ""\n'),
    ("route: inbound impact", OWNER, '            raise CommandRefusal("invalid_semantics", 422, "impact_is_outbound")\n', "            pass\n"),
    ("route: a role nobody has", OWNER, '            raise CommandRefusal("invalid_semantics", 422, "edge_kind_unknown")\n', "            pass\n"),
    ("route: exact roots", OWNER, '        raise CommandRefusal("invalid_semantics", 422, "root_not_of_the_artifact")\n', "        pass\n"),
    ("route: a cut's kind", OWNER, "if cut != exact or cut.version is None or cut.digest is None:", "if cut.version is None or cut.digest is None:"),
    ("route: always partial", OWNER, 'producer_state="partial",', 'producer_state="succeeded",'),
    ("route: no total", OWNER, "Progress(len(refs), None, _UNITS[operation]", "Progress(len(refs), len(refs), _UNITS[operation]"),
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
    # repair round 1 (ADR-298)
    ("dep: the use", DEP, '    yield from use_dependencies(body["current_policy_binding"])\n', ""),
    ("dep: a cycle", DEP, '    require(not has_cycle(whole), "dependency_cycle", "invalid",\n            "the lineage manifest")  # fmt: skip\n', ""),
    ("dep: a cycle through a body", DEP, "for child, parent in (*pairs, *beside)]", "for child, parent in pairs]"),
    ("dep: a cycle through both names of a handle", DEP, "whole = [(as_stored(child), as_stored(parent)) for", "whole = [(child, parent) for"),
    ("dep: an influence nobody knows", DEP, '    require(unknown is None, "dependency_influence_unknown", "invalid", "the lineage manifest")\n', ""),
    ("dep: the digest a body has", DEP, '        require(stated == {str(edge["parent"].get("digest"))}, "dependency_digest_differs",\n                "invalid", name)  # fmt: skip\n', ""),
    ("dep: another role of one field", DEP, '            require(roles is None or edge["role"] in roles, "dependency_role_differs", "invalid",\n                    name)  # fmt: skip\n', ""),
    ("dep: every selector", DEP, '        for selector in edge["field_selectors"]:\n            roles', '        for selector in edge["field_selectors"][:1]:\n            roles'),
    ("dep: negative coverage selects", DEP, '"negative_coverage": frozenset({"selection"})', '"negative_coverage": frozenset(ROLES)'),
    ("dep: the extraction", DEP, 'yield key_of(body["extraction_ref"]), "value", "evidence"', 'yield key_of(body["extraction_ref"]), "control", "policy"'),
    ("dep: a refused row", DEP, "    except _REFUSED as error:\n", "    except ZeroDivisionError as error:\n"),
    ("dep: a row too long for its key", DEP, "psycopg.DataError, psycopg.errors.ProgramLimitExceeded)", "psycopg.DataError)"),
    ("claims: accepted at all", CLAIMS, '    require(not missing, "dependency_not_accepted", "invalid", "; ".join(missing[:3]))\n', ""),
    ("claims: by the base", CLAIMS, "    return known_from <= base.get(str(scope_id), 0)\n", "    return True\n"),
    ("claims: its own digest", CLAIMS, '        require(exact, "dependency_digest_differs", "invalid", key[1])\n', ""),
    ("claims: a bound", CLAIMS, '    require(len(parents) <= DEPENDENCIES_MAX, "dependencies_exhausted", "unavailable", "parents")\n', ""),
    ("claims: one of the same change", CLAIMS, "if parent[0] == ASSERTION and parent not in mine:", "if parent[0] == ASSERTION:"),
    ("claims: an accepted child", CLAIMS, '        require(not others, "dependency_child_differs", "invalid", "; ".join(others[:3]))\n', ""),
    # causes
    ("cause: a word nobody listed", CAUSES, '            return f"{member.name}_unknown"\n', "            pass\n"),
    ("cause: whose it is", CAUSES, "return Classified(found, evidence.tenant_id)", "return Classified(found, None)"),
    ("cause: whose an unknown one is", CAUSES, "return Unclassified(str(found), evidence.tenant_id)", "return Unclassified(str(found), None)"),
    ("cause: a source beside another cause", CAUSES, "source = evidence.observed or any(getattr(evidence, m) for m in _OF_A_SOURCE)", "source = evidence.observed"),
    ("cause: an observation nobody stated", CAUSES, '    if not evidence.observed:\n        return "observation_not_stated"\n', ""),
    ("cause: two things seen", CAUSES, '    if len(shown) > 1:\n        return "several_causes_stated"\n', ""),
    ("cause: a conflict nobody excluded", CAUSES, "    if seen.conflicts is None or seen.first_look is None:\n", "    if seen.first_look is None:\n"),
    ("cause: a first look nobody excluded", CAUSES, "    if seen.conflicts is None or seen.first_look is None:\n", "    if seen.conflicts is None:\n"),
    ("cause: the same nobody excluded", CAUSES, '    if seen.same_signature is None:\n        return "observation_not_compared"\n', ""),
    ("cause: order unknown", CAUSES, '    if seen.precedes_known is None:\n        return "observation_not_compared"\n', ""),
    ("cause: a declared one that is gone", CAUSES, 'shown <= {"declared", "absence"}', 'shown <= {"declared"}'),
    ("cause: an activation is a reading", CAUSES, '                     "ActivationBinding", "F3.CodeMapping")', '                     "F3.CodeMapping")'),
    # containment
    ("hold: oversize apart", HOLD, "small = [c for c in components if len(c) <= component_max]", "small = list(components)"),
    ("hold: one identity is one component", HOLD, "        components = _through_roots(impact)\n", "        pass\n"),
    ("hold: both names of a handle", HOLD, "named = as_stored(node)", "named = node"),
    ("semantic: whose", SEMANTIC, "        if tenant_id != self.tenant_id:\n            return SemanticImpactReport(False, ())\n", ""),
    ("semantic: what has no name", SEMANTIC, "found.complete and len(named) == len(found.held)", "found.complete"),
    ("semantic: complete by the graph", SEMANTIC, "found.complete and len(named) == len(found.held)", "len(named) == len(found.held)"),
    ("f6: a reader's tenant", F6, "        return self._with_semantic(lineage, tenant_id)\n", "        return self._with_semantic(lineage, None)\n"),
    ("f6: a barrier's tenant", F6, "None if barrier is None else barrier.tenant_id)", "None)"),
    # the graph
    ("graph: scopes left", GRAPH, "scopes=frozenset({scope for scope, count in left.items() if count}\n                             | records.elsewhere(conn, tenant_id, base)),", "scopes=frozenset(records.elsewhere(conn, tenant_id, base)),"),
    ("graph: scopes the cut leaves out", GRAPH, "scopes=frozenset({scope for scope, count in left.items() if count}\n                             | records.elsewhere(conn, tenant_id, base)),", "scopes=frozenset({scope for scope, count in left.items() if count}),"),
    ("graph: rows that differ", GRAPH, '                raise refuse("accepted_rows_differ", "unavailable", listed.group_id)\n', "                pass\n"),
    ("graph: an unread group", GRAPH, '            run.unread |= dict.fromkeys(nodes or {(GROUP, listed.group_id, "")}, refusal.code)\n', ""),
    ("graph: an unread group without assertions", GRAPH, 'dict.fromkeys(nodes or {(GROUP, listed.group_id, "")}, refusal.code)', "dict.fromkeys(nodes, refusal.code)"),
    ("graph: every selector of a manifest", GRAPH, 'for selector in stated["field_selectors"]:', 'for selector in stated["field_selectors"][:1]:'),
    ("graph: the manifest is read", GRAPH, "run.read |= {*nodes, group.manifest}", "run.read |= nodes"),
    ("impact: who describes an artifact", IMPACT, "    known |= {node for node, _ in described & set(graph.accepted_in.items())}\n", "    known |= {node for node, _ in described}\n"),
    ("impact: an artifact its own change describes", IMPACT, "    known |= {node for node, _ in described & set(graph.accepted_in.items())}\n", ""),
    ("oracle: who describes an artifact", IMPACT, "own is not None and own in graph.stated_in.get(node, ())", "graph.stated_in.get(node, ())"),
    ("oracle: an artifact its own change describes", IMPACT, "own is not None and own in graph.stated_in.get(node, ())", "False"),
    ("graph: what a group accepted", GRAPH, "dict.fromkeys(group.artifacts, listed.group_id)", "dict.fromkeys({e.child for e in edges}, listed.group_id)"),
    ("graph: every group that describes it", GRAPH, "run.stated_in.setdefault(child, set()).add(listed.group_id)", "run.stated_in[child] = {listed.group_id}"),
    ("dep: a role under both names of a handle", DEP, 'roles = said.get((as_stored(key_of(edge["parent"])), selector))', 'roles = said.get((key_of(edge["parent"]), selector))'),
    ("dep: a kind under both names of a handle", DEP, "agreed.setdefault((as_stored(parent), role, str(selector)), kind)", "agreed.setdefault((parent, role, str(selector)), kind)"),
    ("dep: a scope under both names of a handle", DEP, "scopes.setdefault(as_stored(parent), scope) == scope", "scopes.setdefault(parent, scope) == scope"),
    ("graph: attachments", GRAPH, "                run.edges |= edges\n        else:", "        else:"),
    ("graph: an attachment is read", GRAPH, "                run.read.add(node)\n", ""),
    ("graph: an attachment's use that is not whole", GRAPH, "except (KeyError, TypeError):  # a use", "except ZeroDivisionError:  # a use"),
    ("graph: an unread attachment", GRAPH, "            run.unread[node] = one.code\n", "            pass\n"),
    ("graph: too many attachments", GRAPH, '            run.unread[ATTACHMENT, listed.group_id, ""] = "support_attachments_exhausted"\n', "            pass\n"),
    ("graph: an attachment's observations", GRAPH, '"value", "evidence", "/observation_refs"', '"membership", "identity", "/observation_refs"'),
    ("graph: an attachment's manifest", GRAPH, '    named.append((manifest, "inference", "mapping", "/dependency_manifest_ref"))\n', ""),
    ("graph: an attachment's uses", GRAPH, "    named += [stated for use in one.uses for stated in use_dependencies(use)]\n", ""),
    ("graph: programs", GRAPH, "        self._programs(conn, held, run)\n        return Graph(\n            cut=base, read=frozenset(run.read), edges=frozenset(run.edges), unread=run.unread,\n            scopes=frozenset({", "        return Graph(\n            cut=base, read=frozenset(run.read), edges=frozenset(run.edges), unread=run.unread,\n            scopes=frozenset({"),
    ("graph: programs after the bound", GRAPH, "            if run.deadline.late:\n", "            if False:\n"),
    ("graph: domains after the bound", GRAPH, "                if deadline.late:\n", "                if False:\n"),
    ("graph: a domain's edge", GRAPH, "exact = stated and all(_of_domain(e, asked) for e in found or ())", "exact = stated and all(type(e) is Edge for e in found or ())"),
    ("graph: an edge nobody asked for", GRAPH, "if type(edge) is not Edge or edge.parent not in asked or not", "if type(edge) is not Edge or not"),
    ("graph: a node that is not a domain's", GRAPH, "        edge.child[0] not in (ASSERTION, ATTACHMENT)\n        and ", "        "),
    ("graph: a name nobody gave", GRAPH, "or not named_exactly(edge.child):", "or False:"),
    ("graph: an influence nobody has", GRAPH, "        and edge.dependency_kind in REFINES\n        and edge_problem(how) is None\n", ""),
    ("graph: nodes", GRAPH, '"nodes": self.accepted + self.unknown + len(group.assertions) > limits.nodes', '"nodes": False'),
    ("graph: seconds", GRAPH, '"seconds": self.deadline.late', '"seconds": False'),
    # programs, and what ends the graph
    ("program: its promotion", PROGRAMS, '    "promotion_decision_ref": ("control", "policy"),\n', ""),
    ("program: its evaluations", PROGRAMS, '    "evaluation_refs": ("model", "calibration"),\n', ""),
    ("program: what an entry needs", PROGRAMS, 'for needed in entry["requires"]:', "for needed in ():"),
    ("program: a body of that kind", PROGRAMS, "return conforms(body, C202, kind) and", "return"),
    ("program: a body of that name", PROGRAMS, 'conforms(body, C202, kind) and _named(body["artifact"]) == node', "conforms(body, C202, kind)"),
    ("program: a closure that is missing", PROGRAMS, "    if closure is None or not _is(manifest, closure, MANIFEST):\n        return None\n", '    closure = closure or {"entries": ()}\n'),
    ("program: one name a record", PROGRAMS, '"" if kind in VERSIONLESS else str', 'str'),
    ("program: F1's names", PROGRAMS, 'kind = _F1.get(ref["kind"], str(ref["kind"]))', 'kind = str(ref["kind"])'),
    ("program: it names its closure", PROGRAMS, '    edges.add(Edge(program, manifest, *_MAPPING, "/dependency_manifest_ref"))\n', ""),
    ("node: a leaf", NODES, "    return node[0] in LEAVES\n", "    return node[0] != 'AssertionVersion'\n"),
    ("node: a name", NODES, "        and value == value.strip() != \"\"\n", ""),
    ("node: what nobody sees", NODES, "        and not any(unicodedata.category(c) in (\"Cc\", \"Cs\", \"Zl\", \"Zp\") for c in value)\n", ""),
    ("node: a version", NODES, '    if (node[2] == "") != (node[0] in VERSIONLESS):\n', "    if False:\n"),
    # impact
    ("impact: a root that names nothing", IMPACT, '        raise refuse(min(problems), "invalid")\n', "        pass\n"),
    ("impact: uncertain is not complete", IMPACT, "held = self.uncertain or self.scopes", "held = self.scopes"),
    ("impact: a bound is not complete", IMPACT, "self.uncovered or self.stopped\n", "self.uncovered\n"),
    ("impact: an unread root is not complete", IMPACT, "held or self.unread_roots or", "held or"),
    ("impact: a root nobody read", IMPACT, "unread = tuple(root for root in asked if root[0] in ACCEPTED and root not in graph.read)", "unread = ()"),
    ("impact: a changed handle's one name", IMPACT, "{as_stored(root) for root in asked}", "set(asked)"),
    ("impact: differing unread roots", IMPACT, '        yield "unread_roots"\n', "        pass\n"),
    ("store: a body its digest names", STORED, "exact = profile != _LOGICAL or owner_digest(_LOGICAL, body).hex == digest", "exact = True"),
    ("store: what every member stands on", STORED, "return merge(dict(view.members), *kept)", "return dict(view.members)"),
    ("store: a frontier nobody kept", STORED, '            raise refuse("knowledge_vector_unavailable", "unavailable", group_id)\n', "            pass\n"),
    # who may be told
    ("read: judged last by the witness", READS, "clock(conn), True, scopes)", "clock(conn), False, scopes)"),
    ("read: each scope observed once", READS, "clock(conn), True, scopes)", "clock(conn), True, {})"),
    ("ask: a cut that is told", READS, "if True not in verdicts or self._group(group).receipt != receipt:", "if self._group(group).receipt != receipt:"),
    ("ask: the exact cut", READS, "if True not in verdicts or self._group(group).receipt != receipt:", "if True not in verdicts:"),
    ("ask: a cut nobody can judge", READS, "        if True not in verdicts and None in verdicts:\n            raise refuse(UNKNOWN, \"unavailable\")\n", ""),
    ("ask: the roots beside it", READS, "        allowed |= {row.node for row, _ in root.beside}  # the document names these as well\n", ""),
    ("ask: a bound below", READS, "        if len(rows) > READ_MAX:\n            raise refuse(TOO_MUCH, \"invalid\")\n", ""),
    ("ask: a bound above", READS, "            if len(found) + len(above) > READ_MAX:\n                raise refuse(TOO_MUCH, \"invalid\")\n", ""),
    ("tell: a root beside it", READS, "    _require_roots(found, verdicts)\n", ""),
    ("tell: nodes", READS, "        len(nodes | set(above)) <= asked.nodes\n        and ", "        "),
    ("tell: edges", READS, "        and len(pairs | up) <= asked.edges\n", ""),
    ("tell: depth below", READS, "max(deepest, *depths.values()) <= asked.depth", "deepest <= asked.depth"),
    ("tell: depth above", READS, "max(deepest, *depths.values()) <= asked.depth", "max(depths.values()) <= asked.depth"),
    ("tell: one edge through what is withheld", READS, "    pairs |= {(entry, root.node) for entry in _entries(asked.roots, nodes, pairs)}\n", ""),
    # the routes
    ("route: a kept receipt withheld", OWNER, '        if False in verdicts:\n            return "restricted"\n', ""),
    ("route: a kept receipt nobody can judge", OWNER, 'return "unavailable" if None in verdicts else "available"', 'return "available"'),
    ("route: a kept receipt by any version", OWNER, "return {True if True in one else None if None in one else False for one in said}", "return {v for one in said for v in one}"),
    ("route: a kept receipt judged last", OWNER, "said = [{last.of(row) if first else first for row, first in versions}", "said = [{first for row, first in versions}"),
    ("command: what the receipt is about", SERVICE, "named if about is None else (about, *named),", "named,"),
    ("wire: a document's bound", PROJ, "return tuple((*body, *beside))[:NAMED_MAX]", "return tuple((*body, *beside))"),
    ("barrier: a pending mirror", OPSP, '        "pending": scope.mirror_pending,\n', ""),
]  # fmt: skip
# What only PostgreSQL can show: the SQL text.
PG = [
    ("sql: the latest first", STORED, "ORDER BY g.accepted_at DESC", "ORDER BY g.accepted_at"),
    ("sql: the exact version", STORED, "(v.assertion_id, v.version) IN", "(v.assertion_id, '1') IN"),
    ("sql: an artifact of a readable scope", STORED, "AND a.scope_id = ANY(%s)", "AND %s::text[] IS NOT NULL"),
    ("store: a vector nobody can judge", STORED, 'None if result == "unavailable" else result == "coherent"', 'result == "coherent"'),
    ("rows: one assertion's rows", DEP, "(%s::text IS NULL OR v.assertion_id = %s)", "(%s::text IS NULL OR %s::text IS NOT NULL)"),
    ("sql: tenant", STORED, '_MINE: Final = " WHERE" + visible_group("%(tenant)s") +', '_MINE: Final = " WHERE %(tenant)s::text IS NOT NULL" +'),
    ("sql: cut", STORED, "n.knowledge_sequence <= (%(cut)s::jsonb->>n.scope_id)::bigint", "true"),
    ("sql: elsewhere", STORED, " AND NOT n.scope_id = ANY(%(scopes)s)", " AND %(scopes)s::text[] IS NOT NULL"),
    ("sql: a tenant's groups", STORED, '+ ", " + _OCTETS + " FROM engine_p2.commit_group g WHERE" + visible_group("%(tenant)s")', '+ ", " + _OCTETS + " FROM engine_p2.commit_group g WHERE %(tenant)s::text IS NOT NULL"'),
    ("sql: a group without assertions", STORED, '" AND EXISTS (SELECT 1 FROM engine_p2.commit_group_member n WHERE n.group_id = g.group_id"', '" AND EXISTS (SELECT 1 FROM engine_p2.commit_group_member n JOIN engine_p2.assertion_version v ON v.scope_id = n.scope_id AND v.known_from = n.knowledge_sequence WHERE n.group_id = g.group_id"'),
    ("sql: a tenant's receipt", STORED, '"SELECT g.group_id FROM engine_p2.commit_group g WHERE" + visible_group("%s")', '"SELECT g.group_id FROM engine_p2.commit_group g WHERE %s::text IS NOT NULL"'),
    ("claims: a readable scope", CLAIMS, " AND v.scope_id = ANY(%(scopes)s)", " AND %(scopes)s::text[] IS NOT NULL"),
    ("claims: the tenant's", CLAIMS, '" WHERE" + visible_group("%(tenant)s") +', '" WHERE %(tenant)s::text IS NOT NULL" +'),
    ("sql: what a group accepted", STORED, "WHERE n.group_id = %s\"\n)\n_LOGICAL", "WHERE %s::text IS NOT NULL\"\n)\n_LOGICAL"),
]  # fmt: skip


def near(path: str) -> tuple[str, ...]:
    """The tests beside a file."""
    if "semantic_acceptance" in path:
        return tuple(t for t in T if "semantic_acceptance" in t)
    if path == F6:
        return ("tests/engine/provenance", "tests/engine/causal_lineage")
    if path in (OPS, OPSP):
        return ("tests/engine/workbench/operations/test_barrier_impact.py",)
    return T[2:3] if "workbench" in path else T[:1]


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
            for tests in (near(path), T):  # all of them only when the nearest see nothing
                run = subprocess.run([*runner, *tests], capture_output=True, text=True, check=False)
                if run.returncode:
                    break
        finally:
            file.write_text(whole, "utf-8")
        if run.returncode in (75, 76, 99) or not run.stdout:
            raise SystemExit(f"{number} {name}: refused {run.returncode}: no result")
        print(
            "killed  " if run.returncode == 1 else "SURVIVED", name, *run.stdout.split("\n")[-2:-1]
        )
        survived += [name] if run.returncode != 1 else []
    print(f"{len(survived)} survived: {survived}")
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main(pathlib.Path(sys.argv[1]).resolve(), sys.argv[2], sys.argv[3:]))
