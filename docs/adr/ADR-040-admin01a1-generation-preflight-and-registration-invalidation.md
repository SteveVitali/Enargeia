# ADR-040 — Account generation changes and registration invalidation

- **Status:** Accepted
- **Date:** 2026-11-19
- **Ticket:** ADMIN01A1
- **Amends:** ADR-008, ADR-035, ADR-037, ADR-038 and ADR-039
- **Sources:** 115a, account-flow.md, canonical §15.2, G3 §4, J1 MailboxVerification, E201 §§2–4 and the effective capability GET

## Context

The ordinary reset preflight introduced in ADR-039 also runs during other restricted FUND03 transitions. Several callers had already changed shared state when it could refuse. The planner could also give a current generation to a credential whose stored generation was already inconsistent. Separately, the current mailbox resolver did not follow the authenticator evidence to its consumed proof. The registration reader and its subscribers mishandled incomplete policy evidence and delayed refusal bodies.

## Decision

1. Every existing generation-advancing transition resolves the affected owner, former and current tenants, and active credential bindings under the identity lock before its first shared write. The transition applies the prepared increments after its prescribed revocations. Immediate key rotation prepares a local replacement before revoking the original and issues the replacement with the committed generations. The overlapping rotation keeps its existing expiry rule. The compromise-recovery record enters shared storage only for an accepted, prepared transition.
2. An affected active credential must name its own principal and tenant's exact integer generations at preparation. A mismatch refuses the entire transition before shared effects. This includes a stored counter already equal to the prospective next value. The preparation keeps a neighbor principal's own generation when only its tenant advances.
3. The current mailbox evidence must name the single-use mailbox method and resolve its restricted challenge ID. The consumed verification or email-change challenge must bind the same principal, mailbox, request ID and recorded proof, and remain indexed under its verifier. Both owner flows record the same method and consumption proof. The historic challenge can continue to support the current mailbox after password changes and expiry. A current reset or historical account acknowledgement still goes through its own eligibility check.
4. The reader tests each required policy, lineage and retention flag for explicit true after the existing subject and expiry check. Missing proof on a bound subject yields the declared 503 Problem. A late refusal stops the stream at the next bounded chunk.
5. A current scope-losing HTTP status retires the client and notifies subscribers before reading the error body. The request leaves TanStack Query before the client clears that cache. The bounded Problem reader can then finish independently and drops the diagnostic if a subscriber replaces the session. A replacement during a stalled diagnostic cancels its reader. Invalid registration data retires dependent observations and permits a new authorized read. A local missing catalog binding invalidates dependents while the independent typed capability GET remains available under its own existing checks. All regular successes still require the current session, version and epoch.

## Consequences

The fresh and replay proofs use the same process-local authority and retain its original response shapes. The changes apply to existing owners and routes. They grant no source, tenant data, writer privilege or producer activation. H101, H105, ADMIN02, OPS01/FUND06/OPS02 and PROOF04 own their existing higher-layer duties.

Two existing client tests gained stronger coverage. The missing-declaration test also supplies nonstring stage and version values and keeps its zero-fetch assertion. The stream matrix keeps its former list and bootstrap observations at 1 MiB and one byte over and adds bootstrap acceptance at 2,097,152 bytes and cancellation at 2,097,153. Both operations still split a UTF-8 scalar across chunks and test absent and falsely small Content-Length. The product byte caps and original schema, fixtures and digests retain their existing values.

## Alternatives considered

Leaving a stale credential out of the plan could make a future-valued counter current as a side effect of the increment. Requiring an unexpired pending verification proof for an already verified mailbox would disable legitimate accounts. Waiting for Problem JSON before invalidation would let a stalled stream keep an earlier observation on display. Dropping all Problem details would lose the typed error and Retry-After contract.

## Revisit trigger

Review these decisions when ADMIN02 persists identity transactions, when the owning provider changes its current-policy proof, or when a new read surface introduces different session, diagnostic or streaming constraints.
