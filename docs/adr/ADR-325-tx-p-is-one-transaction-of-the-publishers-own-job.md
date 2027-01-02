# ADR-325: TX-P is one transaction of the publisher's own job

- **Status:** Accepted
- **Date:** 2027-01-02
- **Ticket:** DATA03B
- **Requirement ids:** REQ-P2-ARCH-0001, REQ-P2-EPI-0003
- **Spec:** canonical v0.9.1 §11.1 step 6; 08 §5 step 6 and its failure table; D201 rules 13, 15, 16, 33; the DDL of `engine_release`, `release_scope`, `release_head`, `operation_effect`, `outbox`

## Context

Canonical §11.1 step 6: "TX-P uses publisher's own job/fence and sorted scope/release locks. Verify all required components, current policies, accepted vector and expected prior head, then publish one immutable release vector/head/outbox. A component's latest snapshot cannot publish itself."

## Decision

### 1. The order

1. The tenant's lock; only the last validation of a validated generation; the budget root of the candidate; all rows and components again. No scope waits for this reading.
2. The control rows of the publication scope (to write) and of every included scope (to share), by ascending ID: current control, no barrier.
3. The release head.
4. Every serve use in every scope at its stored epoch, and no open repair that holds anything accepted by the cuts.
5. An effect key that is there already: the same fingerprint is answered with the release that there is, another one is `effect_conflict` (rule 16).
6. The prior head is exactly the one of the candidate, else `stale_head`. The vector is coherent (rule 33).
7. The kernel says that the job may still act, in this transaction.
8. The manifest, the release, its scopes, the head, the effect and one pending outbox row, or nothing.

"Lost publish CAS requires full rebase, never overwrite newer truth" (§11.1): a candidate that lost is not repaired. The generation is validated again, which makes another candidate.

### 2. A publication scope is one tenant's

`release_head` has one row for a scope. So a publication scope is a control scope that a composition gives to exactly one tenant: the same scope for two tenants is refused when the owner is made, and TX-P refuses `publication_scope_taken` if any release in the scope has a publisher of another tenant. Jobs, records, budget root and cancellation are in it. Who chooses these scopes is the operator's (D-DATA03B-3).

### 3. Who is asked

The witness of each scope, the use gate and the owner of open repairs. One that is not connected, raises, or answers anything but a truth value has said nothing, and then nothing is published. A database error stays itself.

### 4. What may be told

The same gates are asked of a release each time it is about to be told (ADR-326 §3).

### 5. After the COMMIT

`published_lower_bound` is the database clock after the locks: nobody saw the release before it. `visibility_observed_at` is set once, by a later transaction that saw it; if nobody could, it stays empty and the release says so. The outbox row is owed work that nobody reads yet. **Published is not delivered**, and nothing here claims a delivery.

| what happens | what is there |
|---|---|
| the publisher dies before the COMMIT | nothing; the kernel runs the job again |
| the COMMIT does not answer | an unknown effect. `recorded` waits for the tenant's lock, which is free only when that transaction has ended, and reads whether the outcome is there |
| cancelled before | `stale_fence`, nothing written |
| cancelled after | the release stays; §11.1: "acceptance first remains" |
| a barrier, an epoch, an ended use or a repair after the validation | refused by its name, nothing written |

## Consequences

- Each refusal writes none of the five rows; `test_publication_pg.py` counts them.
- A publication is refused while the tenant has more than 100,000 accepted assertions, because the question about repairs is bounded (`HELD_MAX`).

## Alternatives considered

- **Repair the prior head of a candidate.** It would publish something that nobody validated.
- **Ask the gates before the locks.** A barrier could be installed in between.

## Revisit trigger

An owner who reads the outbox, or more than one head for a tenant.
