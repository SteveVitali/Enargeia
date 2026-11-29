# REPAIR01A — use-policy hold, entitlement and delegation repairs, and decisive-check tests

PR-Identity: REPAIR01A · PR #61 → main (FUND06 #60 merged)

## Summary

Repairs the confirmed E1 findings (unit E1-01) in the landed use-policy authority
(`engine/use_policy`, formerly FUND04) before OPS01 mounts it, and the codec pointer's array-index
grammar (F-042). A hold can no longer be routed around by recording a new resource version; an
operator can always revoke an entitlement and a revoked one never permits again; a collector or
an unappointed actor cannot widen admission through a delegation; and every decisive evaluator and
registry check the audit named has a test that its single-check mutation fails. Spec:
`docs/tickets/117a_REPAIR01A__fund04-hold-entitlement-delegation-repairs-and-decisive-check-tests.md`
(with its dated notes). The library stays disabled: `CONTROL_UNAVAILABLE` still makes every
evaluation a `PolicyGateFailure`.

## What changed

- `engine/use_policy/registry_records.py`: `SourceHold.blocks` matches every version of each named
  resource id.
- `engine/use_policy/registry.py`: `revoke_entitlement` (appointed operator, current version,
  always recordable, final); `record_entitlement` refuses `revoked=True` and any version of a
  revoked id; decision-recording delegation refused to a collector or an unappointed delegate;
  delegated collector decisions refused; no self-review; `t.at == now`; exceptions open pending
  and resolve only by a current, unexpired, effective covering decision recorded later in registry
  write order.
- `engine/use_policy/entitlement.py`: an entitlement is bounded by its supporting decisions'
  mandatory dimensions.
- `engine/use_policy/record_schemas.py`: lone surrogates refused (`SchemaError`), F-030.
- `engine/codec/json_pointer.py`: array index exactly RFC 6901 ASCII `0|[1-9][0-9]*`; over-long
  indexes out of range before `int()`; every malformed index a `PointerError` (or the caller's
  class), F-042.
- Tests (behaviour-named): `tests/engine/use_policy/test_hold_scope.py`,
  `test_entitlement_authority.py`, `test_registry_write_guards.py`,
  `test_evaluation_decisive_checks.py`, `test_record_schema_json_text.py`;
  `tests/engine/codec/test_json_pointer_indexes.py`, `tests/engine/schemas/test_ref_array_indexes.py`,
  `tests/engine/synthetic/contract_cases/test_case_selector_indexes.py`.
- Existing tests changed with intent kept (ADR-108, ADR-109, flagged): `test_evaluation.py`
  (`test_dimension_expiry_bounds_validity`, `_delegation`), `test_gate.py`
  (`test_validity_is_the_earliest_contributor`), the policy-validator differential
  (`POLICY_VALIDATOR_ONLY_ACCEPTS = {}`) and the pointer frozen-oracle differential
  (`MALFORMED_INDEX_POINTERS`).
- Records: ADR-108, ADR-109 (+ index), AGENTS dated note, architecture.md one sentence, FUND04
  run-ledger dated note, DEFERRALS (D-CODEORG03A-1 DONE; D-FUND04-6 note; D-FUND04-2 note; new
  D-REPAIR01A-3, D-REPAIR01A-4), run ledger, BUILD_INDEX, LEDGER.

## Design decisions

- ADR-108: the seven corrected readings (hold scope O2; final revocation with O1 revival; no
  decision-recording delegation to a collector O4 or unappointed actor O5; no self-review;
  dimension-bounded entitlements; covering resolution later in registry order with a pending
  first version; exact transition clock O3), all **provisional under B10** and joined to
  D-FUND04-6. Corrects ADR-009 §4 and ADR-012 §2. F-030 repaired; F-028 re-checked and routed to
  OPS03 (D-REPAIR01A-3). Test files named by behaviour, not `test_e1_*` (MET-DIFFERENTLY).
- ADR-109: RFC 6901 array-index grammar; supersedes ADR-075's accepted non-ASCII reading.
- Surfaced, not decided: open exceptions bind exact versions (D-REPAIR01A-4); personal dimensions
  do not bound entitlements (ADR-108 §5, D-FUND04-6).

## Requirement IDs

None owned or re-bound. Contributes to REQ-POL-0001, REQ-POL-0003, REQ-POL-0004 and
REQ-POL-0009 (owner FUND04) at the engineered and fixture layers; staging, live and human layers
stay with D-FUND04-1 and D-FUND04-3.

## Acceptance criteria → evidence

| AC | layer reached | status | evidence |
|---|---|---|---|
| AC1 hold scope | fixture-verified | met | test_hold_scope.py (P1 → `source_hold`); fail before |
| AC2 revocation | fixture-verified | met | test_entitlement_authority.py; fail before |
| AC3 delegation | fixture-verified | met | test_registry_write_guards.py; agent tests in test_registry.py unchanged |
| AC4 entitlement clauses | fixture-verified | met | `test_each_entitlement_clause_decides_alone` + mutants 13-23 killed |
| AC5 deliverables 5-8 | fixture-verified | met | test_registry_write_guards.py, test_entitlement_authority.py; fail before |
| AC6 mutation record | engineered | met | 65/66 killed, 1 equivalent (schema `minItems: 1`), runs/REPAIR01A.md#evidence-log |
| AC7 fail-before | engineered | met | 65 new tests fail on 345fe94f (isolated base copy) |
| AC8 consumers | fixture-verified | met | importer list + `make test` (runs/REPAIR01A.md#verification) |
| AC9 records | engineered | met | ADR-108/109; FUND04 and D-FUND04-6 notes; no canonical/packet/schema diff |
| AC-DISABLED | fixture-verified | met | no mount/handler; gate tests with `CONTROL_UNAVAILABLE` |
| AC-LAYERS | engineered/fixture | met | D-FUND04-1/-3/-4 stay OPEN; no synthetic result reported as source/runtime/human evidence |

## Verification

See `docs/build/runs/REPAIR01A.md#verification` for the commands and counts (make lint, make test
with PostgreSQL, browser suite, check_review live, build-memory tree and history). CI: pending
(the coordinator records it at push).

🤖 Generated with [Claude Code](https://claude.com/claude-code)

## Also in this PR: FUND06 post-merge follow-up (tests and records only)

FUND06 (PR #60) merged before its owed database-layer removal pass finished, so the pass lands here (commit ff26992d; `engine/` untouched). 158 single-guard mutants of `engine/execution/transactions.py` ran against the pinned PostGIS harness on isolated copies: 130 killed (18 by 15 new pg tests in `tests/engine/execution/`) and 28 equivalent with recorded reasons, with no kernel defect. Evidence: `docs/build/reports/FUND06-proof/db-removal.json` and the dated section in `docs/build/runs/FUND06.md`.


**Repair round (2026-11-29, test-only):** the surviving mutants of the second independent review (four dispatched mutations, three gaps: exception open point, first-version open default, tuple and cycle/shared walk of the record validator's JSON-text check) are now killed by new tests in `test_registry_write_guards.py` and `test_record_schema_json_text.py`; `engine/` unchanged; receipts in `docs/build/reports/REPAIR01A-proof/repair-round-mutants.json`; the pointer `~` nit is D-REPAIR01A-5.
