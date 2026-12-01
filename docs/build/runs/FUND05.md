# FUND05 — operational ontology and type registry

Spec: docs/tickets/119_FUND05__operational-ontology-and-type-registry.md (incl. the 2026-12-01T20:41:34Z coordinator dispatch note)
Base: bc754747 (OPS01 tip 244254aa + the coordinator's FUND05 dispatch commit)
Branch: fund05-work (worktree /Users/stevenvitali/Enargeia-wt/fund05); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-ops01 while #62 is open, else main
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Skills: a135161
Started: 2026-12-01T20:44:52Z (mtime of the worktree environment `make setup` created, .venv/pyvenv.cfg; the run's first recorded action)
Closed: PENDING
ci: pending (the coordinator reads CI at push)

## Deferrals read

Read in full. Closed: D-FUND02-1 → DONE 2026-12-01 (the registry-level B2014.1 count invariance and
unsupported-consumer/type/grain/codebook cases through `engine.ontology` over the sole codec, and
the mounted ONT-REG parity/history/negative tests). Notes appended (DEFERRALS FUND05 section):
D-ADMIN01A1-1, D-ADMIN01B-1, D-ADMIN01A1-2, D-ADMIN01B-3, D-AMEND01-2, D-REPAIR01B-1,
D-CODEORG01-2, D-ADMIN01B-4 (status unchanged). New: D-FUND05-1 (durable registry store),
D-FUND05-2 (staging parity), D-FUND05-3 (real component source), D-FUND05-4 (H7/H8 hold),
D-FUND05-5 (REQ-P2-ONT-0001/0002 runtime/native/autonomy/evaluation/human legs), D-FUND05-6
(operator confirmation of the registry readings, REC.2).

## Requirements

REQ-P2-ONT-0001 (H1-H8 via explicit module mapping, D1-D8 separate, D8 a cross-domain service);
REQ-P2-ONT-0002 (each module's type/predicate/value/grain/cardinality/clock/compatibility contract;
source profiles bound to epoch/codebook intervals). Both engineered and fixture layers only; the
G-RUNTIME, G-NATIVE and G-AUTONOMY legs and the Q/C/J01 test refs stay at their gates (D-FUND05-5).

## Acceptance criteria (gap table)

(filled at close; see the Gap table section)

## Plan

1. `engine/ontology/` library (new layer, codec only): vocabulary (H1-H8 pinned to B201, D1-D8
   map from the charter's grounding column, lifecycle, literal/temporal domains), signatures
   (closed E201 `OntologyVersion` decoder, meaning checks, `logical-artifact/1` identity),
   compatibility (classification, declarations, consumers, frames), registry (guarded lifecycle),
   conformance (C202 proposals), profiles (codebook intervals). ADR-122.
2. Workbench owners on the shared command protocol: `ontology_registry` (ont_reg_1-9) and
   `inventory` (arch_c01_1-5, the operational capability GET); shared `resources.py` and
   `views/owned_routes.py` (OPS01's view migrated). Shipped runtime connects nothing. ADR-123.
3. Mounted views: `/workbench/meaning` ontology panel (families, modules, version editor,
   lifecycle commands citing served prerequisites, compatibility diff, history) and
   `/workbench/operations` inventory panel; served family table; browser server ops.
4. Layout: dependency rules, module map, architecture.md, Django-free import list, AGENTS note.

## Test matrix

| AC | tests |
|---|---|
| AC1 | tests/engine/ontology/test_horizon_families.py; browser spec "without the registry owner …" (family and application tables) |
| AC2 | test_module_versions.py (shape from the pinned definition, meaning checks); test_assertion_conformance.py (endpoint/value/grain/cardinality/clock/extension); test_compatibility.py (classification) |
| AC3 | test_module_versions.py (identity = codec logical-artifact/1; D201 vectors); test_assertion_conformance.py (exact decimals, no number cast, native vs logical refs, native evidence retained) |
| AC4 | test_registry_lifecycle.py (declared breaking change); test_compatibility.py (consumers, B2014.1 count invariance, grain frames); test_source_profiles.py |
| AC-UI | tests/engine/workbench/ontology_registry/test_registry_routes.py; tests/engine/workbench/inventory/test_capability_inventory.py; frontend/tests/browser/ontology-registry.spec.ts; frontend/tests/unit/{api/ontology,ontology/families}.test.ts |
| layout | tests/architecture/ (dependency rules, Django-free imports), check_review live/map |

## Progress

(filled at close)

## Gap table

(filled at close)

## Evidence log

(filled at close)

## Evidence report

(filled at close)
