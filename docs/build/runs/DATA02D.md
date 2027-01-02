# DATA02D — Semantic acceptance binding and exact accepted envelopes

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-31T08:07:47Z (first clock reading)
Closed: 2026-12-31T08:51:37Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/155_DATA02D__semantic-acceptance-binding-and-exact-accepted-envelopes.md with its dispatch note, plus
briefs/data02d.md and briefs/worker-common.md.
Base: 56fde8d7. Branch: data02d-work in /Users/stevenvitali/Enargeia-wt/data02d (one worker, one context compaction).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-res01e` while #99 is open.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant.

## Inputs read

AGENTS.md; the ticket and dispatch note; the DATA02D packet; the LEDGER head and its last entries; architecture.md; the
packages this act calls, with ADR-162 to ADR-165, ADR-191 to ADR-194 and ADR-265 to ADR-273 as far as they bear on it.

## Deferrals read

The rows that name this ticket or its subject, in full with their notes (a read-only helper listed them); the title and
status of the others. Opened D-DATA02D-1 to -6. Closed none. D-SEM04E-3, D-SEM04E-4, D-DATA02A-2 and D-DATA02C-5 are PARTIAL.

## Requirements

Contributor only (REQ-P2-ARCH-0001, REQ-P2-RES-0001, REQ-P2-RES-0005, REQ-P2-RES-0010); none stamped.

## Acceptance criteria

- **AC1 (engineered): implemented; its database part is unproven.** The act, the stored activation's equality, the accepted
  rows, the envelopes and the real current-use gate exist, through the landed owners. No second writer, codec, eligibility
  check, evaluator or validator. D201's examples 10 and 11 are rebuilt exactly.
- **AC2 (fixture-verified): partly met.** The two bound cases, `derive` and `store`, are judged offline by the real gate over a
  real registry: scope, result and validity equal the published ones. The registry's own evaluation ID, epoch, notices, lineage
  and projection differ, and the case's one decision for two acts is two here, because a registry decision names one act.
  The cases inside the transaction have not run. Examples 7 to 12 as a whole are DATA02F's.
- **AC3: not applicable.** The ticket owns no operation.
- **AC4 (staging-verified): met-engineered(D-DATA02D-6) is claimed only once CI passes the PostgreSQL files.** Tests are written for a
  changed digest, stale head, fence and epoch, withdrawn authority on a replay, a lock timeout, a lost acknowledgement,
  rollback and two callers. Cancellation is the kernel's own test.
- **AC5 (engineered): met.** Gap table below. Synthetic fixtures only.

## Plan

1. Extend the landed owners narrowly. 2. The package. 3. Tests, first the PostgreSQL ones. 4. Registration, records.

## Test matrix

| Concern | Tests (`tests/engine/semantic_acceptance/`) | Ran |
|---|---|---|
| Act: accept, replay, withdrawn authority, lost answer, races, refusals, real gate in the transaction | `test_acceptance_pg.py` | no |
| Stored activation member by member; accepted rows; index | `test_rows_pg.py` | no |
| Envelope against D201 examples 10 and 11, digest subjects, retention | `test_envelopes.py` | yes |
| Real current-use gate | `test_use_gate.py` | yes |
| Adapters over landed owners | `test_landed_owners.py` | yes |

## Progress

- 852fe45b: the package and the four narrow extensions. ab4e0f7a: tests, registration. Then ADR-285, mutants, records.

## Deviations and incidents

- **The PostgreSQL files have never run.** Every guarded try was refused with 75 (19 to 31% of memory free, 35 needed). As the
  dispatch note asks, this is handed back instead of waiting.
- **LEDGER CURRENT STATE is not edited and no BUILD_INDEX row is added**, as for RES01E: the dispatch note forbids the first,
  and the row needs the PR number.
- **A first round of mutants was thrown away.** One new test failed on the unchanged code, so its kills proved nothing. The
  script now refuses to start unless the unchanged code passes.
- **Self-review found and fixed**: the gate did not check that a kept request is the one its evaluation was made for. A store
  that paired a permit with a request for another recipient would have passed.
- `ContentHandler`'s two members are now read-only in its protocol, so that a frozen handler satisfies it. No behaviour changes.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Evidence log

- `make lint`: passed whole (ruff, format, mypy, wire projection, Prettier, ESLint, review checker with `inventory`, `map`, `live`).
- Offline, on the final engine code: this ticket's tests, `tests/architecture`, the egress boundary, the disabled-kernel test, the
  review checker's tests and `tests/harness`: 869 passed, 1 skipped (Linux only). Normalization, canonical commits, canonical content,
  semantic eligibility, native handles and native acceptance: 1639 passed.
- Of these, 37 are this ticket's.
- **PostgreSQL: not run.** Every guarded try was refused with 75 (19 to 31% of memory free, 35 needed). The 80 cases of
  `test_acceptance_pg.py` and `test_rows_pg.py` have never run, nor have the 487 PostgreSQL cases of the neighbouring suites
  on the changed `commit_change`. The SQL was read against the DDL, and every edited proposal decodes offline. That proves no behaviour.
- Removal mutants without a database: 26 of 26 killed on the final code (`docs/build/reports/DATA02D-proof/mutants.py`). One more
  survived and showed a repeated check, which was removed: the evaluator itself refuses an expired use. **[Wrong, corrected in
  repair round 1: the check was not repeated. Another decision could still permit the request after the quoted permit had ended.]**
- Removal mutants that need PostgreSQL: 35 written, none run. Each pattern is found exactly once in the code.
- Validator (CI-pinned) against 56fde8d7: 0 violations in tree mode and in range mode.
- ci: pending (coordinator records at push)

## Gap table

| gap | disposition |
|---|---|
| PostgreSQL evidence; staging leg of AC4 | D-DATA02D-6 |
| Who names an accepted assertion | D-DATA02D-1 |
| The activation's class and its fingerprint's subject | D-DATA02D-2 |
| Replacements and other content categories | D-DATA02D-3 |
| Values the index does not hold | D-DATA02D-4, D-RES01B-4 |
| A production source of semantic uses | D-DATA02D-5 |
| Scope of an assertion, exact locator | D-SEM04E-4 |
| Two owning scopes in a runtime; a job bound to its change | D-DATA02A-1, D-DATA02A-10 (operator) |
| Schema rows and grants | D-DATA02A-3, D-DATA02A-4 |
| Whole two-scope trace | DATA02F (197) |
| Layout, dependency rules, naming, test conventions | followed; `tests/architecture` passes |
| Dates, CI, layers, protected records (operating rules) | dates from `date -u`; CI pending; layers stated per AC; records only appended |

## Evidence report

The act, its rows, its envelopes, the gate and the adapters are written and typed. The parts without a database are tested and
every guard there has a killed mutant **[wrong, corrected in repair round 1: 16 mutants of the reviewers survived]**. What the act does on PostgreSQL is unproven until hosted CI or a guarded run.

## Repair round 1 (2026-12-31T09:44:11Z)

Branch `data02d-fix1` from 168ac210 (the first run with #99's latest version merged in). Brief: briefs/data02d-fix1.md; findings:
the independent review (2 major, 11 minor, 3 nit) and the adversarial audit (5 medium, 12 low) of e7029d51. Decisions: ADR-286.

| finding | disposition |
|---|---|
| Review M1: four database tests fail on correct code | corrected, each for its first purpose. `test_change_cases.py` judges the proposal of every database case offline; the test files type-check under `mypy --explicit-package-bases` |
| Review M2; audit L1, L2: evaluation past its end, from the future, other request | fixed: window, and every member of the answer. A differing field role with the same answer stays unseen (ADR-286 §1, D-DATA02D-5) |
| Audit M1: retention | fixed: the gate compares it. F1 states the ID; nobody states the version, so a store use without one is unknown (D-DATA02D-5) |
| Audit M2: refusal after a lost answer | the refusal stays and says that the effect was not looked up |
| Audit M3, L4, L5: incomplete or contradicting reads | fixed: whole or refused |
| Audit L3: changed retention artifact | detected where its digest does not fit its body; otherwise D-DATA02D-9 |
| Audit M4: fractions | a landed owner refuses them first, at staging: ADR-286 §5, D-DATA02D-7 |
| Audit M5; review MINOR 6, 7: untested guards | tests and removal mutants, below |
| Audit L6 to L11 | fixed. L8: a `first` that ends its transaction is refused; a changed tenant setting or kernel row is only documented |
| Audit L12; review MINOR 2: `assertion_dependency` | D-DATA02D-10, RES04A (157) |
| Review MINOR 1: projection receipt | honest placeholder; D-DATA02D-8, DATA03A (161) |
| Review MINOR 3: activation schema | compared |
| Review MINOR 4, 5: IDs and owners | D-DATA02D-1 and -5 restated, owner RES04C (166); dated note in ticket 166 |
| Review MINOR 8, 9, 11 | stated in ADR-286 §5 and D-DATA02D-4, -5; tested |
| Review MINOR 10: row status | D-DATA02C-5 is OPEN again; the notes on D-SEM04E-3, -4 and D-DATA02A-2 name what is unproven |
| Nits | negative zero fixed; ADR-286 §6 names the sources of the three columns; read-only cases share one copied database |

**Where a report is not exact.** Review MINOR 7 and audit M5 count guards without an offline test; some have database cases, which had not
run. Audit M4 left open who refuses a fraction first: it is `stage_content`. The review says that the closure's owner RES04C is
plausible; its contract does not name the table, so the note in ticket 166 asks for it.

**Incident.** A command with a stray redirection wrote an empty file `/tmp/.keep`, against the rule to write nothing in `/tmp`. It was
stopped, the file was checked to be this worker's (0 bytes, that minute) and removed. Nothing else was touched.

### Evidence of the round

- **The first hosted run (e7029d51) gave no evidence on the act.** All 80 PostgreSQL cases of this ticket were errors in setup, from one
  cause. `register` writes the F3 source record handles, which have no tenant. `validated_record` has forced row security, and a plain storage installation
  has no policy that admits a row without a tenant, so it refuses that row to its owner whatever `app.tenant_id` is. The tenant was in fact set
  (`CommitWorld.seed()` sets it), so ordering the rows by tenant would not have helped. The first run's records say that the SQL was read
  against the DDL. That reading missed the policies. The run's only other failure was #99's old lock test, corrected in 168ac210.
- **The fixture is corrected.** The seeded database is now a row-security installation whose owner is a member of its validated-writer role
  (`writer_database`, as in the native-handle tests; a test-only grant in a throwaway database). Handles stay without a tenant; every other row
  keeps its own. It is built once for both files instead of once for each.
- **The rest of the way to each first assertion was read again**: every INSERT of `register` (executed against a recorder
  that compares columns, order and parameters with the DDL), the landed `seed` and staging helpers, the epoch change, the copies, the hand-made changes of the reading and row
  tests against each CHECK, foreign key and trigger, a second change under one root, and the second tenant. No further fault was found.
  The seeded leases last one hour from the first use of the fixture. This is reading, not a run.
- **PostgreSQL on this head: not run.** The two guarded tries that the brief allows were refused with 75 (27% of memory free, 35 needed). They
  were made before this correction. 107 cases and 18 removal mutants wait for hosted CI and a guarded run. The neighbouring suites
  passed in the hosted run, with `commit_change` as it was then. `transaction_left` is newer and has not run on PostgreSQL.
- Removal mutants without a database: 98 run, 97 killed. The survivor cannot be told from the code by any test (a refusal has an empty
  window) and is no longer listed. An earlier pass had 5 survivors; four led to tests, and this is the fifth.
- Against 168ac210, 19 of the audit's finding probes fail. On the new code the remaining failures are fakes that the new reads do not
  accept, and the decided points D-DATA02D-5 and D-DATA02D-7.
- Offline: `semantic_acceptance`, `canonical_commits`, `canonical_content`, `semantic_eligibility`, `tests/architecture`, `tests/harness`, the
  egress boundary and disabled-kernel tests: 1352 passed, 1 skipped (Linux only). `normalization`, `native_handles`, `native_acceptance`
  and the review checker: 1291 passed. After the fixture's correction, this ticket's suite, the two native suites, normalization, `tests/architecture` and
  `tests/harness`: 1549 passed, 1 skipped.
- `make lint` passed whole on this code (exit 0).
- ci: pending (coordinator records at push)

## Repair round 2 (2026-12-31T10:43:24Z)

Branch `data02d-fix2` from fb6ff69f. Brief: briefs/data02d-fix2.md; findings: the re-review of round 1 (READY WITH MINORS). Decisions: ADR-287.

| finding | disposition |
|---|---|
| MINOR 1: no read of a value the index holds | a read test for each value column, with the real writer; both mutants die |
| MINOR 2: content not compared with its digest; raw `KeyError` | `content_digest_differs`, `allocation_differs`; what cannot be checked is in D-DATA02D-9 |
| MINOR 3: projected fields, notices | tests for a field less, a field left out and another notice; three mutants die |
| MINOR 4: wrong file name | corrected in ADR-287 §4 and DEFERRALS. It stands in ADR-286 and DEFERRALS only, not in code, AGENTS, this ledger or the PR body |
| MINOR 5: two changes not judged offline | both now are (`test_change_cases.py`) |
| N1 | D-DATA02D-7's note |
| N2 | docstring, ADR-287 §3, AGENTS |
| N3 | typed refusal, one condition |
| N4 | two statements, not one: ADR-287 §2 and the docstring. No committed text named a number |
| N5 | no change: decided in ADR-286 §2 |
| N6 | the extent's two columns are compared; `lineage_ref` and `unknown_reason` are named as not compared |
| N7 | a test for each; both mutants die |

- Against fb6ff69f, 5 of the new tests fail: one for each changed behaviour of the code. The others cover code that was right.
- Removal mutants without a database: 109 run, 109 killed. The first pass left one alive, `gate: projected fields`: its test asked
  for no field, which the evaluator refuses for another reason. Two cases that only the projection tells apart replaced it.
- Offline, final code: `semantic_acceptance`, `canonical_commits`, `canonical_content`, `semantic_eligibility`, `tests/architecture`, the egress
  boundary and disabled-kernel tests: 1283 passed.
- `make lint` passed whole (exit 0). The validator is clean in both modes (range from e940c81e).
- PostgreSQL: not run. The one guarded try was refused with 75 (23% of memory free, 35 needed). 108 cases and 18 removal mutants wait for
  hosted CI and a guarded run. When this was written, the coordinator had sent no result of the hosted run on fb6ff69f.
- ci: pending (coordinator records at push)

## 2026-12-31T11:20:59Z — coordinator check of repair round 2, and the first database evidence

- Hosted CI 52946893670 on fb6ff69f (repair round 1): 16354 passed, 3 skipped, 3 failed. 104 of this ticket's 107 database cases passed, every case of
  `test_acceptance_pg.py` among them. The three failures are `test_a_row_its_registry_does_not_know_is_refused` with a changed `value`:
  the test passed `value` twice to its own builder. The call is corrected. Over the scripted registry the three cases get the
  refusals they name (a throwaway probe). The job stops at the first failing suite, so the checker, Chromium and the validator did not run there.
- The coordinator read fb6ff69f..e1738a08 (engine code and tests) in full. The re-review was READY WITH MINORS on condition of the database
  cases, so there is no third review.
- Not run: the 18 removal mutants that need PostgreSQL.
