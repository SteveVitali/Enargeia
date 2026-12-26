# ADR-209: The D203 native starting-state factory in the synthetic realm, consuming the native-admission owners

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** DATA00J2 (139), branch `data00j2-work` from the dispatch base 0a4abb06 (SEM02B tip 916fa494)
- **Requirement ids:** none owned (requirements-owner.json is empty); a fixture contribution to D203 and PROOF04.
  ACs: AC1 and AC2 (fixture-verified), AC3 (engineered at the static layer; the act-time leg is the execution
  adapter's, D-DATA00J2-1), AC4 (closeout).
- **Spec:** the DATA00J2 contract and its dispatch note; packet `docs/build/planning/v09/packets/DATA00J2/`
  (companion, owning sections, closure); the journey's own recipe `docs/design/engine-phase2/D203-execution-check.py`.

## Context

The D203 execution journey (`D203-execution-journey.json`, 723 KB, SHA-256 `87369479…`) is conserved across three
producers: the semantic fixture factory (DATA00J1: `/artifacts`, `/imports`), this native starting-state factory
(twelve members) and the execution oracle adapter (DATA00J3: the request, labels, emission, assertions, links,
subject rows, correction and forbidden effects). Every producer selects the shared `/evidence_class` and `/codec`.
The contract asks for the complete native starting state, validated through the one schema registry and the
"existing native-admission owners", with no runtime acceptance fabricated, and for the companion's six adverse seam
cases. Three facts shaped the design:

1. The recipe validates the parent packet as C201 `NativeBatchReady`, which is not a registered selection (it is
   `allOf [SemanticPacket, kind = native_batch_ready]`); no partial original URI may be registered.
2. The native-admission owners already hold the document rules of two of the bodies: `engine.native_handles` builds
   the final `SourceRecordHandleV2` of a seed (`handle_body`) and the C202 `NativeSubjectBinding` of an observation
   subject (`subject_binding`), behind its closed `NativeHandlePlan` decoder; `engine.semantic_intake` holds the
   closed packet decoder (`decode_packet`). `engine.native_acceptance`'s builders are not reproduction oracles here:
   the journey's observations carry a null preservation hash and its batch manifest hashes the whole observation list,
   so its batch is not that owner's `batch_body`.
3. The synthetic layer could import only `schemas`, `codec` and `checkout`.

## Decision

1. **Home and shape.** `engine.synthetic.native_starting_state` (modules `source`, `assignments`, `problems`,
   `owners`, `checks`, `factory`). `build_native_starting_state()` reads the pinned bytes through `engine.checkout`
   and the codec's pinned loader, selects exactly `OWNED_SELECTORS` in the journey's member order (each node the same
   JSON value in both parsed views) and checks them. `NativeStartingState.passed` is derived: only the object the
   build sealed, built with exactly `schema_validator()`, with no problem and bodies unchanged since. `selection()`
   returns copies; `oracle_problems(selector, candidate)` is the exact typed comparison with the original member (the
   oracle a later produced state is held to). `selection_problems(selected)` runs every check over a caller's
   selection.
2. **Schemas.** Each observation (C201 `NativeObservationV2`), the batch (C201 `NativeAcceptedBatchV2`), each handle
   (D201 `SourceRecordHandleV2`), each binding (C202 `NativeSubjectBinding`), the packet (C201 `SemanticPacket`) and
   the receipt (C201 `ConsumerReceipt`) through the one validator at the original URI, version and digest. An
   unregistered definition or another digest is a `schema unavailable` problem (blocks; never skipped or substituted).
   The packet's `native_batch_ready` kind is decided by the intake owner's decoder (point 3). The six other members
   declare no schema in the recipe and say why (`UNASSIGNED`).
3. **Owners.** The handles' seeds (each handle minus `kind`, `created_commit`, `created_at`, `policy_binding`) are
   decoded as one plan by `native_handles.decode_plan` (key arity, one identity per observation and per native tuple);
   each handle must be the owner's `handle_body` of its seed at its recorded commit, time and binding, and each binding
   the owner's `subject_binding` (JSON value; the owner's member order is its own, the journey's order is held by the
   exact selection). The packet must pass `semantic_intake.decode_packet` (closed schema, NUL refusal) with kind
   `native_batch_ready`. `engine.native_handles` exports `SEED_MEMBERS` and `subject_binding` for this.
4. **Relations** (`checks.CHECKS`, each with a decisive case), under the declared fixture codec
   (`fixture-python-json-ascii/1`, the journey's `/codec`): the recipe's source-document hash, preservation and
   extraction digests, packet/receipt binding and binding/handle/observation join (without the adapter's subject
   rows); and the exact relations the members state among themselves, each verified to hold on the committed bytes:
   every digest-bearing reference to a registry body; locators' representation digests over their captures (two
   locators cite the correction's observations, pinned `OTHER_PRODUCER_OBSERVATIONS`); the batch manifest hash over
   the observation list; the packet fingerprint over the packet without it; the receipt consuming exactly the packet's
   stream contract and native schema; batch membership, run, epoch and contract, and the packet's extraction and
   evidence references in batch order; each observation as its captured row (fields, unparsed literals, key cells,
   the native schema's fields of its kind); extraction records; capture clocks bound to their own capture; the clock
   order capture ≤ interpretation ≤ acceptance ≤ packet ≤ receipt and handle creation ≥ acceptance; the recorded
   policy bindings against the fixture authority and the batch epoch; and the packet's workload-binding files by the
   SHA-256 of their committed bytes. Two evidence references of the packet's native continuity have no body in the
   journey (`UNRESOLVED_IN_SOURCE`): pinned, never manufactured; any other unresolved reference is a problem. A
   member a relation cannot read is reported `unevaluable`. A member no relation reads (for example a handle's
   occurrence discriminator) is held by the exact oracle.
5. **Layer edges.** `synthetic → native_handles, canonical_commits (CommitRefusal), semantic_intake` join the layer
   table (`tests/architecture/test_dependency_rules.py`, `module-map.json`, `architecture.md`). Production still never
   imports the synthetic realm. No grant, schema registration, database object or route.
6. **Static only.** Nothing registers, accepts, admits, evaluates or authorizes. Recorded epochs and bindings stay
   recorded values; the layer table keeps the package away from control, policy and current-control. The act-time
   current checks (head, control, policy) and the integrated journey oracle are the execution adapter's through the
   original handlers, then PROOF04 (D-DATA00J0-1, D-DATA00J2-1).

## Consequences

- DATA00J3 takes the starting state from one sealed object and holds produced states to `oracle_problems` and
  `selection_problems`; it never re-reads or replaces these members.
- The synthetic layer now depends on three production owners: a change to their document rules can fail this
  factory, which is the intent (the owners stay sole).
- The relation set is an engineering reading of the journey's own data, recorded here; the recipe's checks are a
  subset. D-DATA00J2-2 asks the operator to confirm the readings beyond the recipe.

## Alternatives considered

- Keep the factory on `schemas/codec/checkout` only and re-check handles in tests: rejected; the contract names the
  native-admission owners, and a test-only owner call would leave the factory's `passed` blind to them.
- Register `NativeBatchReady`: rejected; the registry is DATA00J0's and no partial original URI is registered.
- Reproduce observations and the batch with `engine.native_acceptance`: rejected (Context 2): it would be a
  replacement of the journey's own convention.
- Fold the exact oracle into `selection_problems`: rejected; every relation would then be undecidable by its own
  test, and a produced state needs the relations reported separately from byte equality.

## Revisit trigger

A registry decision admitting `NativeBatchReady` (or the D201 plan definitions, D-DATA02B-2); a change to the
native-handle or packet-intake document rules; DATA00J3 needing a further starting-state interface; or the operator
rejecting a relation reading (D-DATA00J2-2).
