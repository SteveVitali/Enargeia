# ADR-057 — Workbench session recovery, registration errors and native password entry

- **Status:** Proposed, pending affected recheck and a disposition for exact multiline entry
- **Date:** 2026-11-20
- **Ticket:** REPAIR01D
- **Sources:** 115a deliverables 1, 2 and 4, 115d criteria 5–7, canonical §16.4, E201 §§2–4, browser-security.md, G3 §4, H2 W04 and ADR-056.

## Context

Password confirmation in one tab rotates the shared session and CSRF secret. An already-open sibling receives a transport 403 when it reads registration with its earlier page token. The account owner can still be valid. The existing workbench module GET checks that owner and redirects a lost session to sign-in with its local destination.

A separate reader decision returns a uniform 404 when registration is inaccessible or absent. A completed response carries a closed Problem. An interrupted fetch can leave the client without that evidence.

## Decision

The ambiguous CSRF refusal offers an explicit GET of the module identified in the shell bootstrap. The six registered module links supply the local destinations, with the workbench root as fallback. The existing module view authenticates the request. A valid session can read fresh registration immediately. A lost session goes through the existing safe sign-in return. Known 401 identity loss continues to offer sign-in directly.

For a completed 404 the shell presents the inaccessible-or-absent message only when its shared client supplied the validated `absent` Problem. A 404 with an unverified response gets a generic verification message. A failed fetch keeps the connection-loss message. The client retains responsibility for media, body, observation, cancellation, retry and retirement.

All four password forms retain their masked native controls, autocomplete roles, code-point length constraint and unchanged FUND03 verifier. A small first-party asset refuses CR or LF when the browser exposes them in paste, drop or beforeinput. A canceled edit preserves the existing field and blocks submission with an announced error until another edit. A noncancelable insertion can already have changed the field, so its ensuing input event clears the changed value and reports refusal. Static guidance describes the single-line boundary even without script. Signup adds a keyboard-operated Show/Hide password button. It toggles the existing input, keeps focus and leaves submission to the original form.

## Consequences

**Finding 2 remains partial.** The original frozen mounted comparison still loses CR, LF and CRLF on direct value assignment in signup, reset, sign-in and step-up. All 12 equality comparisons fail on the final product. A direct assignment can discard those characters without any event. In a separate UTF-8 fixture Chromium native text insertion replaced each break sequence with a space when handling was unavailable. Both transformations lose information before the owner receives it. An application cannot recover the original distinction from that single-line value. The protected forms accept each exact credential in a properly encoded POST. Replacing the break with nothing or with a space fails authentication for the same holder. Single-line ASCII, supplementary characters, U+2028 and ordinary paste have positive controls. Evidence covers pinned Chromium, including page-local clipboard-event data. Third-party managers, system clipboard round trips and human assistive-technology use remain unverified.

**Test navigation adjustment.** The existing sibling-logout journey previously selected “Sign in again” directly. That transport can produce the same ambiguous 403 as a still-valid sibling. This journey now selects “Reload this page” and must still arrive at `/signin` with precisely its previous module as the validated return, complete credential proof, and recover current registration. The known reset/401 journey still selects “Sign in again”. All 103 preceding mounted assertion expressions retain their order and expected values. The three original ASCII journeys and separate supplementary-character journey remain. ADR-053 records the earlier, unrelated restricted-action assertion change.

## Alternatives considered

Relaxing the preauthentication check would change account authority. A display-only message on every 404 would misclassify malformed replies. A checkbox asking holders to certify what their manager inserted adds friction and cannot establish the original characters. Changing a verifier or rejecting previously valid passwords at the owner would change existing credentials. Full multiline support through browser interaction would need a specified lossless entry and submission representation, including its no-script behavior. A plain textarea alone normalizes line endings.

## Revisit trigger

Root adjudicates the remaining browser representation at the current ticket. The choices are to retain a documented native-entry limitation with the exact repro open, or specify a lossless UI representation alongside ordinary password-manager entry. Further browser, form transport or credential-policy changes require repeating the frozen comparison as well as the positive holder workflows.
