# CODEORG11B — Synthetic test readability

PR-Identity: CODEORG11B · PR #pending → stevenvitali/enargeia-v09-codeorg11a (#51, ready, unmerged) or main if merged first

## Summary

The synthetic-fixture tests are grouped by the behaviour they check instead of the review round
that produced them. The eight round-named files under `tests/engine/synthetic/` are gone; their
tests, unchanged in body, are in behaviour-named files. Shared fakes, forged rows and builders are
`tests/engine/synthetic/support.py`, the conftests declare fixtures only with qualified names, and
the area is fixtures-only in the support-import scan, so no test module imports another or a
conftest. Duplicate helpers shared with the schema tests are one copy each in `tests/support`.
Two routed renames change engine outputs, each recorded and pinned: `CaseOutcome` /
`CaseReport.f0_validated` → `schema_validated`, and `not a sealed f0-validated build` → `not a
sealed schema-validated build`. Requirement ids: B45; CODEORG11B AC1–AC3 (no canonical REQ id
changes owner).

## What changed

- Contract cases (`tests/engine/synthetic/contract_cases/`): `test_conformance` (kept, plus the
  SEAM-VIEW-NEG keyword and unavailable-group tests), new `test_case_forgery`,
  `test_non_json_rows`, `test_member_order`, `test_pinned_assignments`, `test_report_passing`,
  `test_record_reads`. Deleted: `test_e1_repairs`, `test_repair01c_recheck`,
  `test_repair01c_second_audit`, `test_repair01c_final_recheck`.
- Corpus (`tests/engine/synthetic/corpus/`): `test_corpus` (kept), `test_a3` →
  `test_generation_inputs`, new `test_handles`, `test_corpus_seal`, `test_c202_resolution`,
  `test_reference_resolution`, `test_source_pins`, `test_record_identity`, `test_record_schemas`,
  `test_inventory`. Deleted: `test_review`, `test_recheck`, `test_second_audit`, `test_adverse`.
- Support: `tests/engine/synthetic/support.py`; `tests/engine/synthetic/conftest.py` (one
  `journey_fixture`); conftests declare fixtures only (qualified names, ADR-093 §3); the
  contract-case conftest's unused `companion`/`registry` fixtures, decoder copy and `file_bytes`
  removed; `tests/support/contract_cases.py` (`case_row`, `case_assignment`) and
  `tests/support/schemas.py::c202_entry` shared with the schema tests.
- `tests/architecture/test_support_imports.py`: `tests/engine/synthetic/` is a fixtures-only area
  (20 seeded cases); the seed naming the deleted `test_e1_repairs` names `test_case_forgery`.
- Engine (routed renames only): `engine/synthetic/contract_cases/conformance.py`
  (`schema_validated`), `engine/synthetic/corpus/generation_inputs.py` (the detail text).
- Docs: ADR-093; architecture.md update note and support row; AGENTS.md dated note; DEFERRALS
  locator notes; proof in `docs/build/reports/CODEORG11B-proof/`.

## Design decisions

ADR-093: files by behaviour (A3 is a design-contract id, so `test_a3` becomes
`test_generation_inputs`, as the module-map `create` row names); helpers shared by two files go to
support, single-file helpers stay private; one `journey_fixture` for the three areas; the two
identical `altered` fixtures become one `altered_binding`; the routed renames are recorded output
changes with explicit pins and no compatibility alias.

## Verification

- `make lint`: exit 0. Offline suite: 2759 → 2781 passed, 533 deselected. Review self-test: 356.
- `check_review.py map` PASS; `landed --ticket CODEORG11B --rev HEAD`: FAIL (19) at base, PASS.
- Collected 3292 → 3314: 174 renamed, 22 new, 0 lost (`test-id-map.json`).
- Assertions: 755 of 758 verbatim, 3 mapped by hand, 0 unmapped; distinct 628 → 635
  (`assertion-inventory.json`).
- Each of the 24 synthetic test files passes alone (`files-alone.txt`).
- Controls 22/22 on an isolated copy (`controls.json`): both renames reverted, the realm literal,
  the fixtures-only area, seeded conftest and test-module imports, and every patch target.
- Original checkout import identity: `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- Not run locally: PostgreSQL tests (Docker Desktop hung, F-045; hosted CI runs pg), frontend
  unit and Chromium (nothing frontend-facing changed), test-pg-teardown (no harness change).

## Acceptance criteria → evidence

| AC | layer | status | evidence |
|---|---|---|---|
| AC1 no round-named synthetic file, no test-to-test import, `landed` PASS | engineered | met | `landed` PASS; fixtures-only area + seeded controls |
| AC2 every assertion survives; files pass alone and in the suite | fixture-verified | met | inventory 0 unmapped; id map 0 lost; files-alone; offline suite |
| AC3 verification, controls, stamps, deferrals, ADRs, docs, closeout | engineered | met locally; CI pending | lint, suites, 22/22 controls, ADR-093, notes; PG legs and CI at the pushed head with the coordinator |

Spec: docs/tickets/115o_CODEORG11B__synthetic-test-readability.md. Run ledger:
docs/build/runs/CODEORG11B.md.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
