# ADR-013: Operator rulings on installer rollback, the derived catalog row, FUND04 readings and amendments AM-01..03

- **Status:** Accepted
- **Date:** 2026-11-17
- **Ticket:** FUND04 boundary (coordinator)
- **Requirement ids:** none owned
- **Spec:** G5 §4; G3 §3; F1; D201 `/x-digest-profiles`; amendment record docs/build/planning/v09/amendments/AM-2026-11-17-operator-rulings.md

## Context
ADR-003, ADR-005, ADR-006, ADR-008 and ADR-009..012 each recorded a reading that waited on the operator.
ADRs are immutable, so the rulings are recorded here. The operator's words are LEDGER GATE DECISIONS B7–B13.

## Decision
- **Rollback (B8):** "installation and rollback" is transactional: one transaction, all or nothing, plus
  `dry_run`; no post-commit uninstall. ADR-003/005/008 readings are confirmed.
- **Derived catalog row (B11):** the FUND02.1 `D201.SourceRecordHandleV2` `schema_catalog` row
  (URI = D201-contracts.json `$id` + `#/$defs/SourceRecordHandleV2`, digest = that file's accepted SHA-256)
  is confirmed.
- **FUND04 readings (B10):** ADR-009..012 are the provisional working policy, not canonical; reassessment is
  owed (D-FUND04-6).
- **Digest prefix (B12, AM-03):** the prefix contains one line feed; ADR-007's reading is confirmed.
- **Amendments approved (B7, B9):** AM-01 (page-token guard) and AM-02 (shared-writer path and engine tenant
  RLS) are applied by inserted ticket AMEND01, which records its own ADR.

## Consequences
Later tickets rely on these readings without re-asking. D-FUND04-5 is DONE and D-FUND04-6 is open.
D-FUND02.1-2 and D-FUND03-4 stay OPEN until AMEND01 lands.

## Alternatives considered
The alternatives the operator was offered (test-only teardown, down-migrations, install-time digest
computation, a spec amendment for the catalog row, ratifying or re-reviewing the FUND04 map, amending the
JSON bytes) are recorded with each question's option text in GATE DECISIONS B7–B13.

## Revisit trigger
The operator reverses any of B7–B13; REC.2; or the first HUMAN-H102 real-source act (for B10).
