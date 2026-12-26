# ADR-210: Native starting-state repair: the intake owner's pinned conflicts, an exact seal, the registration's coverage rule, the stated relations and bounded input

- **Status:** Accepted
- **Date:** 2026-12-26
- **Ticket:** DATA00J2 (139), repair round 1, branch `data00j2-fix1` from the PR #84 head eb731ac2
- **Requirement ids:** none owned. This round changes the AC2 evidence: every decisive check now has its own
  test, and the AC1 tests compare order-exact.
- **Spec:** the independent review (READY WITH MINORS), the adversarial audit (1 HIGH, 3 MEDIUM, 4 LOW) and the
  coordinator's `c.require` mutants (26 of 60 survived). Amends ADR-209 §§3, 4 and 6 (ADR-209 is kept as written).

## Context

1. **The intake owner refuses the packet (audit HIGH-1).**
   - ADR-209 judged the parent packet only by `engine.semantic_intake.decode_packet`.
   - The same owner's consumption rules (`SemanticIntake.admission` and `batch_binding`) refuse the journey's
     committed packet on static grounds. These rules need no current state, only the packet and members this
     factory owns.
   - The journey's receipt still records `status: "accepted"`.
2. **The seal (review MINOR-2, audit MEDIUM-2).** It hashed the bodies with the sorted-key fixture codec, which
   also renders a tuple as a list. It left out `schema_validated`. A state rewritten through `_bodies`, or
   through its frozen fields, still passed.
3. **Handle coverage (audit MEDIUM-3).** The factory rebuilt each handle with `handle_body`, using the handle's
   own binding as input, so that comparison was circular. The registration validator's rule that the owning
   participant's derive binding names the seed's resource (`use_binding_scope`) was never applied.
4. **Unchecked relations (audit MEDIUM-4).** Eleven resealed mutations of relations that the members state among
   themselves reported nothing in `selection_problems`.
5. **Untested conditions (coordinator mutants, review MINOR-3, audit LOW-8).** 26 `c.require` conditions, M11,
   M12 and the audit's mutants A–E, G and O survived. One oracle test was tautological.
6. **Failure handling and bounds (review MINOR-1, audit LOW-6).**
   - The owner legs raised on malformed input.
   - A 2000-deep body raised `RecursionError`.
   - The workload path was read wherever it pointed, a FIFO included.
7. **Loose values (audit LOW-7).**
   - The oracle took a `JsonNumber` 3.0 as the int 3.
   - `_instant` accepted ISO week, basic and hour-only forms.

## Decision

### 1. The intake owner's static rules, and the pinned source/packet conflict

`owners.intake_problems` runs the owner's own rules on the sealed packet. No rule is restated.

**What runs:**

- `SemanticIntake.packet_refusal`. This is new: the two packet-only guards of `_consume` (envelope version, and
  a metadata packet naming a batch), extracted with no change in behaviour.
- `admission` and `batch_binding` on a real `SemanticIntake`, over seams that answer only with owned members:
  - the stored batch is the owned `/accepted_batch` with `/native_observations`;
  - the admission's review is at the batch's policy epoch, and agrees on the act and purpose, which the
    starting state does not record;
  - a rule that would read an unowned body (the review's candidates, the batch's store binding) raises a private
    `_Unowned`, which ends that leg. Every rule before it held.

Each refusal is a problem. A receipt recorded `accepted` while the owner refuses the packet is one more problem.

**The conflict, in the committed bytes** (`docs/design/engine-phase2/D203-execution-journey.json`, SHA-256
`87369479…`):

| rule (owner) | journey bytes | owner requires |
|---|---|---|
| `admission_locator_mismatch` (`admission`) | `/parent_packet/admission/evidence_locator` = `"scenario://semantic-author-use"` | `"f1-use-evaluation:semantic-author-use"` |
| `batch_locator_mismatch` (`batch_binding`) | `/parent_packet/accepted_batch/evidence_locator` = `"synthetic://native-ready-outbox-1"` | `"native-batch:D203-batch"` |
| `batch_stream_mismatch` (`batch_binding`, the next rule once the locator is corrected) | `/parent_packet/stream_ref/kind` = `"stream_contract"` | `"acquisition_stream"` |

With all three corrected, the owner's static rules accept the packet (`test_intake_owner.py`).

The receipt also differs from what the owner would write:

- `consumer_id` is `scenario-semantic-author`, not `C202.semantic_intake`;
- `consumed_refs` names two refs, not every versioned ref;
- `consumed_imports` is `[]`, not the admission and the batch.

These are recorded here as part of the same conflict. They are not checked separately.

**Disposition.**

- This is a source/packet conflict for the operator (D-DATA00J2-3). The pinned fixture and its digests are not
  edited.
- `SOURCE_CONFLICTS` pins exactly the factory's three reports: the admission and batch refusals, and the
  receipt's `accepted`.
- A state carries them in `source_conflicts` and passes only with exactly those.
- `selection_problems` does not report the pinned conflicts. It does report any other intake refusal, and any
  pinned conflict that no longer holds.
- `STARTING_STATE_QUALIFICATION` says that the receipt's acceptance is not vouched for.

### 2. The seal

`_SEALED` keeps a `_Seal` for each built state. It holds every field `passed` reads (selectors, problems, source
conflicts, schema outcomes, `schema_validated`, qualification) and a private deep copy of the bodies.

`passed` holds only if all of these are true:

- the fields equal the sealed ones;
- `_bodies` is still a `MappingProxyType` with the same member order;
- each body is exactly the sealed copy by `typed_problems` (member and array order, exact types, a tuple is never
  a list).

The `selectors == OWNED_SELECTORS` and `source_conflicts == SOURCE_CONFLICTS` conjuncts are implied by a build
(a missing member or a changed conflict is a problem), but they stay as defence in depth. Each has its own test:
a state sealed by the factory's own seal but one member short, or without the conflicts (whose conflicts, set
afterwards, are not the sealed ones).

### 3. Handle coverage through the registration owner

`engine.native_handles.use_binding(bindings, scope, act, seed)` is the registration rule that the validator's
private `_binding` already applied, now exported and called by `_binding` itself. It refuses with
`use_binding_ambiguous` or `use_binding_scope`.

The factory applies it to each handle's recorded derive binding. Resources are then tied by relations:

- binding resources equal the authority's (`policy:bindings`);
- the authority's ids are its registry body's resource, which is also the stream's and the catalog's;
- each observation's resource is its handle's (`join:native_identity`).

The batch-store leg of `batch_resource_not_covered` needs the unowned store binding. It stays with DATA00J3
(D-DATA00J2-1).

### 4. The stated relations

The new check `join:packet_bindings` requires:

- the packet's policy epoch is the canonical decimal of the batch's integer epoch;
- the batch coverage is the packet's, and is complete over exactly the handles' ids;
- the continuity epoch is the batch's and the stream's;
- the key selectors are the stream's key;
- the packet's stream ref is the batch contract;
- the admission is named under its own locator, `scenario://<id>`.

Extended checks:

- `join:batch_members`: every handle cites the batch under one ref (the packet's `contract_owner`, the batch id
  and the journey's `synthetic://<id>` locator), and the packet's `contract_owner` is `C201.` plus the batch's
  kind.
- `join:extractions`: the parser ref is that of the extraction record and the preservation profile; the
  projection ref is the packet's; each cell's field policy is the extraction's, inside the extract binding.
- `policy:bindings`: every binding is a `permit`, and is valid at its act (an extract at the observation's
  interpretation, a derive at the handle's creation) within the authority's validity.
- `reference:evidence_objects`: walks every `{kind, id, locator_id}` reference, whatever its `kind`. The kind
  must be `evidence_object` or `metadata_observation`.

The packet does not define the two locator spellings, or which instant an act is judged at. These readings are
recorded in D-DATA00J2-2.

### 5. A test for every condition

`test_condition_coverage.py` has a case for every condition, asserting the exact (check, pointer, detail) it
reports. Covered:

- the 26 coordinator survivors, and every new condition;
- M11 (an offset instant) and M12 (a field-order reversal);
- the strict instant forms.

`test_state_seal.py` adds the seal cases: mutants A and B, the members' order, tuple for list, `schema_validated`,
C, E (`root=` reads the workload files from its own root) and G (read-only bodies). O is held by the
unevaluable-instant cases.

The tautological oracle test is replaced by `test_the_exact_oracle_reports_exactly_the_change`. It asserts each
case's exact oracle output, and nothing for the other members.

### 6. Failure handling, bounds and layering (amends ADR-209 §6)

**Failure handling and bounds:**

- `selection_problems` never raises. A non-mapping selection is an inventory problem. Every owner leg, schema leg
  and file leg runs in one `unevaluable` wrapper (`checks.UNEVALUABLE`).
- Each member is first bounded, iteratively, at `MAX_MEMBER_DEPTH` (127: the codec's 128 less the journey
  object) containers and `MAX_MEMBER_VALUES` (100,000) values. An unbounded member is a `bound` problem and
  blocks the cross-member legs (reported).
- `read_checkout_file` reads a workload file only as the C201 `WorkloadBinding` allows a committed file: an exact
  relative `/` path with no empty, `.` or `..` step (so never absolute), NUL or backslash, inside the root, opened `O_NONBLOCK |
  O_NOFOLLOW`, a regular file of at most 16 MiB. A FIFO, a directory, an absolute path or an escaping symlink is
  an `OSError`, and the file leg reports it.

**Layering:**

- The direct edges are unchanged: `synthetic -> native_handles, canonical_commits, semantic_intake, schemas,
  codec, checkout`.
- Importing the package also loads `engine.admission`, `control`, `execution`, `source_catalog` and
  `use_policy`, through those owners' own imports.
- Nothing in the package calls any of them. The intake rules run over seams; no evaluator, desk, witness or
  kernel is called.

**Why `engine.acquisition` (DISC03B) is not used:** the journey's captures are invented `/source_registry` bodies,
not DISC03B evidence-object records, runs or checkpoints. The owner has no document rule over them, and using it
would mean manufacturing acquisition runs the journey does not record.

### 7. Strict values

- `oracle_problems` adds to `typed_problems` a paired walk: where the original holds an exact `int`, a candidate's
  `JsonNumber` is a difference.
- `_instant` requires `YYYY-MM-DDTHH:MM:SS[.f]Z` (one ASCII full match, which also replaces ADR-209's separate
  `Z` test) before `fromisoformat`.

### 8. Wording

- The `source.py` docstring now says eight non-shared members are DATA00J3's.
- The companion-body and assembly tests are order-exact, and they check that the shared bodies are equal.
- Problem pointers are RFC 6901-escaped.

## Consequences

- DATA00J3 starts from a passing state that names the intake conflict. Driving the original intake handler on this
  packet will be refused until the operator decides D-DATA00J2-3. That is the honest state, and it is routed.
- Two owners gain a small public surface: `use_binding` and `SemanticIntake.packet_refusal`. Each was extracted
  from the owner's own code path, and each owner still has one rule.
- Every change to a relation now fails a named test (the coordinator's mutant rerun is in the run ledger).

## Alternatives considered

- Correct the locators or the stream kind in a fixture copy: rejected. Never edit pinned bytes; the conflict is
  the operator's.
- Mark the state not passed while the conflict stands: rejected. DATA00J3 needs the exact starting state, and a
  pinned, carried conflict is not silent.
- Re-implement the owner's locator and stream rules in `checks`: rejected, because it would be a second rule.
- Seal by an order-preserving serializer: rejected, because it would be a second encoder (codec sole owner). The
  private copy compared by `typed_problems` is exact.

## Revisit trigger

- The operator's decision on D-DATA00J2-3 (the pin changes with any corrected journey).
- A change to the intake or registration rules.
- DATA00J3 needing the conflicts in another form.
