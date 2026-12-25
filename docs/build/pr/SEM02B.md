PR-Identity: SEM02B

# SEM02B — Closed IR compiler and complete logical emission ABI

Implements docs/tickets/138_SEM02B__closed-ir-compiler-and-complete-logical-emission-abi.md (chain row 138),
including the coordinator dispatch note at 2db638b1. Decision: ADR-203.

Requirements: REQ-NORM-0001, REQ-P2-ELE-0002, REQ-P2-SEM-0003.

Acceptance layers:

- AC1 and AC2 are fixture-verified.
- AC-UI is staging-verified, and is met only at direct HTTP. The mounted panel does not fit the bundle: it
  measured +200 gzip bytes against 6 bytes left (F-054). The mounted leg is D-SEM02B-5.
- AC-AUTH is engineered. The packet's closure is complete, and every body is read through its landed owner.

## What changes

- New library `engine.semantic_programs` (`-> semantic_proposals, interpreter, semantic_rules, schemas,
  codec`). It is the one closed IR compiler and IR registry:
  - `EmissionRuleRegistry`: C202 `EmissionRule` versions. It is the mapping owner's `EmissionRules` seam
    (D-SEM01C-2 PARTIAL).
  - `DependencyManifests`: pinned manifests that are closed and acyclic, with each `(kind, id)` once and no
    program, compile or activation entry.
  - `walk_closure`: the exact transitive closure. Every reached ref must be an exact entry that its parent
    states. The walk is bounded and never truncated.
  - `Compiler.prepare` checks:
    - the current compilable proposal head;
    - the exact registry;
    - the pinned compiler targets (a seam);
    - bodies judged by their owners, with leaves pinned;
    - approved joins;
    - the IR, bound by the one interpreter;
    - determinism over the closure.
  - `SemanticPrograms`: an immutable `interpreted_ir_v1` program and its `CompileRecord`, never an activation.
    It is the interpreter's `CompiledPrograms` seam and re-judges at every answer (D-RES01A-1 PARTIAL).
- New workbench owner `engine.workbench.semantic_programs`:
  - `sem_c05_6` compile over the shared protocol, with the path proposal's precondition head;
  - `sem_c05_1/2/3` reads, where stale or unknown programs are partial and omitted from the list.

  The shipped runtime connects nothing, so every route is a typed 503. No grant is added (F-018).
- The layer is registered in the dependency rules, the module map, the Django-free list and the architecture
  guide.
- Changed assertion (ADR-203 §6): the interpreter's boundary test now pins the compiler's two importer modules.

## Evidence

- Tests ran through the coordinator's guard, with targeted suites only.
  - Own suites: 71 library tests and 16 route tests pass.
  - Neighbour suites (architecture, interpreter, semantic_rules, semantic_proposals and their workbench
    owners): 1394 passed, 0 skipped.
- 19 removal mutants were each killed on an isolated copy.
- ruff, format and mypy (linux) are clean, and the review checker passes.
- CI: pending (the coordinator records it at push).
- Not run: browser tests (host hold; CI-verified).

## Deferrals

- Opened: D-SEM02B-1 to D-SEM02B-6.
- Changed to PARTIAL: D-RES01A-1 and D-SEM01C-2.
- Noted: D-SEM01C-4, D-SEM01B-6, D-DATA00F1-1 and D-SEM02A-1, -2 and -3.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
