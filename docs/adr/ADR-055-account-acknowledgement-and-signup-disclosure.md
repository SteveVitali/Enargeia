# ADR-055 — Renderable account acknowledgements and versioned signup disclosure

- **Status:** Proposed, pending independent affected recheck
- **Date:** 2026-11-20
- **Ticket:** REPAIR01D
- **Spec:** 115d criteria 4 and 7, 115a deliverable 2, H2 W04, activation AccountResult and SignupRequest, account-flow.md. Extends ADR-041 and ADR-054.

## Context

A malformed retained public request ID passed FUND03's response check and failed UTF-8 encoding in the actual success template. The audit observed the predicate and rendering. The possible preceding account effect follows from source order. The normal generator emits ASCII. Separately, the audit exercised a configured new terms version with the original content digest. Its hidden field changed, its visible disclosure disappeared, and signup returned 202 with one fixture delivery.

## Decision

FUND03 rejects surrogate code points in the existing public request-ID check. Both public redemption methods pass this check before consumption, including the locked reset check after password work. Acknowledgement of an existing effect passes it again. The existing wire classifier decides expiry, generation conflicts and replay conflicts first. Restricted methods retain their purpose-specific inputs. Other Unicode scalar values keep their original 256-character bound, and Django still escapes the HTML attribute.

The isolated mount has one local disclosure body. Its SHA-256 is the digest in the existing fixture declaration. A valid privacy-terms declaration may name those same bytes under another ID or version. The form uses one lookup for the reference and visible text. POST checks the current declaration again, validates the submitted ArtifactRef and requires an exact match across kind, ID, version and digest. An unknown digest means this mount cannot present the declared content.

| Entry | Current condition | Result |
|---|---|---|
| GET signup | Valid declaration for the available bytes | 200 with the exact reference and the fixture disclosure before the enabled submit button |
| GET signup | Missing, invalid, or content unavailable | Neutral 200 with an explanation, JSON null reference and disabled submit |
| POST after ordinary transport and form checks | Configuration missing, including malformed submitted JSON | 503 |
| POST with configuration present | Parse or exact conversion fails | 400 |
| POST after conversion | Current declaration invalid or content unavailable | 503, including a submitted reference naming the unavailable digest |
| POST under a usable declaration | Converted reference outside the submitted schema | 400 |
| POST under a usable declaration | Valid reference differs, including a version changed since GET | 403 with the current disclosure and form reference |
| POST under a usable declaration | Exact match and otherwise valid signup | Existing generic 202. Any created challenge retains the exact terms tuple |

## Consequences

The form can disclose only the shipped synthetic processing statement. The tests verify the digest of its exact UTF-8 bytes, rendered order, hidden reference, server refusals and accepted challenge binding. This evidence covers the isolated fixture. Actual privacy content, source permissions, commercial assent and human comprehension retain their owning gates. The correction adds regression tests in a new module. All prior maintained assertions and frozen source pins retain their bytes.

## Alternatives considered

Restricting IDs to ASCII would discard valid scalar inputs. Sanitizing a public ID at render time could change an existing acknowledgement's identity. Matching the full default terms tuple hid a valid new version of the same content. Matching only the submitted digest would lose the server's ID and version binding. A separate content service would add an owner and content the fixture does not have.

## Revisit trigger

Revisit when the mount gains another authorized disclosure body or content resolver, or when durable identity changes the representation of public acknowledgements.
