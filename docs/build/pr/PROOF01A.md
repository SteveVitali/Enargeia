PR-Identity: PROOF01A

# PROOF01A — NYC native occurrence profiles, type modules and admission boundaries

This PR implements docs/tickets/144_PROOF01A__nyc-native-occurrence-profiles-type-modules-and-admission-boundaries.md
(chain row 144), including the 2026-12-29T07:44:37Z dispatch note. The decision is ADR-234.

## Requirements

REQ-NYCPERMIT-0001, REQ-NYCPERMIT-0002, REQ-NYCPERMIT-0003, REQ-NYCPERMIT-0006, REQ-NYCPERMIT-0007,
REQ-NYCPERMIT-0008, REQ-P2-ONT-0010, REQ-P2-NYC-0001, REQ-P2-NYC-0002, REQ-P2-NYC-0003, REQ-P2-NYC-0004,
REQ-P2-NYC-0005 (each at the engineered profile contribution).

## Acceptance layers

- **AC1 engineered** at the library and direct HTTP; no panel (F-054): D-PROOF01A-1.
- **AC2 fixture-verified.** The eight pinned profile cases, the plan/row/identity/envelope/template/codebook
  positives and negatives; 10/10 removal mutants killed.
- **AC3** is met-engineered(D-PROOF01A-1). **AC4** is met-engineered(D-PROOF01A-2).

Registration never admits a source. Nothing is defaulted: every synthetic policy, plan and type reference of a
template is bound by its caller, and an unqualified row is observation-local. No runtime grant ships (F-018).

## What changes

- New library `engine/workload_profiles/` (layer `workload_profiles -> ontology, codec, checkout`): the pinned
  D203 members, registration rows, profile plans and occurrence identity, the admission guard order over owner
  receipts, the `SourceRecordHandle` envelope check, template conformance and authoring, the LandUse codebook.
- `engine.ontology.LITERAL_TYPES` gains `geometry` and `native` (never canonical literals).
- ONT-REG: the module state of a head with dependencies no longer raises (shadowed predicate).
- Guard tables, module map, architecture, AGENTS note, ADR-234, D-PROOF01A-1…6, notes on D-FUND05-1/6/7 and
  D-SEM01B-8.

## Verification

make lint 0; offline new suites 145 passed; neighbours workbench 1512, ontology and semantic/policy/execution
1122, architecture 355 passed; no PostgreSQL test added or run. CI: pending (coordinator records at push).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
