# ADR-203: Closed IR compiler, IR registry and the SEM-C05 program owner

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** SEM02B (138), branch `sem02b-work` from the dispatch base 2db638b1 (RES01A tip 53552e68)
- **Requirement ids:** REQ-NORM-0001, REQ-P2-ELE-0002, REQ-P2-SEM-0003. ACs: AC1 and AC2 (fixture-verified), AC-UI
  (staging-verified: met at direct HTTP; the mounted leg is D-SEM02B-5), AC-AUTH (engineered).
- **Spec:** the SEM02B contract and dispatch note; packet owner sections and interface contracts (C202
  `SemanticProgram`, `DependencyManifest`, `CompileRecord`, `EmissionRule`, `x_digest_contract`,
  `x_review_mutation_guards`; E201 `sem_c05_1/2/3/6`, `CompileRequest`). ADR-185/188/195/198.

## Context

RES01A's runtime runs programs only through `engine.interpreter.CompiledPrograms`, which refused every run
until this ticket (D-RES01A-1). SEM01C's mapping owner resolves edges' emission rules through an
`EmissionRules` seam with no owner (D-SEM01C-2). C202 defines the compiled program, its pinned dependency
manifest and compile record; E201 defines the compile command on a proposal and three program reads. The
packet's materialized closure is complete (`unresolved_interpreted_body_roots` is empty), so AC-AUTH's stop
condition does not apply.

## Decision

1. **One library package `engine.semantic_programs`**, layer `semantic_programs -> semantic_proposals,
   interpreter, semantic_rules, schemas, codec`, named by responsibility. Every C202 body is decoded by the one
   validator through the rule owner's `decode_c202`. Identities are the rule owner's `seal`/`scoped_id`
   (`logical-artifact/1`). Pointers are escaped by the codec. IR is bound by the one interpreter. It adds no
   second operator registry, selector parser, validator, evaluator or codec. In process (D-SEM02B-1).
2. **Emission rules** (`EmissionRuleRegistry`): immutable C202 `EmissionRule` versions. Every cited rule must
   be a current recorded `SemanticRule` of the tenant (`emission_rule_ref_unresolved`, stale, unavailable), and
   every expression citation is judged by `judge_citations`. `rule()` is the mapping owner's `EmissionRules`
   seam and answers exactly the named version. The act is library-only: E201 has no route (D-SEM02B-3).
3. **Manifests** (`DependencyManifests.pin`). Each `(kind, id)` appears once (`manifest_entry_repeated`). No
   entry is a program, manifest, compile, evaluation, replay, promotion or activation
   (`manifest_names_later_artifact`, per the digest contract's exclusions). Every `ArtifactRef` in `requires`
   is an exact entry (`manifest_not_closed`). C201 refs are kept by shape and never coerced. The `requires`
   graph is acyclic (`manifest_cycle`, an iterative search). Library-only (D-SEM02B-3).
4. **The compile judgment** (`Compiler.prepare`, in order):
   - the exact `CompileRequest` (four exact refs) and the exact pinned manifest (`manifest_absent`,
     `manifest_not_exact`);
   - the proposal: a `MappingProposal` (`proposal_wrong_kind`) whose exact version is its current head
     (`proposal_superseded`), whose lifecycle is `proposed` or `reviewed` (`proposal_not_compilable`, 409) and
     whose current use still holds;
   - an exact recorded operator registry version;
   - the compiler's targets through the `CompilerTargets` seam (`compiler_unknown`; D-SEM02B-2);
   - the exact transitive closure from the roots (proposal, registry, targets, every manifest `EmissionRule`,
     `ApprovedJoinContract` and `ModelProgramVersion`). Each cited ref must be an exact entry
     (`dependency_missing`, stale `dependency_substituted`) and must be stated in that entry's `requires`
     (`manifest_requires_incomplete`). The closure is bounded (`closure_too_large`, never truncated);
   - each body is read and judged current by its own owner (mapping, join, contract with head and current use,
     profile, view, rule kinds, emission). Each leaf is judged in one of three ways: a review decision through
     the one review book, an ontology version as active through the resolver, and anything else through the
     rule owner's `PinnedArtifacts` (`dependency_unpinned`);
   - the approved joins: every manifest contract approves one of the proposal's joinability proposals
     (`join_not_of_proposal`), and every one of those is approved (`join_unapproved`);
   - the edges' source expressions, their condition rules and the emitting rules' expressions are bound by
     `engine.interpreter.Interpreter` over `RecordedRules`. A refusal is `invalid` (for example
     `operator_not_bound`), so nothing is compiled that the runtime could not bind;
   - `deterministic` is false only if the closure holds a model program or a model-operator node in an
     expression-bearing body. A registry version lists model operators but uses none, so it is excluded.
   The program is then projected: `interpreted_ir_v1` only, `emission_rule_refs`, `approved_join_refs` and
   `model_program_refs` in manifest order. An unreferenced extra entry changes nothing.
5. **Recording** (`SemanticPrograms.compile`). The program and its `CompileRecord` (all seven checks,
   `passed`) are sealed under server identities. Both are validated and stored with one immutable `compile`
   history event. Compiling never reviews, activates or changes the proposal. A refused compile records
   nothing, so a failed `CompileRecord` with diagnostics is D-SEM02B-4.
6. **The runtime seam** (D-RES01A-1). `SemanticPrograms.program(realm, tenant_id, ref)` answers only the exact
   compiled program of the tenant (`program_not_compiled` absent). It first re-runs the whole compile judgment
   from the stored record and compares the projection. A changed dependency is stale; a different projection
   is stale `program_not_current`; unknown authority is unavailable. **Changed assertion:**
   `tests/engine/interpreter/test_library_boundary.py::test_nothing_in_production_imports_or_mounts_the_runtime`
   asserted no production importer. It now pins exactly `engine/semantic_programs/{compiler,programs}.py`. The
   intent is kept: no other importer, and the workbench still names no interpreter.
7. **The SEM-C05 owner** `engine.workbench.semantic_programs` (purpose `semantic programs`). The compile runs
   through `with_handler` (`sem_c05_6`). Its precondition head is the path's proposal (etag over head, events
   and review decisions), so a proposal whose use is not current is refused at the precondition. The input
   `proposal_ref.id` must equal the path id (`proposal_path_mismatch`, 422). Refusals map to 404/409/403/422/
   412/503 at the request member whose closure holds the problem.
   - Reads `sem_c05_1/2/3`: the list omits stale programs (`program_not_current`) and unknown-authority
     programs (`current_authority_unknown`). The item is `{state, document}`, with `partial` and
     `stale:<code>` when not current. History is immutable.
   - `Runtime.semantic_programs` is `None` in the shipped runtime, so every route is a typed 503. No grant
     is added (F-018).
8. **No mounted panel** (F-054). A minimal `RecordPanel` configuration for the programs family in the meaning
   module measured +200 gzip bytes (149,847 to 150,047 at level 6, esbuild as `npm run build`), plus the
   shell's purpose attribute, against 6 bytes left. AC-UI is met at direct HTTP; the mounted and staging
   legs are D-SEM02B-5. The budget is not raised.

## Consequences

The runtime runs compiled programs for the first time, each re-judged at every answer. The journey's
`program-1` and `compile-1` are reproduced from their committed manifest (fixture codec). The world compile
equals that program, apart from the proposal, the manifest, the edge scope and the joins it names, and it runs
to the same values (`test_runtime_seam.py`). The store is in process, and the production compiler targets,
pinned artifacts and references are fixtures. Re-judging re-reads the whole closure on every seam answer.

## Alternatives considered

- **Record a failed compile as a `CompileRecord`.** This was refused, because E201 returns the refusal as a
  `Problem` and there is no diagnostic writer yet (D-SEM02B-4).
- **Trust the stored program at the seam.** This was refused: it would run a program whose dependencies are
  no longer current.
- **Derive the runtime and transform library from the registry.** This was refused, because C202 keeps them as
  separate exact refs of the compiler. A seam keeps them exact.
- **Refuse unreferenced manifest entries.** This was refused, because C202 requires closure, not minimality.

## Revisit trigger

Revisit this decision if any of the following happens:
- the durable program store or the production `CompilerTargets` lands (D-SEM02B-1/-2);
- E201 adds manifest or emission-rule routes (D-SEM02B-3);
- C202 changes the program, manifest or compile-record contract.
