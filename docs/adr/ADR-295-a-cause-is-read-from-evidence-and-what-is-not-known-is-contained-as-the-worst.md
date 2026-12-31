# ADR-295: A cause is read from evidence, and what is not known is contained as the worst

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES04A
- **Requirement ids:** REQ-EVENT-0002, REQ-P2-RES-0009
- **Spec:** 09 §7.2, §7.3 steps 1 to 3; canonical §11.4; D202 `RepairPlan`, `RepairObligation`; D202 scenarios R11, R12, R13, R26

## Context

09 §7.2 lists what each trigger contains and what it may change. No landed code reads a change's cause. The F6 layers and D202's obligations name the owed work, but `RepairRun` is RES04B's.

## Decision

### 1. Causes

`cause_of(Evidence)` gives one row of `TRIGGERS`, or `Unclassified`. The caller states what it knows, and `None` means that nobody states it.

- A first look (`baseline`), a repetition and a limited absence are no events, close nothing and need no repair.
- A complete frame shows only that a record is not in the named view.
- A correction or withdrawal is one only if the publisher itself declares it.
- A changed mapping, program, model or ontology is `system_interpretation`: our reading, never a source event.
- A contradiction that nobody withdrew is `conflict`: disputed. The last to arrive does not win.
- A restoration reopens nothing.
- A cause of one tenant's private record carries `private_to`.

No cause, several at once, an unknown kind of artifact or a member that decides and is unknown is `Unclassified`, and that is held as strictly as a withdrawal.

### 2. The containment plan

`contain` joins an impact with its cause. The plan holds every node that is reached and every one that may be. A scope nobody came to is held whole, and a domain nobody answered for keeps its release closed. A node the graph
never read is held too. `selective_proof` is true only for a complete impact.

Components are planned whole, in batches of at most 1,000 nodes. One that is larger is `oversize`: it needs a staged generation or a new baseline. It is never cut to its
first 1,000 (09 §7.3 step 3: "No silent ceiling increase or first-N promotion").

`contain_scopes` is the coarse form for when the records can no longer be named (R26). `whole_scope` is that for one control scope.

### 3. Obligations

`obligations` gives D202's twelve, one for each F6 layer, with the owner F6 names. Each is `unavailable` and says what it waits for. None is `completed` or
`not_applicable`: both need evidence. Members: `layer`, `action_id`, `target_refs` (semantic layers only), `scope_ref`, `state`, `evidence_refs`, `owner`, `next_action` are stated; `basis_ref` and `completed_at` are null until RES04B.

### 4. Clauses of REQ-EVENT-0002

| clause | here |
|---|---|
| classify baseline, historical, newly observed, source, mapping, identity, policy, private causes from evidence | §1 |
| preserve same-claim ID and explicit distinct successors | the ID stays with its version in every node and answer; a successor is accepted by RES04C (166) |
| bounded coherent corrections with expected heads | batches of whole components (§2) and the exact base; the correction itself is RES04B and RES04C |
| original knowledge and delivery history | an answer at a cut has the state of that cut, and reading changes no clock (R10); delivery is not reached |

## Consequences

- Nothing here installs a barrier, starts a repair or changes an assertion.
- A caller that states too little gets the strictest containment, not an error.

## Alternatives considered

- **Infer a correction from a changed value.** Rejected: 09 §7.2, "Changed bytes alone are not a source event".
- **Default an unknown cause to a new observation.** Rejected: it would contain nothing.

## Revisit trigger

RES04B's repair state machine; an owner that records the evidence of a cause.
