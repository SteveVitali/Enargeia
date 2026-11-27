# CODEORG10A — engine.synthetic: review journey and contract cases

PR-Identity: CODEORG10A · PR #pending · base stevenvitali/enargeia-v09-codeorg09 (#48 open; main once merged) · draft

## Summary

The populated C202 review journey (`engine/semantics/sem00f`) and the C202 contract-case run (the
case harness left in `engine/data/data00f0`) move into `engine/synthetic` as `review_journey` and
`contract_cases`; both old packages are deleted, with no alias. Production may not import
`engine.synthetic` (the exception table stays empty). Behaviour is unchanged: a base-vs-head
differential over the adopted journey, 8,574 journey mutations (72 on the inline-binding paths),
645 registry resolutions, 633 reference occurrences, the 83 contract-case outcomes (real and
forged fixtures) and 13 loader refusals shows no difference. Requirement ids: B45; CODEORG10A
AC1–AC4 (no canonical REQ id changes owner).

## What changed

- `engine/synthetic/__init__.py`: realm docstring, `REALM` (the one owner of `"synthetic-fixture"`),
  no subpackage imported.
- `engine/synthetic/review_journey/`: `load_journey`/`load_journey_bytes` (formerly
  `load_fixture`/`_bytes`), `source` (C202 pin from `engine.schemas.C202`; read through
  `engine.checkout.repository_root()`; `JourneyPointerError`), `records` (formerly `registry`;
  `ArtifactSchemaAssignment`, `*_provenance` fields), `integrity` (formerly `journey`;
  `IntegrityProblem`; the inline-binding locations are key paths, no pointer parse outside the
  codec, D-CODEORG03A-2).
- `engine/synthetic/contract_cases/`: `check_contract_cases` (formerly `run_c202_adapter`),
  `CASE_ASSIGNMENTS`, `CASE_MEMBER_ORDER`, `CaseReport`/`CaseRefusal`/`CaseProblem`; `conformance`
  (formerly `adapter`, moved unchanged; its docstring states the anti-forgery invariant, APP-25),
  `assignments` (`FIXTURE_BODY_PROVENANCE`), `member_order`.
- `engine/checkout.py` docstring scoped (CODEORG10B/12A still to adopt); `engine/__init__.py`.
- Tests → `tests/engine/synthetic/{review_journey,contract_cases}/` (`test_journey` →
  `test_integrity`, `test_registry` → `test_records`, `test_adapter` → `test_conformance`), new
  `tests/engine/synthetic/test_checkout.py`; child-process imports built from module objects.
- Guards (ADR-072 §1): data00f1 `test_ownership` forbids `review_journey.__name__` (also through
  `from engine.synthetic import review_journey`); schemas `test_consumers` scans every schemas
  module recursively for any `engine.synthetic` import; schemas `test_e1_repairs` §9 is
  `review_journey_import_violations` over every former form; the journey closure guard and the
  contract-case "never imports the journey" guard are AST scans. Shared scan:
  `tests/support/imports.py`. Each target is derived from a module object, with seeded and
  vacuous-target controls.
- `tests/architecture/test_dependency_rules.py`: layer table (`engine.synthetic`), `KNOWN_EDGES`
  empty, the re-export special case removed (controls retargeted to `engine.synthetic`), the
  pending removed-edges assertion replaced by a recurrence check with seeded controls.
- Docs: architecture.md, AGENTS.md dated note, probe_support.py, ADR-089, DEFERRALS notes.

## Design decisions (ADR-089)

`REALM` in the realm package root (the contract cases must not import the loader); the inline
bindings as key paths (codec `resolve_pointer` would change the reported missing-node path);
problem texts that say `SEM00F` kept byte for byte (outputs); module names dropped from `__all__`
(three `test_public_names_exist` parametrizations go with them).

## Acceptance criteria → evidence

| AC | layer (required → achieved) | status | evidence |
|---|---|---|---|
| AC1 old packages gone; `engine/synthetic/{review_journey,contract_cases}`; `landed` PASS | engineered → engineered | met | `landed --ticket CODEORG10A` PASS (191 problems at base) |
| AC2 results and seals unchanged; guards retargeted, non-vacuous, removal-sensitive; exception table empty | fixture-verified → fixture-verified | met | differential-summary.json 15/15 equal; controls.json 31/31 decisive |
| AC3 full suites, no lost test | fixture-verified → fixture-verified (offline) | met-pending-CI | offline 2717, frontend unit 108, Chromium 31; 3214 → 3250 collected, 298 renamed, 3 dropped by design (test-id-map.json); PostgreSQL legs from hosted CI |
| AC4 verification, controls, records | engineered → engineered | met | `make lint` 0; ADR-089; architecture.md, AGENTS.md; run ledger, BUILD_INDEX, LEDGER |

Stamped: B45; CODEORG10A AC1–AC4.

Details: docs/build/runs/CODEORG10A.md#gap-table and `docs/build/reports/CODEORG10A-proof/`.

## Verification

See docs/build/runs/CODEORG10A.md#evidence-log. PostgreSQL legs: not run locally (Docker
unavailable, F-045); hosted CI at the pushed head is authoritative. No PostgreSQL harness or path
change (no `test-pg-teardown` owed).

## In-ticket review

A fresh-context read-only reviewer (spec, diff and ADR only) found one major and five minor
items; behaviour preservation confirmed (refusals, journey results, resolution, 83 outcomes,
pins). Fixed in the implementation commit: (major) the §9 guard had lost the relative-submodule
form (`from ..synthetic.review_journey import …`): marker `synthetic.review_journey` and the form
"from relative submodule" added, control `se1-relative-submodule-marker-dropped`; (minor)
`tests/support/imports.py` now treats `__import__` `fromlist` entries as submodules and any
string constant that is a dotted `engine` module name as importable (seeded cases `fromlist`,
`name-held-in-a-constant`, `relative-import-module`; controls `imports-*`); ADR-089 §2 and the
id map no longer name `contract_cases.adapter`; the three dependency-rules tests named after the
removed re-export machinery are renamed (id map). Noted, not changed: `removed_edge_recurrences`
only fires if a removed importer is re-created (sound, narrow; the synthetic rule protects the
layout); data00f1 `_imports_of` is absolute-only and its walk pinned to six files (pre-existing;
CODEORG10B moves it and may adopt `reaching`).

## Deferrals

None opened or closed. D-CODEORG03A-2: review-journey leg verified, ready to flip to DONE at the
first boundary dated after 2026-11-27. Locator notes for D-SEM00F-1/-2, D-DATA00F1-1/-4/-5 and
D-CODEORG02-1.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
