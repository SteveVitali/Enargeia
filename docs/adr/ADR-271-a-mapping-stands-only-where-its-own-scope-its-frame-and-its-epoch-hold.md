# ADR-271: A mapping stands only where its own scope, its frame and its epoch hold

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** RES01B (152), repair round 1, branch `res01b-fix1`
- **Requirement ids:** REQ-P2-RES-0001, REQ-P2-RES-0002 (engineered and fixture layers)
- **Spec:** canonical §12.1, §12.2; 07 §4.5; D202 `x_required_semantic_checks` /1, /2, /11, /12, /14; C201 I20; C202 `SemanticMappingProfile`, `ApprovedJoinContract`

## Context

An independent review and an adversarial audit of ADR-270's kernel found that it copied several members it never
judged. The worst three: a mapping edge's own scope, whether a batch is a whole frame, and the policy epoch of a scope
that is only read. Hosted CI showed the third on PostgreSQL. This ADR extends ADR-270 and corrects it where they differ.

## Decision

### 1. An edge stands only inside its own scope

Each observation's placed scope is compared with each edge's `scope` by the scope owner's `require_scope`. The real
proposal and compile owners do admit two edges of disjoint scopes over one cell; a test compiles such a program.

- An edge that does not cover an observation gives it no value. The diagnostic `mapping_edge_out_of_scope` names both.
  The cell also abstains when no edge that reads it covers the observation.
- A placement that lacks a member, or leaves empty a list the approved scope fills, refuses the run
  `observation_scope_unknown`. Against an edge, an unsaid part is no coverage.
- **Behind a relation** are the edges that target it and those that abstain on one of its key cells. Both ends are
  judged. The pair is refused `relation_edge_abstains`, `relation_edge_does_not_apply` or `target_not_emitted`.

### 2. A named batch is a whole frame only when its reader says so

`read_native_batch` answers `complete_in_frame` or `partial`. A partial batch still gives values; the result is
`complete_in_declared_frame: false`, and joins abstain `join_batch_partial:<batch>`. Any other answer refuses
`batch_completeness_unknown`.

The acceptance owner judges `frame_ref`, `coverage_ref`, `manifest_hash`, the counters, `policy_epoch` and
`prior_head` when it accepts the batch, and stores its conclusion as that one word. The kernel reads the word, the member
list and the stream (`contract_ref`). It neither recounts nor compares two batches' frames.

The declared frame is the batches the request names. A request that names one side only is complete in it, and each
unmatched record is a diagnostic.

### 3. The use is current at the epoch of every base scope

`Eligible.epochs` now gives the stored epoch of each owned and read scope, from the rows the check already locks.
The one use states one epoch, so every scope of the base must be at it, before and after execution and on a replay;
otherwise `stale policy_epoch_changed`. A base whose scopes differ in epoch is therefore refused.
That is a reading for the operator (D-SEM04E-6 (1)).

### 4. A corrected observation is never mapped as current

`engine.native_acceptance.read_corrections` returns every accepted correction, through any chain, in any batch.

| Case | Result |
|---|---|
| Both the corrected and a correcting observation are requested, even if one is withheld | refused `observation_superseded`, naming the correction |
| Only the corrected one is requested | counted and abstained in every cell; supports no pair; the diagnostic names every correction |
| Nobody can say | refused `corrections_unknown` |
| A correction arrives after the run was recorded | the replay is unchanged; recomputation is RES04C's (D-RES01B-3) |

A correction accepted by another transaction while the run executes is not locked against and may be missed.

### 5. Joins

- **Traces.** A refused pair abstains and a diagnostic names both records. Unmatched records of either side, missing
  keys, a collapsed witness and captures of one record that state different keys each have their own diagnostic.
- **Time.** Two captures are compared only when both clocks have the role `actual_capture_interval`, precision
  `instant`, no `unknown_reason` and ordered bounds with an offset. The bounds are inclusive, as the writers state an
  instant by two equal ones, so intervals that touch overlap. Anything else is unknown time, which supports no pair.
- **Keys.** Only `candidate_unique_in_frame`, `documented_key` and `duplicate_identical` support a pair, and only
  under a handle whose continuity is `candidate` or `source_scoped`. A doubtful record still counts as a match, so it can
  break a cardinality.
- **Limits.** `max_group_members`, `max_group_pair_checks` and `max_candidate_pairs` are charged with the witness pairs
  of a key group before any is judged. A group is one key value. Time is read between pairs.
- **Grains.** ADR-270 §11 was wrong that output grain has no owner: the multiplicity rule's `output_grain` is a landed
  statement. Its text differs from example 33's, and `left_grain` and `right_grain` differ from the bindings'
  `native_grain` in the packet's own journey. So texts are not compared, and none is chosen silently: the join works on
  one occurrence of each side by construction, and the output text is the fact owner's (D-RES01B-9).
- **Two contracts of one relation.** A pair both support is one assertion, under the first contract in the program's
  order. `relation_already_stated` names the other.
- A contract's own scope needs no rule here: the eligibility check refuses one narrower than the activation.

### 6. Every answer is measured, copied and checked by exact type

An owner's document is measured before it is copied. A cycle, over 1,048,576 values, nesting deeper than the codec
reads, a subclass or a non-JSON value is an unknown answer. Measuring reads each container once, so refusing a
large answer is cheap. Texts, numbers, cuts, views and clocks are checked by exact type before any comparison.

### 7. A recorded result carries its digest

`RecordedRun.result_digest` is the codec's digest of the exact result. A stored result that does not match is refused
`recorded_result_differs`. The digest detects a changed result; it does not authenticate a store that rewrites both.

### 8. Clocks, limits, transaction

- A date or local time is read as the first instant it can name anywhere on earth; lower-case `t` and `z` are read.
  One that begins after the inference is refused.
- A literal edge is tried only for the records its rule reads.
- `max_dependency_nodes` and `max_dependency_edges` each have their own pointer.
- The placement is asked again before recording: no lock holds it.
- A store that ends the transaction while recording is noticed, even if it began another: the transaction ID differs.
- The locks are taken in ascending scope order over owned and read scopes together. ADR-270 §13 said "owned before
  read", which was wrong.
- A permitted use without an `allowed_projection_ref` is refused `use_without_projection`, as the gate's owner does.

### 9. Members ADR-270 §3 did not list

| Member | Rule, or owner |
|---|---|
| batch `contract_ref`, member order | equal to each observation's `profile_ref`, and to `observation_refs` |
| batch `frame_ref`, `coverage_ref`, `manifest_hash`, counters, `policy_epoch`, `prior_head` | the acceptance owner (§2) |
| observation `key_status`, handle `continuity` | §5 |
| observation `anomaly_refs`, `source_clocks` | D-RES01B-9: shown nowhere in the result |
| edge `native_preservation_rule_ref` | the rule must be current now |
| edge `unresolveds` | D-RES01B-9 |
| use `allowed_projection_ref` | not null; its content is the policy owner's (D-RES01B-9) |
| contract `left_grain`, `right_grain`; multiplicity `output_grain` | §5; D-RES01B-9 |
| `max_group_members`, `max_group_pair_checks` | §5; zero refuses the first group |
| `max_review_tasks`, `max_review_seconds` | not enforced here: the kernel creates no review task. The review task owner's (D-RES01B-9) |
| the job's payload | not bound (D-RES01B-8) |

### 10. Changed assertions

- `test_native_admission.py`, "a base nobody can judge": was `stale base_snapshot_not_coherent`, now `unavailable
  base_snapshot_unknown`. An unknown is not a "no"; the run is still refused.
- `test_normalization_pg.py`: the oracle now compares the whole result; the changed-body test changes the stored body
  and keeps its refusal; the ended-job test ends the job with an outcome the execution kernel knows.
- `tests/support/native_handles.py` stores batches under the comparable effect key, so they really are whole.

## Consequences

- A runtime must connect one more reader, `NativeRecords.corrections`; `StoredNative` does.
- D-SEM01B-6 holds now that no join runs over a partial frame.
- A result may carry more diagnostics than the pinned example's shape needs. Execution-AB's is unchanged.

## Alternatives considered

- **Withhold a corrected observation.** Rejected: withheld means the use or scope does not cover it, which is false here.
- **Require equal grain texts.** Rejected: the packet's own journey would fail.
- **Take the newest epoch for a base of several.** Rejected: it would extend a permit to a policy it never saw.
- **Compare the job's payload digest with some digest of the request.** Rejected: no owner says what such a job's payload is.

## Revisit trigger

An operator answer on the use's epoch, the grain texts or the group limits; a stated job payload; or a batch reader that
answers a third word.
