# DATA00J1 — Complete D203 semantic fixture factory

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2026-12-30T18:02:21Z (dispatch)
Closed: open (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/153_DATA00J1__complete-d203-semantic-fixture-factory.md with its dispatch note, plus
briefs/data00j1.md and briefs/worker-common.md.
Base: 59bd8d8e. Branch: data00j1-work in /Users/stevenvitali/Enargeia-wt/data00j1 (one worker; one context compaction,
one stop by an account error, one pause of the host's tests).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-res01b` while #97 is open.
Config: autonomous, no push and no PR; no network, model, provider or paid call; no grant, record or route.

## Deferrals read

By this worker: the title and status of every open row (359), and in full each row that names this ticket, D203, the
synthetic realm or a rule this factory asks an owner for. A read-only helper was also given the whole file and says it read
all 2258 lines; its reported token use is too small for that, so its coverage is not relied on. The quotes used from it
were checked in the file. Opened D-DATA00J1-1 to -3. Closed none. Notes on D-DATA00J0-1, D-DATA00J2-1, D-DATA00J2-3,
D-SEM00F-2, D-SEM01C-7, D-SEM02B-6, D-SEM02B-7 and D-SEM04E-5.

## Requirements

None owned (requirements-owner.json is empty). None is stamped.

## Acceptance criteria

- **AC1 (fixture-verified): met.** The four owned selectors are exact, ordered and complete. The three producers'
  members rebuild every top-level key of the journey, and the shared texts are equal.
- **AC2 (fixture-verified): met, except that most removal mutants have not run.** Schema, identity, reference and body negatives are refused, and the exact oracle
  disagrees with every change. The removal mutants are in the evidence log.
- **AC3 (engineered): met-engineered(D-DATA00J1-1).** The factory asks for no current control, policy or transaction, and
  stores no eligibility. The act belongs to DATA00J3 (179), then PROOF04.
- **AC4 (engineered):** this record, ADR-275, ADR-276 and the deferral rows. CI is the coordinator's at push.

## Plan and test matrix

| part | tests (`tests/engine/synthetic/semantic_artifacts/`) |
|---|---|
| Selectors, companion bodies, order, assembly of the three producers | `test_exact_selection.py` |
| Rows, imports, the caller's review journey, workload files | `test_row_conditions.py` |
| One case for each condition of the eighteen relations | `test_relation_conditions.py` |
| Each owner's refusal by its own code | `test_owner_refusals.py` |
| The pinned conflicts and names: exact, needed, and gone when repaired | `test_source_findings.py` |
| Every member of every body has a check, or only the oracle | `test_member_coverage.py` |
| The companion's six failure tests at this layer | `test_adverse_cases.py` |
| Seal, copies, a caller's validator, other bytes, missing sources | `test_artifacts_seal.py` |
| The activation owner as a second reading of the chain | `test_activation_owner.py` |
| The shared package, moved unchanged | `tests/engine/synthetic/native_starting_state/` |

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| All 59 bodies and every import | fixture | fixture | met | `ARTIFACT_ROWS`, `IMPORT_ROWS`; `test_exact_selection.py` |
| Dependency graph, mapping, program, compile, evaluation, promotion, activation | fixture | fixture | met | `owners.LEGS`, `checks.CHECKS` |
| Reuse the exact fixture loader | engineered | engineered | met | ADR-275; public names of `native_starting_state` unchanged |
| Digest and reference identity, source equality | fixture | fixture | met | `digest:body`, `reference:bodies`, `oracle_problems` |
| Unavailable imported body blocks conformance | fixture | fixture | met | `test_an_unavailable_review_journey_leaves_no_import` |
| Current head, control or policy change refuses through the owner | staging | the owner refuses in a test world | met-engineered(D-DATA00J1-1) | `test_activation_owner.py` |
| Expected and forbidden outputs, assertions, links, correction | n/a | n/a | DATA00J3's members | `test_exact_selection.py` |
| No absent body manufactured, no fixture edited | engineered | engineered | met | `UNRESOLVED_IN_SOURCE`, `SOURCE_CONFLICTS`; no pinned file in the diff |
| Layout: names, layers, test mirror (B45) | engineered | engineered | met | `check_review.py` live, map, inventory |

## Deviations and incidents

- **LEDGER CURRENT STATE is not edited.** worker-common.md asks for it and the dispatch note forbids it.
- **No BUILD_INDEX row is added.** The row needs the PR number and may never be rewritten; the coordinator adds it.
- **The first factory imported the review-journey loader.** The guard of ADR-016 failed, as it should. The factory now
  takes the loaded journey from its caller; the guard is unchanged.
- **One file was written to `/tmp` itself by mistake** (`/tmp/none`, a scratch diff). It was new, and it was removed.
- **No fresh-context design review was made by this worker.** The coordinator's independent review follows.

## Evidence log

All through the shared runner, offline (`-m "not pg"`). This ticket has no PostgreSQL test.

- Own suite with `review_journey/test_closure.py` (the ADR-016 guard): 757 passed, on eb22c64b.
- `tests/engine/schemas`, `codec` and `semantic_programs`: 978 passed, 3 deselected, on 3c648577 plus the manifest check
  that eb22c64b holds. `tests/architecture`: 355 passed, same state.
- `tests/engine/synthetic` whole: 1380 passed and 1 failed, on that same state. The failure was the ADR-016 guard; it
  passes on eb22c64b. **The whole suite has not run again since.**
- `make lint`: exit 0 on eb22c64b, frontend and review checker included. After fd69c6b8 the Python half and
  `check_review.py` inventory, map and live were run again: pass.
- Every member of all 59 bodies changed one at a time (a one-off probe, 1147 changes): none is silent. Before the last
  fix, 36 were.
- **Removal mutants: 11 of 67 conditions of `checks.py` removed, 11 killed. The other 56, the 26 table entries and 84
  edits of the other modules have not run**: the runner refused for swap, then the host's tests were paused.
- Fail-before: not run yet.
- ci: pending (the coordinator records it at push).

## 2026-12-31T03:20:41Z — repair round 1 (ADR-277)

Harness: claude-code/claude-opus-5-6/subagent (the first run's worker, compacted). Branch `data00j1-fix1` from 7af82192.
Brief: briefs/data00j1-fix1.md, with the independent review (2 major, 7 minor, 3 nits) and the audit (F1 to F8).

**Hosted CI on 7af82192** (run 52841927630): 1 failed, 15,730 passed, 3 skipped. The review checker, the browser tests
and the validator did not run, because the step stops at the first failing suite. The failure was
`tests/engine/egress/test_library_boundary.py::test_no_production_module_grants_a_fixture_activation`: `findings.py` named
a row constant `_ACTIVATION`, a name that guard refuses in all of `engine/`. The constants are renamed (f702630e); the
guard is unchanged. My first run had not run that file. This round runs every test that scans `engine/`.

| finding | disposition |
|---|---|
| Review major 1 | fixed: 22 conflicts and 25 names without a body; D-DATA00J1-3 restated in full |
| Review major 2 | fixed: every citation is read; each repair these bodies allow passes everything, alone and together |
| F1, F8 | fixed: every owner call goes through `_ask` or `_Asked`, each leg through `_run_leg`; `read_contracts` reports any failure |
| F2, F3, F6; minors 2, 3, 7 | fixed where another body states the value; else said truthfully (ADR-277 §4) |
| F4 | fixed: a repeated or reordered approval is reported beside the pinned one |
| F5, minor 6 | fixed: `_seal_build`, two callers named by an architecture test; repeats and order kept |
| F7 | fixed: linear searches, 32 repairs at most |
| Minor 4 | explained, not pinned: no document asks for the entry |
| Nits | fixed: one `ci: pending` line; the packet and receipt entries explained; "not a permit" before the end is read |

**Correction of the evidence log above.** "Every member of all 59 bodies changed one at a time (… 1147 changes): none is
silent" was wrong. It counted a pin that no longer holds, and a changed citation that its manifest entry had not followed,
as findings. The new sweep makes 1,435 schema-valid changes to the last instance of each of the 297 members: for 32
members at least one change is silent, for 18 every change is. `ORACLE_ONLY` lists them.

**Where a report is to be qualified.** The audit says the eligibility owner compares approvals as a set: right, so this
factory's order rule is stricter than that owner. Review minor 4 compares with the C202 manifest correctly, but no document
asks for the entry. The review calls `output_grain` unread: right; the emission batch words the same grain otherwise.

**Fail-before on 7af82192.** A probe of 23 behaviours, using only names both versions have: 21 fail there, all by
behaviour; 23 pass here. The other two are the 200-entry manifest (the growth shows only above it) and a status text the
schema refuses in both. Of the changed test files on that code: 32 failed and 3 files could not be imported (missing names
`MAX_REPAIRS` and `other_producers`). Of the 32, 2 fail for the missing name `_seal_build`, 1 for the new check's name
and 2 because a message changed (the manifest entries' `requires`); the other 27 by behaviour.
Manifest leg with 200, 400 and 800 wrong entries added: 0.05, 0.11 and 0.25 s more there; 0.02, 0.04 and 0.06 s here.

**Mutants on the final engine code** (f702630e; only tests changed after it). 222: 78 conditions of `checks.py`, 27 entries
of the check and leg tables, 117 edits of the other guards. The 16 of the reviewer are among them; the one on the
manifest's repair bound is rewritten for the new bound. Each ran in a fresh interpreter from an in-memory change, with a
passing control in each run.

- First pass, on the test files that name the guard (`test_member_coverage.py` left out): 206 killed, 16 survived. None of
  the 16 was then run on the whole own suite before a test was written for it.
- The 16: two conditions new in this round (one key per join, the operator registry), eight answers to questions no
  journey body asks, two indexes with a body given twice, the count in `only`, a leg's findings before a failure, a join
  without a condition, and a descriptor placed at its journey row. Tests: the new `test_answers.py` and cases in four files.
- Rerun with those tests: 13 on the whole own suite and 3 on the named files, all killed. **222 of 222 killed.** Each
  mutant and the test that kills it: `docs/build/reports/DATA00J1-proof/mutants.tsv`.

**Runs on 0f1ba691** (offline, `-m "not pg"`, shared runner):

- `tests/engine/synthetic` whole and `tests/architecture`: 1,828 passed (257 s).
- `tests/engine/schemas`, `codec`, `semantic_programs` and 13 more files that scan or list `engine/`, the egress guard
  among them: 1,161 passed, 58 deselected (PostgreSQL).
- ruff, ruff format, mypy (638 files) and `check_review.py` inventory, map and live: pass, and its own tests (356 passed).
- build-memory validator, tree mode and `--range 7af82192..HEAD`: no violations.
- Not run here: the PostgreSQL tests, the frontend checks (no frontend change) and the full suite. Hosted CI runs them.

## 2026-12-31T04:19:20Z — repair round 2, records only (ADR-278)

Harness: claude-code/claude-opus-5-6/subagent (same worker). Branch `data00j1-fix2` from bda85bae. Brief:
briefs/data00j1-fix2.md, with the focused re-review (1 major, 6 minor, 6 nits). Nothing outside `docs/` changed.

| finding | disposition |
|---|---|
| M1, groups 9 and 10 | fixed: 07:71-72, 07:397, 15:17, 15:31 and 15:121 read and quoted, on both sides |
| Minor 1 | fixed: batch status and the missing choice (list the fields really unmapped) are in group 5 |
| Minor 2 | fixed: 21 places against one, recounted |
| Minor 3 | fixed: 07:397 and the role of the source document's entry are in group 7 |
| Minor 4 | fixed: Q14 and the profiles are asked in group 2; not settled |
| Minor 5 | fixed: each choice says whether it passes today; ADR-278 corrects "nothing else then objects" |
| Minor 6 | fixed: group 12, a question. The kernel's port takes no join, so one answer refuses one of the two joins |
| Nits | fixed in groups 3, 4 and 8, in the last bullet (`horizon_ids`) and in ADR-278 (`claims/statement`); the seal scan needs nothing |

**What I checked.** Every quoted line in the design files. The counts and values in the committed JSON. By a plain script,
not a pytest run, over a copy of the bodies in memory: 2(a), alone and with all four profiles, Q14 added, 3(a), 3(b), 4(a),
5(a), 6(a), 11(a) (one descriptor, `design://`) and 12(a) give no new refusal; for 12(a) the open name changes its text.
2(b) and 6(b) are refused, and so is the mapping's half of 5(c). The word alone changed in group 9 is refused
(`ontology_version_not_current`).

**By reading only.** The executor's `partial` (`engine/normalization/kernel.py`), its namespace check
(`engine/normalization/joins.py`, `ports.py`), and the effects of 1(b), 4(b), 5(b), 7(b), 8(b), 9(a) to (c), 10, 11(b) and
12(b). The re-review ran 10(a).

**Not run.** pytest, lint and the review checker: no file outside `docs/` changed. Hosted CI on bda85bae is the
coordinator's to record.

### Coordinator addition: hosted CI on the final code (2026-12-31T04:47:52Z)

- ci: pass 52893939442 on bda85bae: Python 15816 passed, 3 skipped (PostgreSQL files included); checker 356; Chromium 165;
  validator 0 violations in tree and history mode. The run took 78 of its 90 minutes.
- Since bda85bae only files under `docs/` changed (round 2 and the ready records).
- Still owed before the PR leaves draft: CI on the head with the ready records.
