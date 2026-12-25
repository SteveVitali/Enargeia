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

## Repair round 1 (ADR-204)

- Withheld proposal use is `forbidden` everywhere: compile 403, item/history 403, list omission
  `use_not_current`; unknown authority on item/history 503 (changed assertion).
- Task policies, model programs and budget profiles are read exactly through SEM03A's
  `TaskConfigurations` (new layer edge); `bounded_ops` needs the budget read (`budget_profile_unread`).
- Only edge-cited emission rules are bound and declared; model programs are those the closure reaches;
  uncited ones are ignored (journey `program-1` conflict recorded, D-SEM02B-7).
- The manifest states C201 refs exactly and D202 VersionRefs; leaves state nothing; role and schema_def
  name the entry's kind.
- One `CurrentnessWalk` per compile (shared with the interpreter binding); the list pages before judging;
  `PROGRAMS_PER_TENANT`.
- The CompileRequest is validated through the one validator first (422 at `/input/...`).
- Changed assertions (ADR-204 §§1, 3): `test_unknown_authority_is_never_available`, the journey
  `emission_rule_refs` exception, `test_compile.py` edge-cited emissions and the model-program determinism
  case, `test_runtime_seam.py` budget/emission bindings.
- Evidence: guarded targeted suites, 36 removal mutants on isolated copies (see the run ledger).
- Deferrals: opened D-SEM02B-7; notes on D-SEM02B-6, D-RES01A-1, D-SEM01C-2.

## Repair round 2 (ADR-206)

- The proposal's owner is asked first: a record SEM01C withholds is 403 on the program item and history
  (and omitted with `use_not_current`) even after the proposal is superseded or rejected.
- Every manifest emission rule is the program's again (journey `program-1` reproduced field for field);
  a rule no edge cites must pass SEM01C's new `program_emission` (native value, narrowing, native predicate,
  slot roles) or the compile is refused.
- Prompts are read through SEM03A (new `prompt_problems`); knowledge packages through their owner, their
  citations entering the manifest; the prompt's E201 refs stay outside it (reading, D-SEM02B-7).
- Leaves are judged after the walk by one owner; `Closure.holds` is indexed; `budget_profile_unread` is a
  server-side 503; SEM01C's `current_use` cost recorded under D-SEM01C-2.
- Restored assertions (the round-1 departures from the packet): the journey comparison, `test_compile.py`'s
  emission refs, `test_runtime_seam.py`'s emission binding.
- Evidence: guarded targeted suites and removal mutants on isolated copies (see the run ledger).
- Deferrals: notes on D-SEM02B-7, D-SEM02B-6, D-SEM01C-2.

## Repair round 3 (ADR-207)

- `draft_manifest` asks SEM01C's `current_use` first: a draft over a withheld proposal is `forbidden`.
- A program-level emission rule gets the edge's unmapped-selector check: SEM01C `program_emission` now takes
  the proposal body and refuses `selector_mapped_and_unmapped`; SEM01C's suite tests the method directly.
- A program whose target is now misconfigured is 503 `dependency_unavailable` on the item and history (the
  compile's code), omitted with `dependency_unavailable` in the list, and `unavailable` at the runtime seam;
  all tested. D-SEM01C-2 cost note extended.
- Evidence: targeted suites, guarded fail-before and 9/9 removal mutants on isolated copies (see the run ledger).
- Deferrals: notes on D-SEM02B-7, D-SEM01C-2, D-SEM02B-1.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
