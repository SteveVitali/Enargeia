# CODEORG10B — engine.synthetic: corpus and generation inputs

PR-Identity: CODEORG10B · PR #50 → main (operator merged #49) · base stevenvitali/enargeia-v09-codeorg10a (#49, ready, unmerged; main once merged) · draft

## Summary

The shared fixture corpus and its A3 generation inputs (`engine/data/data00f1`, the last package
under `engine/data`) move into `engine/synthetic/corpus` under names that say what they are, and
`engine/data` is deleted, with no alias. Production may still not import `engine.synthetic`; the
DATA03B exception table stays empty, and the five names it may one day allow
(`prepare_generation_inputs`, `GenerationInputs`, `GenerationInputsError`,
`resolve_historical_scope_vector`, `HistoricalScopeUnavailable`) are defined at
`engine.synthetic.corpus`. Behaviour is unchanged except one recorded output text: a base-vs-head
differential over the built corpus (30 records, problems, references, the 28 pinned unresolved
occurrences), 30 mutated rebuilds, the inventory oracle, the A3 inputs (closure 71: C202 51 /
correction_registry 11 / registry_additions 9), the always-raising historical resolver, 20
refusals, the resolver and the 83 contract cases differs only in the two `EffectAllocationManifest`
reasons, which now name `schema_registry` instead of `f0_registry`. Requirement ids: B45;
CODEORG10B AC1–AC4 (no canonical REQ id changes owner).

## What changed

- `engine/synthetic/corpus/`: `specs` (formerly `corpus`; `CORPUS`, `CorpusSpec` with
  `semantic_owner_provenance`/`consumers_provenance`, `CorpusSchemaAssignment`; D201/D202 URIs
  from `engine.schemas`), `factory` (`build_corpus`, `FixtureCorpus.schema_validated`,
  `CorpusProblem`, `CORPUS_QUALIFICATION`, `corpus_inventory_problems` over
  `engine.schemas.inventory_diff`, `Report` callable type; docstring opens with the seal
  invariant), `references` (formerly `resolution`; docstring names the review journey),
  `sources` (`CorpusSourceError`, `CorpusPointerError`, `LoadedSource`; reads through
  `engine.checkout.repository_root()`), `generation_inputs` (formerly `a3`). The root declares
  `__all__` and exports no module names.
- `engine/data/` deleted; `engine/__init__.py`, `engine/checkout.py` and `engine/synthetic/__init__.py`
  docstrings updated.
- Tests: `tests/engine/data/data00f1/` → `tests/engine/synthetic/corpus/` (same file and test
  names); the ownership guard rewritten on `tests/support/imports.reaching` (every module, walked
  recursively; targets from module objects; seeded controls for absolute, relative, nested,
  `import_module`, `__import__` `fromlist` and constant-name forms); a pinned test for the renamed
  reason text; `tests/engine/synthetic/test_checkout.py` gains the corpus and generation-input
  cases; the dependency-rules, codec sole-owner and JSON-pointer tests follow the new paths.
- Docs: ADR-090 (+ index), architecture.md (update note, current layout, navigation),
  AGENTS.md dated note, probe_support.py (two corpus probes), DEFERRALS locator notes,
  docs/build/reports/CODEORG10B-proof/.

## Design decisions (ADR-090)

- One deliberate output change (the `_UNREGISTERED` reason text); every other problem, oracle and
  refusal text is kept byte-equal, including those that name plan items.
- `require_fixture` stays a corpus function (sharing it would change its refusal class).
- `CaseOutcome`/`CaseReport.f0_validated` (contract cases, out of scope) and the baseline probe
  labels are not renamed; routed to the coordinator.
- An unreadable A3 binding still raises `CorpusSourceError('source-path')` (unchanged behaviour).

## Verification

| AC | Layer (required → achieved) | Status | Evidence |
|---|---|---|---|
| AC1 | engineered → engineered | met | `check_review.py landed --ticket CODEORG10B` PASS (FAIL 207 at base); `map`/`live` PASS |
| AC2 | fixture-verified → fixture-verified | met | differential-summary.json (18 sections, only the 2 intended notes differ); controls 28/28 decisive; exception table empty |
| AC3 | fixture-verified → fixture-verified (offline) | met, pg pending hosted CI | offline 2738 passed / 533 deselected; review self-test 356; frontend unit 108; Chromium 31; 3250 → 3271 collected, 139 renamed, 21 added, 0 lost |
| AC4 | engineered → engineered | met | `make lint` 0; ADR-090; docs and records; dates from `date -u` |

- Wheel probe outside the checkout: support modes equal to base (corpus checkout-only).
- Original checkout: `engine.__file__` is /Users/stevenvitali/Enargeia/engine/__init__.py.
- PostgreSQL legs not run locally (Docker unavailable, F-045); no PG harness or path change, so
  `make test-pg-teardown` is not owed. CI: pending (the coordinator reads it at the pushed head).

## Review

A fresh-context read-only reviewer (contract, diff and proof only) confirmed behaviour
preservation (seal and `passed`, `EXPECTED_UNRESOLVED`, every problem string, constants, read
paths, no import-time I/O, `inventory_diff` equivalence) and found no major code issue; its one
major item (ADR-090 missing) was a timing artefact: the ADR was written after its snapshot.
Fixed before commit: the shared scan resolves `import_module("..x", __package__/__name__)`
(seeded cases, control `imports-dunder-package-unresolved`); a test asserts the five exception
names are public names of the corpus (control `dep-exception-name-renamed-in-corpus`);
`test_checkout` uses `generation_inputs.A3_BINDING`; the corpus conftest uses `REALM`; the
ownership docstring points to the codec guard. Recorded in ADR-090, not changed: the
`not a sealed f0-validated build` detail (§4), the contract cases' `f0_validated` (§14, routed),
`CorpusSourceError` escaping the generation inputs (§7, pre-existing, routed to DATA03B), the two
journey Protocols.

## Deferrals

None opened or closed. Locator notes for D-DATA00F1-1..6.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
