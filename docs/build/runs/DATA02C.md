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
