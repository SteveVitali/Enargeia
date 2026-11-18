# REPAIR01C — DATA00F0 validator and adapter boundary repairs (E1)

Implements `docs/tickets/113b_REPAIR01C__data00f0-validator-and-adapter-boundary-repairs.md` (chain row 113b; the current text is the 2026-11-18 Phase-4 revision). Stacked on `stevenvitali/enargeia-v09-repair01b`. mergePolicy OPERATOR: do not merge automatically.

## Summary

The composed fixture-schema validator and the C202 adapter now report their boundary inputs. Before this change they crashed, hung or silently kept one of two records:
- lone surrogates, cycles and over-deep values are refused as non-JSON;
- `f0_registry()`/`f0_validator()` are built once under a lock;
- repeated, unassigned and member-reordered records are reported;
- every listed problem-reporting branch has a test that kills its mutant.

Canonical bytes, the companions, every registered body, `C202_ASSIGNMENTS` and every pinned row digest are unchanged.

## What changed

- `engine/data/data00f0/validator.py`: one iterative structural walk serves `instance_problems` and `json_instance`. It refuses surrogate code points in values and member names, cycles (by on-path identity) and nesting deeper than `cjson.MAX_NESTING_DEPTH`, before any keyword. `f0_validator()` is built under a lock, with module-private `_reset_for_tests()`.
- `engine/data/data00f0/registry.py`: `f0_registry()` is built under a lock (the `j0_registry()` pattern), with `_reset_for_tests()`.
- `engine/data/data00f0/member_order.py` (new): `C202_MEMBER_ORDER` maps each case selector to a SHA-256 over the line-feed-joined member pointers of the row, in document order, from the committed bytes. It uses no serializer and is a separate mapping.
- `engine/data/data00f0/adapter.py`: reports a repeated artifact record pointer, an artifact record no pinned assignment names, and a pinned original row whose members are in another order.
- `tests/engine/data/data00f0/test_e1_repairs.py` (new, 28 tests).
- Records:
  - ADR-026 and the regenerated ADR index;
  - `AGENTS.md` (DATA00F0 paragraph: "only fixture-schema validator"; FUND04's closed validator named);
  - dated note in `docs/build/runs/DATA00F0.md` (code heads; mutation claim);
  - D-DATA00J0-2 re-verified and flipped to DONE.

## Design decisions (ADR-026)

- **Non-JSON input is refused first.** Lone surrogates, cycles and nesting beyond 128 containers raise `InstanceError` before any keyword runs, so the instance contract of ADR-019 holds. This was preferred to catching engine exceptions.
- **The order pin covers the whole case row.** It covers the metadata members and the whole body, so it includes the body sequence. It applies only to the pinned original value; any other value is already reported.
- **Repeated record pointers are reported.** A repeated pointer fails the report, though the first record is still evaluated.

## Verification

- `make test`: 1519 passed (PostgreSQL 18.6 via Docker, none skipped).
- `make lint`: clean in a clean detached worktree.
- Fail-before: 17 regression tests fail or hang (under timeout guards) on the pre-repair tree. The 7 characterization tests pass there.
- Mutation pass: 50 mutants (42 listed branches plus 8 further checks). All are killed and there are no equivalents. The four first-pass survivors got killing tests.
- Differential: 1266 instances over the six shared F2 definitions. FUND04 is never more permissive. Its 62 extra rejections are all `format: date-time`.
- Validator: tree and history checks, 0 violations.
- Hosted CI: `ci: pass #21@99e5871 (check 44233063130) · stack: #20 pass` (code head; the closeout commit is re-read after push).
- Independent review: not run in-ticket. Devin CLI cannot spawn a nested subagent (F-027), so the coordinator runs it after close. The self-review followed the on-disk fallback discipline.

## Requirement IDs

None owned or re-bound. DATA00F0 owns none either.

## Acceptance criteria → evidence

| AC | layer (required → achieved) | status | evidence |
|---|---|---|---|
| AC1 surrogates and cycles are reported via `validate` and `run_c202_adapter` | engineered + fixture → same | met | `test_a_lone_surrogate_*` (3), `test_the_adapter_reports_a_surrogate_forged_body`, `test_a_cyclic_instance_is_reported_and_terminates[0-2]`, `test_json_instance_refuses_cycles_*`, `test_the_adapter_reports_a_cyclic_forged_body` |
| AC2 single construction | engineered → engineered | met | `test_f0_registry_and_validator_are_built_once_on_concurrent_first_access` (subprocess, 8 threads), `test_reset_for_tests_forgets_only_the_cached_objects` |
| AC3 forgeries reported; 83 originals unchanged | engineered + fixture → same | met | `test_a_repeated_artifact_record_pointer_is_reported`, `test_an_unassigned_artifact_record_is_reported`, `test_a_member_reordered_{body,row}_is_reported`, `test_a_nested_member_reorder_of_an_artifact_is_reported`, `test_the_order_pins_are_the_committed_document_order` |
| AC4 5(a)–(c) and mutation | engineered → engineered | met | `test_meta_schema_problems_names_a_meta_invalid_body`, `test_the_construction_walker_finds_nested_keywords`, `test_seam_view_neg_fails_at_its_exact_keyword`; mutation table in `runs/REPAIR01C.md` |
| AC5 statements and differential | engineered → engineered | met | AGENTS.md; `test_fund04_is_never_more_permissive_than_f0_validator` |
| AC6 records; no forbidden paths touched | engineered → engineered | met | ADR-026, DATA00F0 note; diff touches no `docs/design/`, canonical, packets, `sem00f`, `engine/foundation` |
| AC7 consumers and full suite | fixture → fixture | met | importer list in run ledger; `make test` 1519 passed |
| AC-DISABLED | fixture → fixture | met | library and test entrypoints only |
| AC-LAYERS | agentic | met | structural and fixture only; D-SEM00F-2 unchanged |

Changed existing assertions: none. Consumer changes: none. Deferrals: D-DATA00J0-2 flipped to DONE; none opened. Everything is structural only: no runtime eligibility, source truth or authorization.
