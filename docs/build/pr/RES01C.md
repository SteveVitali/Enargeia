PR-Identity: RES01C

# RES01C: what accepted assertions say together, and later support for them

Adds `engine.reconciliation`, the one owner of two things:

- **The judgement** of the accepted assertions about one subject, predicate and time at an exact cut: `supported_single`,
  `supported_set`, `conflict`, `unknown` or `unavailable`, with each value's supporting and contrary references, the groups that share an
  origin, and every reason. No value wins by count or by arrival, and no identity is made.
- **Support attachments**: a later observation that repeats an accepted assertion, written by the one semantic acceptance act.

It also mounts the four RES-C08 reads and their view in the knowledge module. Nothing is connected in the shipped runtime, so each route is a
typed 503. There is no command, worker, grant or migration.

**No PostgreSQL case of this ticket has run yet.** Every guarded try was refused for memory (exit 75). CI on this head decides (D-RES01C-6).

## What to review

- `engine/reconciliation/judgement.py`: the order of the states, and `REASONS`.
- `engine/reconciliation/values.py`, `dependence.py`, `policy.py`: what may be compared, what shares an origin, what an authority needs.
- `engine/reconciliation/attachments.py` and `attachment_rows.py`: when an observation repeats an assertion, and its rows.
- `engine/reconciliation/reads.py` and `stored_questions.py`: who may be told, and the SQL, which has only been read against the DDL.
- `engine/semantic_acceptance/act.py`: the act now takes an owner of rows for each other content category.
- `engine/workbench/reconciliation/projection.py`: what the closed E201 document can and cannot say.
- `engine/workbench/released_reads.py`: the twice-judged read, taken out of the normalization store and shared.
- ADR-288, ADR-289, ADR-290: the decisions, with tables of every member.

## Points worth a second look

- **An answer says when something is missing.** If one side of a conflict may not be told of, the answer is `unavailable` with
  `evidence_unavailable`. It does not say what, how many or why. A reader does learn that something exists (D-RES01C-5, for the operator).
- **Different values for an unknown time are `unknown`**, not a conflict. The journey's own status has an unknown time.
- **The wire has no member for the values, the groups or the policy** (D-RES01C-1). The state is the resource's lifecycle and the
  reasons are in `unresolved_reasons`. A list item says neither its state nor its ID, so the view opens it by an assertion.
- **Nobody states dependence, a scoped authority or a restatement yet** (D-RES01C-2). The answers say so.
- **Each question query reads the whole of `assertion_version`**: the pinned schema has no index for it (D-RES01C-3).
- **Aggregates over a join are not delivered**: the packet has no contract for one (D-RES01B-7).
- **The disabled-kernel test now allows one importer** of `engine.semantic_acceptance`: this package, for seven names, never the act.
- **The mounted shell has 265 compressed bytes left** of its 153,600.

## Acceptance layers

- AC1 engineered: met. AC2 fixture-verified: R17 whole; R01 and R13 only for what this ticket adds; the four schema examples are schema only.
- AC3 staging: met-engineered(D-RES01C-6, D-RES01C-8). AC4 staging: met-engineered(D-RES01C-6). AC5: met.
- Requirements stamped at the engineered and synthetic layers only: REQ-P2-EPI-0002, REQ-P2-RES-0007, REQ-P2-RES-0012. Their actual
  source, independent and labelled legs are D-RES01C-7.

## Evidence

- `make lint` passed whole (exit 0).
- Offline: this ticket's tests 215 passed; the neighbouring suites 2008; whole-tree scans 832 passed, 1 skipped (Linux only).
- Chromium: the new spec 4 passed, five neighbouring specs 39 passed. Frontend unit tests 246 passed.
- Removal mutants without a database: 111, all killed.
- **PostgreSQL: not run.** All guarded tries were refused for memory (exit 75): 22 cases and 8 mutants wait for hosted CI and a guarded run.
- ci: pending (coordinator records at push)

## Deferrals

Opened D-RES01C-1 to -8. Closed none. Notes on 16 other rows.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
