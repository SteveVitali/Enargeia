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

**No PostgreSQL test has run on this code.** Every guarded try was refused for memory (exit 75). The act changed, so the landed database cases that accept or read an assertion are as much at stake as the 9 new ones: CI on this head decides (D-RES04A-5).

## What to review

- `engine/semantic_acceptance/dependencies.py`: the role of each reference, when a manifest is refused, the SQL. Then `act.py` and `envelopes.py`: where the rows are written and compared.
- `engine/causal_lineage/graph.py` and `impact.py`: the scan, the bounds, when an index may be believed, and the oracle that shares no traversal with the answer.
- `engine/causal_lineage/reads.py`: who may be told, and what happens to an assertion that is reached through a withheld one.
- `engine/causal_lineage/causes.py` and `containment.py`: what is unclassified, and what a plan holds.
- `engine/causal_lineage/stored.py`: the SQL, which has only been read against the DDL.
- `engine/workbench/causal_lineage/` and `engine/workbench/operations/owner.py`: the wire.
- ADR-293 to ADR-297, with tables of every member.
- The first commit only moves two views out of the shell bundle and changes no behaviour.

## Points worth a second look

- **No impact is complete today.** None of the nine consumers of 08 §6 is connected (D-RES04A-3), and no stored index generation exists (D-RES04A-1). Each impact scans the accepted groups.
- **The routes never say that something is withheld.** Every document and receipt has the same constant words, `partial` among them. RES01C chose the other way for a judgement. The operator is asked to answer both together (D-RES04A-4, D-RES01C-5).
- **An answer beyond the reader's limits is refused, never cut.**
- **The three POST operations are commands**, because E201 states `read_only_post: false`; the dispatch note called them read-only (ADR-296 §4).
- **A contained scope is held whole**: nothing records which records a barrier was installed for (ADR-297).
- **An assertion accepted before this change could no longer be read**, because it has no dependency rows. None exists outside of tests.
- **The mounted shell has 305 compressed bytes left** of its 153,600.

## Acceptance layers

- AC1 engineered: met. AC2 fixture-verified: R18 whole; R10 to R13 and R26 for lineage, cause and containment only; schema example 7 schema only.
- AC3 staging: met-engineered(D-RES04A-5, D-RES04A-6). AC4 staging: met-engineered(D-RES04A-5). AC5: met.
- Requirements stamped at the engineered and synthetic layers only: REQ-P2-RES-0009, and REQ-EVENT-0002 for causes, containment and knowledge history. Its distinct successors, corrections with expected heads and delivery history are not reached at any layer (D-RES04A-6).

## Evidence

- `make lint` passed whole (exit 0).
- Offline: whole-tree scans 389 passed; semantic acceptance, reconciliation and causal lineage 660; six workbench suites, provenance, canonical commits and content 834.
- Chromium: the two new specs 6 passed; seven neighbouring specs passed with them before a last change that touches no view. Frontend unit tests 246 passed.
- Removal mutants without a database: 142 of 142 killed.
- **PostgreSQL: not run** (7 guarded tries refused, exit 75). 9 new cases, the landed cases over the changed act and 9 mutants wait for hosted CI and a guarded run.
- Time added: about 6 s offline and 16 s in Chromium; the database cases are not measured.
- ci: pending (coordinator records at push)

## Deferrals

Opened D-RES04A-1 to -6. Closed none. D-DATA02D-10 and D-OPS01-9 are PARTIAL. Notes on 12 other rows.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
