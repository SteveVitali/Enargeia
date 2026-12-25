# ADR-195: Pure typed operator and interpreted-program runtime

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** RES01A (137), branch `res01a-work` from the dispatch base d36a8809 (DATA02C tip bb69db20)
- **Requirement ids:** consumer-only REQ-P2-RES-0013 and REQ-P2-RES-0016 (original slice RES01). The packet's
  `requirements-owner.json` has no roots. The ACs are AC1 and AC5 (engineered), AC2 and AC3 (fixture-verified),
  AC4 (staging-verified: met at the engineered layer, mounted legs D-RES01A-3) and AC-AUTH.
- **Inputs:** the RES01A contract and its dispatch note, and the packet's owner sections (§0, §8, §20, §10.3,
  §12.1, §12.2; 09 §3, §4.1, §4.2, §4.4, §4.5). From D202: `ValueResult`, `Diagnostic`, `ExecutionLimits`,
  `ConditionParameters`, the operator cases, oracle rules, scenarios R04/R09/R28 and schema examples 0-2. From
  C202: `IRExpression`, `ConditionExpression`, `TransformRule` with `Parameter_*`, `SemanticProgram`,
  `MappingEdge`, `NativeSubjectBinding`, `OperatorRegistryVersion`. From C201: `F2_NativeCell`. ADR-185/186/187
  (the one rule registry, its currentness and bounds).

## Context

RES01A owns the pure operator semantics and the interpreted-IR runtime that later executors call. D202 owns
each operator's behaviour. SEM02A (`engine.semantic_rules`) owns the operator registry versions, transforms,
condition rules, the selector grammar and the expression bounds. The C202 compiler and IR registry (SEM02B,
ticket 138) does not exist yet. The packet's materialized closure is complete: 93 selections, all reached,
none missing, every source at its registered original digest. No route, panel, grant or schema object is in
scope.

## Decision

1. **One library package `engine.interpreter`, layer `interpreter -> semantic_rules, schemas, codec`.** It is
   named by responsibility. Nothing in production imports it and nothing is mounted (AC3: no capability is
   advertised). It holds no registry, compiler, selector parser or validator of its own. Expressions, programs,
   frames, condition parameter literals and rendered results are checked by the one schema validator. The
   rule owner's `value_citations` walk checks the expression bounds, selectors and the handle rule, and its
   `judge_citations` judges every citation. Operators, transforms and condition rules are read through the
   `RuleSource` seam. Its implementation, `RecordedRules`, resolves each one exactly in the one `SemanticRules`
   registry and judges it current at the read: a record that does not resolve is `absent`, one that is no
   longer current is `stale`, and unknown authority is `unavailable`.
2. **Bind, then evaluate.** `Interpreter.bind` finishes binding the whole expression before evaluating any of
   it. Every operator must be bound by the evaluation's exact registry version. Every transform must be of its
   operator, and its `operator_contract_ref` must be the contract that version binds. The node must restate the
   transform's meaning (invalid and unknown behaviour, precision, zone basis, units and basis). Grammars, zones,
   Unicode tables, CRSs and pipelines are bound from `PinnedInputs`. An unpinned zone, Unicode version, CRS or
   pipeline is `unavailable`. A precision or output scale above `MAX_NUMBER_DIGITS` is refused. Evaluation is a
   bounded postorder walk: each node runs once, and its result carries input refs, selectors, its operator's
   implementation `VersionRef` and diagnostics. `StepBudget` bounds the nodes and observations. Cancellation is
   checked before every step. A refusal returns nothing.
3. **Value algebra.** The result types are the five D202 states plus a native-subject handle. The handle is
   never rendered. Unary transforms see present values only: nonpresent, failed and conflicting inputs pass
   through unchanged, and a `null_literal` input is `unknown`. `value_result_problems` checks the D202
   semantics that the schema alone does not. Oracle rule 5 applies: a schema pass is not a semantic pass.
4. **Conditions are three-valued.** Kleene logic with `error`: an error yields to a determining false (AND) or
   true (OR) and otherwise outranks unknown. `case` evaluates its condition once. Unknown and error abstain and
   run neither branch. Every consulted operand enters the lineage, with no short-circuit underreporting. The
   D202 `ConditionParameters` artifact is decoded closed with its `max_depth`. `is_native_state` is true only
   for a genuine native state.
5. **Programs.** `run_program` reads the exact program through `CompiledPrograms`. The shipped
   `NO_COMPILED_PROGRAMS` is `unavailable` (D-RES01A-1). Before any value is produced it validates the
   program, checks its identity and refuses a deterministic program that holds a model node. Then it binds every
   edge and its condition rules, and visits observations in bytewise UTF-8 order and edges in their declared
   order. Effect identity is `(run effect, observation, edge, ordinal)`. A false edge condition skips the edge;
   an unknown one abstains. Observations share no state, so an incremental run equals the full run. Model
   invocations abstain under owner C202: there is no gateway here.
6. **Readings of the operator contract** (the operator should ratify them, D-RES01A-2):
   - **Ordering:** only decimals and comparable temporal values have an order. Text order is an `error`.
     Decimals with different unit, currency or scope are `unknown`.
   - **Temporal comparison:** a local time is incomparable with an instant, and with a local time of another
     zone basis.
   - **Domain naming:** the fixture's "local_datetime" is the C202 grammar precision, and its D201 point domain
     is `local`.
   - **Presence tests:** `is_present` is true for a present value and false for a native nonpresent state or
     `null_literal`. `is_known` is false only for unknown, abstained, invalid and conflict.
   - **Codebooks:** a codebook emits a concept (`id` = target code, `version` = codebook version) only for
     `equivalent_in_scope` and `source_narrower_than_target`. A weaker relation or an unknown code becomes an
     unresolved, namespaced `CodeValue` with a diagnostic (`preserve_unmapped`), or abstains.
   - **Keys:** a composed key is a D201 identifier literal whose literal is the lowercase hex of its
     `length_delimited_utf8_v1` bytes. Its namespace and epoch are `id@version`.
   - **Decimal grammars:** the group separator is optional within a grouping grammar. A literal with no grammar
     is never a number (R28).
   - **Invalid input:** `retain_unparsed` yields `invalid` plus a `retained_unparsed` diagnostic. `abstain`
     yields `abstained`. Date ambiguity and folds always abstain.
   - **Text:** a declared locale is refused (no v1 ABI). `collapse` also trims, following XML Schema.
   - **Geometry:** only simple topology is checked (nesting, minimum positions, ring closure, two finite exact
     numbers, bounds before and after the pipeline). Native GeoJSON text states its CRS by a named-CRS member,
     and when it states none the result abstains `unknown_crs`. Its precision basis is `source_coordinates`,
     with no accuracy claimed.
   - **Native numbers:** a native number keeps its exact token (an `int` or a codec `JsonNumber`), and a binary
     float is refused. A program literal float is accepted only when its shortest decimal form is exact.
   - **Abstained edges:** an abstained edge's `operator_ref` is its registry version.
7. **What this does not do.** Per-pair join guards on real data (`judge_pair`) stay with the executor
   (D-SEM01C-4). So do mounting, fencing, heads, acknowledgements, wall-clock timeouts and replay (D-RES01A-3),
   and production zone, CRS and Unicode table sources (D-RES01A-4). The runtime emits values only. It never
   emits edges, assertions or claims.

## Consequences

- SEM02B supplies `CompiledPrograms` and RES01B/DATA08 mount the runtime. Neither adds a second registry or
  compiler.
- Adding an operator means updating the rule owner's vocabulary, this runtime and the D202 oracles together.
- 32 removal and mutation controls were run on an isolated scratch copy (import identity recorded): every one
  was killed.

## Revisit trigger

SEM02B's compiler and IR registry landing behind `CompiledPrograms` (D-RES01A-1), RES01B/DATA08 mounting the
runtime (D-RES01A-3), production pinned tables (D-RES01A-4), an operator ruling on any reading in §6
(D-RES01A-2), or a new operator in the rule owner's closed vocabulary.
