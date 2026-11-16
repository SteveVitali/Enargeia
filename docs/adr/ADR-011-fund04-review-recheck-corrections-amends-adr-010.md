# ADR-011: FUND04 review-recheck corrections (amends ADR-010)

- **Status:** Accepted
- **Date:** 2026-11-16
- **Ticket:** FUND04
- **Requirement ids:** REQ-POL-0001, REQ-POL-0003, REQ-POL-0009
- **Spec:** F1 §§3, 5, 4 row M12; F6 §§2, 6

## Context

The independent reviewer rechecked ADR-010's fixes. Two were only partial: delegated lifecycle
transitions, and `-00:00` handling in the schema validator. ADR-010 §2, §4 and §7 overstated what
the code covered. The recheck also found five new defects: N1 a refused exception write
corrupting the registry, N2 mutable decision dimensions, N3 a seal that missed projection and
tenant, N4 epochs not bound to their registry, and N5 the correction-notice reading. ADR-010 is
immutable, so this ADR records the corrected decisions and governs where the two conflict.

## Decision

1. **Lifecycle transitions are appointment-only, except quarantine.** A delegation never moves
   the lifecycle forward, resumes it, suspends it or retires it; a delegate may only narrow
   (quarantine). This corrects ADR-010 §2, which implied the delegation scoping was complete.
2. **A refused write leaves no state.** Exception history is written only after every check
   passes (N1). Before this fix, any caller-asserted actor could make the registry unusable.
3. **Typed views are read-only all the way down.** `AdmissionDecision.dimensions` is a
   mappingproxy (N2).
4. **A seal covers all content.** An evaluation's seal binds its canonical record bytes plus
   `tenant_id`, the full `projection` (included and omitted) and the registry `authority_id`. A
   binding's seal binds its record bytes plus `executable`. Every registry has a random
   `authority_id`, and the gate refuses an evaluation from a different registry even at an equal
   epoch number (N3, N4). This corrects ADR-010 §4.
5. **`-00:00` is rejected by the schema validator itself**, so every date-time is covered,
   including fields that are validated but never parsed. This corrects ADR-010 §7.
6. **Correction notices use their own admitted envelope.** `notify_correction` is evaluated over
   the inputs the notice actually uses: a separately admitted first-party delivery or service
   envelope, which must itself be `active`. It never lists the withdrawn payload resource. A
   suspended payload therefore does not disable a necessary notice, and a notice that would read
   the payload is denied (N5; F1 M12, F6 §6). FUND04 exempts no resource from its lifecycle or
   hold checks. This reading joins D-FUND04-5.

## Consequences

- Delegated agents can execute and narrow but never advance a lifecycle. All recorded state
  changes come from appointed roles, apart from quarantine and the opening of exceptions.
- A correction-notice route needs its own admitted resource, field policy and decision, which
  OPS03/H4 must provide before any notice is sent (D-FUND04-3 and D-FUND04-4).

## Alternatives considered

- *Scope delegated transitions by resource*: rejected because F1 §5 gives no basis for it.
  Appointment-only is the conservative reading.
- *Exempt `notify_correction` from the payload resource's lifecycle state*: rejected. It would let
  a notice read withdrawn data. A separate envelope satisfies F6 §6 without that risk.

## Revisit trigger

The operator rules on D-FUND04-5. OPS03 defines the correction-notice envelope. OPS01/OPS03
replace the in-process registry, together with its `authority_id`.
