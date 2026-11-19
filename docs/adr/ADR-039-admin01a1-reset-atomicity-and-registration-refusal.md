# ADR-039: Atomic ordinary reset and registration scope loss

- **Status:** Accepted
- **Date:** 2026-11-19
- **Ticket:** ADMIN01A1
- **Amends:** ADR-035, ADR-036, ADR-037 and ADR-038
- **Sources:** Ticket 115a, original 115 with B22/B35 corrections, account-flow.md, canonical §15.2, G3 §4, E201 §§2–4 and 7, effective Wire_arch_c01_4, H6 §§2 and 4.

## Context

Review round three identified two different sets of account dependencies. Eligibility requires a current owner membership. Generation advancement also needs the tenants of former memberships and the principals and tenants of credentials being rebound. A reset could reach its first effect before discovering one of those dependencies was missing. Historical acknowledgement also used a weaker lookup than fresh redemption. The same review found that registration consumers disagreed about scope loss, epoch bounds and maximum list bytes. An intermittent Chromium failure measured the unstyled account document.

## Decision

1. FUND03 prepares the concrete generation updates under its existing lock. Preparation resolves the bound principal, every distinct membership tenant including a revoked former membership, and every affected active credential's generation dependencies. Each referenced counter is a nonnegative integer on its owning row. Ordinary reset completes that preparation after the password work and current-owner recheck, before consuming the proof. Under the same lock it installs the maintained verifier, revokes the prescribed sessions and challenges, applies the prepared values to the principal, tenants and surviving active credentials, and records the committed effect. Each affected tenant advances once.
2. Ordinary mailbox verification and password reset share one purpose-bound lookup for fresh redemption and historical acknowledgement. It checks the indexed request ID, purpose and stored verifier using FUND03's existing digest and constant-time comparison. Current disclosure and exact-key checks still govern a genuine committed acknowledgement after expiry. An unresolved principal produces the closed proof refusal. An unresolved or malformed mailbox-evidence record suppresses ordinary reset delivery and preserves generic acceptance. Idle session expiry includes the exact deadline used by current authorization.
3. Registration checks the subject binding and expiry before classifying the policy epoch. An inaccessible subject receives 404. Missing or malformed epoch evidence on a bound subject receives 503. The same owner check runs before metadata, buffer release and every controlled chunk.
4. An HTTP 404 from the registration endpoint closes the shared registration/capability scope. Subscribers receive the authority-change notification after cached observations and in-flight reads retire. A refusal with malformed content or an unexpected media type carries the safe HTTP status and exposes no typed Problem. The registration poll stops. Absence of an individual capability page leaves the scope available. Both reads use the epoch bounds from the effective capability wire schema. E201 limits list responses to 1 MiB. The local registration bootstrap retains its separately documented 2 MiB bound. The client counts incoming bytes during streaming and cancels an oversized body.
5. The account target check waits for the linked workbench stylesheet to enter the document's CSSOM, then reads computed style and measures the original 44 CSS-pixel target at normal and doubled text. A separate mounted test holds delivery of the actual stylesheet while the account response is already present. The existing long-identifier, reflow, focus, keyboard and axe checks continue.

## Verification choices and assertion changes

The coordinator accepted two distinct proofs for R3-01 and R3-02. Pure owner preparation and lookup tests exercise the real validation code and can safely run with an individual check removed. Fixed-path instrumentation establishes call ordering, refusal before consumption or copying, and preservation of state. Valid paths exercise actual reset and genuine historical acknowledgement. The old implementation has no standalone equivalent preparation or shared exact-proof lookup. The author did not run an end-to-end defective reset or receipt-release demonstration for these two findings. Independent baseline observations remain identified as prior evidence.

In test_reader.py the pre-existing empty-epoch expectation changes from 404 to 503. The malformed-epoch and prepared-buffer assertions now require 503 specifically. Their original pre-lookup, no-payload and chunk-stop expectations are retained. In shell.spec.ts the target measurement gains stylesheet readiness and a delayed-delivery case. Width, height and text-growth criteria retain their original values. No original source, fixture, digest, toolchain pin or CSS target was changed.

## Consequences

The reset preparation holds object references only within the single-process identity transaction. ADMIN02 owns the durable equivalent. A registration-scope refusal requires a newly established scope for subsequent client reads. Positive provider observations remain engineered. H101 runtime and H105 human/assistive-technology evidence, and the composed OPS01/FUND06/OPS02/PROOF04 work, retain their existing owners. The coordinator owns the fresh recheck and blind whole-diff audit.

## Alternatives

Skipping unresolved former tenants would leave some generations unchanged. Catching an exception after consumption would retain partial account effects. Adapter-wide exception handling would hide unrelated defects. Treating every resource 404 as scope loss would invalidate unrelated observations. Trusting Content-Length would miss chunked or misdeclared responses. Retrying an undersized measurement until it passes would conflate stylesheet readiness with the accessibility assertion.

## Revisit trigger

Revisit the generation preparation when ADMIN02 introduces durable identity and the read limits when a new registered operation supplies its own representation contract. Requalify the CSS measurements when the supported browser or stylesheet delivery mechanism changes.
