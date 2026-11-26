# ADR-054 — Registration expiry and declared signup terms

- **Date:** 2026-11-20
- **Status:** Proposed, pending independent recheck
- **Ticket:** REPAIR01D
- **Spec:** 115d criteria 5 and 7, 115a deliverable 2, canonical §16.4, E201 §3, account-flow.md and the activation SignupRequest and ArtifactRef. Extends ADR-053.

## Context

The workbench tells a user to sign in again on 401 and to wait for current control on 503. An expired context led to different guidance depending on how the identity snapshot reported its outage. Signup also blamed a well-formed submission when the server supplied a non-scalar identifier or version in its privacy terms. The frozen R12 review observed both refusals before any protected output or account effect.

## Decision

Translate a timeout or connection failure from the identity snapshot into FUND03's existing unreadable snapshot representation. Pass it to the same `context_problem` decision used for a returned snapshot. A prepared read checks installation continuity first. On the same installation, known expiry yields 401. A live context with unreadable authority yields 503. The exception chain retains the originating transport error internally. Ordinary programming errors propagate. The existing iterator stops at the first failed check.

Use one declaration lookup for the signup form and its POST adapter. It requires the configured four-member tuple, checks its mapped fields with the existing activation `valid_signup_reference` helper and requires the privacy terms kind. FUND02 owns scalar text and digest validation. The activation contract restricts ID and version to 1–256 characters. A valid tuple is returned to the identity owner only after an exact submitted match.

On POST, missing configuration wins with 503. With configuration present, FUND02 parsing and DATA00F0 conversion run first. A parse or conversion failure yields 400. Once the submission converts, an unusable declaration yields 503 before the submitted reference check. Under usable configuration a schema-invalid reference yields 400, a valid different reference yields 403, and an exact match follows the existing 202 signup path.

## Consequences

For an unusable declaration the hidden form field contains JSON `null`. This is a parseable absence value. Submitting the rendered form reaches the configuration refusal without copying unusable server strings into the form. Valid declarations round-trip, including 256 astral characters. The normal refusal page retains the safe code, original request key and private/no-store headers.

The frozen R12 non-scalar form probe assumes the hidden field echoes the unusable ID and indexes it before POST. It now stops at that setup assertion. The frozen run passed 40 of 41. The maintained regression separately submits the actual form without editing its hidden value and checks 503 and empty signup, principal, challenge and delivery stores. Every pre-existing maintained test retains its original bytes in this correction. ADR-053 records the earlier grant_admin assertion revision.

## Alternatives considered

A reader-side expiry test would duplicate FUND03's identity decision. Classifying every invalid declaration before decoding the submitted input would change the existing malformed-request precedence. Sending the malformed hidden value back through the normal form confuses a server configuration failure with a user input error.

## Revisit trigger

Revisit if the snapshot owner adds an availability signal, the form's declaration source changes, or the activation reference domain changes.
