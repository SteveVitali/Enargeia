# ADR-060 — Lossless password entry in the fixed account forms

- **Ticket:** REPAIR01D
- **Status:** Proposed for independent affected recheck
- **Date:** 2026-11-20
- **Sources:** G3 §4, H2 W04, H6 §4, the accepted account-flow contract, ADR-057/058 and the dated representation decision in 115d.

## Context

On signup, password reset, sign-in and step-up, a native password control can silently discard a carriage return, line feed or both before the page sees the edit. Those twelve observations also hold with the new forms in ordinary mode. FUND03 accepts credentials containing each sequence and compares the holder’s original characters.

## Decision

Each password page offers a keyboard-accessible link to a server-rendered escaped entry form. Ordinary entry is the default, with its existing autocomplete, single-line guidance, observable-edit handling and signup Show control. Both modes mask the field by default. With scripts disabled the holder can select either mode, enter the password and submit the same protected form.

The escaped form posts on the existing route with the single nonsecret selector `entry=escaped` and a distinct field named `password_json`. The value is one ASCII JSON string literal, including its two quotes. JSON escapes distinguish CR, LF, CRLF, a literal backslash, quotes and every Unicode scalar. ASCII on the wire also keeps a form decoder’s replacement of malformed UTF-8 from becoming part of a credential. An ordinary credential that looks like JSON retains its quotes and backslashes.

The longest spelling of one Unicode scalar uses two six-character surrogate escapes. The form limit is therefore `2 + 12 × FUND03.MAX_LENGTH`, currently 1,538 characters. The server checks the encoded length and alphabet before parsing. FUND02 parses the string exactly once. The adapter checks its type and decoded character count against FUND03’s limits and passes it under the original operation field. FUND03 performs its existing policy and verification checks. The signup password is still discarded.

The ordinary and escaped field sets are disjoint for the password carrier. Unknown or repeated selectors, conflicting carriers, repeated fields and malformed representations receive a safe form error. An invalid representation leaves a blank masked field, identifies it as invalid, and links the focused error summary to it. The selected mode and allowlisted sign-in destination survive a failed submission. A mode switch is an explicit GET and carries only the mode and an already validated destination. The request for a recovery code continues to post its original ordinary intent.

## Consequences

The HTML adapter owns this choice. The seven operation declarations, signed recovery intents, registration, session authority, password hashing and verification keep their original owners. Third-party password managers, assistive-technology use and production transport retain their original evidence gates.

All predecessor assertions, fixtures and pins are preserved. The frozen probe retains the native observations separately. The new tests compare the independently specified original values at the adapter-to-owner boundary. The original ASCII and supplementary-character journeys still run.

## Alternatives considered

A textarea normalizes line endings. Intercepting paste or input can refuse an observable bad edit but cannot reconstruct an opaque assignment. Guessing from leading quotes would reinterpret valid ordinary passwords. An explicit representation selected before entry supports both types of credential on the existing route.

## Revisit trigger

Recheck the four normal entry points, no-script transport and the original native observations when the owner’s credential limits, HTML form encoding, parser, browser control or supported browser changes.
