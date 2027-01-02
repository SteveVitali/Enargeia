# ADR-314: One relation is accepted once; a plan is judged by what was observed, at every reliance

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** RES01D
- **Requirement ids:** none of its own; consumes REQ-P2-RES-0013, REQ-P2-RES-0016, REQ-P2-RES-0007
- **Spec:** canonical v0.9.1 §6.4, §8, §11.3, §12.5; `docs/design/engine-phase2/09_resolution_maintenance.md` §4.5, §6.1, RES-C07; `07` §4.1 and its table of artifacts; D202 `RelationPlan`; E201 `ApplyPlanRequest`; ADR-126, ADR-128, ADR-289, ADR-302, ADR-310 to ADR-313

Corrects ADR-311 §2, §6 and §7, ADR-312 §3 and §4, and ADR-313 §1, §2 and §4, which stay as they were written. Made after an independent review and an audit of 32cece8d.

## Decision

### 1. A lost COMMIT stays unknown (corrects ADR-312 §3)

- Ending the connection never raises and never replaces the error under way. Before, the rollback of a dead connection hid `CommitOutcomeUnknown`, the route said "definitely not", and the key was released.
- `CommitRefusal` has a new attribute, `effect_absent`. The kernel sets it, and only after it looked the effect up under the locks of the change's scopes and did not find it. The sending that did not answer held those locks until it ended, so it accepted nothing and no longer can.
- **Only such a refusal settles an earlier sending.** Every other one leaves it unknown: one that says `NOT_LOOKED_UP`, one without the mark, an error. ADR-312 §3 let every refusal settle whose disposition was not `unavailable`; its test is changed.

### 2. One question, one open or accepted relation (corrects ADR-311 §7, ADR-312 §3 and §4)

The state is kept by question, not by plan, and changed under one lock (`questions.Question`). A question is the contract, the predicate, the two subjects by kind and identifier, and the valid time by its bounds. The words of an extent (`uncertainty_reason`) are no part of it.

| the question | a later plan | its apply |
|---|---|---|
| nothing open | recorded, and takes the earlier one's place | goes on |
| a plan of it is being applied, or its outcome is unknown | recorded; the earlier keeps its place until that is settled, and then makes way | 409 `relation_unsettled` |
| a relation of it was accepted | recorded; the accepted one stays `applied` | 409 `relation_already_accepted` |

- **Always refused once accepted.** No landed owner can say that an accepted assertion was retracted or superseded: the act refuses every change that replaces one (`closure_unowned`). So nobody is asked, and nobody's silence lets a second one through. When such an owner lands, it is to be asked in the same snapshot (D-RES01D-3). Whether and when a relation may be applied again is the operator's question (D-RES01D-4).
- **Inside the transaction** `RelationHandler` refuses the same, also for a stager that does not come through `apply`: by the state of this process, and by the accepted plans that the owning scope has stored, whose lock the kernel holds. The second survives a restart. It reads every accepted plan of the scope, without an index: D-RES01D-2 has the cost.
- **What the 409 tells.** That the same relation is open or accepted, without saying by which plan, by whom or when, even where that plan is withheld from this caller. It is accepted because only a caller who may be told of an own plan of the same question gets it, and so knows both subjects, the contract and the predicate already; and because without it the caller would send a second assertion. `blocked` in the view says the same.
- Another version of a predicate or of a contract is another question. Nothing compares the two.

### 3. Settle first, tell second (corrects ADR-312 §3, ADR-313 §1)

- An apply of any plan of the question first reads whether the earlier sending was accepted, and records it, under who sent it. Only then is this plan judged for telling. A caller who may no longer be told gets the 404 and no more.
- If the stored groups cannot be read, that is said after the judgement: 503 `earlier_outcome_unread`. "Not found" settles nothing by itself: the same change is sent again.
- **A second sending needs the heads of the first**, since it is exactly that change. Other heads are 412 `expected_heads_not_as_first_sent`.
- Over the routes, an apply needs an admission, and a plan that may not be told has none. There, an apply of another plan of the question settles it, **if the first change was accepted**. If it was not, only the same plan, sent again and looked up by the act under its locks, settles it. Where that plan cannot get so far any more (its use was withdrawn, its evidence no longer holds, its activation is no longer eligible, its root is exhausted), the relation stays `relation_unsettled` until the process restarts, for every other plan too. Nothing is accepted twice, but the relation cannot be applied meanwhile. The cure is a lookup of an effect under the locks of its scopes that sends nothing, which the kernel does not offer: D-RES01D-6.
- **An exhausted budget root stops even an apply that would only settle** (429), since the shared protocol asks the root first. The operator allowed two operations to accept an exhausted root (B70), and this is neither. Not changed here: D-RES01D-6.

### 4. Cardinality: the registry's too (corrects ADR-311 §2)

The registered cardinality `one` is read as its landed reader has it (`engine.ontology`, `check_batch`): "under a ``one`` predicate, one extraction never asserts two different values for one subject, identified by its kind and identifier whatever type it names (different extractions may contradict and coexist)". Here that is one frame: if the left subject matches more than one right subject, the check fails and every such plan is a candidate, whatever the contract allows.

**What that leaves open.** One frame is judged. An assertion accepted earlier, from another frame or under another contract, is not compared, and by the quoted text it may coexist.

### 5. Valid time is an observed fact (corrects ADR-311 §2 and §6)

`PairFacts.extent` is the valid time that the contract's own rule gives for exactly this pair, or nothing where nobody can say. It is the duty of the owner of the records to read it from the two records, and never from what the plan states (D-RES01D-1).

- Nothing said is `unknown`. Another extent than the plan's, in its shape or in any bound, fails, and the plan is `contradicted`: what was observed speaks against the relation at that time.
- The shape must be the one that the rule states itself (`extent.kind`), which is the member that the kernel reads, and one field can only give a point, two only a span. **The kernel has no table of modes and shapes to share**: `normalization/emission.py` refuses every mode but `unknown` (D-RES01B-4). The fields of each mode are the rule registry's (`_EXTENT_SELECTORS`), which refuses a rule that breaks them.

### 6. Evidence (corrects ADR-311 §2)

- The observations that state the two keys must be in the effect's `support`. An effect with any `contrary` evidence is not supported: the check is `unknown`, the plan abstains, and the reason says so.
- The effect's support must locate each cell that the contract's `evidence_selector_refs` name, in an observation of that side, as the kernel does for its own proposals.
- `multiplicity_rule_ref` is not judged: it says how witnesses of one pair are counted once, and that is done where the frame is built. The port's text gives it to the owner of the records (D-RES01D-1).
- The predicate's `evidence_requirement_ref` is not judged. No landed owner resolves it (D-FUND05-7).
- A type that its own subject contradicts makes the answer no answer. A type that is not registered fails, also where the predicate names no object type.

### 7. Asked again at the write (corrects ADR-312 §4)

- The uses of the facts that were just read, and the plan's own, are judged each time a plan is relied on. Before, the fresh ones were read and dropped.
- Inside the transaction `RelationHandler` asks those uses and the open repairs about every record that the plan names. **Not asked twice:** the assertion's own `current_policy_binding` in its owning scope, which the act asks itself (`engine/semantic_eligibility/assertions.py`, `_current_use`). No gate of the act asks the repairs, so they are asked here for all.
- A registry that changed since makes a plan `stale` (412), not the request `invalid` (422).

### 8. The reads (corrects ADR-313 §1, §2 and §4)

- **The list judges before it cuts.** It judges the latest 1,000 recorded plans and tells at most 200 of them. So a withheld plan takes no place of another within those 1,000. Every answer says both numbers. Past them the limit of ADR-313 §1 is real: a tenant with more plans does not see the older ones, and withheld plans count for that bound.
- **The history** has the entry of the plan that took its place only if that plan may be told to this caller, since the entry has its author and its time. Every history says that such an entry may be missing. The state still says `superseded`: that is what became of this plan.
- **An apply that could only be refused is not offered**: the view and the apply read the same state (`PlanApplication.blocked`).
- **Every reference of an apply has a schema.** The plan's must be D202's and the activation's C202's, else 422 at that member. The others go to `ApplyEvidence` with the schema they were stated under.

### 9. Texts that ADR-311 did not quote

- **Against `contradicted`**, the strongest: RES-C07 calls the outcome a "supported/candidate/abstained edge plan", without it. For it: D202's `decision` has the word. Still a reading (D-RES01D-4).
- **On the join diagnostics**: canonical §6.4 wants the contract itself to "report eligible counts, duplicate keys, unmatched/null counts, projected/observed fanout, sample coverage and unsearched groups". The conclusion stands: no landed owner gives the rows (D-SEM01C-3).
- **"Compiled join"** (07, table of artifacts): a contract cannot be compiled from its proposal alone. The proposal has no member for the two aliases, the namespace and issuer of each key pair, the condition and evidence rules, or the endpoint types. Somebody must state them, so the contract is a statement of its own that its owner compares with the proposal (D-SEM01C-4).

## Consequences

- No new layer and no new writer. `engine.canonical_commits` marks its own refusals; no rule of it changed.
- An accepted relation cannot be planned to acceptance again, also where an operator would want it.
- A frame that gives a `one` predicate two values is a candidate even under a `many_many` contract.

## Alternatives considered

- **Settle when the group is not found.** Rejected: the COMMIT may still be under way.
- **Settle while the admission is made.** Rejected: it would pass the budget question by.
- **A 404 for a question that another plan holds.** Rejected: the caller's own plan is there, and the view shows it.
- **A second table of extent modes.** Rejected: the rule's own members say it.

## Revisit trigger

An owner that retracts or supersedes accepted assertions; the operator's answers to D-RES01D-4 and D-RES01D-6; an owner of `PairObservations`.
