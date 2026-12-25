# DATA02C — Complete inline and partition content validator and inspector

Spec: docs/tickets/136_DATA02C__complete-inline-and-partition-content-validator-and-inspector.md (incl. the 2026-12-25T07:14:07Z coordinator dispatch note)
Base: 0d298231 (the coordinator's DATA02C dispatch commit on stevenvitali/enargeia-v09-data02c)
Branch: data02c-work (worktree /Users/stevenvitali/Enargeia-wt/data02c); PR: opened by the coordinator (#81 assumed in DEFERRALS `as-of` cells)
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none. No content is accepted in any runtime.
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context was summarized once during the run; the obligations carried forward)
Skills: implement-spec, build-memory (validator pin ca89962, ADR-173)
Started: 2026-12-25T07:14Z
Closed: 2026-12-25T08:51:09Z
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole, incl. the DATA02A/DATA02B/SEM01C notes), SETUP.md, worker-context.md, the briefs
(data02c.md, worker-common.md), the ticket in full with its dispatch note, the packet (companion.json decoded
by its stated rule, owning-sections.md §8, §11.1, §11.3, §11.4, §20 and the D202 §4.3/§4.5/§4.6/§7.4 producer
sections, requirements-owner.json (no roots), schema.sql (empty), closure.json, budget.json), the LEDGER head and
the last PHASE LOG entries, manifest rows 136-137, architecture.md (the sections changed), the landed owners
(engine.canonical_commits, engine.native_handles, engine.schemas, engine.execution) and their tests and support
(tests/support/canonical_commits.py, native_handles.py). Rule slips: DEFERRALS outside the named rows was read by
search, not line by line; EXECUTION_PROTOCOL and conventions.md were not re-read in full; one 0.4 s offline
pytest ran in the worktree while the mutation runner's pytest ran in the isolated copy.

## Deferrals read

D-DATA00F1-2, D-FUND06-4, D-DATA02B-1, D-DATA02B-9, D-DATA02A-2, D-DATA02A-5, D-DATA02A-11, D-DATA02A-12,
D-ADMIN01A2-2; a search for DATA02C, content manifest, partition, allocation and staging_bundle found no other
row naming this ticket.

## Requirements

Contributor only (original slice DATA02; consumer-only REQ-P2-ARCH-0001, REQ-P2-RES-0001, REQ-P2-RES-0005,
REQ-P2-RES-0010); no requirement is credited by carrying its id.

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | engineered | `engine.canonical_content` (ADR-191): the D202 content union over registered definitions (compositions for `PartitionContent` and D201 allocation documents agree with the extended-registry oracle on fixtures and every member mutant, test_document_compositions.py), the validator installed once per identity through the kernel's one dispatch port, staging stores the D202 schema revision by its pinned URI/version/digest |
| AC2 | fixture-verified | test_d202_oracle_cases.py: oracle_rules (5, rule 5 as a verdict table), examples 10, 11, 13, 15, 16, 22, 23, 28 each with its schema verdict (all schema-valid) apart from its implemented verdict: 10/11/22/23 pass, 13 `content_counts`, 15/16 `content_shape` (no standalone acceptance), 28 `allocation_owner_mismatch`; 11 has no acceptance until both partitions validate. Composed legs stay DATA07/DATA08 |
| AC3 | fixture-verified (internal; no operational capability) | the validator through the landed kernel `accept_change`: inline and partitioned two-scope content accepted with heads moved and partitions bound to their scopes' real commits (`accepted_artifact`), replay idempotent, missing/foreign/inexact/refusing handler refused (test_content_acceptance_pg.py); nothing installed in the shipped runtime, no route (D-DATA02C-2/-3) |
| AC4 | staging-verified (fixture database) | changed digest (`reference_unresolved`, `partition_digest`), stale head, stale fence, changed policy epoch, lost control, denied/unknown/timeout current use, each judged before any handler runs and writing nothing; lost-ack: a phase that ends the transaction is `CommitOutcomeUnknown` and the resubmission reconciles to the original receipt (test_subtype_phase_integrity_pg.py); completed shortcut: replay returns the original receipt and binds nothing again |
| AC-AUTH | engineered | test_materialized_closure.py: 33 seeds and 26 typed bodies all resolve with their recorded identities, 0 unresolved, owned opaque references' producer bodies present, source SHA-256 values unchanged: no stop |
| AC5 | engineered | this ledger's gap table; synthetic fixture state only |
| universal | locally-green on the targeted suites (the one full run was interrupted by the coordinator's disk guard) | commands below; ci pending |

## Plan

1. Kernel: `apply` phase, phase integrity probes, kind reservation and `schema=` in `store_artifact`.
2. `engine.canonical_content`: categories, documents (compositions), union, handlers, validator, staging,
   inspection; layer tables.
3. Offline oracle, composition and union tests; PostgreSQL acceptance, staging, inspection and kernel tests.
4. Fail-before and mutation pass on an isolated copy; ADR-191; DEFERRALS; AGENTS note; architecture guide.

B45 layout preflight: named by responsibility, nothing under `engine/data`; the layer is in the dependency-rules
table, the module map, the Django-free import list and architecture.md; `check_review.py live` PASS.

## Test matrix

| behaviour | test file |
|---|---|
| D202 oracle cases (AC2) | tests/engine/canonical_content/test_d202_oracle_cases.py |
| compositions vs the oracle (D-DATA00F1-2) | tests/engine/canonical_content/test_document_compositions.py |
| every union check and bound | tests/engine/canonical_content/test_union_checks.py |
| allocation agreement, head identifier, handler registry | tests/engine/canonical_content/test_allocation_agreement.py |
| acceptance through TX-A, authority negatives, partitioned allocation | tests/engine/canonical_content/test_content_acceptance_pg.py |
| staging, kind reservation, inspection | tests/engine/canonical_content/test_staging_and_inspection_pg.py |
| AC-AUTH closure | tests/engine/canonical_content/test_materialized_closure.py |
| phase integrity (D-DATA02A-12) | tests/engine/canonical_commits/test_subtype_phase_integrity_pg.py |

## Commands and results

All runs with `UV_PROJECT_ENVIRONMENT=/Users/stevenvitali/Enargeia-wt/data02c/.venv` from the worktree, one
pytest at a time except the slips in Inputs read and below; `df -g /` was checked first (17-22 GB free before each
PostgreSQL run). A first `tests/engine/execution tests/engine/workbench` run was started while the SEM01C worker's
pytest was running and stopped by its own task id within seconds (nothing left behind); it was rerun after.

| command | result |
|---|---|
| `make lint` | exit 0 (ruff, format, mypy strict, wire check, tsc, ESLint, Prettier, `check_review.py inventory`/`map`/`live` PASS) |
| `uv run --frozen mypy --platform linux` | 0 issues, 442 source files |
| `pytest tests/engine/canonical_content tests/engine/canonical_commits tests/engine/native_handles tests/engine/synthetic tests/engine/schemas tests/architecture` | 1603 passed, 1 failed (the codec sole-owner guard flagged the codec name in two new docstrings; reworded, 72/72 guard tests pass) |
| `pytest tests/engine/canonical_content` (final) | 113 passed, 0 skipped (with `test_disabled_kernel.py` and the phase-integrity file: 128 passed) |
| `make test` (once, 2026-12-25T07:53:36Z..08:31:56Z) | interrupted at 78 % by the coordinator's disk guard (SIGINT at 08:31:30Z, free disk 11 GiB; the harness removed its container): pytest had reached 7487 passed, 1 skipped (`test_sandbox_runner.py` RLIMIT_AS, Linux-only), 1 failed (`test_disabled_kernel.py::test_nothing_in_production_mounts_or_imports_the_kernel`: the new stager imports `engine.execution`; added to that guard's named bridges, now passing); the review-checker, frontend-unit and browser steps did not run. Not restarted, on the coordinator's instruction; CI runs the full suite |
| `pytest tests/engine/execution tests/engine/workbench` (the part the interrupted run did not reach that this change can affect) | 1001 passed, 0 failed when this worker stopped it at 47 % (free disk fell to 10 GB; stopped by its own PID per the brief; the harness removed its container); then `pytest tests/engine/workbench/commits tests/engine/workbench/native_handles tests/engine/native_handles` (the consumers of the changed kernel modules): 220 passed, 0 skipped |
| fail-before on the isolated copy with the base 0d298231 `acceptance.py`/`artifacts.py` | 10 failed, 24 passed: the four phase-integrity tests, the four kind-reservation cases and the two partitioned apply-phase tests fail; the content package itself is new (its tests fail at import on the base) |
| `check-build-memory.sh` (pin ca89962) tree and `--range 104d1123..HEAD` | run on the close commit (results in the hand-back) |
| from /Users/stevenvitali/Enargeia, UV_PROJECT_ENVIRONMENT unset: `uv run --frozen python -c "import engine;print(engine.__file__)"` | `/Users/stevenvitali/Enargeia/engine/__init__.py` |

## Mutants

Isolated copy `/private/tmp/claude-501/s/634250339942/scratchpad/d2c/iso` (`git archive` of the work branch, then
rsync of `engine/` and `tests/`, compared equal with `diff -rq`), run from inside the copy with
`python -m pytest`; a probe test asserted `engine.__file__` =
`/private/tmp/claude-501/s/634250339942/scratchpad/d2c/iso/engine/__init__.py` in every run. One check removed
per run (runner `tools/mutate.py` in the scratchpad). First pass 55: 51 killed. Survivors: the running byte total
and the running item count in `_partitioned` were unreachable (each partition's bytes and counts must equal its
declared ones, already bounded before resolution), so both were removed and a declared-item bound before any
resolution replaced them; `ContentHandlers.with_handler`'s one-per-category refusal and `_ended`'s transaction-id
comparison survived and got tests. Second pass 4/4 killed (declared items, one handler per category, category
vocabulary, transaction id). Final: 55 of 55 checks killed: every union check (24), handler registry and result
checks (5), validator checks (15), staging (4), inspection tenancy, partition shape, kind reservation, apply-phase
call and the four phase-integrity probes.

## Fixes and changes outside the new package

- `engine/canonical_commits/acceptance.py`: the validator `apply` phase; the phase-integrity probes (`_xid`,
  `_ended`, `_require_group`) around `accept_change`'s savepoint.
- `engine/canonical_commits/artifacts.py`: `ARTIFACT_KIND_PRODUCERS`, `store_artifact(..., schema=)`,
  `require_schema_revision(conn, document=)`; schema identity from `engine.schemas.D201`.
- `tests/architecture/test_dependency_rules.py`, `test_django_free_imports.py`,
  `docs/engineering/review/module-map.json`, `docs/engineering/architecture.md`: the new layer.
- No existing assertion, fixture or digest changed; the production registry stays at 180 entries.

## Gap table

| gap | disposition |
|---|---|
| Root-budget charging of validation work | D-DATA02C-1 |
| Real semantic handlers; runtime installation; current-use gate | D-DATA02C-2 (with D-DATA02A-2) |
| Operational inspection route, partition paging, dedicated views (6 B left) | D-DATA02C-3 (with D-DATA02A-5, D-DATA02A-11, D-ADMIN01A2-2) |
| Unaccepted staged content retention | D-DATA02C-4 |
| Native owner onto the `apply` phase | D-DATA02B-1 (PARTIAL) |
| Phase escape prevented (not only detected); X01-X10 test items | D-DATA02A-12 (PARTIAL) |
| F5 staging-bundle recovery | D-FUND06-4 (re-routed; no producer here) |
| Composed acceptance; assertion meaning and eligibility | DATA08; SEM04E |

## Evidence report

- AC1 engineered; AC2, AC3 fixture-verified (internal only); AC4 staging-verified on a fixture database;
  AC-AUTH engineered (closure complete, 0 missing); AC5 engineered.
- Synthetic fixture success only: no source, runtime, human, cost or production evidence; no grant, role, policy,
  schema object, pinned SQL or frontend byte added (F-018, F-054).
- Deviations: (0) the one full `make test` was interrupted by the coordinator's disk guard (counts above) and
  not rerun; CI runs the full suite. (1) D-DATA00F1-2 closed by composition rather than registering the D201 definitions (ADR-191 §2;
  flagged for the coordinator). (2) The full ARCH-C03 views and operational inspection are not delivered
  (D-DATA02C-3; bundle). (3) One offline pytest overlapped the mutation runner (different checkouts).
- Unverified: the rest of `tests/engine/workbench` and the review-checker, frontend-unit and browser steps
  locally (neither interrupted run reached them; no frontend or checker file changed); CI (pending at push); the PR number #81 used in two DEFERRALS `as-of` cells is assumed.

## Repair round 1 (ADR-193)

Branch: data02c-fix1 (worktree /Users/stevenvitali/Enargeia-wt/data02c), round diff base d2bd12c0 (the PR #81 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context was summarized once during the round).
Inputs: the independent review at d2bd12c0 (CHANGES REQUIRED: MAJOR-1, MAJOR-2, MINOR-1..5, surviving M08, M09, M11,
M13), the adversarial audit (findings 1-10 and its probes, inverted as tests), the coordinator's surviving mutant h11,
the repair brief and the common brief, ADR-191 and the DATA02C DEFERRALS section. Rule slips: the full DEFERRALS file,
SETUP.md and worker-context.md were read selectively (a bounded repair).

### Repair table

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| review MAJOR-1 (U1) | `references`: every closure, support and plan reference resolves in the union or as the exact artifact accepted in a readable scope by the base cut; native refs only through the owner's seam (`reference_resolver_unavailable`, D-DATA02C-5); bounded by `max_references` | test_reference_union.py (10), test_reference_resolution_pg.py (6), test_d202_oracle_cases.py case 22 | U1-references |
| review MAJOR-2 / audit 2 (U2) | the entry's own `dependency_manifest_ref` compared too | test_union_checks.py `other_entry_dependency`, test_content_acceptance_pg.py | U2-entry-dependency |
| review MINOR-1 / audit 1 / h11 (U3) | `_ended`: idle, aborted (savepoint probe), another xid, closed after a phase → `CommitOutcomeUnknown`; no false positive for a phase that only raised; `commit_change` keeps the unknown outcome on a closed connection | test_subtype_phase_integrity_pg.py (commit/rollback-then-return, aborted raised/returned, closed, savepoint-name reuse, apply commits then fails, swallowed failure, lost before any phase) | U3-h11-normal-return, U3-aborted-probe |
| audit 3 (U4) | per-transaction tuple counters over `KERNEL_TABLES` around validate, apply and then (`subtype_kernel_write`; `phase_integrity_unavailable` without `track_counts`); no shipped object | test_subtype_phase_integrity_pg.py (8 forgeries × phases, own inserts allowed, counters off) | U4-kernel-write-guard |
| audit 4, 9 (U5) | `<scope>/<name>` identities (`staging_identity_scope`, same answer held or absent, other tenant included); identical re-stage returns its ref, other body conflicts | test_staging_and_inspection_pg.py (namespace, tenancy, idempotence, conflict) | U5-namespace, U5-idempotent |
| review MINOR-2 / audit 6 (U6) | `ProducerSeal` per reserved producer, minted once in the owner module; a string never stores a reserved kind or uses a reserved name; DATA02B through its seal | test_producer_seals.py (14), test_staging_and_inspection_pg.py reserved-kind tests | U6-reserved-name |
| review MINOR-3 / audit 5 (U7) | `partition_accepted` (conflict) before any handler; the apply phase maps a racing binding to it | test_content_acceptance_pg.py (changed: was the raw `UniqueViolation`) | U7-early-accepted |
| review MINOR-4 / audits 7, 8 (U8) | the kernel's one allocation reading (`allocations`), bounded by the validator's `allocation_bounds`; `plain_copy` typed refusals (surrogate, digits, float, NUL, depth) | test_document_compositions.py (5 new), test_content_acceptance_pg.py (bounds) | U8-allocation-bound, U8-nul |
| review MINOR-5 (U9) | tests for M13, M11, M09, M08 | test_content_acceptance_pg.py (cuts differ, first row), test_union_checks.py (overlap), test_staging_and_inspection_pg.py (digest) | U9-M13-cuts, U9-M11-overlap, U9-M09-first-row, U9-M08-digest |
| audit 10 (U10) | not binding (example 10 descending); recorded in ADR-193 §9 | test_union_checks.py `test_items_within_a_category_are_a_set_not_a_key_order` | — |

Changed tests (intent kept; ADR-193 §10, flagged): the raw-`UniqueViolation` test now expects `partition_accepted`;
the allocation-reader tests call the kernel reading (`allocation_manifest`, was `allocation_shape`); staged ids carry
their scope's namespace; the deferred-break subtype breaks its own `fixture_subtype.pending` foreign key; five tests
whose phase stands for a concurrent writer or a commit-time failure call `kernel_writes_unguarded`; the fingerprint
test's `_pending` stand-in takes `allocation`. Support added: `tests.support.canonical_commits.kernel_writes_unguarded`.

Fail-before: a `git archive d2bd12c0` copy with the round's test files and test support overlaid
(/private/tmp/claude-501/s/634250339942/scratchpad/fix1-before, engine.__file__ inside it): six modules fail at
collection (test_reference_union, test_reference_resolution_pg, test_producer_seals, test_d202_oracle_cases,
test_document_compositions, test_content_acceptance_pg: the new names do not exist), and in the other eight 54 failed,
121 passed (fix1-before.txt beside it; the five `kernel_writes_unguarded` tests fail there on the missing guard
attribute, a harness shim, not a behaviour).
Mutants: 16 of 16 killed, one removal per fix (U1, U2, U3 ×2 incl. the coordinator's h11 on the normal-return path,
U4, U5 ×2, U6, U7, U8 ×2, U9 M13/M11/M09/M08, plus an M11 variant comparing first keys only), each on its own copy
of the work tree with engine.__file__ checked inside it (runner
/private/tmp/claude-501/s/634250339942/scratchpad/fix1-mutants/run.py, results results-all.json).

### Repair round 1 commands and results

| command | result |
|---|---|
| `make lint` | 0 (ruff, format, mypy 444 files, wire check, tsc/eslint/prettier, review checker inventory/map/live PASS) |
| `uv run mypy --platform linux` | 0 (444 files) |
| `pytest tests/engine/canonical_content tests/engine/canonical_commits tests/engine/native_handles tests/architecture` | 954 passed, 0 skipped |
| `pytest tests/engine/execution/test_disabled_kernel.py` | 9 passed |
| full `make test` | not run (disk hold in the brief; CI is the full-suite gate) |
| tests/engine/workbench/canonical_commits | not present |

## Repair round 2 (ADR-194)

Branch: data02c-fix2 (worktree /Users/stevenvitali/Enargeia-wt/data02c), round diff base bb69db20 (the PR #81 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker, no summarization).
Inputs: the focused re-review at bb69db20 (CHANGES REQUIRED: MAJOR-1, MINOR-A..C, NITs; surviving R04, R06, R07,
R13, R14; its probes inverted as tests), the repair brief (V1-V4), the round-1 brief, ADR-193 and the DATA02C
DEFERRALS sections. Rule slips: AGENTS.md, SETUP.md, worker-context.md and the full DEFERRALS file were read
selectively (a bounded repair; the brief's own reads were complete).

### Repair table (round 2)

| finding | fix | test (fails before the fix) | mutant |
|---|---|---|---|
| MAJOR-1 TRUNCATE (V1) | `phase_guard`: refused while this backend holds an `AccessExclusiveLock` on a kernel table (TRUNCATE direct, CASCADE or in a savepoint; DDL); a baseline taken under such a lock is `phase_integrity_unavailable` | test_subtype_phase_integrity_pg.py `test_a_phase_that_truncates_a_kernel_table_is_refused` (8), `test_a_kernel_table_already_locked_exclusively_cannot_be_guarded` | N01, N11 |
| MAJOR-1 inserts (V1) | every insert into every kernel table counted, in any scope or tenant; the artifact tables admit exactly the kernel-path inserts (`store_artifact` in an owning scope, new `accept_artifact` at the assigned commit); content `apply` uses `accept_artifact`; `schema_revision`, `artifact_head` added to `KERNEL_TABLES` | `test_an_insert_outside_the_kernels_path_is_refused` (5 forgeries × 3 phases), `test_a_phase_stores_only_in_an_owning_scope`, `test_an_artifact_is_accepted_only_in_a_post_assignment_phase_and_an_owning_scope`, `test_a_kernel_path_insert_cannot_cover_a_raw_one` (2), `test_a_phase_cannot_start_another_acceptance`, `test_a_phase_stores_and_accepts_its_own_records_only_through_the_kernel` | N02, N03 (R06), N07, N08, N09, N10, N20 |
| MAJOR-1 baseline (V1, R07) | one baseline at the kernel's first statement after dispatch (before any validator code), checked again right before the kernel's own writes and replaced only after them; every phase checked on return (validate, apply, then); a phase leaving the transaction unusable is `subtype_phase_escaped` before any query | `test_an_apply_write_is_refused_before_the_then_phase_runs`, `test_validator_code_run_between_phases_is_never_absorbed` (2) | N04 (R07), N04b, N05, N06, N12, N13, N21 |
| MINOR-A (V2) | seal registry and seals only in closures (`_seal_registry`, `stage_content`, `registration._store_attachment`, `artifacts._store_kernel_record`); no `_MINTED`/`SEAL`/`_SEAL`; `ProducerSeal()` always raises; no test borrows a seal | test_producer_seals.py `test_no_module_attribute_holds_a_seal_or_the_minted_registry`, `test_the_kernels_writer_stores_only_its_records_and_only_from_its_own_writes`, the fresh-interpreter seal test, `test_a_forged_seal_object_is_not_a_minted_seal` (R13) | N14, N15 (R13), N16 |
| MINOR-B (V3) | `plain_copy` refuses a cycle or a container on two paths while walking (the `instance_problems` tree rule) | test_document_compositions.py `test_a_cyclic_or_shared_body_is_refused_typed` (12), `test_the_copy_refuses_a_shared_container_that_the_members_would_admit` | N17 |
| MINOR-C (V4) | tests only | test_reference_union.py `test_a_support_attachment_of_the_same_generation_resolves_in_the_union` (3, R04), `test_exactly_the_admitted_number_of_references_is_resolved` (R14) | N18 (R04), N19 (R14) |
| NITs | fixed: reference-member boundary stated (references.py, ADR-194 §4); `KERNEL_TABLES` scope; R13 forged-seal branch tested (no `pragma: no cover`); `inspect_content` `ORDER BY` before `LIMIT 1`. Not fixed: a raising native seam stays untyped (noted on D-DATA02C-5); the two commit-refusal tests still switch the guard off (a subtype-owned DEFERRABLE FK would keep it on); items stay `MappingProxyType` over mutable nested values | — | — |

Changed tests (intent kept; ADR-194 §5, flagged): `test_a_phase_may_insert_its_own_records` pinned an unsafe
allowance (a raw, digest-mismatched copy of a reserved-kind record) and is replaced by the kernel-path test, the raw
copy now being a refused forgery; `test_without_write_counters_the_kernel_refuses` reads `row[1:4]`; the seal tests no
longer read `staging._SEAL`/`registration._SEAL`/`artifacts.SEAL` (`test_staging_and_inspection_pg.py`'s seal half
moved to the fresh-interpreter test); `kernel_writes_unguarded` patches `phase_guard._require_unwritten`.
Simplified during the round: the file-node comparison and a "poisoned" flag were dropped (the lock alone decides
TRUNCATE; the server counts an attempted tuple even when rolled back, so a failed kernel-path insert never covers a
raw one; both shown by tests).

Fail-before: a `git archive bb69db20` copy with the round's test files overlaid
(/private/tmp/claude-501/s/634250339942/scratchpad/fix2/base, engine.__file__ inside it; the phase test file gets a
one-line `accept_artifact = None` shim, since the name does not exist there): of the new phase-integrity tests 28
failed and 5 passed (the outbox inserts at all three phases and the flat head TRUNCATE at apply and then, which
bb69db20 already refused: retention tests for R06 and the lock); test_producer_seals.py 2 failed (no module attribute
holds a seal; the kernel's writer), 11 passed (the seal rules kept from round 1); test_document_compositions.py 13
failed (every cyclic or shared body, the cycles by the 10 s time limit). The R04/R14 tests pass there by design
(boundaries; their mutants are killed).
Mutants: 21 of 21 killed, one removal per fix, each on its own `git archive HEAD` copy with engine.__file__ checked
inside it (runner /private/tmp/claude-501/s/634250339942/scratchpad/fix2-tools/run_mutants.py and mutate.py, results
fix2/mutants-final.jsonl; N06 and N13 re-run on 3cd9c8a3): N01 lock, N02 artifact-table inserts, N03 R06 other-table
inserts, N04b R07 rebase on every phase entry, N05 apply unchecked, N06 validate unchecked, N07 store scope, N08 accept
phase, N09 store uncounted, N10 nested acceptance, N11 baseline under a lock, N12 escape before the check, N13 no rebase
after the kernel's writes, N14 seal leak, N15 R13 forged seal, N16 kernel writer, N17 cycle, N18 R04, N19 R14, N20 raw
content binding, N21 no pre-write check. An earlier batch on bb8ad330 had R07's literal form (rebase when a phase
starts) survive as equivalent; the baseline then moved before any validator code with a pre-write check, which made
it killable (N04b).

### Repair round 2 commands and results

| command | result |
|---|---|
| `make lint` | 0 (ruff, format, mypy 445 files, wire check, tsc/eslint/prettier, review checker inventory/map/live PASS) |
| `uv run mypy --platform linux` | 0 (445 files) |
| `pytest tests/engine/canonical_content tests/engine/canonical_commits tests/engine/native_handles tests/engine/execution/test_disabled_kernel.py tests/architecture` | 1011 passed, 0 skipped (fb6f7c72); the one test added after it passes |
| full `make test` | not run (disk hold in the brief; CI is the full-suite gate) |

## Repair round 3 (ADR-197)

Branch: data02c-fix3 (worktree /Users/stevenvitali/Enargeia-wt/data02c), round diff base 6a3573b9 (the PR #81 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker, no summarization).
Inputs: the narrow re-review of round 2 at 6a3573b9 (CHANGES REQUIRED: MAJOR-1, MINOR-1..4, NIT-1..5; probes P1-P9;
mutants K1-K15), the round-3 brief with the coordinator's threat-model decision, ADR-194 and the round-2 table. Rule
slips: AGENTS.md, SETUP.md, worker-context.md and the full DEFERRALS file were read selectively (a bounded repair).
HOST HOLD: no pytest and no database were run in this round (the operator's fseventsd leak; swap 1.1 GB free).

### Repair table (round 3)

| finding | fix | test (expected to fail before the fix) | mutant |
|---|---|---|---|
| threat model (brief) | the guard is a fail-closed detector among cooperating owners, not a sandbox; residuals stated in `phase_guard`, `acceptance`, ADR-197 §1, AGENTS, DEFERRALS; D-DATA02C-6 opened (database containment, F-018) | records only | — |
| MAJOR-1 locks (X1) | any kernel-table relation lock but `ROW_LOCK_MODES` is flagged at the baseline (`phase_integrity_unavailable`) and at every check (`subtype_kernel_write`) | `test_ddl_under_a_weaker_lock_than_exclusive_is_refused` (5 × validate/apply/then: P1 inheritance child with a forged B acceptance, P2 trigger, P3 index, DISABLE TRIGGER, LOCK SHARE), `test_a_kernel_table_already_locked_beyond_its_rows_cannot_be_guarded` (3) | K15 |
| MAJOR-1 definitions (X1) | one catalog fingerprint (`kernel_definitions`: `pg_inherits`, `pg_trigger` + `tgenabled` + function `pg_proc`, `pg_rewrite`, `pg_policy`, `pg_index`, `pg_class`, by `xmin`) at the baseline, compared at every check, never re-read; a child table at the baseline is unavailable | `test_a_replaced_trigger_function_is_refused_without_any_table_lock`, `test_a_kernel_table_with_a_child_table_cannot_be_guarded` | M02, M03 |
| MAJOR-1 deferred (X1) | `Guard.settle_deferred`: `SET CONSTRAINTS ALL IMMEDIATE` and a check in a rolled-back savepoint before the call returns; a failing deferred check is left to COMMIT (`commit_refused`) | `test_a_deferred_trigger_writing_a_kernel_row_is_refused_before_the_call_returns` (P4), `test_the_deferred_probe_leaves_the_callers_constraint_modes_and_pending_checks` | M04, M05 |
| MINOR-1 (X2) | `with_validator` copies the identity once; `dispatch` returns `Dispatched(validator, identity)`; the transaction reads only the copy | `test_dispatch_uses_the_identity_copied_at_installation` (offline), `test_dispatch_never_runs_a_validators_identity_property` (P7) | M10 |
| MINOR-2 (X3) | (a) a reserved kind only through the validator type its producer bound (`bind_producer_validator`; content binds `ContentValidator`), an unreserved kind only with the dispatched validator's `producer_ref` (`acceptance_producer`); (b) replay: `Guard.replaying()` (escape check) apart from the assigned `cuts`, `accept_artifact` refused | `test_a_phase_accepts_only_what_was_produced_for_its_validator` (3, P6), `test_a_replayed_phase_accepts_no_artifact` (P5), `test_a_replayed_phase_that_ends_the_transaction_is_an_unknown_outcome` (K3), `test_a_producer_binds_its_validator_type_once_and_only_with_its_seal` | M07, M08, M09, K3, M18 |
| MINOR-3 (X4) | guard state in closures (`_registry`, `Guard`); `active` returns a frozen `PhaseView`; the counting call issued once, held in the closure of `store_artifact`/`accept_artifact` | `test_the_guards_view_cannot_cover_a_raw_insert` (P9), `test_the_guards_counter_is_issued_once` | M11, K2 |
| MINOR-4 (X5) | `registration._store_attachment` only inside the native registration's own phase (slot, assigned acceptance, exact validator type, its reference) | `test_the_native_writer_stores_nothing_outside_its_registration` (P8) | M12 |
| NIT-1 | held binding at the same commit returned, at another `artifact_accepted`; content maps it to `partition_accepted` | `test_a_binding_already_held_at_the_same_commit_is_returned`, `test_a_binding_held_at_another_commit_is_a_typed_conflict` | M13 |
| NIT-2 | TRUNCATE test docstring | — | — |
| NIT-3 | `artifact_shape` for a non-tree record in `seal_artifact`/`store_artifact` | test_artifact_records.py (2) | M14 |
| NIT-4 | `plain_copy` depth bound while walking, containers kept alive, past-length sequence refused | `test_the_copy_bounds_its_walk` | M15, M16, M17 |
| NIT-5 | per-owner seal coverage restored | `test_each_owners_seal_writes_its_own_and_unreserved_kinds_only` (3) | — |

Changed tests (intent kept; ADR-197 §9, flagged): `test_dispatch_is_by_the_exact_validator_version_reference`
(`.validator is handler`); `test_the_kernels_writer_stores_only_its_records_and_only_from_its_own_writes` (a real
`guard.phase` on a connection stand-in); `test_then_inside_the_callers_transaction_shares_the_kernels_savepoint`
(committed `subtype_world`, since in-transaction DDL now locks `commit_point` beyond its rows).

Fail-before, mutants and suites: PENDING (host hold). Commands:
- fail-before: `/private/tmp/claude-501/s/634250339942/scratchpad/fix3-tools/failbefore.sh` (a `git archive 6a3573b9`
  copy with the round's test files overlaid and one import shim; engine.__file__ printed inside the copy);
- mutants: `.venv/bin/python /private/tmp/claude-501/s/634250339942/scratchpad/fix3-tools/run_mutants.py` (19 removal
  mutants including K2, K3 and K15, each on its own `git archive HEAD` copy with engine.__file__ checked; `--check`
  verified every anchor occurs exactly once at 04d6129b);
- targeted: `uv run pytest tests/engine/canonical_commits tests/engine/canonical_content tests/engine/native_handles
  tests/engine/execution/test_disabled_kernel.py tests/architecture`, then `make test`.

### Repair round 3 commands and results

| command | result |
|---|---|
| `uv run ruff check .`, `uv run ruff format --check .` | 0 |
| `uv run mypy --platform linux` | 0 (445 files) |
| `check_review.py live` | PASS (0 problems) |
| `run_mutants.py --check` | 19 of 19 anchors found once |
| pytest (any), `make test`, fail-before, mutants | NOT RUN (host hold) |

## Round-3 CI corrections (ADR-199)

Branch: data02c-fix3b (worktree /Users/stevenvitali/Enargeia-wt/data02c), base 7e1d0053 (the PR #81 head).
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker). Input: CI 51795085818 on 7e1d0053 (119 failed,
6 errors, 9546 passed); every failure and setup error in its log was read. HOST HOLD: no pytest and no database.

| failure group (CI) | root cause | fix | test |
|---|---|---|---|
| `phase_integrity_unavailable: … locked beyond its rows` at `start` (native fixtures seeded SERIALIZABLE) and at `kernel_wrote` (native registration, routes, hand-off, commit routes) | a SERIALIZABLE read's relation-level `SIReadLock` (this backend's pid) was counted as a non-row mode | `SIReadLock` added to `phase_guard.ROW_LOCK_MODES` (ADR-199 §1) | `test_a_serializable_transactions_read_locks_are_not_a_kernel_change` (new) |
| `subtype_kernel_write` at the validate check (`acceptance.py:731`) on every `commit_change` path: races, `committed_world` phase-integrity, subtype writes | the kernel's own reads between baseline and validate took `SIReadLock`s; no kernel-path insert was involved | as above | the CI cases |
| `set() == {False, True}`; `phase_integrity_unavailable` instead of `commit_refused` and the native refusals; `CommitRefusal` instead of `DivisionByZero`; route 503/400/404 cascades | refused at an earlier check by the same cause | as above | the CI cases |
| `UndefinedTable engine_p2.commit_point` (index-validate/apply/then, index-before) | probe written wrong: the table is `g2_contract.commit_point` | test corrected (ADR-199 §2) | — |
| `artifact_version` +1 (P6 × 3, P9) | probe written wrong: counts read before `single_owner_proposal` staged its allocation | proposal built before the counts (ADR-199 §3) | — |

Removal mutant (pending, host hold): S1 removes `"SIReadLock"` from `ROW_LOCK_MODES`; run
`.venv/bin/python /private/tmp/claude-501/s/634250339942/scratchpad/fix3b-tools/run_mutants.py` (a `git archive HEAD`
copy with engine.__file__ checked; expected killed by the new test and the race tests).

### Round-3 CI corrections commands and results

| command | result |
|---|---|
| `uv run ruff check engine tests`, `uv run ruff format --check engine tests` | 0 |
| `uv run mypy --platform linux` | 0 |
| build-memory validator (tree; `--range 9869cfd0..HEAD`) | see the worker close |
| pytest (any), mutant S1 | NOT RUN (host hold); CI is the run |


## Repair round 4 (ADR-200)

Branch: data02c-fix4 (worktree /Users/stevenvitali/Enargeia-wt/data02c), round diff base b530dc16 (the PR #81 head;
CI 51799219901 passed on it). Harness: claude-code/claude-opus-5-5/subagent (one fresh worker, no summarization).
Inputs: the narrow re-review of round 3 at b530dc16 (READY WITH MINORS: MINOR-1..5, NIT-A..G), ADR-197, ADR-199 and
the round-4 brief (keep it small; ADR-197 §1's threat model stands). Rule slips: SETUP.md, worker-context.md, the
manifest and the full DEFERRALS file were read selectively (a bounded repair). HOST HOLD: no pytest and no database.

### Repair table (round 4)

| finding | fix | test (expected to fail before the fix) | mutant |
|---|---|---|---|
| Z1 MINOR-3 (regression) | any deferred failure in the probe (but 40001/40P01, retried) is `commit_refused` with its cause | `test_a_deferred_failure_of_any_sqlstate_is_commit_refused` (22023, 42501, 55P03) | Z1-only-integrity |
| Z2 MINOR-2 | PostgreSQL fires nothing after the first error, so any deferred failure in the probe refuses (chosen alternative, ADR-200 §1); the counters are re-checked first | `test_a_deferred_failure_cannot_hide_a_later_kernel_writing_trigger` (Q2), `test_a_deferred_trigger_that_writes_a_kernel_row_and_then_fails_is_a_kernel_write` (D1) | Z2-failure-accepts, R8-no-recheck |
| Z3 MINOR-4, NIT-G | every relation, function, type and operator of `_SNAPSHOT`/`_DEFINITIONS`/`_HOOKS` in `pg_catalog` (operators as functions); `pg_locks` read once per snapshot (materialized CTE) | `test_the_guards_catalog_reads_cannot_be_shadowed` (temporary `pg_locks`, temporary `pg_inherits` + P1 child, `search_path` function; Q4, Q5) | Z3-unqualified-locks, Z3-unqualified-pid |
| Z4 MINOR-1 | `start` refuses `phase_integrity_unavailable` unless the kernel tables' non-internal triggers and rules are exactly `INSTALLED_HOOKS` (done: cheap and exact) | `test_a_hook_the_installation_does_not_declare_cannot_be_guarded` (foreign trigger, rule, disabled kernel trigger; Q1), `test_kernel_hooks.py` (2, offline pin to the packaged SQL) | Z4-no-hook-check |
| Z5 MINOR-5 | the native writer is bound to the registration's own `then` (`registration._writing`, entered by `_phase`); each condition tested alone | `test_each_condition_of_the_native_writer_refuses_alone` (all-hold + 11) | Z5-no-own-phase, Z5-any-slot, Z5-no-in-phase, Z5-no-cuts, Z5-any-type, Z5-any-producer |
| NIT-A | a supplied `Dispatched` re-copied with `_snapshot`; a subclass refused | `test_a_supplied_dispatched_entry_has_its_identity_copied` | A-dispatched-kept |
| NIT-E | a non-mapping `artifact` or `producer_ref` is `artifact_kind_owned` | the two shape cases of the writer test | E-artifact-shape, E-producer-shape |
| NIT-B, C, D, F | wording: catalogs named, the reflected counter, READ COMMITTED only, "beyond the row modes" (docstring, ADR-200 §5) | — | — |
| G1 (probe) | — | `grant` case of `DEFINITION_CHANGES` (× validate/apply/then) | — |

Changed test (intent kept; ADR-200 §4, flagged): `test_a_replaced_trigger_function_is_refused_without_any_table_lock`
now replaces the installation's own trigger function with its own definition instead of committing a foreign trigger
first (which the baseline now refuses); the expected `subtype_kernel_write` is unchanged.

Fail-before, mutants and suites: PENDING (host hold). Commands:
- fail-before: `/private/tmp/claude-501/s/634250339942/scratchpad/fix4-tools/failbefore.sh` (a `git archive b530dc16`
  copy with the round's four test files overlaid; engine.__file__ printed inside the copy);
- mutants: `.venv/bin/python /private/tmp/claude-501/s/634250339942/scratchpad/fix4-tools/run_mutants.py` (15
  removal mutants on their own `git archive HEAD` copies through fix3-tools/mutate.py; `--check` found every anchor
  exactly once at a66128d0);
- targeted: `uv run pytest tests/engine/canonical_commits tests/engine/canonical_content tests/engine/native_handles
  tests/engine/native_acceptance tests/engine/workbench/commits`, then `make test`.

### Repair round 4 commands and results

| command | result |
|---|---|
| `uv run ruff check engine tests`, `uv run ruff format --check engine tests` | 0 (1004 files formatted) |
| `uv run mypy --platform linux engine tests/support` | 0 (444 files) |
| `run_mutants.py --check` | 15 of 15 anchors found once |
| build-memory validator (tree; `--range 9869cfd0..HEAD`) | see the worker close |
| pytest (any), `make test`, fail-before, mutants | NOT RUN (host hold); CI is the first run |

### Coordinator verification, rounds 3 and 4 (2026-12-25T16:29:20Z)

Local checks ran on a guarded serial runner, with the factory poller's agreement under the host hold:
- one pytest at a time;
- one throwaway PostGIS container per job (`--memory 1g`, removed after it);
- a watchdog stopping a job on a pytest-tree RSS above 2 GiB (1 GiB for bound-removing mutants), swap rising more
  than 1.5 GiB, free disk below 12 GiB, or a hard wall clock.

| check | result |
|---|---|
| removal mutants, round 3 (19, K15 re-pointed as K15b at the round-4 `ROW_LOCK_MODES`), round-3 CI fix (S1), round 4 (15) | 35 of 35 killed. M15 (walk depth bound removed) was killed by runaway at the RSS trip, as expected. One mutant (Z3-unqualified-pid) first ran with a `-k` that matched no test; it was rerun with a matching selector and killed. The runner now reports pytest exit 5 as `NO TESTS RAN`. |
| fail-before round 3 (`git archive 6a3573b9` plus round-3 tests) | 53 failed, 7 passed. `test_the_copy_bounds_its_walk` was **deselected**: on the old code it builds an endless structure and reached 2.67 GiB (watchdog trip), so it was not run on the old code. M15 and CI on the fixed code cover it. |
| fail-before round 4 (`git archive b530dc16` plus round-4 tests) | 24 failed, 7 passed. The worker predicted some passing cases (Q5 temporary pg_inherits, the new G1 probe). |
| per-job footprint | pytest tree at most 125 MiB, PostGIS at most 125 MiB, 3–55 s |

Finding: `test_the_copy_bounds_its_walk` has a 10 s time limit but no memory limit. A regression would exhaust memory
before the time limit (F-057).
