# ADR-343: A blocking policy declares its passes, and two of the six families can be run

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** RES02A
- **Requirement ids:** REQ-P2-RES-0003
- **Spec:** 09 §5.1; canonical §12.3; D202 `ResolutionTask`, `BlockAccounting`; dispatch questions 3 and 4

## Context

`blocking_policy_ref` and `policy_ref` are bare references; the packet has no body for either. 09 §5.1 lists six families of passes. A pass that is listed and cannot be run must not look like one that found nothing.

## Decision

1. **The blocking policy is this ticket's record** (`BlockingPolicy`, sealed, closed shape): the relation, the rule for nulls, and up to 16 passes in order, each with its family, its exact predicate, its qualifiers, its number of partitions and its two bounds (records of one key, pairs of the pass). `declare_policy` records one. It activates nothing. No route leads to it (D-RES02A-2).
2. **The families:**

| family | runs | why |
|---|---|---|
| scoped identifier | yes | issuer, namespace and literal of an accepted identifier, and each declared qualifier (program, epoch), exactly as held in the index table |
| native cross-reference | yes | two entities whose accepted source links, under one predicate, name the same target record. Equal target, not equal entity |
| normalized name with a scope | no | `no_name_normalization_is_registered` |
| address and time | no | `no_address_components_are_registered` |
| lexical or embedding | no | `no_text_configuration_and_no_embedding_model_is_registered` |
| spatial | no | `no_rule_that_normalizes_a_geometry_is_registered` |

3. **A family that cannot be run may be declared.** It has one row, `unavailable`, with an unknown number, in every run of the policy. So a search under that policy is never complete.
4. **The resolution policy is another owner's** (RES02B, 171). Its port `PolicyStanding.may_run` is asked whether exactly this policy is activated for the relation and names exactly this blocking policy and feature program. Only the value `True` says yes; an owner that raises, answers nothing or something truthy has not said it. **No owner is connected, so in production every task is refused `resolution_policy_not_active`.**
5. A predicate of a pass has to be registered with the kind of value that its family needs (`pass_predicate_differs`).

## Consequences

- A policy with any of the four other families can show candidates, and never that there are none.
- The reasons are constants of the code. Who registers a configuration changes them in the same change.

## Alternatives considered

- *Exact equality of the raw name as the third family.* 09 says normalized, and an unnormalized comparison under that name would claim more than it does.
- *Accept a task whose policy nobody activated, marked as a trial.* Nothing in D202 carries such a mark.

## Revisit trigger

RES02B lands a policy owner, or a text, address, geometry or embedding registration lands (D-DATA03A-1).
