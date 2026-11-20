# ADR-058 — Sign-in return, observable password replacements and registration presentation

- **Status:** Proposed, pending independent affected recheck
- **Date:** 2026-11-20
- **Ticket:** REPAIR01D
- **Spec:** 115d criteria 4–7, original 115/115a, G3 §4, H2 W04, E201 §§2–4 and 7, canonical §16.4. Extends ADR-056 and ADR-057.

## Context

Two pending sign-in forms in one browser shared one return destination. A native password field could also accept a transformed value when only the final input event exposed the original text. The registration reader distinguishes a current empty frame, a known refusal and unknown authority. Its response can arrive after status-based retirement has already cleared the prior observation.

## Decision

Each sign-in form carries its own allowlisted navigation destination in the query on its fixed POST action. Django checks that parameter again on the submitted request, including retries. Missing, repeated, external and unregistered destinations use the workbench root. The view releases the continuation link after successful sign-in. CSRF, preauthentication, credential rotation and the closed account command body stay with their existing owners.

All four enhanced password controls check the original text exposed by the final input event. A detected CR or LF clears the transformed value, sets a custom validation error and announces the refusal. Ordinary editing clears that error. The same handler checks text exposed directly or through the event’s plain-text transfer. FUND03 still owns exact credential processing. Opaque native assignments can lose CR, LF or CRLF before any observable event. The twelve frozen equality failures remain open. The script-free field still gives the entry limitation before submission.

The shared reader classifies fatal UTF-8 decoding as an invalid response. The shell uses existing validated status and Problem codes to describe a known permission denial, a dependency failure and unknown current authority. The last message identifies the current-control witness owner without assigning fault. Browser metadata and CSRF retain their specific recovery instructions. Other unverified 403 replies, including the origin refusal, receive neutral verification wording. A successful empty registration shows that its current frame has no available operations. The status, observation time and absence of rows together describe that frame.

## Consequences

One existing assertion in the stalled registration journey changes under the operator’s intent-preserving exception. In `frontend/tests/shell.spec.ts`, `expect(refusalMessage).toBe("Current control unavailable · OPS01")` now requires exactly `"Current authority could not be verified. OPS01 owns the current-control witness."` The old wording attributed every such response to a specific cause. The reader also returns `current_authority_unknown` for an unreadable identity, bad scope, missing evidence or changed installation. The test still requires the actual direct 503 and code, immediate clearance, one request, settled diagnostic, retained peer ownership, suppression of later requests and successful recovery. Separate tests cover the typed dependency, actual middleware origin refusal, bounded malformed representations and the current permitted empty frame. The 128 predecessor mounted assertion expressions retain their order with this single literal substitution.

## Alternatives considered

A session-wide slot loses another tab’s selection. A per-form server-side nonce table adds state for a choice that the existing finite destination allowlist can decide on each request. Choosing a banner from HTTP status alone loses the difference between the browser transport and the registered read. Naming an unavailable component requires evidence of its identity.

## Revisit trigger

Recheck when the form transport, allowed module set, native entry support or registered diagnostic contract changes. Root retains disposition of the opaque native-field limitation and final integration.
