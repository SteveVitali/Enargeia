# ADR-266: What an eligibility owner must state, and what an evaluation covers

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** SEM04E (151), verification run, branch `sem04e-verify`
- **Requirement ids:** none stamped (contributor only)
- **Spec:** C202 `semantic_constraints_not_proved_by_json_schema`; 07 §6.2 `activate`, §8.2; ADR-261 §3, §8
- **Amends:** ADR-265 §4 (evidence, promotion, scope, time, unknown), §5 (the emission rule), §7 (rows below)

## Context

ADR-265 was written before EVAL02B's repair round (ADR-261) was merged. The verification run compared the
two and walked ADR-265 §7 against the packet. It found answers the check accepted without reading them,
failures that reached the caller untyped, and three places where the evaluation owner now says more than
the check used. None is reachable in the shipped runtime, where no owner is connected.

## Decision

### 1. An owner's answer states everything it is asked

An answer value (`Held`, `CompiledHeld`, `DecidedSubject`, `JoinHeld`, `PolicyHeld`, `EvaluationHeld`,
`ActiveHead`) cannot be made with a member of another type. Before this, `omissions=None` read as "no
omission". The owner that would give such an answer raises, so it said nothing (`unavailable`).

`require_program_current` returns nothing or raises. Any answer, `False` included, is `program_unknown`.

### 2. Every failure is typed

- A control row that cannot be read is `control_unavailable`, a database error included. A caller that
  wants to retry a lock timeout or a serialization failure retries the refusal.
- An assertion's emission rule is read like every other record: kind, closed body, exact identity, digest
  and time. It was not decoded before.
- A recorded clock that is not a document is unknown, not a rewritten clock.
- Whatever still escapes a question is `eligibility_unjudged` or `assertion_unjudged` (`unavailable`).

### 3. What an evaluation covers

- **Scope.** Unchanged, and compared with ADR-261 §3, which reads an empty list as unknown. A binding that
  lists something is beyond an evaluation that lists nothing there. Where both lists are empty the check
  accepts, because the pinned journey leaves its sources and representation versions empty in both.
  Whether that may stand for a real source is D-SEM04E-5.
- **Eligibility.** An executed result counts only when its study readout says `eligible_scoped`. A
  descriptive or undecided readout, or a run with no study protocol, is `readout_not_eligible` in every
  environment. The unexecuted fixture result still stands in for its own synthetic environment only.
- **Reasons.** Every reason the evaluation owner gives stands against the result, except the two its own
  ADRs say only name something: `charter_superseded` and `lock_milestone_readout_superseded`. A blocked
  promotion was ignored before. A reason added later refuses until someone lists it.
- **Pending duties.** A lock with a pending milestone duty refuses, as in ADR-261 §8. Remaining
  obligations are named by their owner and do not refuse, there or here.
- **A revised charter** supports no new activation (`evaluation_charter_superseded`) and ends none already
  made (ADR-256 §7, ADR-261 §8).

### 4. The proposal's scope and authors

The binding's scope lies within the mapping proposal's. No owner behind the closure knows the binding's
scope, so nobody else could compare them, and a program without joins was not limited by what it was
mapped for. The proposal's authors are everyone who recorded a version up to the compiled one, as for
reviews. A promotion by the first author of a proposal someone else revised was accepted before.

### 5. When a replay and a promotion were recorded

Neither body states an instant. Their owner must say when they were recorded (`recorded_at_unknown`
otherwise), and the activation takes effect no earlier than either.

### 6. Rows that change ADR-265 §7

| body | judged here | not judged here, and why |
|---|---|---|
| MappingProposal (new row) | artifact, scope, every author up to its version | profile, evidence view, ontology, edges and their scopes, joinability proposals, unmapped selectors, applicability, status, traces: the mapping owner and closure |
| EmissionRule (new row) | artifact, the predicate or relation it emits | expressions, extent rule, evidence selectors: closure |
| EvaluationBinding | also the current eligibility of its study readout, its pending duties and its charter's standing | unchanged |
| ReplayImpact, PromotionDecision | also when the owner recorded it | unchanged |
| SemanticMappingProfile | unchanged | its scope: the mapping owner holds the proposal's scope within the evidence view's. The pinned journey's profile lists sources its binding leaves open, so the two are not compared here |

### 7. Tests that changed

| test | change | intent kept |
|---|---|---|
| three emission-rule tests in `test_assertion_effects.py` | the code is `record_wrong_kind` or `record_not_exact`, not `emission_rule_not_exact` | the same rules are refused at the same member |
| `production_chain`, `Passing` (support) | the readout says `eligible_scoped` | they stay hypothetical positive paths |
| `journey_chain` (support) | its replay and promotion were recorded at the compile's instant | the pinned bodies are unchanged |
| `test_an_executed_failing_or_unlocked_result_is_refused_in_the_synthetic_realm_too` | also needs an eligible readout | an executed result is judged in every realm |
| "activated before its review" and "before its compile" in `test_chain_links.py` | the replay and promotion are older there | each instant is still refused on its own |
| the "mappings" case of `test_a_record_its_owner_no_longer_answers_is_absent` | the owner is asked for the proposal, not one version | an owner with no answer is still absent |

### 8. What the merge did not change

The functions this check calls (`EvaluationRuns.evaluation`, `current_reliance`, `digest_of`, the instants
and `INDEPENDENT_BASES`) are unchanged by ADR-261. The check still reads no metric, group count or cost.
`EvaluationRuns.still` could close the evaluation part of D-SEM04E-2 for a caller that writes in process;
the caller here writes to PostgreSQL, so the limit stays as stated.

## Consequences

- An activation needs more from its owners than before. SEM04A's stores must state when they recorded a
  replay and a promotion.
- A new unprefixed reason in the evaluation owner stops activations until it is classified here.
- A database conflict met while reading a control row is no longer retried by itself.

## Alternatives considered

- **Treat a revised charter as the end of every activation under it.** Rejected: its owner says a revision
  ends nothing.
- **Compare the binding's scope with the profile's.** Rejected: the pinned journey would be refused.
- **Let database errors through for the caller's retry loop.** Rejected: the check promises one kind of
  failure, and the kernel already holds the owning rows before it asks a handler.

## Revisit trigger

The evaluation owner adds or renames a reason; SEM04A lands the replay and promotion stores; or the
operator answers D-SEM04E-5 differently.
