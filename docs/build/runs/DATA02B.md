# DATA02B — native handle registration and explicit legacy attachment

Spec: docs/tickets/129_DATA02B__native-handle-registration-and-explicit-legacy-attachment.md (incl. the 2026-12-23T23:15:59Z coordinator dispatch note)
Base: 59dbeaa7 (DATA02A tip 2909fe1b + the coordinator's DATA02B dispatch commit)
Branch: data02b-work (worktree /Users/stevenvitali/Enargeia-wt/data02b); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-data02a while #73 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Started: 2026-12-23T23:18:00Z (the run's first `date -u`)
Closed: see the PHASE LOG worker-close entry
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole, every dated note through DATA02A), SETUP.md, worker-context.md, docs/tickets/DEFERRALS.md
(the rule preamble and rows 1-200 in full, every section heading, and in full every section from DISC03A
onward plus every row and note bearing on this ticket: D-DATA02A-1..9, D-DISC03A-1..7, D-DISC03B-1..10,
D-DISC04-1..9, D-DATA00F1-1..6, D-FUND06-4, D-ADMIN01A2-2, D-ADMIN01B-1..5, D-OPS03-10, D-FUND05-7,
D-DISC01A-1/-8, D-DISC02-7), the LEDGER head through OPEN FINDINGS and the last PHASE LOG entries, the
manifest's global sections (How to build through Out of scope) and rows 114/126/128/129/130, the ticket in
full (initial load and again at gap closure), the four mandatory packet files in full (companion.json decoded
with its own dictionary rule: 112 selections, 1 owned edge; owning-sections.md; schema.sql;
requirements-owner.json, empty), ADR-162, ADR-163, the DATA02A audit report, architecture.md and
conventions.md (relevant sections). The companion's C202 effective hash 6ae3e371… is the overlay identity;
the installed file (b6b6855f…, the registry's pin) holds byte-equal journey bodies.

## Requirements

| id | disposition |
|---|---|
| original slice DATA02 | contributor (native identity registration before semantic execution; DATA08 owns the composed A-stateful acceptance) |
| REQ-P2-ARCH-0001 | consumer only |
| REQ-P2-RES-0001 | consumer only |
| REQ-P2-RES-0005 | consumer only |
| REQ-P2-RES-0010 | consumer only |

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | engineered | `engine.native_handles`: the one subtype validator through `SubtypeValidators.with_validator` (exact `validator_version`, kind `NativeHandlePlan`, operation `native_handle_registration`, acts derive/store), the closed plan decoder, the final handle judged by the one validator, the composed TX-A; test_documents.py (100), test_registration_guards_pg.py (34) |
| AC2 | fixture-verified | the twelve cases below; test_native_trace_pg.py (7), test_committed_registration_pg.py (4) |
| AC3 | staging-verified layer reached as the mounted fixture run only (D-DATA02B-6) | `e201_native_handle_read` over the shared transport against a real PostgreSQL row-security installation: test_native_handle_routes_pg.py (6); keyboard headless Chromium: source-records.spec.ts (3); layout-accessibility.spec.ts (13, budget 153,197/153,600) |
| AC4 | fixture-verified (staging leg D-DATA02B-6) | changed plan digest, stale head, stale fence, changed policy epoch, cancellation, unavailable control, use deny/unknown/missing, lost acknowledgement then same-proposal reconciliation, completed shortcut after the current fence, competing tuple between read and write |
| AC5 | engineered | gap table below; source/fixture/runtime/human distinctions in ADR-166/167 and the deferrals |
| universal | locally-green | commands below; ci pending |

## Fixture cases (Tests section)

| case | kind | tests |
|---|---|---|
| D201 `native_trace` | implemented (V2 handles at A:1/B:1, rows equal the trace's except writer ids and the actual clock; handle group, commit rows, schema catalog row, batches accepted first; forbidden effects; wrong_scope_case by the installed check; later canonical group G2 at A:2/B:2) | test_native_trace_pg.py (all), test_registration_guards_pg.py::test_the_storage_refuses_a_handle_whose_scope_is_not_its_created_commit |
| `current_use_bindings/derive` | implemented (the participants' current derive binding, judged at the act; bound into the handle and attachments) | test_registration_guards_pg.py::test_the_current_use_binding_fixtures_register_and_bind_the_handle, ::test_current_derive_and_store_use_is_judged_at_the_act |
| `current_use_bindings/store` | implemented (the store binding judged; missing → `use_binding_missing`, deny/unknown refused) | same, ::test_both_current_derive_and_store_bindings_are_required |
| `schema_examples/0`, `/1` | implemented (the writer's final bodies equal them; trace body hashes reproduced) + schema-only validity | test_documents.py::test_the_final_handle_bodies_are_schema_examples_0_and_1, ::test_each_schema_example_has_its_declared_validity |
| `schema_examples/2` | implemented (the plan decodes) + schema-only (oracle) | ::test_the_plan_decodes_schema_example_2 |
| `schema_examples/3` | implemented (the registration command itself) + schema-only | test_native_trace_pg.py (every test registers it), test_documents.py::test_the_registration_command_and_its_receipt_decode |
| `schema_examples/4` | implemented (receipt fields equal the registration's receipt) + schema-only | test_native_trace_pg.py::test_the_handle_group_is_the_traces_receipt_with_real_positive_commits |
| `schema_examples/5`, `/6` | implemented (stored attachments equal them except the writer's artifact identity) + schema-only (oracle) | ::test_the_attachments_are_the_schema_examples_at_the_registration_cuts, test_documents.py::test_the_attachments_are_schema_examples_5_and_6 |
| `schema_examples/19` | implemented (false F2 observation kind refused as a seed, `plan_shape`) + schema-only invalid | test_documents.py::test_a_false_f2_observation_and_a_cut_zero_are_refused, test_registration_guards_pg.py::test_a_false_f2_observation_in_a_seed_is_refused |
| `schema_examples/20` | implemented (cut zero refused by the one validator and by the installed `created_sequence>0` check) + schema-only invalid | same, ::test_the_storage_refuses_a_handle_whose_scope_is_not_its_created_commit |

## Commands and results

| command | result |
|---|---|
| `make lint` (ruff, format, strict mypy engine/tools/support/review, Prettier, tsc, ESLint, wire check, review checker inventory/map/live) | exit 0 |
| `uv run mypy --platform linux` | 0 issues, 355 files |
| `pytest tests/engine/native_handles tests/engine/workbench/native_handles tests/engine/canonical_commits tests/engine/execution tests/engine/workbench/commits tests/architecture` | 885 passed, 1 failed: `tests/engine/execution/test_disabled_kernel.py::test_nothing_in_production_mounts_or_imports_the_kernel`, which fails identically on the base 59dbeaa7 in an archive copy (DATA02A's `engine.canonical_commits` imports `engine.execution` outside the test's allowed list; the DATA02A repair round owns it; `engine.native_handles` imports no `engine.execution`) |
| `pytest tests/engine/workbench -m "not pg"` | 1107 passed |
| `npm run test:unit` | 244 passed |
| Playwright source-records, layout-accessibility, canonical-commits, refresh-acquisition, document-extraction | 3 + 23 passed (bundle 1,470 + 149,772 + 1,955 = 153,197 of 153,600) |
| build-memory validator, tree and history (`--range "$(git merge-base origin/main HEAD)..HEAD"`, `--range 2909fe1b..HEAD`) | tree 0 violations (19 warnings, pre-existing reqindex notes); history 0 violations on both ranges (87ca246e..HEAD: 30 record dates; 2909fe1b..HEAD: 14) |

## Mutants

26 seeded mutants on `git archive` copies (`PYTHONPATH=<copy>`, run from inside the copy, `engine.__file__`
asserted inside it; copies deleted): 25 killed, 1 equivalent. m05 (the effect/seed batch equality) and
m26 (the batch's resource epoch) survived the first run on f3d146fc and are killed on d77a64a3 by the two
added tests; m23 (the registration's own operation precheck) is equivalent: the kernel's dispatch refuses
the same proposal with the same `subtype_unsupported` before any statement (defence in depth). Killed:
owner slot, activation, impact, lineage, observation key, readable scopes, tuple collision, id collision,
continuity, binding resource, existing attachment, type ambiguity, savepoint, replay, tenant visibility,
digest verification, head moves, platform scope, handle schema, subject schema, key arity, plan
reference, unique-violation mapping.

## Gap table

| clause | disposition |
|---|---|
| deliverable 1 (sole concern; consume producers) | met: kernel, codec, schemas consumed; no second writer, validator, codec or occurrence registry |
| deliverable 2 (schema/protocol/storage) | met at engineered/fixture: every schema.sql object pre-installed, none re-created; typed refusals; current gates the kernel's |
| deliverable 3 (API/admin co-delivery) | met at the mounted fixture layer (ADR-167); staging owed (D-DATA02B-6); dedicated panels owed (D-DATA02B-7) |
| deliverable 4 (tests, review, closeout) | met locally; CI pending at push |
| "register exactly the subtype through the one registry; never copy the commit transaction" | met for TX-A (consumed whole); the `commit_change` retry loop is composed (D-DATA02B-1) |
| "native-only needs no ActivationBinding; positive registration precedes semantic execution" | met: activation refused; G2 accepted after A:1/B:1 |
| "complete native_trace retained with its later canonical-group relation" | met (test_native_trace_pg.py) |
| tenant scope (ADR-133 §5, ADR-139 §1) | met: library writes take the acting tenant; reads the registering tenant's; platform grant 403 |
| no grant/role/policy (F-018) | met: test-only membership in throwaway databases (D-DATA02B-4) |
| bundle | met inline: 153,197/153,600; dedicated drawer forms deferred with the measurement (D-DATA02B-7) |
| responsibility naming, layer table, module map, checker (B45) | met: `engine/native_handles`, `engine/workbench/native_handles`; architecture/conventions followed |
| BM-CLOCK-01 | met (`date -u` at start and for every record) |
| BM-DEFER-01 | met: full read of bearing rows; new rows D-DATA02B-1..8; notes on the rows the dispatch names |
| BM-TEST-01 | met: no living-record pins; each new check has a removal-sensitive test (mutants) |
| BM-HARNESS-01 | met (header, trailers) |
| fixture/runtime/human distinction | stated: synthetic fixture state only; no source, runtime, human, cost or public claim |

## Kernel defects and limits reported (not fixed here)

K1 no subtype phase after commit assignment (D-DATA02B-1). K2 the kernel reserves no operation to its
validator: any installed validator declaring `native_handle_registration` would accept one with no handle
rows (the native validator refuses outside its owner; a kernel rule would make this structural). K3
`artifacts.store`/`sealed` are internal, so the attachment artifacts are inserted by this owner (producer
`native handles`). K4 (audit F5, being repaired) `PendingChange` bodies were mutable; this validator copies
every input with `plain()`, which also accepts frozen views.

## Repair round 1 (ADR-168)

Branch `data02b-fix1` from a522622b (DATA02B with DATA02A repair rounds 1 and 2 merged forward). Fresh
worker; harness claude-code/claude-opus-5-5/subagent. Started 2026-12-24T03:01:13Z (the round's first
`date -u`). Inputs: the independent review (CHANGES REQUIRED: MAJOR F1, MINOR F2-F4, NIT F5-F9 and its
mutants.py/mutants.log) and the adversarial audit (F1-F9 and its probes); AGENTS.md DATA02A and DATA02B
notes through ADR-165; DEFERRALS D-DATA02B-1..8, D-DATA02A-*, D-DISC01B-10, D-OPS03-10 and the DATA02A
round-2 notes; ADR-165, ADR-166 (whole), ADR-167 (tenant passages); this ledger; the PR body; the LEDGER
tail; the packet's owning sections and schema.sql by search (`tenant_private=false`).

### Findings and repairs

| item | finding(s) | change | killing test (revert checked: mutant id) |
|---|---|---|---|
| R1 | review F1 MAJOR, audit F1, K1 | copied retry loop deleted; `register_native_handles` = `commit_change(..., then=_phase(...))`, `accept_registration` = `accept_change(..., then=...)` (registration.py `_phase`, `accept_registration`, `register_native_handles`); a replay reads the stored rows | test_commit_classification_pg.py: definite refusal is `commit_refused` (f1a), 40001/40P01 inside the writes retry and re-run them (f1b, f1c), exhaustion, busy connection (r15), a raising phase leaves no kernel or handle row, outside a transaction `transaction_required`; lost COMMIT reconciles (existing test) |
| R2 | audit F5, review F5, K2 | `install_validator` (validator.py) = `with_validator(..., exclusive={OPERATION})`; the registration installs through it | test_registration_identity_pg.py::test_a_second_validator_declaring_the_operation_is_refused_at_installation (f2), ::test_the_registration_installs_its_validator_exclusively |
| R3 | review F4, K3 | attachments through `store_artifact` (producer `native handles`, `producer_ref` the validator's VersionRef) | ::test_attachment_artifacts_record_the_native_owner_and_its_validator (r18, f3) |
| R4 | audit F2 | plan-wide `observation_repeated` (documents.py `decode_plan`); `observation_registered` across plans (validator.py `_seed`, `registry.observation_holders`, observation row locked FOR NO KEY UPDATE) | ::test_one_plan_citing_one_observation_for_two_identities_is_refused (f4a), ::test_an_observation_registered_under_one_identity_is_refused_for_another[2] (f4b), ::test_an_observation_bound_only_as_a_subject_is_also_held (f4c) |
| R5 | audit F3, review F3 | decided: attachment to another tenant's shared handle allowed (tenant_private=false, one identity per tuple; refusing repeats D-DISC01B-10's lock-in); `read_handle` lists only attachments of groups the reader may read (reads.py) | test_cross_tenant_pg.py: t2 attaches (documented reading), ::test_each_tenant_reads_only_what_its_own_registrations_made (f5), the held-tuple refusal names no holder |
| R6 | audit F4, review F7 | only the seven-column unique tuple is `tuple_collision`, the PK `handle_id_collision` (registration.py `_occurrence`, catalog lookup of the violated constraint); validator refuses `handle_storage_held` / `attachment_identity_held` before writes; a race at the write is the raw unique violation | ::test_a_held_attachment_identity_is_refused_as_what_it_is[A,B] (f6b), ::test_a_held_attachment_identity_at_the_write_is_the_database_error_it_is, ::test_a_held_handle_storage_id_is_refused_as_what_it_is (f6c), ::test_an_identity_taken_at_the_write_is_a_handle_id_collision (f6a); competing tuple still `tuple_collision` (r16) |
| R7 | audit F6 | batch member read only with batch and observation in readable scopes (registry.py `member`) | ::test_an_observation_stored_outside_the_readable_scopes_answers_as_absent (f7); batch scope (r25) |
| R8 | audit F7, review F6 | replay reads the plan by exact ref (kernel `resolve`) and reports in plan order (registration.py `_stored`) | ::test_a_replay_returns_the_handles_in_the_original_plan_order (r11) |
| R9 | audit F9 | `registry.legacy_adapters` + `_legacy_adapter`: two adapters `legacy_adapter_ambiguous` | ::test_two_matching_legacy_intake_adapters_are_refused (f9), ::test_a_legacy_attachment_without_an_adapter_records_none |
| R10 | review F2, F8, F9 | single-field tests: lineage observation ids (r03), store binding alone (r06), source subject type / identity scope (r08), observation namespace, resource ref, epoch, key fields (r10); owner identifier bounds unit test (r21); D-DISC01B-10 cited (DEFERRALS) | as listed |
| R11 | records | ADR-168; AGENTS note; DEFERRALS section (new D-DATA02B-9, notes); this section; PR body; PHASE LOG | n/a |

Audit F8 (the spurious `BEGIN` warning): the explicit `BEGIN ISOLATION LEVEL SERIALIZABLE` is now only
the kernel's (`commit_change`); not changed here (kernel owner; cosmetic, the level holds). Review's
pre-existing `RecordPanel` `..` note: frontend, outside this round, untouched. No existing test asserted
the faulty behaviour, so no test was corrected; no fixture, digest, pinned SQL or expected value was
edited. No frontend source changed (bundle unchanged at 153,197 of 153,600).

### Commands and results

| command | result |
|---|---|
| `make lint` (after the code commit 7165302d) | exit 0 |
| `uv run mypy --platform linux` | 0 issues, 355 files |
| `pytest tests/engine/native_handles tests/engine/workbench/native_handles tests/engine/canonical_commits tests/engine/execution/test_disabled_kernel.py tests/architecture` (PostgreSQL; 20 GB free) | 737 passed |
| `pytest -m "not pg"` native handles, workbench native handles, architecture | 453 passed, 85 deselected |
| `pytest -m "not pg"` test_disabled_kernel.py, canonical_commits | 62 passed, 137 deselected |
| first run of the existing native suite on the new production code (before the new tests) | 145 passed |
| first run of the three new PG files | 10 failed, 24 passed: test bugs (`.kind` for `.disposition`; counts taken before staging; a squat row that broke a CHECK), fixed, then green in the 737 run |
| frontend unit, `source-records.spec.ts`, `layout-accessibility` | not run: no frontend change |

Disk: `df -g /` before every PostgreSQL run; for about 30 minutes after the new tests were written it read
11 GB and no PostgreSQL run was started (only non-PG tests and records); runs resumed at 14-20 GB; the mutant runner checks the
12 GB floor before each mutant.

### Mutants

The review's mutants.py adapted (`/private/tmp/claude-501/s/226171940502/scratchpad/data02b-fix1/mutants.py`)
on a `git archive` of 7165302d (`PYTHONPATH` the copy, run inside it, `engine.__file__` inside it; copy
deleted), each against its named killing files: 37 run, 36 killed, 1 equivalent. r12, r13, r14 (the copied
loop) have no target: the loop is deleted; r15, r11, r25 are re-anchored (r15 and f1a-c mutate the
kernel's `commit_change` and are killed through the native owner). r05 survives as the review found
(equivalent: the kernel's `_check_allocations`). r01 survived its first run because it was given the wrong
file; rerun against test_documents.py it is killed.

| ids | result |
|---|---|
| r01-r04, r06-r11, r15-r26 | killed (r01 on rerun) |
| r05 | equivalent |
| f1a, f1b, f1c, f2, f3, f4a, f4b, f4c, f5, f6a, f6b, f6c, f7, f9 | killed |

### Deferred

D-DATA02B-9 (new: artifact-kind ownership; a squatted attachment identity still refuses that attachment,
now by name). D-DATA02B-1 keeps the in-TX-A `apply` phase (DATA02C). D-DATA02B-5 gains the readings of
ADR-168 §§4-9. The held-tuple existence answer of the one registry stays (ADR-168 §5; D-OPS03-10,
D-DISC01B-10).

### Rule slips

- Reads were selective: DEFERRALS rows by id and search, not the whole file; the ticket file and its
  dispatch note, ADR-167 and the LEDGER head were read by search or tail only.
- The AGENTS note reuses the 03:24:58Z `date -u` value of the DEFERRALS heading (written a few minutes
  later).

### Validators (at 19ca8f51)

| command | result |
|---|---|
| `check-build-memory.sh .` | exit 0, no violations (pre-existing reqindex warnings of other tickets) |
| `check-build-memory.sh . --range 87ca246e..HEAD` (merge base with origin/main) | exit 0, no violations (45 record dates) |
| `check-build-memory.sh . --range "$(git rev-parse stevenvitali/enargeia-v09-data02a)..HEAD"` (f586a2b1) | exit 1, 6 violations, none from this round: the base ref moved past this branch's fork point (f586a2b1, the coordinator's DATA02A close commit, is not an ancestor of HEAD), so its new DEFERRALS section (D-DATA02A-12) and LEDGER entries read as removed; they arrive when the coordinator merges f586a2b1 forward |
| `check-build-memory.sh . --range 5a2e8c87..HEAD` (the fork point, the merge base with f586a2b1) | exit 0, no violations (19 record dates) |
