# PROOF01A — NYC native occurrence profiles, type modules and admission boundaries

Harness: claude-code/claude-opus-5-5/subagent
Skills: implement-spec, build-memory (validator pin per briefs/durable-tools, ADR-173)
Started: 2026-12-29T07:50:00Z (approximate: after the 07:44:37Z dispatch; the first clock read was lost to a context compaction)
Closed: 2026-12-29T08:17:11Z

## Spec / Base / Branch / Config

Spec: docs/tickets/144_PROOF01A__nyc-native-occurrence-profiles-type-modules-and-admission-boundaries.md (incl.
the 2026-12-29T07:44:37Z coordinator dispatch note) and briefs/proof01a.md.
Base: 174b4b8e (the coordinator's PROOF01A dispatch on the EVAL01B tip).
Branch: proof01a-work (worktree /Users/stevenvitali/Enargeia-wt/proof01a); PR: opened by the coordinator.
Config: full implement-spec, autonomous, without push or PR. Live stage offline-only; production mutations none.
No model is called; no network, source contact, NYC data, held data or admission.

## Inputs read

AGENTS.md (through the EVAL01B repair round 1 note), SETUP.md, worker-context.md, the MANIFEST rules and row
144, the ticket contract and its dispatch note, the complete PROOF01A packet (normative.json decoded by its own
rule: every root equals its committed source at its selector; prose.md, requirements.json,
requirements-owner.json, landing-boundary.md), the FUND05 owner (`engine.ontology`: registry, signatures,
conformance, profiles, ADR-122), the native handle owner's `source_subject`, the D201 registry tables and the
ONT-REG route owner and tests.

## Deferrals read

No row names PROOF01A or PROOF01 (searched). Read in full D-FUND05-1, -5, -6, -7 and D-SEM01B-8, and the
SEM01C/SEM02B rows on the dispatch note's owners by search. Rule slip, recorded: the DEFERRALS file was read by
header and search, not line by line.

## Requirements

REQ-NYCPERMIT-0001, -0002, -0003, -0006, -0007, -0008, REQ-P2-ONT-0010, REQ-P2-NYC-0001 … -0005: each at its
engineered profile contribution (registration and refusal), never population, query, history or admission.

## Acceptance criteria

- AC1 (engineered): MET at the library and direct HTTP. Typed interface `engine.workload_profiles`; the sole
  writer stays `OntologyRegistry` (create through its unchanged path and the ONT-REG route). Current authority:
  the admission boundary asks owner receipts in D203 order and its disabled state is the typed
  `unavailable:admission_owners_not_connected`. Co-delivered UI: not mounted (F-054), so D-PROOF01A-1.
- AC2 (fixture-verified): MET. The eight pinned `profile_cases` pass through `admission_outcome`; plan, row,
  identity, envelope, template and codebook positives and negatives through the implemented entrypoints; H2 and
  H3 registered as drafts with their dependency closure; 10/10 removal mutants killed.
- AC3 (staging-verified): NOT MET, so met-engineered(D-PROOF01A-1).
- AC4 (human, keyboard, assistive, admitted sources): open, so met-engineered(D-PROOF01A-2).
- AC5 (universal gate): see the gap table.

## Plan

New library `engine/workload_profiles/` (vocabulary, source, registry_rows, profiles, admission, source_links,
modules, codebook); two literal types in `engine.ontology`; the guard tables; tests by behaviour; ADR-234.

## Test matrix

| behaviour | test |
|---|---|
| pinned bytes, packet equality, fresh copies, number refusal, other checkout | tests/engine/workload_profiles/test_pinned_contract.py |
| registration by class and closed domains (20 refusals, shapes, no summing) | test_registry_rows.py |
| plans keep native meaning; field/type/native-type refusals; occurrence identity | test_profile_plans.py |
| guard order over owner receipts; the eight `profile_cases`; unavailable; inexact | test_admission_boundary.py |
| `SourceRecordHandle` envelope and handle types | test_source_record_links.py |
| template conformance, authoring, H2/H3 registration, literal types never canonical | test_type_modules.py |
| LandUse codes, unknown states, no broader use | test_land_use_codebook.py |
| H3 over the ONT-REG routes; template and stale dependency refused (422) | tests/engine/workbench/ontology_registry/test_nyc_type_modules.py |

## Progress

- 2026-12-29T08:00Z (approx.): code and tests committed at 85634e34 (coherent point).
- Then the mutants, ADR-234, DEFERRALS, AGENTS and architecture notes and this closeout.

## Evidence log

- `make setup` exit 0; `engine.__file__` = the worktree.
- `make lint` exit 0 (ruff, format, mypy, wire check, tsc/eslint/prettier, review checker inventory/map/live PASS).
- Offline `-m "not pg"` (one process; `pgrep -f pytest` before each run): new suites 145 passed
  (tests/engine/workload_profiles 142, the HTTP file 3); tests/engine/workbench 1512 passed, 426 deselected;
  tests/engine/{ontology,semantic_proposals,semantic_knowledge,use_policy,execution,scheduling} 1122 passed,
  545 deselected; tests/architecture 355 passed.
- No PostgreSQL test was added or run (in-process registry, D-PROOF01A-6), so no guarded run was needed.
- Fail-before: the new tests on 174b4b8e fail at collection (`engine.workload_profiles` absent); the two
  changes to existing code are shown by their mutants (literal types: H2 registration errors; shadowed `served`:
  the HTTP read raised `TypeError`).
- Removal mutants (a `git archive` copy of 85634e34 under the session scratchpad, `.venv` symlinked,
  `engine.__file__` asserted inside the copy, one pytest at a time, each copy removed after): **10/10 killed**:
  served shadow (1 failed), literal types (1 failed, 5 errors), guard order (8), exact receipt (2), refused
  identity bases (4), native-type value kind (3), cross-type identity (1), envelope target type (2), lookup
  agreement (1), entity type redeclared (1).

## Fixes and changes outside the new modules

`engine/ontology/{vocabulary,__init__}.py` (`LITERAL_TYPES` + `geometry`, `native`; exports `E201_CONTRACTS`,
`TYPE_KIND`), `engine/workbench/ontology_registry/projection.py` (the shadowed `served` predicate, ADR-234 §11),
`tests/architecture/test_dependency_rules.py`, `docs/engineering/review/module-map.json` and
`docs/engineering/architecture.md` (the new layer). No existing assertion, fixture or digest changed.

## Gap table

| gap | disposition |
|---|---|
| Mounted panel (F-054) and AC3 staging; editor literal types | D-PROOF01A-1 |
| Actual profiles, stream contracts, native schemas, catalog and meaning profiles; human legs | D-PROOF01A-2 |
| Production admission and handle seams; coverage/closure/replay/impact guards | D-PROOF01A-3 |
| LandUse relation vocabulary and profile bindings | D-PROOF01A-4 (PROOF01C) |
| Owner readings | D-PROOF01A-5 (ADR-234) |
| Durable registry rows | D-PROOF01A-6 (with D-FUND05-1) |
| H2 body over HTTP (16,340 bytes input) | D-SEM01B-8 (note) |
| PR checks | ci: pending (coordinator records at push) |
| BUILD_INDEX row 144 | added once the PR exists (BM-INDEX-01) |
| LEDGER CURRENT STATE | not edited (task instruction); PHASE LOG entry only |

## Evidence report

The pinned D203 contract decodes closed and agrees with itself; the templates register only after every
synthetic reference is bound by its caller, and registration stays a draft that admits and activates nothing.
Synthetic fixture success supplies no source, runtime, human or production evidence.
