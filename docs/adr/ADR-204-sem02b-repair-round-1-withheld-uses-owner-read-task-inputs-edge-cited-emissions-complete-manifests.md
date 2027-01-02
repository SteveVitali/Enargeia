# ADR-204: SEM02B repair round 1: withheld uses, owner-read task inputs, edge-cited emissions and complete manifests

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** SEM02B (138), repair round 1, branch `sem02b-fix1` from the PR #83 head 3fb34bac
- **Requirement ids:** unchanged from ADR-203
- **Spec:** the SEM02B contract; C202 `SemanticProgram`, `DependencyManifest`, `CompileRecord`, `EmissionRule`;
  E201 `CompileRequest`, `Wire_sem_c05_2`; ADR-203; SEM03A (ADR-170 family) `TaskConfigurations`
- **Amends:** ADR-203 §3 (task inputs), §4 (emission and model refs, the "unreferenced extra entry changes
  nothing" sentence), §5 (manifest completeness) and §7 (reads). ADR-203 stays as written.
- **Inputs:** the independent review (MAJOR-1, MAJOR-2, MINOR-2..4, mutants M7/M8/M10), the audit (F1-F7,
  mutants M1/M3/M5/M6/M9/M10/M11) and the coordinator's mutant survivors p1, p3, p4, e1

## Context

The review found that a proposal use its owner withholds (SEM01C `forbidden`) was answered as a 412
staleness and that program reads kept serving the proposal-derived content. Task policies, model programs and
budget profiles were judged only as pinned leaves, never read through their owner. Every manifest emission
rule and model program entered the program, cited or not. The manifest could omit the C201 citations and D202
VersionRefs of a body. Each rule judgment walked its own closure, so a compile and a list read were
super-linear. The CompileRequest was not schema-validated. Several checks had no test that fails without them.

## Decision

1. **A withheld use is forbidden, everywhere.** The compiler keeps `forbidden` (and `unavailable`) from the
   proposal owner; every other proposal refusal is `stale`. A compile over a withheld use answers 403. The
   program owner's `ProgramState.withheld` names the owner's code; the item and history reads answer 403 and
   the list omits the program with `use_not_current`. Unknown current authority on the item and history is
   503 `current_authority_unknown` (it was a partial item; **changed assertion**:
   `test_program_routes.py::test_unknown_authority_is_never_available`). A superseded proposal stays a stale
   program (`partial`).
2. **Task inputs through their sole owner.** `TaskPolicyVersion`, `ModelProgramVersion` and `BudgetProfile`
   are resolved exactly through `engine.task_configuration.TaskConfigurations` (new edge
   `semantic_programs -> task_configuration`): a budget by `budget` (decoded, logical-artifact/1 digest
   verified, unexpired), a model program by `resolve` + `availability` (unknown authority is 503, otherwise
   not available is stale), a task policy by `resolve` + `policy_omissions`. The packet does not say how a
   non-head policy version is judged; the compiler judges the cited version as if it were the head (the
   history sliced to it; reading, D-SEM02B-7). Their bodies are read, so their own citations enter the
   closure and the manifest; those citations are judged by that owner and need no pin. A body-less or
   unrecorded model program is `dependency_unresolved`. `bounded_ops` is claimed only when the compiler's
   budget profile was read (`budget_profile_unread`, `invalid`). The route world's budget is re-sealed by the
   configuration owner's `seal` (journey body, `expires_at` far): the journey budget is fixture-codec and
   expired, so it cannot be the owner's.
3. **Only cited emission rules and reached model programs.** `emission_rule_refs` are the manifest's
   EmissionRule entries an edge cites (manifest order); only they are bound, and each passes the
   emission-ABI checks over the exact registry (`literal` is refused `operator_not_bound`).
   `model_program_refs` are the ModelProgramVersion entries the closure reaches. An uncited emission rule or
   unreached model program in the manifest is ignored: never read, bound, declared, and it never decides
   `deterministic`. This corrects ADR-203 §4: an unreferenced extra entry changes the manifest digest only;
   it is not in the program. Packet conflict: the journey `program-1` lists `emit-scoped-relation`, which no
   edge or body cites; the conformance test now asserts that and compares the rest (**changed assertion**:
   `test_journey_conformance.py`, `emission_rule_refs` excepted; `test_compile.py` first test now expects
   edge-cited refs; `test_runtime_seam.py` binds the budget and edge-cited emissions). D-SEM02B-7.
4. **The manifest states the whole closure.** A body's C201 `Ref`s must equal its entry's C201 `requires`
   exactly (missing `manifest_requires_incomplete`, extra or fabricated `manifest_requires_not_cited`).
   D202 VersionRefs (`{kind,id,version,digest}`) are cited refs: walked, located on four members and stated
   in `requires`; a drafted entry gives a VersionRef `schema_version` "1", because C202 has no VersionRef
   entry form (reading, D-SEM02B-7). A leaf entry has empty `requires` (`manifest_leaf_requires`). An entry's
   `role` is `dependency` or its kind's own role (`KIND_ROLES`), and an unknown kind takes no kind-specific
   role (`manifest_role_mismatch`); the last segment of `schema_def` names the entry's kind when either is a
   known kind (`manifest_schema_def_mismatch`). Review decisions are read as the review book's exact bodies,
   so their citations are in the closure.
5. **Bounded work.** One `CurrentnessWalk` serves every rule judgment of a compile: the compiler's rule
   bodies, emission checks and the interpreter binding (`RecordedRules(..., walk=)`, a RES01A owner change;
   `rejudge` keeps its own walk). The list pages before it judges and judges only the page. A tenant holds at
   most `PROGRAMS_PER_TENANT` (1,024) programs (`conflict program_limit_reached`). SEM01C's own
   `current_use` cost is not memoized here. The ladder probe runs under `tests.support.bounded_process.bounded`.
6. **The request is schema-validated first.** E201 is not a registered schema document, so the closed member
   set is checked by shape and each member through `schema_validator()` as a C202 ArtifactRef; a refusal is
   422 `compile_request_shape` at `/input/<member>/<field>` (`/input` for a missing member).

## Consequences

Every item has a test that fails when its fix is removed (`tests/engine/semantic_programs/test_owner_judgments.py`,
three route tests). The mutant table is in the run ledger. D-SEM02B-6 is narrowed and D-SEM02B-7 records the
readings; D-RES01A-1 and D-SEM01C-2 get notes. No schema object, grant, route or panel is added.

## Alternatives considered

- **Refuse an uncited emission rule or model program.** Rejected for this round: the journey `program-1` lists
  `emit-scoped-relation`, which nothing cites, so a refusal would reject the packet's own example. Ignoring it
  keeps it out of the program and out of determinism; the operator may choose refusal (D-SEM02B-7).
- **Judge only the task policy head.** Rejected: a manifest pins an exact version, and judging the head would
  answer for a version the program does not cite.
- **Keep each rule judgment's own walk.** Rejected: a ladder of rules each citing two below makes a compile
  and every seam answer exponential in depth.

## Revisit trigger

Revisit this decision if any of the following happens:
- the operator rules on a D-SEM02B-7 reading, or the packet corrects the journey `program-1`;
- SEM03A changes how a non-head policy version or a budget profile is judged;
- C202 adds a VersionRef manifest entry form or changes the manifest's `role`/`schema_def` vocabulary.
