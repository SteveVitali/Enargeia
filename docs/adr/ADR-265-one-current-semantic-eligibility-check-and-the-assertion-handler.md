# ADR-265: One current semantic eligibility check, and the assertion handler over it

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** SEM04E (151)
- **Requirement ids:** none stamped (contributor only)
- **Spec:** 07 §6.2 `activate`, §8.2, §R1.1; C202 `semantic_constraints_not_proved_by_json_schema`, `x_review_mutation_guards`; D201 `x-semantic-rules` 11, 19, 22, 37; D202 `x_required_semantic_checks/0`

## Context

A C202 `ActivationBinding` names a program, its closure, reviews, evaluations, replay, promotion, task
policy, scope, authority, epoch, generation and predecessor. Each record can be well formed while
something behind it has changed. The contract asks for one check inside the caller's transaction, used by
every path, and no new record, token or operation. Some owners behind the chain have not landed.

## Decision

### 1. One judgement, asked again on every path

`engine.semantic_eligibility.SemanticEligibility` has two entry points over one judgement.
`require_activatable` judges a binding about to be activated; `require_current` judges one a caller relies
on. Both raise `EligibilityRefusal(kind, code, pointer)` at the first link that does not hold. `Eligible`
lists what was read. It is not permission, and no owner accepts it.

Nothing is stored or remembered, so the normal, retried, completed and recovered paths of a caller are the
same call. The canonical kernel answers a completed effect with its original receipt and does not dispatch
the content handler again. DATA02D must therefore run `require_current` itself before it returns a receipt
(D-SEM04E-3; `test_eligibility_pg.py` pins both halves).

### 2. Every link by exact identity

An owner returns the body it holds, and the digest is recomputed from that body by the owner's identity
rule. The check requires the reference, the body's own `artifact` and that digest to be equal, and decodes
the body through the one C202 decoder. A record the owner no longer holds at its head is stale. The
closure, joins, policy and evaluations are judged again by their owners (`rejudge`, `current_use`,
`policy_omissions`, `current_reliance`), never by a copy of their rules.

### 3. Owners that do not exist yet answer unknown

`LandedOwners` reads the program, review, join, policy and evaluation registries. No owner has landed for
activation, promotion and replay records, the plans they cite, release authority, reviewer roles, or the
value C202 calls `control_generation`. Those are ports, and `UNCONNECTED` answers unknown to all of them
(D-SEM04E-1). Nothing in the shipped runtime constructs the check, and nothing would be eligible.

### 4. Rules this ticket had to decide

1. **Environment.** The realms `synthetic` and `synthetic-fixture` have the environment
   `synthetic_contract_fixture`; `evaluation` and `production` have their own. Any other realm is refused.
   A synthetic chain can never satisfy another realm.
2. **Evidence.** An evaluation counts when it passed, completed and has a standing lock. The journey's
   designed expectation (`design_expected_unexecuted`) is accepted only in the synthetic environment, and
   only when it is wholly unexecuted. Production also needs independent truth and a run outside a fixture
   environment. Every evaluation the binding lists must count. No threshold is adopted, so every landed
   run is `inconclusive` and is refused.
3. **Reviews.** The cited review must be the last decision on its subject, say `reviewed`, and come from
   someone who authored no version up to the one reviewed, by recorded authorship. An approval that leaves
   a required claim unresolved does not activate, although its owner lets a program be compiled and
   measured under it. C202 pair SEAM-REVIEW-UNSUPPORTED expects no activation in that state.
4. **Promotion.** Its approvals are exactly the reviews judged here, and its readouts exactly the
   binding's evaluations. Its recorded author did not author the mapping proposal. Modes D0 and D1 run no
   model. D2 to D4 are not told apart here; the packet gives no rule this check could apply.
5. **First mapping.** A null baseline, the cause `first_mapping` and no predecessor go together. Otherwise
   the baseline is the predecessor's program. The impact's expected heads must still be current when the
   binding is activated, but not afterwards, because the activation's own commits move them.
6. **Scope.** The binding's scope lies within the join, policy, evaluation and promotion scopes. An empty
   list restricts nothing, so an empty list inside a listed one is wider and is refused.
7. **Time.** Instants are compared exactly. Intervals are half open. The binding expires no later than its
   policy and promotion, and takes effect no earlier than its reviews, compile and evaluations. A record
   dated after the judgement is `clock_behind_records` (unavailable).
8. **Unknown.** An owner that raises, answers another type or says nothing is `unavailable`, and never a
   default. Only the exact values `True` and `False` answer a yes or no question.

### 5. The assertion handler

`AssertionEligibility` is the `assertion_effects` content handler (D-DATA02C-2). It judges each cited
activation for the proposal's owning scopes, then checks the assertion against that program: its rule,
predicate, mapping profile, join and model; its evidence, clocks and replacements; and its current use for
`derive`. The owner comes from the registered predicate version. It judges an activation once per call and
confirms it after the last item. Refusals reach the kernel with the same code and disposition.

It reads no native table. Observations, batches, capture clocks and replaced assertions come from the
`AssertionEvidence` port, subjects and targets from `NativeReferences`, and the predicate signature from the
ontology owner through `PredicateSignatures` (D-SEM04E-4). A native link to a source resource is refused,
because no seam resolves that version yet. The handler can say that the cited observation is
the accepted one and that its clock was not rewritten. It cannot say that the content at a locator supports
the claim (D-SEM03B-7).

### 6. Lock order and check to use

1. Control scope rows, ascending, `FOR SHARE`, until the caller's transaction ends.
2. The stores' own locks on the caller's connection.
3. The in-process registries, each under its own lock for one read.

A concurrent change to a control row waits for the caller. The in-process registries are not isolated by
the transaction. `confirm` therefore judges everything again right before the caller's first write, and
refuses unless every identity is unchanged. A change after `confirm` is not seen (D-SEM04E-2).

### 7. Every member of every interpreted body

"Schema" means the closed C202 schema fixes it. "Closure" means the program owner judges it again.

| body | judged here | not judged here, and why |
|---|---|---|
| ActivationBinding | artifact, program, manifest, compile, profile review, evaluations, replay, promotion, policy, authority, scope, state, environment, epoch, generation, effective and expiry times, predecessor | effect_key, effect_fingerprint, outbox_ref, writer: DATA02D's body, reference and sidecar equality |
| SemanticProgram | artifact, manifest, proposal, compiler, profile, operator registry, emission rules, joins, models, deterministic | mapping_edges, ontology, input and output schemas, transform library, runtime, budget: closure; execution_mode: schema |
| DependencyManifest | artifact, entries | closure_complete, cycles_allowed, resolution: schema and closure |
| CompileRecord | artifact, program, manifest, proposal, compiler, checks, status, compiled_at | diagnostic_refs: diagnostics of a passed compile, information only |
| SemanticReviewDecision | artifact, subject, decision, reviewer, authority, independence, unresolved claims, decided_at | evidence_refs: the review owner resolved them; canonical_activation: schema |
| EvaluationBinding | artifact, program, manifest, policy, scope, evidence class, result, truth basis, completed_at | charter, oracle, input manifest, metric readouts, limits: the evaluation owner (`current_reliance`) |
| ReplayImpact | artifact, program, manifest, baseline, cause, status, complete scope, withheld count, unavailable reasons, expected heads, repair plan | input batches, affected assertions, queries and dependencies: the replay owner, SEM04A |
| PromotionDecision | every member | none |
| TaskPolicyVersion | artifact, scope, expiry, method, models, review role | task_kind, tools, sink, fallback, input and result schemas, budget: `policy_omissions` and the task owner; canonical_write_authority: schema |
| ModelProgramVersion | its exact reference, in the closure and allowed by the policy | its content: `policy_omissions` and closure |
| ApprovedJoinContract | artifact, proposal, review, scope | the rest: `current_use` and closure; grants_identity_equivalence: schema |
| SemanticMappingProfile | its exact reference, its reviewed lineage and authors | the rest: the profile owner and closure |
| AssertionProposalV2 | activation, program, rule, predicate, mapping, join, model, operation, value, object, subject, support, contrary, replaces, cause, times, clocks, use binding | polarity, origin, extents, output grain: signature port and schema; extraction, native preservation, anomalies, conflict group: carried unchanged for their owners; knowledge_commit: the kernel |

### 8. The questions the reviews of earlier tickets raised

Each answer has a test in `tests/engine/semantic_eligibility/` that fails without it. The run ledger
records the removal mutants.

| question | answer | tests |
|---|---|---|
| Is every link resolved by exact identity? | §2. Nested links too: the proposal, joins, models, plans and prior binding | `test_one_changed_link_refuses`, `test_a_reference_with_another_digest_resolves_nothing` |
| Is every field of the rule covered? | §7 | `test_one_changed_link_refuses`, `test_an_assertion_that_breaks_one_rule_refuses` |
| Is the state judged the state acted on? | §6, with the in-process limit stated | `test_no_other_writer_changes_a_scope_between_the_check_and_the_callers_commit`, `test_a_change_between_the_check_and_the_effect_refuses` |
| Does an outage refuse and record nothing? | §4.8 | `test_an_owner_that_raises_said_nothing`, `test_a_malformed_answer_is_no_answer`, `test_a_refusal_reaches_the_caller_unchanged_and_writes_nothing` |
| Can a judgement be dated before its records? | No, §4.7 | `test_one_changed_link_refuses`, `test_confirmation_never_runs_before_the_judgement_or_past_expiry` |
| Groups or rows? Is an unknown cost known? | Every listed evaluation and review must hold, not one of them. The check reads no metric, group or cost; those stay with the evaluation and comparison owners, and an evaluation they leave inconclusive is refused | `test_the_landed_chain_ends_at_its_inconclusive_evaluation` |
| Can a synthetic realm authorize production? | No, §4.1 and §4.2 | `test_the_fixture_activation_is_refused_in_every_other_realm`, `test_the_production_rules_admit_only_executed_locked_independent_evidence` |
| Is independence taken from recorded authorship, now? | Yes, §4.3 and §4.4 | `test_the_recorded_author_of_a_revision_is_never_its_reviewer`, `test_one_changed_link_refuses` |

## Consequences

- Every consumer gets the same answer from the same code, and pays for the whole chain on every call.
- Nothing is eligible until D-SEM04E-1's owners land and a threshold policy is adopted.
- The kernel's completed-effect answer needs its caller's own check.

## Alternatives considered

- **Return a sealed token and accept it later.** Rejected: that is a cached approval.
- **Dispatch the handler again on a replay inside the kernel.** Rejected here: it changes the kernel's
  contract for every subtype, and DATA02D already owns the path that needs it.
- **Read the control generation from an existing column.** Rejected: no owner says which stored value it
  is, and a guess would make a stale activation look current.
- **Let an approval with open required claims activate.** Rejected: an approval is not an activation.

## Revisit trigger

SEM04A lands the activation, promotion and replay stores; an owner defines `control_generation`; the
registries become durable; or the operator adopts a threshold policy or a meaning for modes D2 to D4.
