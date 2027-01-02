# ADR-303: F6 is the authority for copies, the repair for what it owes, and only the owner of a layer settles an action

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES04B (158)
- **Requirement ids:** REQ-P2-ADMIN-0014, REQ-P2-RES-0014 (consumer only)
- **Spec:** 09 §7.3 step 8 and §8 (the row "Repair layer/dispatch"); D202 `RepairObligation`; F6 `LayerOutcome`; D202 scenarios R26, R30; ADR-130 to ADR-135

## Context

Two records speak of the twelve layers: the F6 propagation run and `repair_action`. 09 §8 says that `repair_action` "mirrors exact typed LayerOutcome/body". The dispatch note says that D202 does not define a `LayerOutcome`. That is
right, and F6 does.

## Decision

### 1. Who is the authority for what

- **F6** (`engine.provenance`): what became of the copies of a layer, and which barrier stands.
- **`repair_action`**: what one repair still owes, each action with its state.

An F6 record becomes evidence of a repair by exact reference: kind, ID, version and the SHA-256 of its body. The repair never becomes evidence for F6. `PropagationLayers` answers for an action only when the named run is the current
revision, stands behind the barrier of the repair, is the tenant's, and worked on every target.

`engine.release.RepairLedger` is another thing: the repair of code.

### 2. The two lists of states

| state | F6 `LayerOutcome` | D202 `RepairObligation` | settles | needs |
|---|---|---|---|---|
| pending, running | yes | yes | no | a next action |
| requires_decision, unavailable | yes | yes | no | a next action |
| failed | yes | yes | no | evidence and a next action |
| completed | yes | yes | yes | evidence and an end |
| restricted_retained | yes | yes | yes | evidence and a basis |
| uncontrolled | yes | yes | yes | evidence; only P01 and P08 |
| not_applicable | **no** | yes | yes | evidence |

F6 has no word for `not_applicable`, so it never confirms one. A copy that F6 kept although it is to be deleted is `requires_decision`, as F6 leaves such a run.

### 3. Who settles

Anybody with the run's authority may say that an action is running or has failed. A state that closes a duty is taken only when the owner of the layer says the same now (`LayerOwner`), and every owner is asked again at completion.
P08 is `completed` only by a notice or a repair with the recipient. No answer, an error or another type leaves the action open.

**R26.** Tried and failed is `failed`, with the evidence of the try and what to do next. Untried is `pending` or `unavailable`. Evidence is never dropped from an action. The run cannot be completed with it. The other three members of R26 are
shown by landed owners: coarse containment without selective proof by RES04A's plan, the blocked restore by `engine.provenance` (ADR-134).

### 4. Members

| `RepairObligation` | judged |
|---|---|
| `layer`, `action_id` | the plan's; no other can be written |
| `target_refs`, `scope_ref` | the plan's; an update may not change them |
| `basis_ref` | required for `restricted_retained`; never resolved: the owner's answer covers it |
| `state` | the table above |
| `evidence_refs` | bounded; only ever added to |
| `owner` | the caller's word |
| `next_action`, `completed_at` | as the state needs |

| `RepairPlan` | judged |
|---|---|
| `artifact` | its `logical-artifact/1` digest |
| `trigger_ref`, `cause` | `cause` equal to the containment's trigger; both kept by a new plan and by a replacement |
| `base_snapshot`, `affected_scope_ref`, `impact_complete` | against the containment (ADR-302 §5) |
| `obligations`, `required_effect_count` | every layer at least once over the whole containment, no action twice, none said to be worked on, the exact count |
| `expected_heads`, `impact_manifest_ref`, `lineage_manifest_ref`, `program_refs`, `partitions`, `limits`, `full_recompute_oracle_ref` | the shape alone. RES04C states and resolves them, and the acceptance compares heads. |

The writer seals what a planner states (`seal`) and refuses a plan that contradicts itself. RES04C builds the whole of one. The design's own `repair-plan-control` has a digest that does not verify under this profile (D-DATA00F1-3). It is used
for its shape and never stored.

## Consequences

- No action of a real layer can be settled before its F6 adapter lands (D-OPS03-3).

## Alternatives considered

- **Copying F6 outcomes into actions by themselves.** Refused: two repairs may owe different things of one copy.

## Revisit trigger

An F6 adapter lands for a layer, or F6 gains a word for what does not apply.
