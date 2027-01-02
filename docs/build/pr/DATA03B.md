PR-Identity: DATA03B

# DATA03B: one writer publishes a generation as one immutable release

Mounts eleven operations over a new library, `engine.generation_releases`, with two views that are loaded on demand:

- `arch_c04_1` to `arch_c04_6`: generations (list, one, history, validate, publish, build).
- `arch_c05_1` to `arch_c05_5`: releases (list, one, history, compare) and serving heads.

Requirements: REQ-P2-EPI-0003, REQ-P2-ELE-0008, REQ-P2-ARCH-0001 (engineered; the runtime, staging, source and human layers are unperformed).

**No Python test, database case, browser spec or mutant of this PR had run when it was written**: the host refused each try for lack of memory. Hosted CI is their first run.

**Nothing is connected in the shipped runtime**, so each route is a typed 503. There is no worker, grant or migration. Even connected, nothing could be published yet: no landed owner states the resolution view, the coverage, the exact compiler or the serve uses of a release, and each missing answer is refused by its name.

## What to review

- `engine/generation_releases/publication.py`: TX-P, in the order of ADR-325 §1.
- `gates.py` and `reading.py`: what is asked now, by the publisher and by each reader.
- `operations.py`: one operation as one kernel job; a COMMIT that does not answer.
- `engine/canonical_projections/generations.py` and `operations.py`: a rebuild does not take the rows from under a published head.
- `engine/generation_releases/fixed_generation.py`: the one production import of `engine.synthetic`.
- `engine/workbench/generation_releases/`: what a caller's manifest and review are compared with.
- ADR-323 (rows and jobs), ADR-324 (pins), ADR-325 (TX-P), ADR-326 (telling), ADR-327 (synthetic import), ADR-328 (the operations).

## Points worth a second look

- **Published is not delivered.** One outbox row is written, and nobody reads it (D-DATA03B-7).
- **A release that may not be told is as if it never was**, and two answers together can show that something restricts it (ADR-326 §3, D-DATA03B-4).
- **A tenant whose scopes had their last commits in different groups cannot publish**: D201 does not say what the group digest is over (D-DATA02A-6, REC.2).
- **A scope before its first commit is in no release**, because nobody proves that it is empty.
- **The review in a publication is recorded and proves nothing** (ADR-328 §3).
- **The text component is not built**: no text configuration is registered (D-DATA03A-1).
- **`arch_c10_4` changed**: `basis_refs` may name the one published release that gives way.
- **The shared record view changed**: a document that is listed by its own name opens where its entry leads.
- **Cost**: a validation and a publication each read all rows of the generation twice, at most 5,000 assertions or 64 MiB.

## Acceptance layers

AC1 engineered: met. AC2 fixture-verified: met-engineered(D-DATA03B-6). AC3 and AC4 staging: met-engineered(D-DATA03B-3, D-DATA03B-6). AC5: met.

## Evidence

- `make lint` whole: exit 0 on the final code (ruff, format, mypy over 785 files, the wire, TypeScript, ESLint, prettier, the review checker's inventory, map and live).
- Frontend unit tests: 262 passed, 0 failed.
- Every statement and insert was read against the DDL with its CHECKs, foreign keys and triggers.
- Transfer, gzip: `workbench.js` 150,090 bytes, `record-views.js` 5,589 of 8,192. The mounted total was not measured.
- Not run: the offline, database and Chromium suites that the run ledger lists, and all 84 offline and 31 `pg` removal mutants in `docs/build/reports/DATA03B-proof/mutants.py`.
- Validator (CI-pinned) against f32d6499: 0 violations in tree mode (19 warnings) and in range mode.

## Deferrals

Opened D-DATA03B-1 to -7. PARTIAL: D-DATA00F1-4, D-DATA02A-6, D-DATA03A-2, D-DATA03A-6. Notes on D-PROOF03A-3, D-RES04A-3, D-RES04B-1, D-DATA03A-1, -3, -4, -5 and -7, D-DATA02D-4, D-RES01C-5, D-RES04A-4, D-DATA02E-2, D-FUND05-3, D-FUND06-4, D-OPS03-3, D-AMEND01-3, D-SEM01B-8 and D-ADMIN01A2-2. None closed.

## The Python suite in two CI parts (ADR-329, operator decision B81)

This PR also changes `.github/workflows/ci.yml` and the `Makefile`: the part `python` is split into `python-1` (five directories that take about half of the time) and `python-2` (everything else, by `--ignore` of the same list). No test is left out. `check` passes only if all four parts did.

## Repair round 1 (ADR-330)

Answers every finding of the independent review and of the adversarial audit, and the failures of the first hosted CI run. The table of findings is in `docs/build/runs/DATA03B.md`.

- **A head only moves forward.** A generation that lacks a scope of the served release, or has an earlier commit of one, is `generation_superseded`, at its validation and again under the head lock. A rollback is not built.
- **Scopes may have different policy epochs.** Each needs a serve use at its own. A reader is judged by the uses that are current now, so an epoch move no longer hides older releases for good.
- **The accepted manifest is registered as it is**, under `release-record/1`, and its effect has a receipt.
- **A release that may not be told is as if it never was for commands too.** What can still be computed about one is listed in ADR-330 §6 and asked of the operator (D-DATA03B-4).
- **`policy_epoch_at_build` is the epoch at the build**: the build keeps it.
- **Two product faults that CI found**: a candidate could not be recorded at all (one container in two places), and the browser forms sent null versions.
- **Known and declared**: a repair that is opened while TX-P runs can lose the race; the head is then withheld at once (D-RES04A-3). A first build cannot be asked through `arch_c04_6` from what the reads tell (D-DATA03B-8, opened).

**None of this round has run locally**: no pytest, lint, type check or frontend test. Hosted CI is its first run. The mutants are 107 offline and 37 `pg`; none has run.

## Repair round 2 (ADR-331)

After a focused re-review, which closed every major finding of the first review and the audit.

- A generation that states no build epochs is built again at the same commits, as another revision.
- The operator is also asked whether the job of an operation may tell its exact code (`arch_c11_2`, D-DATA03B-4).
- One test started its second turn from rows that the first had changed; corrected.
- The reads by tenant have no index (D-DATA03B-9, opened).

2027-01-02T04:25:20Z: `make lint` whole has run since repair round 1, exit 0. Tests, browser specs and mutants of both rounds have not run locally; hosted CI is their first run.

## Hosted CI (replaces what the evidence above calls not run)

- **Hosted CI 53249639902 passed on b2eab1ed (repair rounds 1 and 2): 18,759 passed and 3 skipped in Python and PostgreSQL, checker 356, Chromium 213, validator clean in both modes.**
- Before it: 53241271977 on 21522df4, the first run ever, failed (18,610 passed and 111 failed in Python and PostgreSQL, Chromium 210 passed and 3 failed): no candidate could be recorded, and the browser forms sent null versions; 53246634541 on a3986991 failed on six tests, all faults of the tests, and on the formatting of five files (18,753 passed in Python and PostgreSQL, Chromium 213).
- Not run anywhere, because the host refuses local runs for lack of memory: the 109 offline and 37 `pg` removal mutants, and the probes of the reviewer and the auditor.
- CI on the closing head is a condition of leaving draft.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
