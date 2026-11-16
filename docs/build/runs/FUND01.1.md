# Run ledger — FUND01.1 Denied physical storage primitives

- **Spec:** `docs/tickets/105_FUND01.1__denied-physical-storage-primitives.md`
- **Base:** `stevenvitali/enargeia-v09` @ `4486e0dac0a2c6df0a2a5f90efb23371abaffacd`
- **Branch:** `stevenvitali/enargeia-v09-fund01.1`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** agent-skills e981ec5 (`e981ec57d487a2c41d416672483b5a4df15b1233`)
- **Started:** 2026-11-16T17:09:16Z
- **Closed:** 2026-11-16T17:46:19Z
- **ci:** pass #3@78f62b7 (check 43921585441; check 43921572098) — read by ci-boundary.sh --pr 3 --stack on the code head; record docs/build/logs/ci-FUND01.1.json (gitignored)

## Deferrals read

Full `docs/tickets/DEFERRALS.md` read first (BM-DEFER-01). Existing rows (D-LIVE.1-1, D-READ.1-1,
D-PUB.1-1, D-GROW.1-1, D-READ.1-2, D-RUNTIME.1-1, D-MARKET.2-1) are later-activation/commercial
skeletons; none is unblocked by FUND01.1 (no dependency, no live/source/runtime act). None closed.
Opened: D-FUND01.1-1 (kind P, HUMAN-H101 rule), D-FUND01.1-2 (kind H, FUND01.2 seam).

## Requirements

Ticket deliverables (no owned requirement IDs: "Contributor only; no additional sole requirement
ownership"; `requirements-owner.json` has no nodes):

- R1 Produce the exact denied physical SQL base, original J1 lines 1-1213, as the sole base
  migration contribution; preserve every table/constraint/RLS/revoke and complete statement; not a
  complete installation, not advertised or granted to runtime callers.
- R2 Publish an immutable byte-verified base artifact and its exact original schema/constraint
  interface for FUND01.2; no duplicate installation manifest, no customer/provider/source activation.
- Foundation work (operator B3/B4 dispatch): uv Python 3.13 project + lock, package layout at the
  planned anchors, isolated PG18 harness, hosted CI incl. build-memory validator, concise AGENTS.md
  engineering section.
- Out of scope: semantic/native/query/resolution owners, any writer/witness/registry/policy/
  scheduler/budget/receipt authority, activation of source/customer/provider tables, FUND01.2 work.

## Acceptance criteria

- AC1 exact base matches pinned range + whole statement boundaries; PG base structural tests cover
  only defined tables/constraints/RLS/revokes and declared unresolved later guards (engineered and
  fixture-verified).
- AC2 base never advertises install-complete, runtime grants or readiness; a full installation
  without the tail fails closed; final functions/integrated rollback belong FUND01.2 (engineered and
  fixture-verified).
- AC3 FUND01.2 can consume the immutable base by exact identity/hash/order and type/constraint
  interface; changing bytes invalidates its assembly evidence (engineered and fixture-verified).
- AC-DISABLED only isolated test/library/migration entrypoints (fixture-verified).
- AC-LAYERS preserve full layers; record outstanding evidence with owner/trigger/claim/control
  (agentic; actual layers at their gates).
- AC-UNIVERSAL verification green; removal-sensitive tests; ids stamped; D-rows; ADRs; BUILD_INDEX +
  LEDGER; operating clauses (clock, CI read, layers, no living pins, append-only, verbatim gates,
  harness header).

## Plan

1. Toolchain: `pyproject.toml` (psycopg 3.3.8 runtime = spec candidate pin; dev pytest/ruff/mypy
   exact), `.python-version` 3.13.18, `uv.lock`, `Makefile`, `.gitignore` additions.
2. `engine/foundation/fund01_1/`: packaged byte copy of the base; `sqlsplit` (statement splitter);
   `artifact` (BASE identity, load/verify, assembly binding); `inventory` (declared vs catalog
   objects, LATER_GUARDS, fail-closed probe); `apply` (isolated fixture entrypoint).
3. `tests/conftest.py` shared PG18 harness; `tests/engine/foundation/fund01_1/` offline + PG tests.
4. CI workflow; AGENTS.md section; ADR-001 (toolchain/harness/CI), ADR-002 (artifact interface).
5. Self-review, independent fresh-context review, gap table, PR, CI read, closeout.

## Test matrix

| AC | test (tests/engine/foundation/fund01_1/ unless noted) | layer |
|---|---|---|
| AC1 bytes/range | test_artifact: packaged_bytes_match_pinned_identity, base_is_exactly_the_original_line_range, any_byte_change_is_rejected | engineered |
| AC1 statement boundary | test_artifact: base_ends_on_a_whole_statement_boundary_of_the_original, identity_checks_statement_structure_not_only_hash; test_sqlsplit (all) | engineered |
| AC1 structure | test_base_pg: catalog_realizes_exactly_the_declared_objects, every_policy_is_the_tenant_guc_predicate, original_alter_effects_are_in_place, cyclic_and_commit_foreign_keys_are_deferred, schema_catalog_holds_exactly_the_inserted_record_types | fixture-verified |
| AC1 behaviour | test_base_behavior_pg (36 cases: domains/checks, tenant RLS, null-tenant denial, typed FKs, immutable evidence, deferred job/root cycle, all 8 base trigger functions) | fixture-verified |
| AC1 later guards | test_artifact: later_guards_are_created_only_by_the_original_tail; test_base_pg: nothing_advertises_installation_or_readiness, guard_probe_reads_the_live_catalog | engineered + fixture-verified |
| AC2 | test_base_pg: no_runtime_grants_exist, unrelated_role_and_public_have_no_access, nothing_advertises_installation_or_readiness, failed_apply_leaves_nothing_after_rollback, reapplying_onto_the_base_fails_closed, apply_refuses_autocommit; test_apply_guards (major/transaction/autocommit refusals); test_artifact: identity_is_frozen_and_denied | engineered + fixture-verified |
| AC3 | test_artifact: assembly_binding_round_trips_and_detects_other_bytes, binding_never_carries_a_completion_or_grant_claim, any_byte_change_is_rejected; test_base_pg: apply_runs_every_statement_into_an_empty_database | engineered + fixture-verified |
| AC-DISABLED | test_artifact: only_library_entrypoints_are_published | fixture-verified |
| harness/CI | tests/test_harness_config.py (same image digest, make targets, SHA-pinned actions) | engineered |

## Progress

- 2026-11-16T17:09:16Z oriented: AGENTS, SETUP, worker-context + selected ACTIVE_WORK/EXECUTION_PROTOCOL sections, manifest globals, full DEFERRALS, LEDGER head/last entries, ticket, full packet (contracts, prose, SQL 1-1213, landing boundary, requirements-owner), FUND01.2 header/deliverables, H101-H105 DEFERRALS rules.
- Branch created from 4486e0da. Packet SQL == head -1213 of the original (sha 88bc676d…), original sha 45f3d52f… confirmed.
- Implemented toolchain, package, harness, tests, CI, AGENTS section, ADR-001/002, D-rows.
- Self-review Pass 1 (make lint, make test) and Pass 2 (own design sweep): fixed splitter O(n²) line counting, private helper naming, readiness-failure diagnostics.
- Independent review (fresh-context subagent, Claude Opus 5.5, effort high; given the contract and code, not the author's conclusions): verdict "close to approve". Major 1 (harness: in-transaction `SET ROLE` undone by rollback -> superuser, bypassing RLS) FIXED: role set at connection start via `-c role=`, `assert_not_superuser` in `connect()`, regression test `test_role_connections_survive_rollback_without_superuser`. Minor 2 FIXED (external DSN waits ready; CI health check over TCP). Minor 3 partly: `UV_LOCKED=1` added; push+pull_request double trigger KEPT (operator asked for both; ADR-001 records the cost). Minor 4 FIXED (effective ACLs via `acldefault`, types included; default PUBLIC USAGE on types asserted explicitly; EXECUTE checked for PUBLIC too; D-row wording corrected). Minor 5 FIXED (AC3: changed packaged bytes make a recorded binding fail, `test_changed_packaged_bytes_invalidate_a_recorded_binding`). Minor 6 FIXED (per-item cleanup with warnings; cleanup command documented). Minor 7 recorded in D-FUND01.1-2 (FUND01.2 must call the probe). Nits fixed: `%%`, no-op json round trip, NULL-key filter in `catalog_interface`, stdout+stderr logs, single load in `verify_assembly_binding`. Nits kept: exact `__all__` set (deliberate AC-DISABLED surface statement), CREATE-head counting heuristic. Reviewer disclosed it briefly created and deleted a probe test file under `tests/` (no tracked change).
- First hosted CI run failed in setup (uv 0.12.6 has no managed CPython 3.13.18 download); fixed by actions/setup-python v7.1.0 supplying the exact interpreter. A follow-up commit editing ADR-001 tripped per-commit history mode on push (landed-ADR rewrite), so the branch was squashed to one code commit 78f62b7 (force-with-lease, unmerged own branch); both push and pull_request runs then passed.
- Gap analysis: ticket re-read in full at 4.1 (2026-11-16T17:33Z). Gap found and closed: AC3 "existing type/constraint interface" had only object names -> added `catalog_interface` + two tests.

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| R1 exact base, original lines 1-1213, every statement preserved | engineered | engineered + fixture-verified | met | `engine/foundation/fund01_1/sql/j1_base_lines_0001_1213.sql`; test_artifact `test_base_is_exactly_the_original_line_range`, `test_packaged_bytes_match_pinned_identity`; test_base_pg `test_catalog_realizes_exactly_the_declared_objects` |
| R1 not advertised / not granted | engineered | fixture-verified | met | test_base_pg `test_no_runtime_grants_exist`, `test_unrelated_role_and_public_have_no_access`, `test_nothing_advertises_installation_or_readiness` |
| R2 immutable byte-verified artifact + schema/constraint interface for FUND01.2 | engineered | fixture-verified | met | `artifact.py` BASE/load_base/assembly_binding/verify_assembly_binding; `inventory.py` declared_objects/catalog_objects/catalog_interface/LATER_GUARDS; ADR-002 |
| R2 no duplicate installation manifest / no activation | engineered | engineered | met | no installer, manifest, marker, grant or role in the diff; `apply.py` docstring + test_base_pg inventory equality |
| AC1 | engineered and fixture-verified | engineered + fixture-verified (PG 18.6 disposable container; hosted CI service) | met | test_artifact (boundary, range, tamper), test_sqlsplit, test_base_pg (inventory, policies, ALTER effects, deferred FKs, schema_catalog rows, later guards absent), test_base_behavior_pg (36 cases over all 8 base trigger functions, RLS, domains, FKs, immutability, deferred cycle) |
| AC2 | engineered and fixture-verified | engineered + fixture-verified | met | grants/ACL tests; `refuse_incomplete_installation` raises with `missing == LATER_GUARDS`; `test_guard_probe_reads_the_live_catalog`; apply refusals (autocommit, non-18, bad transaction) in test_apply_guards/test_base_pg; failed apply leaves nothing after rollback; re-apply fails closed. Final functions/integrated rollback left to FUND01.2 (D-FUND01.1-2) |
| AC3 | engineered and fixture-verified | engineered + fixture-verified | met | `test_assembly_binding_round_trips_and_detects_other_bytes`, `test_changed_packaged_bytes_invalidate_a_recorded_binding`, `test_type_and_constraint_interface_snapshot`, `test_interface_snapshot_detects_a_changed_constraint`, `test_apply_runs_every_statement_into_an_empty_database` |
| AC-DISABLED | fixture-verified | fixture-verified | met | `test_only_library_entrypoints_are_published` (no scripts/entry points/`__main__`; exact library surface) |
| AC-LAYERS | agentic; actual layers at their gates | engineered + fixture-verified | met-engineered(D-FUND01.1-1) | no owned requirement ids; runtime/independent verification withheld under HUMAN-H101 rule (D-FUND01.1-1, owner/trigger/withholds/control recorded); no synthetic result claimed as runtime, human or source evidence |
| AC-UNIVERSAL verification green | engineered | locally-green; hosted CI see `ci:` | met when `ci:` reads pass | `make lint`, `make test` (96 passed) |
| AC-UNIVERSAL removal-sensitive tests | engineered | engineered | met | byte hash pins every statement; each guard has a negative test whose expected message disappears if removed; positive cases prevent always-closed passes |
| AC-UNIVERSAL ids stamped | engineered | engineered | met | PR body states "none owned" (ticket is contributor only) |
| AC-UNIVERSAL D-rows | engineered | engineered | met | D-FUND01.1-1 (P), D-FUND01.1-2 (H) |
| AC-UNIVERSAL ADRs | engineered | engineered | met | ADR-001, ADR-002, index regenerated |
| AC-UNIVERSAL BUILD_INDEX + LEDGER | engineered | engineered | met at closeout commit | `docs/build/BUILD_INDEX.md`, `docs/build/LEDGER.md` |
| Op: Clock BM-CLOCK-01 | - | - | met | every stamp from `date -u` |
| Op: CI BM-CI-01 | - | - | met at closeout | ci-boundary.sh read recorded in `ci:` |
| Op: Status BM-STATUS-01 | - | - | met | layers per row above |
| Op: Gates BM-GATE-05-09 | - | - | met | no gate answered or ticked; GATE DECISIONS untouched |
| Op: Production BM-PROD-01 | - | - | met | no production mutation; throwaway local/CI databases only |
| Op: Tests BM-TEST-01 | - | - | met | pins only frozen artifacts (original SQL, packet copy, base identity); no living-record values |
| Op: Harness BM-HARNESS-01 | - | - | met | header, PHASE LOG, BUILD_INDEX, commit trailers name claude-code/claude-opus-5-5/subagent |
| Op: History BM-HIST-01 | - | - | met | history mode over 4486e0da..HEAD exit 0 before final push |
| Op: Deferrals BM-DEFER-01 | - | - | met | full file read first; rows appended only |
| Op: Reporting BM-DIGEST-01 | - | - | met | achieved layers and owed legs stated; no unrun check claimed |
| Op: Read boundary | - | - | met | worked only in /Users/stevenvitali/Enargeia-v09-build |
| Op: Context / Extension | - | - | met | no scope extension needed |
| Op: Full tail | - | - | n-a | tail tickets not in scope |
| Out of scope respected | - | - | met | no SEM/DATA/RES behaviour, writer, witness, registry, scheduler, budget or receipt authority; no source/customer/provider activation |
| Cross-cutting invariants 1-9 | - | - | met (scope-limited) | canonical bytes unchanged; no authority granted (7); layers kept (8); all mandatory packet bodies read (9) |

## Evidence log

- Server: `SELECT version()` -> "PostgreSQL 18.6 (Debian 18.6-1.pgdg13+2) on x86_64-pc-linux-gnu, compiled by gcc (Debian 14.2.0-19) 14.2.0, 64-bit"; image `postgis/postgis:18-3.6@sha256:4a43e3c3e5d55b9208240fc71db543b79c638766280c625a425bd0a2390989c4` (index; amd64 manifest `sha256:530bb81a…5791`), run with `--platform linux/amd64` on Apple silicon.
- Bytes: `shasum -a 256` packet SQL = `88bc676d…1edf` = `head -1213` of the original; original `45f3d52f…793f`, 1853 lines; split(original) = 645 statements = 251 base + 394 tail; tail starts line 1214 with `CREATE TABLE j1_contract.schema_catalog`.
- `make lint` -> ruff check clean, ruff format clean, mypy strict "no issues found in 7 source files".
- `make test` (Docker harness) -> 96 passed in 21.48s; `docker ps --filter label=enargeia-test` empty afterwards.
- CI-equivalent path: manual container + `ENARGEIA_TEST_PG_DSN` -> all tests passed; afterwards only `postgres`, `template0/1`, `template_postgis` databases and no `fund01*` roles remained (cleanup verified). Re-run after the review fixes, started without any readiness wait (exercises `_wait_ready` on the external DSN): 96 passed in 17.70s; 0 `fund01%` databases and 0 `fund01%` roles left.
- Docker absent: `PATH=/usr/bin:/bin .venv/bin/pytest ... test_base_pg.py` -> 14 errors "PostgreSQL tests need Docker (or ENARGEIA_TEST_PG_DSN)...", exit 1 (fails loudly, no skip).
- Review regression: old harness reproduced by the reviewer (`is_superuser` on after rollback); new test `test_role_connections_survive_rollback_without_superuser` passes on the new harness.
- Live verification (5.3): the ticket is `Live stage: offline-only`; the runtime surface is the isolated database itself, driven above. No deployed/runtime environment exists or is authorized -> D-FUND01.1-1.

## Evidence report

**PR:** see `docs/build/pr/FUND01.1.md` (submitted body). **ci:** see header.

| AC | required layer | achieved | status | evidence |
|---|---|---|---|---|
| AC1 exact base + structure | engineered and fixture-verified | engineered + fixture-verified | MET | byte/range/boundary tests; PG18 inventory, policy, ALTER-effect, deferred-FK and 36 behaviour tests |
| AC2 denied, fail closed | engineered and fixture-verified | engineered + fixture-verified | MET | effective-ACL/grant tests, no markers, `refuse_incomplete_installation`, apply refusals and atomic failure |
| AC3 consumable by identity/hash/order/interface | engineered and fixture-verified | engineered + fixture-verified | MET | assembly binding tests incl. changed packaged bytes; `catalog_interface` snapshot tests |
| AC-DISABLED | fixture-verified | fixture-verified | MET | only library/isolated-test entrypoints |
| AC-LAYERS | agentic; actual layers at gates | engineered + fixture-verified | MET-ENGINEERED (D-FUND01.1-1) | runtime/independent verification withheld (HUMAN-H101) |
| universal | engineered | locally-green + hosted CI per `ci:` | MET (CI per header) | lint/test green, D-rows, ADR-001/002, ledger/index advanced |

Gap analysis: one gap after first implementation (AC3 type/constraint interface) closed with
`catalog_interface`; independent review found one major harness defect (role lost on rollback)
and five minors, fixed as listed in Progress. Deviations: none from the canonical SQL or ticket.
Deferrals opened: D-FUND01.1-1 (P), D-FUND01.1-2 (H); closed: none. Not run: any deployed
runtime, actual roles/restore, independent human verification (D-FUND01.1-1).
