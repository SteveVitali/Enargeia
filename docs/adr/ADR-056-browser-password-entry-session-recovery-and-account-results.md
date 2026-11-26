# ADR-056 — Browser password entry, session recovery and account result representation

- **Status:** Proposed, pending independent affected recheck
- **Ticket:** REPAIR01D
- **Spec:** 115a deliverables 1, 2 and 4, 115d criteria 4 and 7, G3 §4, H2 W04, browser-security.md and the activation AccountResult. Extends ADR-008, ADR-035, ADR-038 and ADR-055.
- **Date:** 2026-11-20

## Context

The original account owner counts characters. Chromium counted UTF-16 units in a password field with a native maximum length and retained only 64 characters of the holder's valid 90-character input. A separate browser observation found that both a privacy-related transport denial and a permission denial appeared restricted. After an ordinary reset or logout in another tab the open workbench cleared its data and offered no way to sign in.

Two retained account values also failed at the public response boundary. On the pinned interpreter a 4,301-digit counter failed decimal rendering. In Chromium an attribute containing CR or NUL changed on parsing. The observations involved inert values. Normal request IDs have hexadecimal suffixes. External reachability, an incorrect account effect and downstream receipt use were unestablished.

## Decision

The form adapter builds an HTML pattern from FUND03's minimum and maximum character counts. The four password fields keep their password-manager autocomplete roles. The browser retains the whole entered value and checks the Unicode-aware pattern on submission. Password validation, hashing and authentication stay with FUND03.

The shared read client recognises the middleware's single-member JSON response for HTTP 403. It carries only the two codes the shell presents specially. A missing same-origin fallback proof gives supported-browser and reload instructions. A rejected CSRF token tells the user the page could not verify the session. The existing bounded reader handles decoding, cancellation and ownership. Engine Problems continue through their declared media and status check. The permission denial keeps its restricted message.

After session loss the shell offers an explicit sign-in link carrying only the current pathname. The existing form checks its local destination allowlist at sign-in GET and again on success. The protected destination authenticates and reads current registration after the user continues.

Public mailbox verification and ordinary password reset check the ID and decimal counter used by the success form. The fresh value is the prospective principal generation. A retained reply uses the original committed generation. The check follows the wire classifier's existing refusal order, and reset repeats it under the lock after password preparation. The ID must meet the existing prefix, length and scalar rules and survive the browser attribute parser. CR and NUL refuse. Ordinary HTML escaping preserves quotation marks, ampersands and angle brackets. Decimal conversion uses the active interpreter's bound. Restricted callers retain their own result shapes and integer domain.

## Consequences

The mounted same-browser journey enters a supplementary-character password through the controls and follows the user-visible recovery link. It retains all 81 pre-existing mounted assertion statements in order, including direct-versus-mounted JSON equality after renewed sign-in. The former direct navigation to sign-in in the lost-session leg was a test action. This correction needed no change to an existing assertion or expected value. The distinct earlier assertion decision is recorded in ADR-053.

The automated evidence covers a single-process synthetic account and the pinned browser. B51 and D-REPAIR01D-1 retain their required proof and review duties. The inherited combined narrow-width and doubled-text overflow remains a separate observation. H105 owns actual human and assistive-technology evidence.

## Alternatives considered

Increasing native maxlength would still silently change sufficiently long input, including a candidate that the server must reject. Inferring a permission or session outcome from every 403 would lose the reason supplied by the responding owner. Sanitizing an ID in the template would return a different identity. A limit on all FUND03 generations would change restricted account semantics.

## Revisit trigger

Recheck when the password policy, supported browser, FUND03 error representation, trusted return destinations, account success template or interpreter integer rendering changes.
