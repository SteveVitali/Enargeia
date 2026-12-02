# FUND05 — operational ontology and type registry

Spec: docs/tickets/119_FUND05__operational-ontology-and-type-registry.md (incl. the 2026-12-01T20:41:34Z coordinator dispatch note)
Base: bc754747 (OPS01 tip 244254aa + the coordinator's FUND05 dispatch commit)
Branch: fund05-work (worktree /Users/stevenvitali/Enargeia-wt/fund05); PR: opened by the coordinator (ticket-pr.py) → main (#62 merged as 68d025e6 during this run; merge-base with origin/main is 244254aa)
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: a135161
Started: 2026-12-01T20:44:52Z (mtime of the worktree environment `make setup` created, .venv/pyvenv.cfg; the run's first recorded action)
Closed: 2026-12-01T23:42:40Z
ci: pending (the coordinator reads CI at push)

## Deferrals read

Read in full. Closed: D-FUND02-1 → DONE 2026-12-01 (the registry-level B2014.1 count invariance and
unsupported-consumer/type/grain/codebook cases through `engine.ontology` over the sole codec, and
the mounted ONT-REG parity/history/negative tests). Notes appended (DEFERRALS FUND05 section):
D-ADMIN01A1-1, D-ADMIN01B-1, D-ADMIN01A1-2, D-ADMIN01B-3, D-AMEND01-2, D-REPAIR01B-1,
D-CODEORG01-2, D-ADMIN01B-4 (status unchanged). New: D-FUND05-1 (durable registry store),
D-FUND05-2 (staging parity), D-FUND05-3 (real component source), D-FUND05-4 (H7/H8 hold),
D-FUND05-5 (REQ-P2-ONT-0001/0002 runtime/native/autonomy/evaluation/human legs), D-FUND05-6
(operator confirmation of the registry readings, REC.2).

## Requirements

REQ-P2-ONT-0001 (H1-H8 via explicit module mapping, D1-D8 separate, D8 a cross-domain service);
REQ-P2-ONT-0002 (each module's type/predicate/value/grain/cardinality/clock/compatibility contract;
source profiles bound to epoch/codebook intervals). Both engineered and fixture layers only; the
G-RUNTIME, G-NATIVE and G-AUTONOMY legs and the Q/C/J01 test refs stay at their gates (D-FUND05-5).

## Acceptance criteria

AC1 families/applications; AC2 signatures; AC3 exact identity, decimals and refs; AC4 breaking
declarations and codebook intervals; AC-UI shared handler and mounted view parity (required
layer staging-verified); AC-LAYERS; the universal phase-gate AC. Rows in the gap table.

## Plan

1. `engine/ontology/` library (new layer, codec only): vocabulary (H1-H8 pinned to B201, D1-D8
   map from the charter's grounding column, lifecycle, literal/temporal domains), signatures
   (closed E201 `OntologyVersion` decoder, meaning checks, `logical-artifact/1` identity),
   compatibility (classification, declarations, consumers, frames), registry (guarded lifecycle),
   conformance (C202 proposals), profiles (codebook intervals). ADR-122.
2. Workbench owners on the shared command protocol: `ontology_registry` (ont_reg_1-9) and
   `inventory` (arch_c01_1-5, the operational capability GET); shared `resources.py` and
   `views/owned_routes.py` (OPS01's view migrated). Shipped runtime connects nothing. ADR-123.
3. Mounted views: `/workbench/meaning` ontology panel (families, modules, version editor,
   lifecycle commands citing served prerequisites, compatibility diff, history) and
   `/workbench/operations` inventory panel; served family table; browser server ops.
4. Layout: dependency rules, module map, architecture.md, Django-free import list, AGENTS note.

## Test matrix

| AC | tests |
|---|---|
| AC1 | tests/engine/ontology/test_horizon_families.py; browser spec "without the registry owner …" (family and application tables) |
| AC2 | test_module_versions.py (shape from the pinned definition, meaning checks); test_assertion_conformance.py (endpoint/value/grain/cardinality/clock/extension); test_compatibility.py (classification) |
| AC3 | test_module_versions.py (identity = codec logical-artifact/1; D201 vectors); test_assertion_conformance.py (exact decimals, no number cast, native vs logical refs, native evidence retained) |
| AC4 | test_registry_lifecycle.py (declared breaking change); test_compatibility.py (consumers, B2014.1 count invariance, grain frames); test_source_profiles.py |
| AC-UI | tests/engine/workbench/ontology_registry/test_registry_routes.py; tests/engine/workbench/inventory/test_capability_inventory.py; frontend/tests/browser/ontology-registry.spec.ts; frontend/tests/unit/{api/ontology,ontology/families}.test.ts |
| layout | tests/architecture/ (dependency rules, Django-free imports), check_review live/map |

## Progress

1. Recovery reads, packet decode (contracts.json `$pack`), plan. `make setup`; `engine.__file__`
   resolves inside the worktree.
2. 55f93a02: `engine/ontology/` and the ONT-REG/ARCH-C01 owners, routes, views, runtime wiring,
   shared `resources.py`/`owned_routes.py`, layout tables; Python tests.
3. bb6294f6: mounted views (`/workbench/meaning` ontology panel, `/workbench/operations`
   inventory panel), served family table, browser server ops, Playwright spec, unit tests.
4. 0a1969ae: ADR-122/123, DEFERRALS, AGENTS and architecture notes, run ledger and PR drafts,
   mutant script; a reviewed revision supersedes a suspended version.
5. Independent fresh-context review (1 BLOCKER, 4 MAJOR, 11 MINOR, 6 NIT): da1ce19f fixes,
   e9f20243 decisive tests; mutation receipts 43/44 killed (1 argued equivalent).
6. Full verification (counts in the evidence log).

## Self-review

One fresh-context reviewer subagent (spec, diff and conventions only). Findings and dispositions:

1. BLOCKER nested extension JSON reached `canonical` (value payload problems discarded; nested
   members unchecked). Fixed: `check_proposal` takes the caller's mandatory `structure` check
   (the C202 `AssertionProposalV2` schema through the one schema validator), closes the value
   payload by kind and the extent bounds; tests at `/value`, `/value/literal`,
   `/valid_extent/lower`, `/subject`, `/support/0`, plus a lax-structure defence-in-depth test.
   The reviewer's "logical ref in support" case is schema-valid (`Port_D202_LogicalRef`), so the
   test instead refuses a ref that is neither native nor logical.
2. MAJOR suspend/retire ignored dependents. Fixed: `dependents_active` refusal; served as
   `dependent` links; action blocked.
3. MAJOR untested guards. Fixed: tests for every citation (rubric, impact, candidate) on
   activate/suspend/retire, stale head on review, every decision transition, `decision_not_approve`
   over HTTP.
4. MAJOR UI compatibility diverged from the server's impact. Fixed: the head's impact is served
   (`impact_classification`, `impact_base`, `impact_change`) and rendered; the diff compares with
   the served base.
5. Approval not bound to its impact: added for first activations (argued unreachable today:
   mutant `approval-impact-bound` survives as equivalent).
6. Reactivation rules: recorded as a reading (ADR-122 §4, D-FUND05-6).
7. Reviewer could activate: fixed (author, evaluator and approver independent); a third principal
   in the route tests and the browser spec.
8. `BreakingMigration` not tied to its change: recorded reading (D-FUND05-6).
9. Types resolved from inactive versions: fixed (`resolve_type` active only), decisive test.
10. Extent claims overstated: bounds enum and closed points added; docstring corrected.
11. Evidence requirement not enforced: D-FUND05-7.
12. Codebook intervals: keyed per resource, epoch and field; no interval starts before it is
    recorded; quarantine is D-FUND05-7.
13. Capability GET wiring: ONT-REG mutations count only with the registry owner connected; test.
14. Leakage: history pseudonymises other principals ("you" for the reader); review ids per module.
15. Health documents typed; test.
16. Paging untested: list/history paging, filter and bad cursor tests added.
17-22. NITs: `setdefault` after refusals (fixed); `another_version_active` removed; family table
    predicate closed (test); editor uses the served families; versions read with `limit=200`.
    Kept: the E201 URN constant per owning module (wire identity named where used) and the
    inventory conftest importing the ONT-REG support module (support, not a test module, rule 23).
    The OPS01 refactor was confirmed behaviour-preserving by the reviewer.

## Gap table

| item | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| AC1 H1-H8 explicit; D1-D8 separate; D8 cross-domain service; no deferred family activated by registry entry | engineered, fixture | engineered, fixture | met | `engine/ontology/vocabulary.py`; tests/engine/ontology/test_horizon_families.py (pinned B201 horizons, grounding column, D8 only service, application id refused as family, held family registers/reviews but never activates, registration activates nothing); browser "without the registry owner…" (family and application tables) |
| AC2 endpoint/value/grain/cardinality/clock/payload signatures; no unvalidated extension JSON; no silent type/grain/cast upgrade | engineered, fixture | engineered, fixture | met | `signatures.py` (closed decoder, meaning checks), `conformance.py`, `compatibility.py`; test_module_versions.py (member set from the pinned E201 definition; 15 meaning negatives), test_assertion_conformance.py (endpoint, grain, output grain, literal type, clock, object-on-literal, nested extension at any depth, cardinality), test_compatibility.py (grain/literal/cardinality/clock/endpoint changes breaking) |
| AC3 exact decimal and producer identity/hash; typed native/logical refs distinct; unknown native evidence retained without canonical upgrade | engineered, fixture | engineered, fixture | met | `version_digest` = codec `logical-artifact/1` (test reproduces it and the pinned D201 codec/digest vectors); decimal stays an exact string, a JSON number is `inexact_number`, identity differs for 1.20 vs 1.2, JsonNumber kept; refs through codec `parse_port_logical_ref`/`PortVersionRef`/`C202ArtifactRef` and the C202 schema; native subject/inherited value → `native_evidence` |
| AC4 breaking compatibility needs explicit declaration; codebook interval changes never remap prior meaning | engineered, fixture | engineered, fixture | met | registration vs parent and activation vs served version (`test_a_breaking_change_is_declared_or_refused`, `test_activation_compares_with_the_served_version_not_only_the_parent`); consumers typed incompatibility; B2014.1 count invariance; test_source_profiles.py (forward-only per resource/epoch/field, unknown code unmapped) |
| AC-UI every operation through the shared handler and the mounted view (empty creation, inspect/edit/history, current rights, blocked/stale/partial/conflict/unknown, keyboard, safe retries; identical versions/digests/heads) | staging-verified | engineered, fixture | met-engineered(D-FUND05-2) | tests/engine/workbench/ontology_registry/test_registry_routes.py (every ont_reg op over HTTP: empty first use, lifecycle, 412 stale admission and epoch, 409 head conflict, replay and key conflict, 403 rights per operation, 422/400 field errors, held family blocked, outcome unknown + lookup, paging); tests/engine/workbench/inventory/test_capability_inventory.py (arch_c01_1-5); frontend/tests/browser/ontology-registry.spec.ts (three principals; lifecycle/digest/etag parity with direct HTTP; keyboard; axe; blocked/stale/revoked/unknown; inventory parity). Partial state: `availability: partial` with `dependency_not_active` (projection; library tests of dependencies) |
| AC-LAYERS exact source/live/public/human layers recorded with owners | per layer | engineered, fixture | met-engineered(D-FUND05-5) | D-FUND05-2 (staging, H101), D-FUND05-4 (H7/H8 operator hold), D-FUND05-5 (runtime/native/autonomy/evaluation/human legs, PROOF04), D-FUND05-3, D-FUND05-1, D-FUND05-6, D-FUND05-7 |
| Phase-gate AC: verification green, removal-sensitive tests, ids stamped, deferrals, ADRs, BUILD_INDEX/LEDGER | agentic | partial | met-engineered(coordinator) | lint/test counts in the evidence log; mutants 43/44 (1 equivalent); REQ-P2-ONT-0001/0002 in pr/FUND05.md; ADR-122/123; LEDGER and BUILD_INDEX are the coordinator's (brief: the worker does not edit LEDGER; the BUILD_INDEX row needs the real PR number) |
| Out of scope: semantic programming/activation, DATA/RES acceptance and query, second writer/witness/registry/validator/evaluator | — | — | met | no SEM/DATA writer; schema checks through `schema_validator`; codec through `engine.codec`; commands through `CommandRegistry.with_handler`; no table written, no grant |
| Layout (B45): responsibility names, dependency rules, module map, checker, Django-free imports | — | — | met | layer `ontology → codec`, edge `workbench → ontology` in test_dependency_rules.py, module-map.json, architecture.md; check_review inventory/map/live PASS; Django-free list extended |
| Operating clauses (clock, CI, status, gates, production, tests, harness, history, deferrals, reporting, read boundary, context) | — | — | met | dates from `date -u` (Started from the environment's mtime, named); CI read by the coordinator at push; layers stated; no gate words; no production mutation; no living-record pins; harness line above; protected records only appended (DEFERRALS flip with a new date); no held path read; run fit in one fresh context |

## Evidence log

All runs in this worktree (`engine.__file__` = /Users/stevenvitali/Enargeia-wt/fund05/engine/__init__.py),
PostgreSQL through the throwaway postgis/postgis:18-3.6 harness, one pytest process at a time. The
host was heavily loaded by other workloads during the final runs (load average 32-40, under 1 GB
free memory), which stretched the PostgreSQL suite to 64 minutes.

- `make lint` at da1ce19f + e9f20243 tests: pass (ruff, format, mypy strict 183 files, wire
  generator check, tsc + ESLint, Prettier, review checker inventory/map/live PASS).
- `uv run pytest` (full, at e9f20243): 4639 passed, 4 failed in 3868.5 s. The 4:
  `test_codec_sole_owner.py::test_a_fold_beyond_its_work_budget_fails_closed_and_fast` ×2
  (1.45 s and 1.85 s against a 1.0 s bound) and
  `test_ref_memo_equivalence.py::test_a_valid_128_level_ir_chain_stays_fast` (2.07 s against
  1 s): the brief's known load-sensitive timing tests, untouched by this change; and
  `test_page_copy.py::test_no_signed_in_page_or_state_carries_a_ticket_identifier`, which matched
  `OPSL8` inside a random per-request token on the account "session lost" page (a page FUND05 does
  not change): a random-token collision with the ticket-ID pattern. Standalone rerun:
  `test_page_copy.py` 9 passed, `test_a_valid_128_level_ir_chain_stays_fast` passed; the two codec
  fold timings failed again standalone under the same load (see the final note below).
- `pytest docs/engineering/review/test_check_review.py`: 356 passed.
- `npm run test:unit`: 191 tests, 191 pass, 0 fail.
- Browser (Chromium): full suite 104 passed at bb6294f6 (8.8 min). Final full run at bcbdc165:
  103 passed, 1 failed (18.2 min under load): the new spec's stale-epoch step advanced the epoch
  before the command's precondition read had completed, so the command was prepared at the new
  epoch (a race in the test, not the product). Fixed by waiting for the reviewed command before
  advancing the epoch; the ontology spec then passed 10 of 10 (`--repeat-each=2`).
- Codec fold timing (`test_a_fold_beyond_its_work_budget_fails_closed_and_fast`, synthetic
  shapes, no FUND05 code): under the same load it fails intermittently both here (3 standalone
  runs: fail, fail, pass) and in a scratch copy of the base bc754747 (pass, 1 of 2 failed, 1 of 2
  failed): load-sensitive, not a regression.
- `make lint` at the final head: exit 0.
- build-memory validator: tree `✓ no violations (18 warnings, pre-existing reqindex notes)`;
  history `--range 244254aa..HEAD` `✓ no violations`.
- Mutation receipts: docs/build/reports/FUND05-proof/mutants.json (commit e9f20243, the copy's
  `engine/__init__.py` imported, baseline exit 0): 43 of 44 killed; `approval-impact-bound`
  survives, argued equivalent (Evidence report).
- Interactive: the Playwright spec drives the real mounted views on the loopback test server with
  three accounts and compares lifecycle, digest and transport head with direct HTTP reads of the
  same session; axe finds no violation on the meaning and operations views.

## Evidence report

FUND05 lands the one ontology and type registry (`engine.ontology`) and mounts its ONT-REG
operations and the ARCH-C01 inventory on the shared HTTP command protocol with task-specific
views. AC1-AC4 are met at their engineered and fixture layers; AC-UI is met at the engineered and
fixture layers with three independent principals and direct-HTTP parity, its staging-verified
layer owed (D-FUND05-2); the runtime, native, autonomy, evaluation and human legs of
REQ-P2-ONT-0001/0002 stay at their gates (D-FUND05-5). The shipped runtime connects nothing:
every ONT-REG and ARCH-C01 route is a typed 503. FUND05 writes no table and adds no grant.
D-FUND02-1 closed; D-FUND05-1..7 opened. Mutants 43 of 44 killed, 1 argued equivalent
(`approval-impact-bound`: after a review the head is the activation target and the version it is
compared with cannot change without another activation or a retirement, so the binding check is
defensive). CI: read by the coordinator at push.

## Repair round 1 (after the independent review and adversarial audit of bc754747..f39235c8)

Harness: claude-code/claude-opus-5-5/subagent (fresh Opus build worker)
Worktree: /Users/stevenvitali/Enargeia-wt/fund05-fix, branch fund05-fix1 from a6729464
Started: 2026-12-02T06:55:00Z (mtime of the worktree environment `make setup` created, .venv/pyvenv.cfg)
Decision record: ADR-124 (amends ADR-122 §§4, 6, 7, ADR-123 §§3, 4 and ADR-104 §§2, 5 by
statement; OPS01's operations owner corrected)

Recovery read: AGENTS.md, SETUP.md, worker-context.md, DEFERRALS (FUND05/OPS01 sections and rows in
full), LEDGER head and last PHASE LOG entries, the ticket and its dispatch note, the packet
(prose ONT-C01 and charter §4.1, contracts `OntologyVersion`/`ReviewInput`, E201
`x-semantic-guards`), ADR-104/122/123, this run ledger and the PR body. The probe files of the
review and the audit were ported (attack kept, assertion inverted).

| finding | change | proving tests (fail before: receipt row) |
|---|---|---|
| MAJOR A pinned dependents | `ResolvedPredicate.pinned_types` (types of the exact versions the predicate's module pins); `check_proposal` resolves endpoints through them; `activation_blockers(..., pinned)` refuses a breaking successor of a pinned version (`dependents_active`); `is_pinned`/`is_served`; omissions use `is_served` | test_pinned_dependencies.py: `test_P01_*[False/True]`, `test_p2_*`, `test_p6_*`, superseded version answers nothing outside its dependents (rows `pinned-resolution`, `dependents-check-on-supersession`) |
| MAJOR B independent evaluators | `ModuleState.evaluators`; every approver, rejecter or changes-requester of the version is barred (view and handler) | test_independent_activation.py (`test_P02_*`, `test_P02b_*`, `test_p3_*`); test_registry_command_refusals.py `test_R02_*` (rows `evaluator-independence`, `-removed`) |
| MAJOR C purpose | `CommandRegistry.with_handler(..., purpose=)`, `require_purpose` at precondition, submission and lookup before any scope; ONT-REG and OPS01 owners declare theirs | test_registry_command_refusals.py `test_R03_*`, every-command test; operations/test_operations_purpose_binding.py (OPS01 regression); commands/test_closed_dispatch.py (rows `purpose-check`, `-submission`, `-precondition`, `-lookup`) |
| MAJOR D grain | a subject/object at its own type's grain, which must equal the endpoint's | test_assertion_conformance.py subtype tests (row `subtype-grain-equal`; `subject-own-grain` argued equivalent) |
| horizon TypeError | `type(h) is not str` before the mapping lookup | test_module_versions.py `test_P03_*`; `test_R01_*` (400, key reusable) (row `horizon-shape`) |
| cardinality slot | slot keys on subject kind and id | `test_one_subject_named_by_two_type_refs_keeps_one_value` (row `cardinality-subject-identity`) |
| profiles | `interpret(..., now)` refuses an observation not strictly past; monotonic store clock; naive times refused | test_source_profiles.py `test_P06_*`, `test_P06b_*`, clock test (rows `observation-not-past`, `clock-monotonic`, `naive-time`) |
| disclosure | keyed, tenant-scoped pseudonyms (`resources.actor_display`, `DigestKey`); others' command ids withheld; review ref binds the command id; ARCH-C01 history pseudonymised | test_history_disclosure.py (`test_P07_*`, `test_R05_*`, review-ref oracle); inventory history test (rows `pseudonym-keyed`, `pseudonym-tenant-scoped`, `command-id-withheld`, `review-ref-no-reviewer`, `inventory-history-pseudonym`) |
| capability GET | each operation under its own purpose's grant (`Runtime.purpose_of`), `feature_state` over permitted ops, unknown grant → partial page; fixture per purpose | inventory `test_R06_*` (two), unknown-grant test (rows `capability-own-purpose`, `feature-state-permitted-only`, `purpose-grant-unknown-omission`) |
| `_metric` inf | finite percentiles only | non-finite/extra-member test (rows `metric-finite`, `metric-closed-members`) |
| `BreakingMigration` form-only | kept: the packet gives `compatibility_plan_ref` as a bare `Ref`; dated note on D-FUND05-6 | n/a |
| test gaps | value_on_relation, object_required, retired dependency, dependency set alone, extra G5 member, cancelled approval | rows `value-on-relation`, `object-required`, `retired-not-dependable`, `dependency-set-breaking`, `metric-closed-members`, `approval-cancelled-by-reject`, `reject-clears-approval` all killed |
| browser awaits | the spec awaits each "Command receipt" region before the next step | frontend/tests/browser/ontology-registry.spec.ts |

Not ported: the review's `test_probe_wire.py` (validates through `jsonschema` directly, which
AGENTS.md forbids outside the one validator; E201 is not in the schema registry). The audit's OPS01
transport differential is shipped as tests/engine/workbench/operations/test_owned_route_transport.py
(60 cases, unchanged).

Flagged test changes: ADR-124 "Flagged test changes" (per-purpose fixture grants; `interpret`
gains `now`; another principal's history `operation_id` is `withheld`; adapted probe assertions).

DEFERRALS: dated notes (no status change) on D-FUND05-6, D-FUND05-1, D-FUND05-7, D-FUND05-2 and
D-OPS01-1. No row opened or closed.

Mutants: docs/build/reports/FUND05-proof/repair-round-1-mutants.json (runner
repair-round-1-mutants.py; isolated copy of ff549037, the copy's `engine/__init__.py` imported,
baseline 289 passed): 32 rows, 30 killed, 2 argued equivalent (`subject-own-grain`,
`etag-counts-reviews`; ADR-124). The original set re-run at ff549037
(repair-round-1-original-rerun.json): 44 rows, 40 killed; 3 not applied because this round
replaced their anchors (`subject-grain`, `approval-independence`, `history-pseudonym`; their
successors are killed rows above); `approval-impact-bound` survives as before (argued
equivalent). No regression.

Verification (repair round 1; code at ff549037, records at f7b4b8dd; host load average up to 41
from other work):
- `make lint` at f7b4b8dd: exit 0 (ruff, format, mypy strict, wire check, tsc/eslint, prettier,
  review checker inventory/map/live).
- `uv run pytest` (Python with PostgreSQL, throwaway postgis/postgis:18-3.6 containers): 4751
  passed, 2 failed in 42:52. The two are the brief's known load-sensitive timings
  (`tests/architecture/test_codec_sole_owner.py::test_a_wide_fold_with_results_stays_fast_and_exact[a chain of replaces with results]`,
  `tests/engine/schemas/test_ref_memo_equivalence.py::test_a_valid_128_level_ir_chain_stays_fast`);
  rerun standalone: 3 passed (the fold test's parameters plus the IR chain). No container left.
- `pytest docs/engineering/review/test_check_review.py`: 356 passed.
- `npm run test:unit`: 191 tests, 191 pass, 0 fail.
- `make test-browser` (Chromium): 104 passed (3.8 min).
- build-memory validator: tree `✓ no violations (18 warnings)` (pre-existing reqindex notes);
  history `--range 244254aa..HEAD` `✓ no violations`.
- Mutants: above (30 of 32 killed, 2 argued equivalent; original set no regression).

Closed: 2026-12-02T08:19:18Z (repair round 1; not pushed: the coordinator pushes and reads CI)
