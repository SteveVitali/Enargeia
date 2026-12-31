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
  survived and showed a repeated check, which was removed: the evaluator itself refuses an expired use.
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
every guard there has a killed mutant. What the act does on PostgreSQL is unproven until hosted CI or a guarded run.
