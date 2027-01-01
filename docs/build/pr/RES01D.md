PR-Identity: RES01D

# RES01D: one association between two subjects, planned by its checks and applied only through the one acceptance act

Mounts the five RES-C07 operations over a new library, `engine.relation_planning`, with one view that is loaded on demand:

- `GET /v1/engine/relation-plans`, `/{id}` and `/{id}/history`: the plans, one exact plan with its checks, and what became of it.
- `POST /v1/engine/relation-plans`: state a closed D202 `RelationPlan`. The server makes ten checks and decides: supported, candidate, abstained or contradicted.
- `POST /v1/engine/relation-plans/{id}/apply`: hand one staged change, which holds exactly this plan and its effect, to the one acceptance act.

**Nothing is connected in the shipped runtime**, so each route is a typed 503. Connecting the routes is not enough either: no landed owner says what was observed of a pair (D-RES01D-1), stages the change, or answers for the validation, reviews, evaluations and impact of an apply (D-RES01D-3). There is no worker, grant or migration.

**The rule that decides the design: the caller's checks and decision are never kept.** They are read for their shape. An effect is kept with a supported plan only; what nobody can say is `unknown`, and `unknown` is never a pass.

## What to review

- `engine/relation_planning/checks.py`: the ten checks, and which failure contradicts (a reading, D-RES01D-4).
- `engine/relation_planning/applying.py`: what is asked before the act, and what happens after a COMMIT that did not answer.
- `engine/relation_planning/content.py`: the handler and rows of `relation_plans` inside the canonical transaction. Its one SQL statement is `_STORED`.
- `engine/content_inspection/reads.py`: content with relation plans is told now, under the conditions of its change. Before, it was refused.
- `engine/workbench/relation_planning/`: who is told what, and the refusals.
- ADR-311 (checks, decision, effect, composition, the two routed duties), ADR-312 (apply, accepted content), ADR-313 (who may be told, the operations).

## Points worth a second look

- **The two duties that were routed here are not delivered.** The join diagnostics of `sem_c04_7` have no rows to read outside an activated program, and no contract body for their counters (D-SEM01C-3). No act of the packet records an `ApprovedJoinContract` over HTTP (D-SEM01C-4). ADR-311 quotes both sides of each. No route was added.
- **Composition is a refusal, not a rule.** A plan that rests on another relation, or an inferred effect, is `composition_unregistered`.
- **A later plan about the same question takes the place of one that was not applied**, whatever either decided.
- **A plan whose contract is no longer current is 404 to everybody**, its author too.
- **Plans live in process.** After a restart an unapplied plan is gone, and so is the memory that a change was sent (D-RES01D-2).
- **An accepted plan is told under the uses of its change**, not under the uses its facts were read under (ADR-312 §5).

## Acceptance layers

- AC1 engineered: met. AC2 fixture-verified: R05 gives the two supported edges, the candidate `U` without an effect and no identity; `actual_J01_pass` stays false.
- AC3 staging: met-engineered(D-RES01D-1, D-RES01D-3, D-RES01D-5); an apply is not driven through the browser. AC4 staging: met-engineered(D-RES01D-3, D-RES01D-5). AC5: met.
- Contributor only. Consumed: REQ-P2-RES-0013, REQ-P2-RES-0016, REQ-P2-RES-0007.

## Evidence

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

## Deferrals

Opened D-RES01D-1 to -5. Closed none. Notes on D-SEM01C-3, D-SEM01C-4, D-RES01B-7, D-RES01C-2, -4, -5, -7, D-RES04A-4, D-DATA02D-1, -7, D-RES04B-1 and D-DATA02E-1 to -7.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
