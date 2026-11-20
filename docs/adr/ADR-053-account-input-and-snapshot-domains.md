# ADR-053 — Identity snapshot failures and account input domains

- **Status:** Proposed, pending independent recheck
- **Ticket:** REPAIR01D
- **Spec:** Ticket 115d criteria 3, 5 and 7, 115a deliverable 2, canonical v0.9.1 §16.4, E201 §3, activation.schema.json SignupRequest and ArtifactRef, G3 P01 AccountAction
- **Date:** 2026-11-20

## Context

At 4514775b the mounted reader collapsed FUND03's unreadable snapshot decision into the sign-in error. A transport exception from the snapshot lookup escaped release handling. Signup compared any convertible JSON value to its configured terms. FUND03 could copy malformed keys and unknown action names into otherwise ordinary conflict or refusal records.

## Decision

1. Registration reads the identity snapshot through the existing dependency wrapper. Only a timeout or connection error at that lookup becomes the existing 503 dependency failure. FUND03's context_problem owns the identity decision, including the order of minted context, context expiry, snapshot readability and credential state. Its unavailable result maps to current_authority_unknown. The other identity refusals retain their 401. Both paths use the same response construction and chunk rechecks. A programming error still propagates.
2. Signup uses FUND02 to parse the submitted bytes and DATA00F0 to convert the result. After the existing declaration checks, FUND02 VersionRef checks the closed four-member shape, scalar strings and lowercase digest. The adapter applies the narrower activation id and version limits of 256 characters and the kind enum from the pinned activation artifact. A malformed reference receives invalid_request (400). A valid reference differing from the declaration receives proof_required (403). A missing declaration still wins before parsing. An invalid configured four-field declaration still wins after JSON conversion and before reference comparison. A matching declaration follows ordinary signup (202).
3. After the original minted-context and expected-generation checks, FUND03 requires a scalar idempotency key of 1–256 Unicode characters and a string from the G3 action enum. The action domain combines the existing advancing and unsupported sets with issue_key, whose actual issuance has a separate owner entry point. Malformed inputs raise SafeFailure with invalid_request (400) before replay lookup. A known unsupported action still takes the original refusal path. The original step-up, unsupported-action, conflict, replay and commit decisions remain in place.

## Authorized assertion change

In test_identity.py, test_account_actions_commit_once_conflict_on_stale_generation previously included grant_admin in a loop requiring the returned record's state to equal refused. Such a record would carry an action outside the G3 enum. The dated ticket ruling requires a safe input error. The same actor, action, idempotency key, clock and generation arguments now have to raise SafeFailure with exactly status 400 and code invalid_request. The test also compares all eleven account stores across the call. The error yields no grant. The refused-record assertion still applies to both change_mfa and change_membership. This is the sole change to an original test expectation.

## Consequences

The change affects the existing in-process owner and mounted forms. The snapshot checks use a legitimate synthetic session and an unavailable result or exception. After loss the stream yields zero further bytes. The key-bound controls use an already-stale expected tenant generation. The unknown-action control keeps the original unsupported-action refusal in place. These controls establish error classification only. Actual replacement, commit and replay are exercised with intact owners. D-REPAIR01D-1 and B51 keep the earlier authentication proof receipts unverified.

## Alternatives considered

A reader-side authentication decision would duplicate FUND03 and risk changing the expiry order. A new schema registry or JSON validator would duplicate an existing owner for a single bounded input. Relabeling grant_admin as a known action would misstate the caller's intent.

## Revisit trigger

Revisit the error mapping when OPS01 supplies a concrete snapshot dependency or the canonical contracts change. ADMIN02 owns durable identity and replay semantics.
