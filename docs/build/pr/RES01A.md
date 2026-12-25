PR-Identity: RES01A

# RES01A — Pure typed operator and interpreted-program runtime

Implements docs/tickets/137_RES01A__pure-typed-operator-and-interpreted-program-runtime.md (chain row 137),
including the coordinator dispatch note at d36a8809. Decision: ADR-195. It covers the pure runtime, its layer,
the readings of the operator contract and what it leaves to SEM02B and RES01B.

Requirements: contributor only. The original slice is RES01; REQ-P2-RES-0013 and REQ-P2-RES-0016 are
consumer-only.

Acceptance layers:

- AC1 and AC5 are engineered.
- AC2 and AC3 are fixture-verified. The runtime is internal only: nothing imports it in production, no route,
  panel, grant or schema object is added, and the compiler seam is unavailable.
- AC4 is staging-verified and is met only at the engineered layer. The mounted legs are D-RES01A-3.
- AC-AUTH is engineered. The closure test reaches all 93 selections, with 0 missing and 0 unresolved.

## What changes

- New library `engine.interpreter` (`-> semantic_rules, schemas, codec`). It is the one pure runtime of the
  D202 value algebra and of validated C202 IR:
  - five result states and seven native nonpresent states;
  - three-valued Kleene conditions, where unknown and error are never false;
  - exact decimals and rational unit conversion;
  - Gregorian dates under pinned TZif zones, where an unknown zone stays local and folds abstain;
  - pinned Unicode text normalization;
  - pinned CRS/pipeline geometry, where an unknown CRS abstains;
  - ordered native keys, codebooks and join frame semantics.
- `Interpreter` binds before it evaluates.
  - Binding uses the one schema validator, the rule owner's citation walk and judge, and an exact
    registry-version operator binding.
  - Transforms and condition rules are read current through `RecordedRules` over the one `SemanticRules`.
  - Evaluation is a bounded postorder walk with lineage, step budget and cancellation.
- `run_program` runs a compiled program through `CompiledPrograms`. That seam is unavailable until SEM02B.
  - Observations are visited in UTF-8 order and edges are gated by their condition rules.
  - Effect identities are deterministic, and an incremental run equals the full run.
- `decode_condition_parameters` and `evaluate_condition_parameters` own the D202 condition artifact.
- The layer is registered in the dependency rules, the module map, the Django-free list and the architecture
  guide. AGENTS.md has a dated note.

## Evidence

docs/build/runs/RES01A.md has the commands, the counts, the gap table and the mutant results.

- `make lint` passes, and `mypy --platform linux` reports 0 issues.
- `tests/engine/interpreter`: 131 passed.
- Owner suites (semantic_rules, codec, schemas) and architecture: 1609 passed.
- The mutant controls ran on an isolated copy: 32 of 32 were killed.
- The full `make test` was **not run locally (disk hold)**. CI runs the full suite.
- All evidence is synthetic contract-oracle fixtures. It is not source, runtime, human or production evidence.

## Deferrals

- Opened:
  - D-RES01A-1: the compiler and IR registry seam (SEM02B).
  - D-RES01A-2: the readings of the operator contract.
  - D-RES01A-3: the mounted and staging AC4 legs (RES01B, DATA08).
  - D-RES01A-4: the production zone, CRS, pipeline and Unicode tables.
- Notes, with status unchanged: D-SEM02A-4, D-SEM02A-2, D-SEM01C-4, D-SEM01B-6 (PARTIAL) and D-DATA00F1-1.

## Repair round 1 (ADR-196)

- A `BoundExpression` is sealed to the interpreter that bound it, and its authority is re-judged at every
  evaluation. One step budget covers each run, binding included.
- Binding is memoized, budgeted, cancellable and depth-bounded: 128 composed nodes, 32 citations.
- Calendar edges, long exponents and long coordinates are typed outcomes.
- Folds abstain at every time precision. Outputs and literals are bounded at 64 digits. A literal can never
  claim a native state. Underflow rounds under an explicit rounding mode.
- `run_program` honours the edge relation, mirroring SEM01C.
- Codebook, invalid-behaviour, model-closure, input-schema, date-precision, axis-order, join and dedup gaps
  are closed. `collapse` follows the packet's literal text.
- Tests that reproduce runaway faults run in a memory- and time-bounded child.
- Pending the host hold: the bounded fail-before of test_bounded_binding, the removal mutants, the
  bounded-process harness test and `make lint`. docs/build/runs/RES01A.md has the repair table and results.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
