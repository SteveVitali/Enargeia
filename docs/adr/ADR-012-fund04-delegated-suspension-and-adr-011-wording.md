# ADR-012: FUND04 delegated suspension and ADR-011 consequence wording (amends ADR-011)

- **Status:** Accepted
- **Date:** 2026-11-16
- **Ticket:** FUND04
- **Requirement ids:** REQ-POL-0003
- **Spec:** F1 §5 (suspension by operator/policy evaluator; delegated envelopes)

## Context

The reviewer's final recheck raised two nits. (A) ADR-011 §1 let a delegate quarantine but not
suspend, although suspension only narrows and F1 §5 gives it to the operator or policy evaluator.
(B) The ADR-011 Consequences sentence "all recorded state changes come from appointed roles, apart
from quarantine and the opening of exceptions" is inaccurate. A delegate can also record
internal-channel decisions on resources it did not propose (ADR-010 §2), install holds and propose
resources. ADR-011 is immutable, so this ADR corrects both points.

## Decision

1. A current delegation of `policy_evaluator` may **suspend** a resource version, just as any
   appointed or delegated role may quarantine it. Every non-narrowing transition (forward,
   resume, retire) still needs the role by appointment.
2. Corrected statement of who records what. **Appointment only:**
   - forward, resume and retire transitions;
   - field policies;
   - exception closures;
   - hold releases;
   - entitlements;
   - customer-channel decisions.

   **A current delegation also suffices for:**
   - quarantine and suspension;
   - opening an exception;
   - installing a hold;
   - proposing a resource;
   - internal-channel decisions within the delegation's acts and purposes, on resources the
     delegate did not propose.

## Consequences

Delegated authority can narrow (quarantine, suspend, hold, open an exception) and record ordinary
internal research decisions. It can never widen, promote, resume or close.

## Alternatives considered

Keeping suspension appointment-only was rejected. It is safe, but it blocks a delegated
evaluator from performing a restrictive act that F1 assigns to it.

## Revisit trigger

The operator rules on D-FUND04-5, or the delegation contract becomes canonical.
