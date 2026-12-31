PR-Identity: RES04A

# RES04A: what an accepted assertion rests on, what rests on it, and what must be held when something changes

Adds `engine.causal_lineage`, the one dependency graph over accepted assertions, and the rows it needs:

- **Dependencies.** The semantic acceptance act now writes `assertion_dependency`: one row for each thing that an assertion's body or its change's lineage manifest names. Every reading of a group
  compares the rows with both.
- **Impact.** What rests on a changed record, at an exact cut, within stated bounds. It is never "none" while anything is unknown: an unread group, a scope outside the cut, a consumer nobody connected, a bound that was met.
- **Causes and containment.** One row of the design's table for each cause, read from evidence and never guessed; a plan of whole components; the twelve owed layers, none of them said to be done.
- **The F6 port** `SemanticImpact`, which nobody implemented before.

It mounts five RES-C10 operations with their view, and `arch_c16_4` in the operations owner that exists. Nothing is connected in the shipped runtime, so each RES-C10 route is a typed 503. There is no
worker, grant or migration.

**The first run (f885c03c) ran on PostgreSQL in hosted CI only.** 24 of its 26 new and changed database cases passed, with every landed one over the changed act. Two failed: a wrong expectation, and a real defect, that a right receipt was refused as a cut. **Repair round 1 (ADR-298) has worked on PostgreSQL**: hosted CI 53033088486 on 599be132 passed with every database case. Round 2 added one query and extended two cases, so CI on this head decides (D-RES04A-5).

## Repair round 1

The review and the audit found that the first run took unknown things as known. Now:

- A lineage manifest is refused when it says that an influence is unknown, contradicts a body or an accepted record, closes a cycle through a body, or adds a parent to an earlier change.
- An impact is not complete while a root, or a parent of a kind that nobody listed, is unread. Support is a node with everything it rests on, and a group that only attaches support is read.
- Evidence that shows two causes is one row only where one explains the other. Otherwise it is unclassified and held as the worst.
- The F6 port gets the tenant of the question.
- A question beyond the reader's limits is refused in both directions, counted over told records.

## Repair round 2 (ADR-299)

- An artifact of a kind that does not end the graph counts as read only where the change that accepted it describes it. What another change says of it is an edge, and the hold stays.
- The two names of a source record handle are one in every comparison of the manifest with the body.
- **What the act does not judge:** whether an edge gives a later parent to an attachment or artifact that was accepted earlier, and whether a cycle closes through stored rows. Both only make an impact hold more (D-RES04A-1).

## What to review

- `engine/semantic_acceptance/dependencies.py`: the role of each reference, when a manifest is refused, the SQL. Then `act.py` and `envelopes.py`: where the rows are written and compared.
- `engine/causal_lineage/graph.py` and `impact.py`: the scan, the bounds, when an index may be believed, and the oracle that shares no traversal with the answer.
- `engine/causal_lineage/reads.py`: who may be told, and what happens to an assertion that is reached through a withheld one.
- `engine/causal_lineage/causes.py` and `containment.py`: what is unclassified, and what a plan holds.
- `engine/causal_lineage/stored.py`: the SQL, which has only been read against the DDL.
- `engine/workbench/causal_lineage/` and `engine/workbench/operations/owner.py`: the wire.
- `engine/semantic_acceptance/claims.py` and `engine/causal_lineage/nodes.py`, both new in the repair: what a manifest may say of accepted records, and the closed table of kinds that end the graph.
- ADR-293 to ADR-299, with tables of every member. ADR-298 corrects the five before it, and ADR-299 corrects ADR-298.
- The first commit only moves two views out of the shell bundle and changes no behaviour.

## Points worth a second look

- **No impact is complete today.** None of the nine consumers of 08 §6 is connected (D-RES04A-3), and no stored index generation exists (D-RES04A-1). Each impact scans the accepted groups.
- **Two answers together show that something is withheld.** When A supports a withheld B and B supports C, the impact of A names C and the lineage of C does not name A. Leaving C out would hide a true impact. The operator decides (D-RES04A-4 (2)).
- **A kept receipt still prints its references** when its result may no longer be told. That is the shared protocol's (D-RES04A-7).
- **A lineage deeper than three levels cannot be asked for whole**: E201 caps the depth, and an answer is never cut (D-RES04A-2).
- **No single answer says that something is withheld.** Every document and receipt has the same constant words, `partial` among them. RES01C chose the other way for a judgement. The operator is asked to answer both together (D-RES04A-4, D-RES01C-5).
- **An answer beyond the reader's limits is refused, never cut.**
- **The three POST operations are commands**, because E201 states `read_only_post: false`; the dispatch note called them read-only (ADR-296 §4).
- **A contained scope is held whole**: nothing records which records a barrier was installed for (ADR-297).
- **An assertion accepted before this change could no longer be read**, because it has no dependency rows. None exists outside of tests.
- **The mounted shell has 305 compressed bytes left** of its 153,600.

## Acceptance layers

- AC1 engineered: met. AC2 fixture-verified: R18 in the plan, which blocks the output; no release path asks it yet; R10 to R13 and R26 for lineage, cause and containment only; schema example 7 schema only.
- AC3 staging: met-engineered(D-RES04A-5, D-RES04A-6). AC4 staging: met-engineered(D-RES04A-5). AC5: met.
- Requirements stamped at the engineered and synthetic layers only: REQ-P2-RES-0009, and REQ-EVENT-0002 for causes, containment and knowledge history. Its distinct successors, corrections with expected heads and delivery history are not reached at any layer (D-RES04A-6).

## Evidence

- `make lint`: passed whole (exit 0).
- Offline, by the shared runner: causal lineage, semantic acceptance and reconciliation 821 passed; provenance, five workbench suites and the browser protocol 646; canonical commits, content, normalization and their routes 1,139;
  the whole-tree scans (architecture, egress boundary, disabled kernel, review checker) 745. In the first run of the scans one failed: the list of names that the lineage may take from the acceptance package was out of date. It was corrected, and that file passed.
- Chromium: `artifact-lineage` and `barrier-impact`, 6 passed.
- Removal mutants without a database: 213 of 213 killed. In the first run 9 survived; each has a test now and was run again. One more could change nothing and was removed from the list.
- The probes of both reports: 67 of 69 failed on f885c03c, 60 of 69 pass now. The run ledger says why the other 9 do not.
- **PostgreSQL:** hosted CI 53033088486 on 599be132 passed: Python 17229 passed and 3 skipped, all database cases of this ticket among them; checker 356; Chromium 185; validator clean in both modes. No guarded run was possible here (exit 75), so the mutants of the SQL wait. The coordinator found one more SQL defect by reading and fixed it before the push (e1889769: an ambiguous `USING` join in the octet count).

Repair round 2:

- `make lint`: passed whole (exit 0).
- Offline, by the shared runner: causal lineage, semantic acceptance, reconciliation, provenance and the disabled kernel 1,039 passed; all workbench suites 2,048; `tests/architecture` 363.
- Removal mutants without a database: the 14 that are new or whose code changed were run, all killed. The other 207 were not run again.
- The re-review's own probes: the two for findings 1 and 3 failed on 599be132 and pass now, as does its case with a later change. Seven others still fail: one about the path identifier, five for what ADR-299 §2 leaves as it is, and one for §4.
- **PostgreSQL: not run here.** The one guarded try was refused with 75 (24% of memory free, 35 needed). The one new query and the two extended database cases were only read against the DDL. 69 cases of the three files and 14 mutants of the SQL wait.
- No browser test ran: neither a view nor the wire changed.
- ci: pending (coordinator records at push)

## Deferrals

Opened D-RES04A-1 to -7. Closed none. D-RES04A-5, D-DATA02D-10 and D-OPS01-9 are PARTIAL. Notes on 12 other rows.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
