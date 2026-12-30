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
