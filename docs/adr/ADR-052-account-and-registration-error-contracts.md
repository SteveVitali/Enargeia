# ADR-052 — Registration dependency failures and malformed account inputs

- **Status:** Proposed, pending independent recheck
- **Date:** 2026-11-20
- **Ticket:** REPAIR01D
- **Sources:** Ticket 115d criteria 3, 5 and 7, ticket 115a deliverable 2, canonical §16.4, E201 §§3–4, the account OpenAPI and G3 AccountAction. Extends ADR-035 and ADR-041.

## Context

The mounted registration reader can receive a timeout while fetching current authority. Its HTTP view handles ReadFailure and its iterator stops on the same exception. Signup compares a submitted terms reference with the configured declaration after exact JSON conversion. The restricted account action includes the caller’s expected generations even when it returns a conflict. Full independent review on 405cfd63 found an unhandled exception in each of the first two paths and a boolean generation in the third.

## Decision

1. Interpret a Python TimeoutError or ConnectionError raised by a current-control or discovery lookup as an unavailable dependency. The port declares no driver-specific exception. The reader maps these two transport failures at the call site, retaining their cause internally. Identity and installation checks still run in their original order. The existing HTTP adapter renders the closed 503 current_authority_unknown Problem. The existing iterator ends at the first failed recheck. Only individual 403 denials filter an operation from initial enumeration. A subject lookup that loses its dependency makes the prepared registration unavailable as a whole. Programming errors propagate to their ordinary diagnostic path.
2. Map DATA00F0.InstanceError to the signup form’s existing 400 invalid_request response. FUND02 still parses the original bytes and DATA00F0 still decides exact representability. Configuration absence retains its 503. A convertible reference that differs from the declaration retains its prior comparison and refusal. The original request key and permitted form fields follow the existing view’s handling.
3. Once FUND03 verifies that the context was minted, check both expected generations with its existing exact, nonnegative integer predicate before using the action key or building a record. Malformed input receives the existing 400 invalid_request. Valid stale integers still produce conflict records carrying the submitted values. The genuine same-actor replay keeps its original result and issues no second credential.

## Consequences

No stored format or client contract changes. Tests add coverage through the supported Django forms, the reader response and the restricted owner call. The generation controls use only a stale tenant generation. Each checks the effect stores, including actions, credentials and principals. The provider controls exercise error classification under a legitimate fixture grant. The separate signup control observes a form error before any delivery. All original test files retain their complete previous bytes as prefixes.

## Alternatives considered

Catching general exceptions in the view would hide implementation errors and would miss exceptions after headers. Reimplementing exact number conversion or coercing generations would give two owners different interpretations of the same input.

## Revisit trigger

Revisit the dependency exception list when OPS01 supplies a concrete provider with documented failure types. ADMIN02 owns durable transaction and replay evidence. The independent recheck, B51 verification hold, remaining audits and higher-layer evidence follow their existing gates.
