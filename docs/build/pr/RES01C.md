PR-Identity: RES01C

# RES01C: what accepted assertions say together, and later support for them

Adds `engine.reconciliation`, the one owner of two things:

- **The judgement** of the accepted assertions about one subject, predicate and time at an exact cut: `supported_single`,
  `supported_set`, `conflict`, `unknown` or `unavailable`, with each value's supporting and contrary references, the groups that share an
  origin, and every reason. No value wins by count or by arrival, and no identity is made.
- **Support attachments**: a later observation that repeats an accepted assertion, written by the one semantic acceptance act.

It also mounts the four RES-C08 reads and their view in the knowledge module. Nothing is connected in the shipped runtime, so each route is a
typed 503. There is no command, worker, grant or migration.

**It has worked on PostgreSQL.** In hosted CI 52992986362 on repair round 1 all 23 database cases passed: attachments and later assertions written by the one act, and their reads.
In the first hosted run 19 of 22 had stopped at the kernel, because the tests stated a torn vector. Repair round 2 changed engine code and added one case, so CI on this head decides (D-RES01C-6).
Offline, only a part of the kernel's checks runs over the later changes (ADR-292 §4).

## What to review

- `engine/reconciliation/judgement.py`: the order of the states, and `REASONS`.
- `engine/reconciliation/values.py`, `dependence.py`, `policy.py`: what may be compared, what shares an origin, what an authority needs.
- `engine/reconciliation/attachments.py` and `attachment_rows.py`: when an observation repeats an assertion, and its rows.
- `engine/reconciliation/reads.py` and `stored_questions.py`: who may be told, and the SQL, which has only been read against the DDL.
- `engine/semantic_acceptance/act.py`: the act now takes an owner of rows for each other content category.
- `engine/workbench/reconciliation/projection.py`: what the closed E201 document can and cannot say.
- `engine/workbench/released_reads.py`: the twice-judged read, taken out of the normalization store and shared.
- ADR-288, ADR-289, ADR-290: the decisions, with tables of every member. **ADR-291 corrects them** after an independent review and an adversarial
  audit (repair round 1), and **ADR-292** corrects ADR-291 after a focused re-review; the later one is right.

## Points worth a second look

- **An answer says when something is missing.** If one side of a conflict may not be told of, the answer is `unavailable` with
  `evidence_unavailable`. It does not say what, how many or why. A reader does learn that something exists; D-RES01C-5 quotes the design on both
  sides, for the operator. What is missing and cannot change the answer leaves no trace while its question stays below the bound of 1,000 (D-RES01C-3): every answer
  has the same two constant words, and `base_vector` names only commits that were told (ADR-291 §1, §2; ADR-292 §2).
- **What was not read is never dissent**, and a cut that leaves out a scope with an assertion of the question gives `unavailable` (ADR-291 §3, §5).
- **Different values are a conflict only at one known time**: an instant, or a state's period with both ends known. A bare year is an interval and gives
  `unknown`. No landed producer emits a known extent today, so no assertion of the landed kernel can conflict yet (D-RES01B-4).
- **The wire has no member for the values, the groups or the policy** (D-RES01C-1), and the request none for a cut or a policy. The state is the resource's lifecycle and the
  reasons are in `unresolved_reasons`. A list item says neither its state nor its ID, so the view opens it by an assertion.
- **Nobody states dependence, a scoped authority or a restatement yet** (D-RES01C-2). The answers say so. An owner that connects is asked for the caller's cut, or for the latest state
  of the snapshot, never for a cut made of rows (ADR-292 §1).
- **Each question query reads the whole of `assertion_version`**: the pinned schema has no index for it (D-RES01C-3).
- **Aggregates over a join are not delivered**: neither this packet nor RES01D's has a contract for one (D-RES01B-7, REC.2).
- **The disabled-kernel test now allows one importer** of `engine.semantic_acceptance`: this package, for seven names, never the act.
- **The mounted shell has 265 compressed bytes left** of its 153,600.

## Acceptance layers

- AC1 engineered: met. AC2 fixture-verified: R17, for which the test supplies the time, the multiplicity and the evidence of the copy; R01 and R13 only for
  what this ticket adds; schema examples 12 and 14 schema only, 20 and 21 **not run**.
- AC3 staging: met-engineered(D-RES01C-6, D-RES01C-8). AC4 staging: met-engineered(D-RES01C-6). AC5: met.
- Requirements stamped at the engineered and synthetic layers only: REQ-P2-EPI-0002, REQ-P2-RES-0012, and REQ-P2-RES-0007 without its composition clause,
  which is not reached at any layer. Their actual
  source, independent and labelled legs are D-RES01C-7.

## Evidence

- `make lint` passed whole (exit 0).
- Repair round 2, offline: this ticket's suites and semantic acceptance 510 passed, 132 deselected (database cases); `tests/architecture` 363 passed. Ten tests fail on d9e15eaf.
- Repair round 1, offline: 315 passed, 23 deselected (the database cases); neighbours 671, 1220 and 1031 passed, 1 skipped (Linux only).
- Chromium: the new spec 4 passed (again after the repair), five neighbouring specs 39 passed (first run). Frontend unit tests 246 passed.
- Removal mutants without a database: 191 of 191 killed, 15 of them new, the re-review's nine among those. The full run left one survivor, since this round had changed the test that caught it; the test was corrected and that mutant killed in a second run.
- **PostgreSQL:** hosted CI 52992986362 on repair round 1 (d9e15eaf): 23 of 23 cases passed, in a run of 16719 passed and 3 skipped; checker 356, Chromium 179, validator clean in both modes. The 24th case and round 2's code wait for CI on this head. The 9 removal mutants that need PostgreSQL have not run: every guarded try was refused for memory (exit 75).
- ci: pending (coordinator records at push)

## Deferrals

Opened D-RES01C-1 to -8; -1, -5 and -7 are restated in repair round 1; notes on -1, -2, -3 and -6 in repair round 2; -6 is PARTIAL. Closed none. Notes on 16 other rows.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
