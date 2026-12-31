# ADR-297: A contained scope is held whole, and its barrier names what is owed without saying that any of it is done

- **Status:** Accepted
- **Date:** 2026-12-31
- **Ticket:** RES04A
- **Requirement ids:** REQ-P2-RES-0009
- **Spec:** 09 §7.2, §7.3; canonical §11.4; E201 `arch_c16_4`, `BarrierInspection`; ADR-112, ADR-113 §7

## Context

`arch_c16_4` was `unsupported` until this ticket. A barrier belongs to a control scope. Neither its rows nor its evidence name the records it was installed for. D-OPS01-9 asks for the obligations in its document.

## Decision

### 1. The operation

It is one more handler of the operations owner that exists, through an optional `ScopeImpact`: scope ID to `ContainmentPlan`. The connected answer is `whole_scope`: the scope and every
consumer domain held. Nothing narrower can be shown, because nobody states a barrier's records. The receipt is `partial`, "0 of 9 consumer domains that answered".

| case | answer |
|---|---|
| direction `inbound` alone, or any `edge_kinds` | 422 `impact_not_narrowed` |
| a root that is not this scope | 422 `root_not_of_the_barrier` |
| a cut that is not the scope's latest control | 409 `control_head_differs` |
| a retired scope | 409 `scope_retired` |
| an unknown or hidden scope | 404 |
| no owner connected | 503 `impact_provider_unavailable` |
| an owner that raises, or answers another type or less than the whole scope | 503 `impact_provider_unanswered` |

`max_depth`, `max_nodes` and `max_edges` change nothing: the answer is one scope.

### 2. What is owed

`required_obligations` has the twelve of ADR-295 §3 for a scope whose semantic barrier is installed and not retired, which has recorded control evidence, and whose owner is connected. In every other case the list is empty
**and** the document says `required_obligations_unavailable`. An empty list alone would read as nothing owed.

A barrier never reopens on this. With an owner connected the reason is `impact_incomplete`, otherwise `impact_provider_unavailable`. RES04B records the obligations' work.

### 3. Members of `BarrierInspection`

| member | where |
|---|---|
| `required_obligations`, and its omission | §2 |
| `reopen_eligible` and the block reason | §2 |
| `repair_refs` | empty: no repair run exists before RES04B |
| `installed_at` | unchanged: ADR-113 §7; the time for a scope that was never controlled is OPS04's |
| `id`, `scope_refs`, `reason`, `current_generation`, `evidence_refs` | unchanged: OPS01's |

## Consequences

- D-OPS01-9 is PARTIAL: the obligations are named, not tracked, and only in the case of §2.
- In the shipped runtime no owner is connected, so nothing changes there.

## Alternatives considered

- **Guess the records from the time or the reason of the barrier.** Rejected: that is a selective proof nobody has.
- **A second barrier owner.** Rejected: OPS01 is the one.

## Revisit trigger

Control evidence that names the records it was recorded for; RES04B's repair runs.
