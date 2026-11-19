# ADR-041 — Account proof, replacement sessions and registration read lifetime

- **Status:** Proposed, B51 author work pending full verification and independent review
- **Date:** 2026-11-19
- **Ticket:** REPAIR01D
- **Requirement ids:** REQ-SEC-0001/0002, REQ-P2-EPI-0001/0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008, REQ-P2-ADMIN-0001/0002/0004/0021. Contributes to REQ-UX-0500/0501 and REQ-P2-ADMIN-0020.
- **Spec:** 115d AC1–7, original 115 and 115a, G3 §4, canonical v0.5 §15.2 and v0.9.1 §16.4, E201 §§3–4, account-flow.md. Extends ADR-035 and ADR-038–040.

## Context

The public forms and restricted account methods share FUND03’s identity store. Password hashing can release its lock. A registration may have been prepared before a change to the authenticated account, grant or witness. The shared client receives HTTP status before the diagnostic body, which can remain open after the shell has cleared the previous results.

## Decision

FUND03 resolves the indexed challenge, verifies its purpose-keyed digest, and checks the exact owner, pending mailbox and reverse index before activation. It repeats the pending checks after password preparation. Redemption uses the supplied event time. A retained mailbox uses the original consumption time. Both require comparable UTC times in the positive original interval, inclusive at issuance and exclusive at expiry. Verification and change-email have an 86,400-second ceiling and ordinary password reset has a 900-second ceiling. Consumed proofs used for historical account replies must still resolve to an eligible owner. A public reply requires the issuing authority’s nonsecret request ID and the recorded integer generation. Change-email retains its own restricted idempotent result.

For a restricted password change the authority prepares the verifier, generation plan, replacement credential, final metadata, revocations and actor-bound action under the owner lock. Shared writes begin after preparation. The new session and surviving keys bind to the committed generations. The original action can be acknowledged once again without issuing another session secret.

The reader applies the same grant classification on preparation and release. It checks installation continuity before consulting the current identity. Malformed operation/permission sets or expiry make authority unknown (503) before a binding comparison. A present incompatible binding or elapsed, well-formed expiry establishes inaccessibility (404), even when another binding is absent. An absent binding with no established mismatch yields 503. This applies the canonical unknown-authority rule to missing server evidence. A denied bootstrap operation returns 403. Individual denied discovery rows are filtered until a result has been prepared. Losing an included operation then refuses the prepared release. A bounded stream terminates before handing over the next chunk. The reader checks the retained and live grant against the initial snapshot.

WorkbenchClient owns an abort controller for each physical read through query completion and consumption of its diagnostic. Header-time loss retires ordinary reads and clears observations before synchronously notifying subscribers. The selected diagnostic may finish after that notification. Replacing the session or disposing the shell cancels the obsolete body, including the interval before a reader attaches. Shell pagehide and unmount call explicit disposal. An idempotent close in the authority notification preserves an ordinary typed Problem and Retry-After.

## Consequences

The existing same-browser Chromium journey gains a separate reset from an independent preauthentication context, loss of the old registration, a fresh sign-in and mounted/direct comparison, and a pagehide during notification. Its existing checks of keyboard behavior, reflow, measured enlargement, safe account targets, unavailable state, step-up and logout still run. The fixture delays only an actual registration refusal and observes closure of its loopback peer before releasing the response. The additional password is used by the later step-up in that same journey. No original expected status, size, clock bound, source, digest or fixture oracle was relaxed.

The two B51-withheld demonstrations for each AC1–6 remain UNVERIFIED. Successful corrected-tree checks establish only their exercised fixture behavior. The draft retains the parent quality hold. Higher-layer evidence stays at its existing H101, H105, ADMIN02 and OPS01/FUND06/OPS02/PROOF04 gates.

## Alternatives considered

Checking the owner only before hashing leaves the eventual commit dependent on an earlier observation. Validating historical proof against today’s wall clock would invalidate accounts after legitimate redemption. Creating the replacement metadata after revocation could leave the account changed when preparation fails. A status-only client would lose typed diagnostics and retry timing. Waiting for a stalled diagnostic before retiring the page would leave earlier results on display.

## Revisit trigger

Revisit when ADMIN02 persists account transitions, OPS01 supplies an operational witness, the registration provider acquires transactional snapshots, or the client’s read and diagnostic transport changes.
