# RES01D — Typed relation planning and supported association adapter

Harness: claude-code/claude-opus-5-6/subagent
Skills: implement-spec, self-review, build-memory (validator pinned per briefs/durable-tools)
Started: 2027-01-01T08:54Z (dispatch 2027-01-01T08:53:31Z)
Closed: 2027-01-01T11:20:19Z (provisional; the coordinator confirms after independent review and CI)

## Spec / Base / Branch / Config

Spec: docs/tickets/160_RES01D__typed-relation-planning-and-supported-association-adapter.md with its dispatch note, plus briefs/res01d.md and briefs/worker-common.md.
Base: a48580a5. Branch: res01d-work in /Users/stevenvitali/Enargeia-wt/res01d (one worker, compacted once or more).
The coordinator opens the PR, which targets `stevenvitali/enargeia-v09-data02e`.
Config: autonomous, no push and no PR; no model, provider, paid or source call; no grant.

## Inputs read

The ticket and dispatch note; the RES01D packet; canonical §8, §11.1, §11.3, §12.1, §12.5; 07 §4, §4.1; 08 §4; 09 §4.5, §6.1, RES-C07; 10; 15 l.37; the D202, C202 and E201 shapes of the operations; D202 `oracle_rules` and R05;
the storage SQL of the artifact tables; the manifest's invariants and operating rules; SETUP.md; the packages that the code consumes.

**Not read in full**: DEFERRALS.md (977 KB; the rules, the headings and every line about a row of the dispatch note were read), AGENTS.md lines about landed packages that are not used here, LEDGER.md beyond its head and end, `conventions.md` in part,
ACTIVE_WORK.md, EXECUTION_PROTOCOL.md §2, the bodies of ADR-188 to ADR-190, ADR-270 and ADR-281 beyond the named sections, and SEM01C's packet beyond `sem_c04_7`.

## Requirements

Contributor only. Consumed, not owned: REQ-P2-RES-0013 (DATA07), REQ-P2-RES-0016 (PROOF03B), REQ-P2-RES-0007 (RES01C).

## Acceptance criteria

- **AC1 (engineered): met.** One planner over the landed registry, contracts, join, pair judgement, act, group and use rules. No second one of any.
- **AC2 (fixture-verified): met for what is this ticket's.** R05 and the oracle rules below.
- **AC3 (staging-verified): met-engineered(D-RES01D-1, D-RES01D-3, D-RES01D-5).** Five routes against the E201 and D202 shapes; one view driven by keyboard in Chromium: nothing connected, a supported and an abstained plan, a later plan that takes a place. **An apply is not driven through the browser**: the test server connects no stager, so the view shows why it is blocked. The apply is tested at the routes with a scripted act, and in the library over the real checks.
- **AC4 (staging-verified): met-engineered(D-RES01D-3, D-RES01D-5).** Changed digest, stale heads, a superseded plan, a changed epoch, use, contract and repair, exhausted, absent and unknown roots, a lost answer of each command, a repeated key with a changed member. Fences and cancellation have no case: neither command is a job.
- **AC5: met.** Gap table below. Synthetic fixtures only; no actual J01.

| case | what it shows here |
|---|---|
| R05: `P at_site Z`, `L at_site Z` | behaviour: both supported, each with its own contract and evidence |
| R05: `U` shares only a street | behaviour: a candidate without an effect |
| R05: no identity edge | schema only: `identity_claim` is a constant; nothing here writes an identity |
| R05: `actual_J01_pass: false` | stays false: a human and source gate |
| oracle rules: exact sets; an absent unknown is not false; a schema pass is no semantic pass | followed: an unknown check abstains, and a well-formed plan is still judged |
| oracle rule on recomputation | a plan is judged again over the same facts when it is relied on |
| oracle rules on generated IDs and execution clocks | followed: IDs are compared by reference; clocks by order |

## Plan

1. The library: statement, checks, decision, later plans. 2. Applying and accepted content. 3. Telling, routes, view. 4. Database cases. 5. The two routed duties. 6. Self-review, mutants, records.

## Test matrix

| Concern | Tests | Ran |
|---|---|---|
| Ten checks, the decision, R05 | `tests/engine/relation_planning/test_constraint_checks.py` | yes |
| The closed statement, its effect, composition | `test_plan_statements.py` | yes |
| Recording, faulty owners, limits, later plans, judged again | `test_recorded_plans.py` | yes |
| Applying, each member, lost answers | `test_applying.py` | yes |
| Accepted content, the kernel's own checks up to the first write | `test_plan_content.py` | yes |
| The same on PostgreSQL (3) | `test_accepted_plans_pg.py` | **no** |
| Plans told with their change | `tests/engine/content_inspection/test_relation_plans.py` | yes |
| Five routes against the wires | `tests/engine/workbench/relation_planning/` | yes |
| The view by keyboard, axe | `frontend/tests/browser/relation-plans.spec.ts` | yes |
| The record configuration | `frontend/tests/unit/knowledge/relation-plans.test.ts` | yes |

## Deviations and incidents

- **Neither routed duty is delivered** (ADR-311, "The two routed duties"). D-SEM01C-3: nobody gives the rows of an admitted snapshot outside an activated program, and no contract body holds the counters. D-SEM01C-4: no act of the packet records a contract over HTTP. No route was added.
- **Nothing can be planned or applied in the shipped runtime**: the owners of the pair's facts, of the staged change and of the apply's evidence do not exist yet.
- The journey fixture names its predicate without a module, so the real `OntologySignatures` cannot hold it. `RelationPlans` takes the signature owner as an argument; the tests over the journey pass the fixture's. The tests of the checks use the real registry.
- The schema validator cannot follow D202's relative references from E201, so the route tests check a plan from D202's own base.
- The test class `Later` moved from `tests/engine/reconciliation/test_later_changes.py` to `tests/support/first_change.py`.
- No BUILD_INDEX row is added: it needs the PR number. LEDGER CURRENT STATE is not edited.
- No fresh-context review was made by this worker. The coordinator's independent review follows.

## Evidence log

- `make lint` whole: exit 0 (ruff, format, mypy, prettier, TypeScript, ESLint, the review checker's inventory, map and live). After it one guard, tests and records changed; ruff, format and mypy ran again.
- Offline, by the shared runner: both own suites 214 passed (12 s). **After that run** an unreachable guard was taken out of `engine/relation_planning/content.py`, `journey_plan` got an argument and three cases were added (`test_a_plan_without_an_effect_is_no_accepted_content`, `test_a_plan_without_an_effect_has_nothing_to_apply`, `test_a_list_that_loses_an_answer_before_it_is_told_says_so`). **None of this has run**: more than ten tries in 45 minutes were refused (75).
- Offline, before the last tests were added: the browser server's test, the own library and `tests/architecture` 531 passed. Before the change of the view's actions (`engine/workbench/relation_planning/projection.py`): own library, content inspection, reconciliation, ontology, semantic acceptance, semantic proposals, `tests/architecture`, the egress boundary and the disabled kernel 1,554 passed, 162 deselected (database cases).
- Frontend unit tests: 255 passed. Chromium, one worker: `relation-plans` 3 passed on the final frontend code; `layout-accessibility` and `common-inspection` 26 passed.
- Transfer, compressed: `workbench.js` 149,724 bytes, `record-views.js` 4,472 of its 8,192. `layout-accessibility` passed with this bundle.
- Removal mutants (`docs/build/reports/RES01D-proof/mutants.py`): 85 without a database, 3 with one. **52 of the 85 have run (numbers 0 to 51) and are killed**, three of them (10, 13, 16) only after new cases. **Numbers 52 to 84 have not run** (who may be told at an apply, the members of an apply, accepted content, the routes, content that is read): the host had 18 to 21% of memory free, 22 are needed (75). Reading them against the tests found the missing cases above.
- **PostgreSQL: not run.** Each of three guarded tries was refused with 75 (18 to 23% of memory free, 35 needed). Never run: the three cases of `test_accepted_plans_pg.py`, the landed database cases over `engine/content_inspection/reads.py`, and the 3 mutants marked `pg`. The one new statement was read against the DDL.
- Not run here: the other suites of `tests/engine/workbench`, `tests/engine/causal_lineage`, and the browser specs `accepted-content` and `artifact-lineage`, which share the asset loaded on demand. Hosted CI runs them.
- Time added: about 14 s of offline tests and 11 s in Chromium. The three database cases share one copy of the accepted state that other suites use, not measured.
- Validator (CI-pinned) against a48580a5: 0 violations in tree mode (19 warnings, none about this ticket) and in range mode.
- ci: pending (coordinator records at push)

## Gap table

| gap | disposition |
|---|---|
| Who says what was observed of a pair | D-RES01D-1 |
| Plans survive a restart | D-RES01D-2 |
| The staged change and the evidence of an apply | D-RES01D-3 |
| Readings for the operator | D-RES01D-4 |
| Evidence that the host had no memory for | D-RES01D-5 |
| Join diagnostics; recording a join contract | D-SEM01C-3, D-SEM01C-4 |
| An aggregate over a join | D-RES01B-7 (REC.2) |
| Composed stateful acceptance | DATA07 (184), DATA08 (198) |
| Actual J01 | PROOF03B, PROOF04 and their gates |
| Code map and conventions (B45) | followed: architecture.md has the package; names by responsibility, one import path for each symbol |
| Operating clauses | dates from `date -u`; harness in the header and trailers; append-only records; layers stated; hosted CI is the coordinator's |
