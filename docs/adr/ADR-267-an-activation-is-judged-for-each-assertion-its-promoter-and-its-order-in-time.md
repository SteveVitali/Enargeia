# ADR-267: An activation is judged for each assertion, its promoter and its order in time

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** SEM04E (151), repair round 1, branch `sem04e-fix1`
- **Requirement ids:** none stamped (contributor only)
- **Spec:** C202 `semantic_constraints_not_proved_by_json_schema`; D202 `x_required_semantic_checks` /0 and /11; 07 §6.2 `activate`; ADR-162 §4; ADR-200 §1
- **Amends:** ADR-265 §4 (promotion, evidence, time), §5 (scope, replacement, origin), §6 (lock order), §7 (rows below); ADR-266 §2 (retryable errors)

## Context

The independent review (1 major, 9 minor) and the audit (2 high, 6 medium, 8 low) of 08b62a04 found that the
check accepted what it was not told. An assertion outside the approved scope passed, because the handler never
read the scope. A promotion by anybody passed, because the authority owner was never told who promoted. Two
callers that followed the documented order could each hold a shared lock the other needed. None of this is
reachable in the shipped runtime, where no owner is connected.

## Decision

### 1. The approved scope reaches every assertion

For each item the evidence owner states the C202 `Scope` that this assertion falls in (`AssertionEvidence.placed`),
from its records. The handler compares it with `ActivationBinding.scope`, member by member, by the rule every other
scope is compared with: a listed member is a subset, a single member is equal, and an empty list is not a subset of
a listed one. Outside is `scope_beyond` (`forbidden`). An answer that leaves a member out is
`assertion_scope_unknown` (`unavailable`).

- A `Scope` has no time member. An assertion's time is bounded by the activation: `produced_at` is not before
  `effective_at`, and the check refuses at or after `expires_at`.
- An assertion whose evidence names a source is refused when the approved scope names none. The pinned journey
  names no source, so its fixture owner states none. A real activation must list its sources and representations.
  This is a reading for the operator (D-SEM04E-5).
- `AssertionEvidence.covered` says whether the bound use names the resources and source jurisdictions of the
  evidence. The use binding and the scope write jurisdictions in different vocabularies, so only the owner can say.
- `placed`, `located`, `replaced` and `conforms` are given the exact assertion and the approved scope.

### 2. Who promoted

`Standing.may_promote` is given the promoter. The check takes them from the recorded promotion
(`Held.author_ids`), asks for each one, now, for the realm, tenant, scope and effect, and names them in the basis. A valid
authority that is somebody else's is `authority_denied`. A mapping proposal whose authors are unknown is
`authorship_unknown`: an unknown author was read as independence before.

### 3. The lock protocol

The check takes every control scope row once, ascending, exactly as the canonical kernel does (ADR-162 §4):

1. `Act.scope_ids`, the scopes the change owns: `FOR UPDATE`;
2. `Act.read_scope_ids`, the other scopes it reads: `FOR SHARE`;
3. one ascending order over both kinds together;
4. then the stores' locks on the connection, then the in-process registries.

A caller that checks and then accepts in the same transaction therefore holds every row in the strength the
kernel asks for, and the second of two callers waits at its first row instead of deadlocking later. The caller
passes the same owning and read scopes as its proposal. The kernel did not change. A caller that writes
nothing still names one owned scope and takes it `FOR UPDATE`, so readers of one scope take turns.

Only an owned scope's epoch and generation must be the binding's. A scope that is only read must have available
control and may have another epoch.

An `Eligible` names the transaction it was judged in. `confirm` in any other is `transaction_changed`, and a
judgement whose transaction ended during its last question returns nothing.

### 4. The order in time

Evidence comes first, then the promotion that rests on it, then the activation. Every review decision, compile,
completed evaluation, lock, replay, and the recording of every record the promotion cites is no later than the
promotion's own recording (`promotion_precedes_evidence`), and all of them, the promotion included, are no later
than `effective_at` (`activation_precedes_evidence`). `EvaluationHeld.locked_at`, the instant the standing lock's
review was recorded, replaces the bare `locked`. A record whose owner states no instant is bounded by the dated
records that cite its digest.

### 5. Environment, impact and identity

- The predecessor's `environment` must be this act's, in every realm.
- Production accepts a run environment only from the list the run owner observes something in, each with its one
  evidence class: `admitted_source` with `source_observed`, `human_study` with `human_observed`.
- A successor whose impact names affected assertions but no expected head is `expected_heads_missing`. The
  comparison was skipped before.
- A candidate's digest is the caller's claim. Its store recomputes it (`ActivationStores.sealed_digest`), and
  `confirm` goes the same way, so an altered `Eligible` is refused.
- References are compared with their `schema_version`.

### 6. Retryable database errors

A serialization failure or a deadlock keeps its own type through the check and the handler, so `commit_change`
can run the transaction again. These are exactly the errors the kernel retries, and a test compares the two lists.
Every other failure stays a typed refusal, a lock timeout included. This replaces the first bullet of ADR-266 §2.

### 7. Replacement and retraction

The evidence owner states what each replaced assertion is about (`Replaced`). The handler requires the same
subject, the same exact predicate version, the same owner, still effective, each named once. Every retraction needs its
own support (D202: a "supported retraction cause"). The signature owner is not asked about a retraction: it has no
value, and `check_proposal` answers `literal_type_mismatch` for a null one.

### 8. Rows of ADR-265 §7 that change

Each row was compared with the code of the owner it names.

| member | was assigned to | what the owner does | now |
|---|---|---|---|
| `AssertionProposalV2.origin` | signature port | lists it, never judges it | judged here: a program that runs no model only maps; one that runs a model may also infer; neither claims a native field or an adjudication |
| `AssertionProposalV2.polarity` | signature port | lists it, never judges it | nobody: D-SEM04E-6 |
| `valid_extent`, `inherited_valid_extent` | signature port | judges the first alone | the bridge is judged here: shape, bounds, end states and the domain of a known end; literal and precision: D-SEM04E-6 |
| `EmissionRule.action.op` | not listed | not compared | judged here: a relation rule emits a relation, a value rule no entity object |
| `ReplayImpact.affected_assertion_ids` | replay owner | none landed | read here for §5 only |
| `EvaluationBinding.limits` | `current_reliance` | writes it, never reads it | nobody: D-SEM04E-6 |
| `EvaluationBinding.metric_readout_refs` | `current_reliance` | always writes it empty; the readout itself is judged | unchanged in effect |
| `SemanticMappingProfile.source_semantics_effective_interval` | the profile owner | no engine code reads it | nobody: D-SEM04E-6 |
| `TaskPolicyVersion.task_kind`, `output_sink`, `fallback` | `policy_omissions` | does not read them; the schema closes the last two, and neither has a canonical value | D-SEM04E-6 |

The mutation row R1-rule and the first half of R1-dependency are refused because the program's owner refuses
them, not by a comparison of this check. The landed owner's own answer is tested for both.

### 9. Smaller corrections

- The check itself writes nothing. `EvaluationRuns.current_reliance` may record a lock it finds fallen in its own
  registry, and a rollback does not undo that.
- A missing manifest or proposal is named as such, not as a missing program.
- An observation bound without a time is refused when even its first midnight on Earth (UTC+14) is after
  `produced_at`.
- `confirm` without an `Eligible`, and a missing connection, are typed refusals.

### 10. Tests that changed

| test | change | intent kept |
|---|---|---|
| `test_every_scope_is_locked_in_ascending_order_before_any_owner_is_asked` | the statements end `FOR UPDATE` | every scope is locked first, in one order |
| `test_a_supported_replacement_is_accepted` | the retraction keeps its support | a supported replacement is accepted |
| `test_an_observation_captured_after_production_refuses_and_a_date_is_not_compared` | a later date is refused | a date that may have begun is accepted |
| `test_an_executed_failing_or_unlocked_result_is_refused_in_the_synthetic_realm_too`, `production_chain` | the promotion is recorded after the evaluation | hypothetical positive paths |
| the successor of `test_chain_links.py` (now `succeeding`, in support) | its impact names an expected head | a consistent successor |
| two tests of `test_landed_owners.py` that expected `None` for a missing manifest or proposal | the refusal is typed and names the record | an owner with no answer is absent |
| `EvaluationHeld` shapes and `.locked` in `test_owner_answers.py`, `test_landed_owners.py` | `locked_at` | the lock is still read from its owner |
| the `replaceable` rows of `test_assertion_effects.py` | `replaced` states facts | an unknown answer refuses |
| the R1-executable row of `test_mutation_guards.py` | the handler is asked too, and its code is added | the same two halves are refused with the same codes |
| the promoter of `test_landed_owners.py` | the fixture's authorized promoter | the hypothetical positive path |

## Consequences

- Every port a real owner implements has a wider question. `AssertionEvidence` needs the place and the use coverage of an
  assertion; the authority owner needs to know its promoters; the activation store must state a body's identity.
- Callers that check the same scope at the same time wait for each other.
- An activation over two owned scopes at different epochs can never be eligible, because C202 gives a binding one
  epoch. It fails closed and is recorded (D-SEM04E-6).

## Alternatives considered

- **Keep `FOR SHARE` and let PostgreSQL abort one caller.** Rejected: ordinary contention would become failures.
- **Have the kernel take the shared locks first.** Rejected: it changes a landed owner for a caller's mistake.
- **Ask one yes-or-no question about scope.** Rejected: an owner would decide what this check exists to compare.
- **Read an empty approved list as no restriction.** Rejected here: "outside or unknown" must refuse.

## Revisit trigger

An evidence, authority or activation owner lands; the operator answers D-SEM04E-5; or C202 gives a binding an epoch
per scope.
