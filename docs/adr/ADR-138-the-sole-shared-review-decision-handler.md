# ADR-138: The sole shared review-decision handler

- **Status:** Accepted
- **Date:** 2026-12-22
- **Ticket:** DISC01A (122)
- **Requirement ids:** REQ-P2-DISC-0001 (shared compound duty; fixture-verified only)
- **Spec:** docs/tickets/122_DISC01A__catalog-identity-and-frozen-source-groups.md (AC3, AC-UI);
  E201 `sem_review_decisions_create`, `ReviewInput`, `/x-command-protocols/review`; C202
  `SemanticReviewDecision`, `ArtifactRef`, logical subject

## Context

AC3 asks for the sole shared review-decisions handler with full typed `ReviewInput` and
`SemanticReviewDecision`, an independent reviewer and current target-kind, provider and permission
checks; later domains register their exact validators, and unlanded kinds stay unavailable with
no early scope grant. The review protocol fails on self review where forbidden, unavailable
evidence, a changed artifact and a missing rubric.

## Decision

1. `engine.review_decisions` (layer `review_decisions -> codec`) owns `ReviewTargets` (immutable,
   one owner per exact kind, `with_target`), the `ReviewTarget` protocol (the kind's own
   permission, its current exact subject with authors and published rubric, the evidence a review
   may cite, its own validator) and `ReviewDecisionBook` (in-process, append-only; D-DISC01A-3).
2. Check order, each refusing before any change: a representable decision (`approve` ->
   `reviewed`, `reject` -> `reject`, `request_changes` -> `needs_evidence`; `abstain` records no
   decision and is refused 422 `decision_unrepresentable`, D-DISC01A-5); exact references
   (candidate, rubric, readouts, impact); a registered target for the candidate's kind (else 503
   `review_kind_unavailable`, before any reference is read); the kind's permission in the current
   grant (403); the subject exists (404) and the cited version is current (409); independence
   (403 `self_review`); the exact published rubric (422); every cited rubric, readout and impact
   available (422); the kind's validator (422).
3. The decision document is the C202 `SemanticReviewDecision` (checked by the one schema
   validator in tests): server reviewer, `independent_of_author` computed, `decided_at` the
   server clock, `canonical_activation: false`, `required_unresolveds` the remaining obligations
   as cited, without losing identity (`<schema_uri> <kind>:<id>[@<version>#<digest>]`; they are
   the reviewer's statement of what stays owed, recorded and not resolved here), `evidence_refs`
   the target's `ArtifactRef`s of the cited rubric, readouts and impact, and
   `reviewer_authority_ref` a `ReviewerGrant` `ArtifactRef` whose digest (and id,
   `grant:<digest>`) is SHA-256 of the codec bytes of the exact grant binding (principal, tenant,
   realm, purpose, permission, policy epoch). Identity: an opaque random id, version `1`, schema
   version `1`, digest the codec's `logical-artifact/1` (the C202 logical subject). The recorded
   document is frozen and read only through deep copies.
4. `engine.workbench.review_decisions.ReviewDecisionsOwner` installs the one handler under the
   purpose `semantic review` (route `REVIEW_DECISION_ROUTES`, collection admission); the receipt's
   `target_ref` is the candidate and its `result_refs` the exact decision. There is no read
   route. The shipped runtime connects no owner (typed 503); no production kind is registered
   (the semantic kinds' owners are SEM01B/SEM01C and later). The evaluation module mounts
   `ReviewDecisionPanel`; the test server adds `add_review_candidate` over a synthetic
   `FixtureProfile` kind.
5. **Time of check.** The target's checks run before the book's append, outside any target lock:
   in this in-process build a candidate could change between its check and the append. The
   decision binds the exact version it checked (`subject_ref` digest), so a consumer that relies
   on it compares that digest with the version it activates; a re-check under one transaction is
   owed with the durable book (D-DISC01A-3).

## Consequences

Later owners register their exact kinds and consume `ReviewDecisionBook.decisions`. An approval
is only a review decision: activation and grants stay with their owners.

## Alternatives considered

- *Map `abstain` to `needs_evidence`*: rejected; abstaining is not a request for evidence and
  C202 has no abstention value, so recording one would misstate the reviewer.
- *Register catalog objects as a review kind now*: rejected; no owner consumes such decisions yet
  (readiness transitions are DISC01B's), so it would be an early, unconsumed grant surface.

## Revisit trigger

The first semantic kind registers a target, the durable decision store lands (D-DISC01A-3), or
REC.2 reconciles the abstention value (D-DISC01A-5).
