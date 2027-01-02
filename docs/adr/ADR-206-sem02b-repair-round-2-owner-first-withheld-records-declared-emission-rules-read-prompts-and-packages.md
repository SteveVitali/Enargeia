# ADR-206: SEM02B repair round 2: owner-first withheld records, declared emission rules, read prompts and packages

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** SEM02B (138), repair round 2, branch `sem02b-fix2` from the PR #83 head d3b3437c
- **Requirement ids:** unchanged from ADR-203
- **Spec:** the SEM02B contract; C202 `SemanticProgram`, `DependencyManifest`, `EmissionRule`,
  `DomainKnowledgePackage`, the review journey (`program-1`, `expected_emission/proposals/1`,
  correction instance `R1-scoped-join-output`); E201 `PromptVersion`; ADR-203; ADR-204
- **Amends:** ADR-204 §1 (the order of the proposal checks), §3 (emission rules), §2 (the closure stops
  at the prompt) and the D-SEM02B-7 wording. ADR-203 and ADR-204 stay as written.
- **Inputs:** the focused re-review of repair round 1 (verdict CHANGES REQUIRED: MAJOR 1-2, MINOR 3-4,
  nits a-d) and its probes `test_p01` and `mutant-policy-head`

## Context

The re-review found that a program whose proposal was superseded or left a compilable lifecycle still
served the proposal's content (200 `partial` with `mapping_edges`) after SEM01C withheld the record,
because `_proposal` answered `proposal_superseded`/`proposal_not_compilable` before asking the owner.
It found that ADR-204 §3's edge-cited `emission_rule_refs` contradicts the packet: the journey
`program-1` declares `emit-scoped-relation`, which no edge cites, and the journey's
`expected_emission/proposals/1` (`expected-scoped-relation`, correction `R1-scoped-join-output`) is
emitted by `program-1` under exactly that rule through `approved-join-1`. ADR-204 §3 and D-SEM02B-7
said only "which no edge or body cites", leaving the expected emission out. The non-head task-policy
reading had no test; the closure stopped at a model program's prompt and packages; leaf judgment
depended on visit order; `Closure.holds` scanned; a server-side target misconfiguration was a client
422; SEM01C's `current_use` cost had no deferral record.

## Decision

1. **The proposal's owner is asked first.** `Compiler._proposal` runs the mapping owner's
   `current_use` of the record right after it is found, before `proposal_not_exact`,
   `proposal_superseded` and `proposal_not_compilable`. A record the owner withholds is `forbidden`
   whatever version the program names and whatever its lifecycle, so the item and history answer 403,
   the list omits it with `use_not_current`, and a compile over it is 403. Every program read reaches
   the proposal only through this path (`SemanticPrograms.state` → `rejudge` → `prepare`).
2. **The manifest's emission rules are the program's (the packet's reading).** Every `EmissionRule`
   entry of the manifest is a compile root, bound by the one interpreter, counted for determinism and
   declared in `emission_rule_refs` in manifest order, as ADR-203 did and the journey `program-1`
   shows. Each one no edge cites is judged by the new SEM01C owner method
   `MappingProposals.program_emission(realm, tenant_id, ref, edges, at)`: the same `_emission` checks
   an edge's rule gets, for an edge with no supported target (a broad relation): it may abstain,
   assert only a preserved native value (`native_value_required`) under a predicate the references
   seam vouches as native (`emitted_predicate_not_native`) or emit a source-qualified native relation
   under one; its valid-extent rule and selectors hold their slots' rule kinds (`rule_wrong_kind`);
   its expressions are walked; and it never emits the target of a broad or approximate edge of the
   proposal (`narrower_target_emitted`). A failing rule is refused `invalid` at
   `/dependency_manifest_ref` with the owner's code, never dropped, so round 1's protection holds: no
   declared rule emits a narrower target as present. Model programs stay closure-reached (ADR-204 §3).
   The journey comparison is restored field for field (`emission_rule_refs` included), and
   `test_compile.py`'s first test and `test_runtime_seam.py` again expect every manifest rule
   (**restored assertions**, the round-1 departures from the packet). `ProgramsWorld.draft` declares
   every recorded emission rule by default again; `emissions=[]` declares none beyond the edges'.
   This corrects ADR-204 §3, which said an uncited rule "is ignored", and its "Alternatives" entry,
   which named the journey rule as dead. Reading, D-SEM02B-7: the compile does not require an approved
   join of the program for a program-level `emit_native_relation` (the packet's scoped relation is
   emitted through `approved-join-1`, which SEM05 binds at emission).
3. **The cited task policy version is judged as recorded.** The ADR-204 §2 reading (history sliced to
   the cited version) now has a test where the head and the cited version differ in one omission each
   way; the re-review's head-substitution mutant is killed.
4. **Prompts and packages are read.** A `PromptVersion` is read exactly through
   `TaskConfigurations.resolve` and judged by the new SEM03A method `prompt_problems` (its schemas,
   prohibitions and demonstrations resolve now: the create's own checks; `_check_prompt` uses it).
   Its `prohibition_refs` and `demonstration_refs` are E201 `Ref`s (`schema_uri`, kind, id, version,
   digest), while a C202 `DependencyManifest` entry's `requires` items are only `ArtifactRef` or
   `C201Ref`: they cannot enter the manifest, and they are judged at every compile and read instead
   (reading, D-SEM02B-7, citing C202 `#/$defs/DependencyManifest/properties/entries/items/properties/requires`
   and E201 `PromptVersion`). A `DomainKnowledgePackage` is read exactly through the task-configuration
   owner's packages seam (the knowledge package owner), unretired; its C202 citations are manifest
   entries in its `requires`, judged by their owners (ontology versions active, rules by the rule owner,
   other artifacts as pinned leaves).
5. **Leaves are judged after the walk.** `_OwnerReader.leaf` records each leaf and
   `judge_leaves()` (called by `prepare` and `draft_manifest` after the walk) judges each by one owner
   chosen from everything that reached it: a reference only task-configuration bodies (task policy,
   model program, budget) cite was judged by that owner when it read them; a root or one any other body
   also cites is an active ontology version or a pinned artifact of the rule owner. The answer no
   longer depends on visit order (nit a).
6. **`Closure.holds` is an index lookup** over the reached refs' exact keys and four-member prefixes
   (nit b), same `matches` rule.
7. **`budget_profile_unread` is server-side.** A new `RefusalKind` `misconfigured` (a configuration the
   server pinned that the compile cannot rest on) answers 503 `dependency_unavailable` with no field
   error; the reads treat it as not judgeable now (unknown, 503) and the runtime seam as `unavailable`
   (nit c).
8. **SEM01C's `current_use` cost is recorded** in a D-SEM01C-2 note (nit d).

## Consequences

Each item has a test that fails when its fix is removed (`tests/engine/semantic_programs/test_owner_judgments.py`
ADR-206 block and W3 block, two route tests); the mutant table is in the run ledger. Two landed owners gain
one public method each (SEM01C `program_emission`, SEM03A `prompt_problems`); no new owner, validator or
evaluator is added. D-SEM02B-7 is corrected by a dated note. No schema object, grant, route or panel is added.

## Alternatives considered

- **Keep edge-cited emission rules and only correct the record.** Rejected: the packet's journey declares
  and uses a program-level rule; dropping it means SEM05 cannot emit the journey's scoped relation.
- **Judge a program-level rule by the narrowing check alone.** Rejected: without an edge there is no
  vouched target, so the strictest edge case (broad) is the only safe reading.
- **Judge each leaf by a kind-to-owner table.** Rejected: `ArtifactDescriptor` is both a compiler target
  schema and a task-configuration citation; the citers, not the kind, decide.

## Revisit trigger

Revisit this decision if any of the following happens:
- the operator rules on a D-SEM02B-7 reading, or the packet changes the journey `program-1`;
- C202 lets a manifest state an E201 `Ref`, or SEM05 needs a program-level relation's join at compile;
- SEM01C or SEM03A change the emission ABI or the prompt checks.
