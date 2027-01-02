# ADR-311: A relation plan is decided by its checks, and never by who states it

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** RES01D
- **Requirement ids:** none of its own; consumes REQ-P2-RES-0013, REQ-P2-RES-0016, REQ-P2-RES-0007
- **Spec:** canonical v0.9.1 §11.3, §12.1, §12.5; `docs/design/engine-phase2/09_resolution_maintenance.md` §4.5 (step 8, joins), §6.1, RES-C07; D202 `RelationPlan`, `ConstraintCheck`; C202 `ApprovedJoinContract`; D202 fixture R05; ADR-122, ADR-188 to ADR-190, ADR-270 to ADR-273

## Context

A caller states one relation between two subjects as a closed D202 `RelationPlan`. Its body has the caller's own `checks`, `decision` and `effect`. 09 §6.1 says who decides: "D202's relation planner consumes that registry and a C202-approved JoinContract. It verifies operand grain and namespace, candidate/frame completeness, required evidence, cardinality and temporal compatibility before staging an edge assertion."
The registry of predicates, the contracts, the join over a whole frame and the judgement of one pair have landed owners. Nobody made a plan from them.

## Decision

`engine.relation_planning` is the one relation planner. It is a Django-free library, in process, without a worker, a route or a grant.

### 1. What the server states

The artifact's ID, version and digest, every check and the decision are the server's. The caller's are read for their shape alone. Every plan says `identity_claim: false`, as the schema requires.

### 2. The ten checks

Each is a `ConstraintCheck` with its verdict, a reason in words, and the exact contract with the plan's evidence where it rests on that.

| check | asks | answered by |
|---|---|---|
| `predicate_signature` | is the contract's predicate registered and active | `OntologyRegistry` |
| `endpoint_types` | are both subjects as their owner states them, of the types of the contract and of the predicate, in this direction | `endpoint_admits` (new in `engine.ontology`), `judge_pair` |
| `operand_grain` | are both at the contract's grains | the facts and the contract |
| `key_authority` | is every key authoritative, in the contract's namespace, by its issuer | `judge_pair`, and the key's own basis |
| `key_equality` | is every part equal, none missing | `judge_pair` |
| `contract_conditions` | does every condition of the contract hold | the owner of the records |
| `frame_complete` | was the whole frame seen | the same |
| `cardinality` | does the whole frame keep the contract's cardinality for this pair | `join_frame` |
| `required_evidence` | is the key of each subject stated by an observation that the plan names | the same |
| `valid_time` | do the two records share a time, of a shape that the contract reviewed and the predicate allows | `judge_pair`, the contract's extent rule, the registry |

The join is the interpreter's `join_frame` and the judgement of the pair the contract owner's `judge_pair`. There is no second one. No count and no score enters.

### 3. The decision

In this order: a failure of `key_equality`, `contract_conditions` or `valid_time` is **contradicted**, because something observed speaks against the relation; any other failure is a **candidate**; any unknown is **abstained**; otherwise **supported**.

- For the candidate: RES-C07, "failure preserves candidate without canonical promotion"; 09 §6.1, "An approximate name/address match produces a candidate association, not equality".
- Keys that differ contradict only where they identify. If one is approximate, the plan stays a candidate.
- Several matches beyond the cardinality are all kept as candidates, or the plan abstains, by the contract's ambiguity rule: 09 §4.5, "if observed multiplicity violates a declared one-side uniqueness, retain candidates/abstain according to ambiguity policy; never first-match selection".
- The line between `contradicted` and `candidate` is a **reading**. The schema has both words, and no text says which check gives which (D-RES01D-4).

### 4. The effect

An effect is kept with a supported plan only: canonical §11.3, "candidate/abstained relations cannot enter the supported edge index". It must be one new assertion of exactly this relation: the same subjects, predicate, valid time and contract, its evidence exactly that of the plan, and the ontology owner's own signature check. A plan that is not supported is recorded without it.

- **A supported plan without an effect** says that the sources support the relation. It holds no assertion, so there is nothing to apply.
- **A source record is never made an entity.** It travels as the exact native link in `value`, with `object` null (D202 `x_required_semantic_checks/20`); anything else is refused `incompatible_schema`.

### 5. No composition

Canonical §12.5: "A two-hop supported path is not automatically an inferred fact"; "Default is no rule". No inference rule is registered here. A plan that cites a relation as its evidence, or whose effect is of origin `inference`, is a typed refusal, `composition_unregistered` (09 §6.1, "Unsupported predicate composition is a typed refusal"). Two hops are two plans, each with its own evidence. This is the composition clause of REQ-P2-RES-0007 that D-RES01C-7 routed here: the refusal is delivered, and no rule.

### 6. Who says what was observed

`PairObservations` is the port to the owner of the observed records. **No landed owner answers it**: the kernel builds frames only inside the run of an activated program. Nothing is connected, and every creation is then 503 (D-RES01D-1). An owner that raises, answers nothing, a truthy value, another type, a word outside the closed vocabulary, or facts about another pair has said nothing: `pair_facts_unknown`, and nothing is recorded. "May not be used" and "nobody knows" are the same refusal.

### 7. History, later plans and limits

- No operation revises a plan. A later one about the same question (contract, predicate, both subjects, valid time) takes the place of an earlier one that was not applied, whatever either decided. The earlier stays readable as `superseded`. An applied one stays `applied`. That a later plan takes the place of an earlier one is a **reading** (D-RES01D-4).
- A plan is judged again each time somebody relies on it. If its contract is no longer current, or a check no longer passes, it is not applied.
- The schema allows 100,000 evidence references and as many checks. More than 1,000 of either is refused before anything in the list is read; a frame holds at most 10,000 records and its facts at most 100 uses.
- Plans live in process, like the proposals and contracts they rest on (D-RES01D-2).

### 8. R05

Synthetic only. `P at_site Z` and `L at_site Z` are supported, each under its own contract and evidence; `U`, which shares only a street, is a candidate without an effect; no plan states an identity; `actual_J01_pass` stays false, and nothing here can make it true.

| behaviour | schema only |
|---|---|
| both edges and their evidence; `U`; each change that stops an edge being supported: an approximate, reused, foreign or missing key, different keys, another grain, type or direction, a frame that may lack records, a second match, no evidence for one side, times apart or unknown, a false or unknown condition, an inactive module | `identity_claim: false`, a constant of the schema; `actual_J01_pass`, which is a human and source gate |

## The two routed duties

**D-SEM01C-4, a way over HTTP to record an `ApprovedJoinContract`: not delivered, because no act is named.**

- For one: this ticket's Goal, "full ApprovedJoinContract bodies"; 07 §4.1 says what a contract must answer; 07's table, "SemanticReviewDecision / ApprovedJoinContract | Review exact proposal/profile".
- Against: E201 has one route for approved joins, `e201_semantic_joins_get`, and it reads. No operation takes the contract as its input: the five operations here take a plan or an apply, and `e201_semantic_join_proposals_post` a proposal. The input of a review (`ReviewInput`) has no member for the body of a contract.
- So no route is added. This package consumes full contract bodies and judges by them. Next owner: REC.2 (the contract gap), after the operator's answer.

**D-SEM01C-3, the join diagnostics job of `sem_c04_7`: not delivered, because its input cannot be read.**

- For it: 07 §4.1 lists the counters ("left/right eligible counts, distinct keys, duplicate-key distributions, unmatched/null counts, projected and observed output rows, per-key fan-out, sample coverage and maximum affected groups"), and `join_frame` exists.
- Against: 07's table, "diagnostic job only admitted snapshots". No landed owner gives the rows of an admitted snapshot outside an activated program; the port of §6 answers about one pair under an *approved* contract, and the job runs over a *proposal*. No C202 or E201 body holds those counters, and the result of the operation is a `StatusDocument`. A job over an unconnected port that records a shape of our own would claim more than it does.
- The 503 `join_diagnostics_unavailable` stays. Proposed next owner: SEM04A (168), which replays drafts over admitted records; the counters' body is REC.2's.

## Consequences

- An association can be planned, kept and explained without an assertion being written.
- `engine.ontology` exports `endpoint_admits`, `engine.semantic_proposals` its `VersionBook`, `engine.semantic_acceptance` `subject_key`. No rule of theirs changed.

## Alternatives considered

- **Take the caller's checks and compare them.** Rejected: a wrong one would still need a server's answer, and then it alone counts.
- **Refuse a plan that is not supported.** Rejected: 09 wants the candidate preserved, and the decision enum has four values.
- **Let the candidate keep its effect, marked as such.** Rejected by §11.3.

## Revisit trigger

An owner of `PairObservations`; a registered inference rule; the operator's answer to D-RES01D-4.
