# ADR-270: One kernel admits native records and executes the activated program in the caller's transaction

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** RES01B (152), branch `res01b-work`
- **Requirement ids:** REQ-P2-RES-0001, REQ-P2-RES-0002 (engineered and fixture layers)
- **Spec:** canonical §12.1, §12.2, §11.3; D202 `NormalizeRequest`, `NormalizeResult`, `x_required_semantic_checks` /1, /2, /11, /12, /14, /21, /24, /26, /27; C202 `ExecutionRequest`, `EmissionBatch`, `AssertionProposalV2`; D201 `normalize-effect/1`

## Context

The pure runtime (ADR-194) executes a program over frames it is handed and has no current authority. The
eligibility check (ADR-265) judges an activation and executes nothing. Nobody admitted native records for a run,
judged a candidate pair before a relation (D-SEM01C-4), or bound a run to its job, its use and its effect
(D-RES01A-3). RES01E, DATA07, DATA08 and DATA02D will all call the same service.

## Decision

### 1. One service, in the caller's transaction

`engine.normalization.Normalization.run(conn, request, tenant_id=, scope_id=)` takes the D202 `NormalizeRequest`
and returns the D202 `NormalizeResult`. It commits nothing, accepts nothing and starts no transaction. TX-A judges
and accepts the proposals separately. There is no route, worker, grant or `Runtime` member.

The order is fixed: decode; activation; job; use; recorded effect; knowledge head; native admission and scope;
program and joins; result checks; activation, job and use once more at a fresh clock; record. Any refusal is a
typed `NormalizationRefusal` and records nothing.

### 2. The request is decoded here, its members by the one validator

D202's `NormalizeRequest` root is not in the schema registry, but its members are, under their own owners. The
wrapper is decoded as a closed document, and each member is validated under its original registration. No second
schema is registered. A test extends the registry with the root and compares the two decoders on broken forms.

### 3. What a run rests on

Members enforced by this kernel, with the refusal of each:

| Body | Member | Rule |
|---|---|---|
| `NormalizeRequest` | `request_fingerprint` | recomputed under `normalize-effect/1` before any lookup |
| | `root_budget_id`, `cancellation_generation` | equal to the `ExecutionRequest`'s copy; then to the job's |
| | `job_id`, `fence`, `cancellation_scope_id` | the execution kernel's effect authority, and the job read under its locks |
| | `base_snapshot` | sorted (codec), retained and coherent, exactly the named head's vector, holds the job's scope |
| | `expected_heads` | empty for a first mapping (D-RES01B-3) |
| | `limits` | §7 |
| | `run_id` | equal in the result; otherwise only identity |
| `ExecutionRequest` | `program_ref`, `dependency_manifest_ref`, `budget_ref` | exactly the activated program's |
| | `activation_ref` | `SemanticEligibility.require_current`, then `confirm` |
| | `current_control_generation` | the binding's |
| | `native_batch_refs`, `observation_ids`, `native_subject_bindings` | §4; each named once, one binding each |
| | `current_policy_binding` | a permitted `derive` use, this epoch, begun by the inference and not ended now, granted now by `UseGate` in every scope of the base |
| | `inference_at` | §6 |
| | `mode` | `first_mapping` only (D-RES01B-3) |
| | `effect_key` | the job's effect; §5 |
| | `request_id` | equal in the result |

Members not judged here:

| Member | Why, and whose |
|---|---|
| `native_batch_refs[].evidence_locator` | bound by the fingerprint only. The landed form is `native-batch:<id>` and the pinned examples say `synthetic://…` (D-DATA00J2-3) |
| the program's compiler, runtime, library and schema refs; `ontology_refs`; the binding's approvals, evaluation and task policy | `SemanticEligibility`, inside the same transaction |
| `AssertionProposalV2` acceptance: signature, owner, replacement, heads | DATA02D through TX-A; a test passes the emitted assertions through the landed handler |
| `ApprovedJoinContract` beyond §8; reconciliation | RES01C (156) |
| `ExecutionLimits.binding_ref` | no landed owner resolves it (D-RES01B-5) |
| a locator's `representation_digest` | the observation carries no digest to compare it with. The locator's owner vouches for it (D-RES01B-2) |

### 4. Native admission

Each observation must be a member of one named accepted batch, under its own `extract` and `store` permits, with
no canonical meaning stated by the native layer. Its binding must be the registered one, and must match the record
and the handle member by member. The handle must be verified, committed at a positive sequence and attached from
this batch, all inside the base vector. A legacy record, a commit at zero or a binding before registration is
refused. An observation and the one it supersedes are never both mapped.

`engine.native_handles.read_subject_binding` is the new tenant read of the registered binding.

### 5. The effect

- One effect is one tenant's `(effect_key, fingerprint)`. A changed request under the key is `effect_conflict`.
- A record whose completion nobody knows is `run_outcome_unknown`, never run again here.
- A completed effect is served unchanged: original clocks, policy and proposals. It is served only after the
  activation, job, use, head, admission and scope were judged again now. If an input is now withheld that was
  not withheld then, it is `recorded_use_withdrawn`.
- An assertion's `effect_id` is the execution owner's `scoped_ref` over the run effect, the observations, the
  emission rule and an ordinal. It holds no attempt and no clock. C202 allows 512 octets, and the readable form
  can exceed that.
- The store of run effects is a port (D-RES01B-1).

### 6. Time

`inference_at` is the actual inference. It is not before the activation, the claim, the acceptance, the
extraction, the capture or the registration it rests on. It is not in the future, and not older than
`max_elapsed_ms`. The clock is the database's, read again before the effect is recorded.

### 7. Limits

`max_input_records`, `max_candidate_pairs`, `max_output_assertions`, `max_dependency_nodes`,
`max_dependency_edges`, `max_bytes`, `max_elapsed_ms` and `expires_at` are each `exhausted` when passed. The run
is refused whole; nothing is cut to fit. `expires_at` also bounds serving a recorded result. Equality is allowed
for every count and refused for `expires_at`.

### 8. Joins

The interpreter's `join_frame` gives candidates. `judge_pair` is asked for every pair of witnesses, with the key
authority the source documents, the two capture intervals and the whole-frame counts, and each contract condition
must be true. A frame that is not whole supports no pair. Observations of one occurrence with one key are one
join record with all its witnesses. A relation without an approved contract is refused. An aggregating contract
is refused (`aggregate_unavailable`).

### 9. Withheld, abstained or refused

- **Withheld:** an observation the use or the approved scope does not cover. It is counted and named; the rest runs.
- **Abstained:** a value, pair or extent the program cannot state. It carries its reason, once.
- **Refused:** anything false, stale, unknown or over a limit.
- `status` is `success` only when nothing is unmapped, abstained or withheld, and `blocked` when nothing was read.

`engine.interpreter` now has a second production importer beside the program compiler (ADR-203 §6).
`test_library_boundary.py` listed the compiler alone, and `test_disabled_kernel.py` the execution kernel's importers.
Both now name this package. The second also pins the eight names it takes, none of which registers, claims or
schedules a job.

### 10. What the rule bodies do not state

The kernel writes these itself, and D-SEM04E-6 asked who judges them:

- **Polarity** is always `asserts`. No C202 emission action states another. A source's own denial stays in its
  native value.
- **Extent** is always unknown. No rule states the grammar that reads an endpoint cell, so any other extent rule
  abstains with `valid_extent_not_readable` (D-RES01B-4). No literal, precision or timezone is written.
- **`task_kind`, `output_sink`, `fallback`** govern a semantic task that drafts. This kernel executes an activated
  program and reads no task policy. A program with a model node is refused `model_execution_unavailable`.

### 11. What nobody states

Output grain, uncertainty reason, relation scope, key authority, a source profile's streams, an observation's
scope, evidence locators, the head's vector and the lineage manifest have no landed owner. They are asked of
`ExecutionFacts`. `UNCONNECTED` answers unknown, so the shipped runtime runs nothing (D-RES01B-2). The relation
class, consequence class and population of D-SEM04E-4 are among them.

### 12. Two owner changes

- `run_program` stamped a program-level result with a C202 reference, whose `schema_version` made the D202
  `ValueResult` invalid. It now stamps the D201 form. This was a latent defect of RES01A.
- `RecordedRules.rule` reads one rule body of a named kind, current now, for the extent, key, evidence and join
  rules.

### 13. The six review lessons

| Lesson | Answer | Test |
|---|---|---|
| Every link by exact identity | §3, §4 | `test_a_run_that_breaks_one_rule_…`, `test_a_native_link_that_does_not_hold_…`, `test_each_member_of_a_binding_is_the_records` |
| Check to use, locks | scopes first, owned before read, ascending; judged twice; the kernel has no lock of its own to hold while an owner is asked | `test_the_scopes_are_locked_first_…`, `test_what_falls_while_the_run_executes_…`, `test_a_second_caller_waits_…` (PostgreSQL) |
| Effects | §5 | `test_recorded_effects.py`, `test_a_job_that_ended_…` (PostgreSQL) |
| Outages and time | `asked` and `known`; §6 | owner-down cases of both tables, `test_what_nobody_connected_refuses` |
| Scope per item | §9 | `test_an_observation_beyond_the_use_or_scope_is_withheld_alone` |
| Groups, unknowns, realm, authorship | §8; `None` is never a value; the realm is the installer's; authorship is re-judged by `require_current` | the join tests, `test_another_realm_has_no_activation` |

## Consequences

- RES01E mounts the service and adds no second admission.
- The result differs from schema example 33 in two declared texts: the wording of an abstention, and the field
  policy of the status cell, which we take from the accepted observation. `OWN_WORDS` in the oracle test names
  both. Assertion IDs compare by bijection, as the packet's oracle rules allow.
- A program whose alias cannot be told from its profiles is refused, not guessed.

## Alternatives considered

- **Return a verdict and let the caller record it.** Rejected: the state judged would not be the state acted on.
- **Register the D202 request root.** Rejected here: a new selection moves the registry's pinned inventory.
- **Take defaults for the unstated facts.** Rejected: each would be an invented fact.

## Revisit trigger

A landed owner for any fact of §11, a mode other than `first_mapping`, or a rule that states an extent grammar.
