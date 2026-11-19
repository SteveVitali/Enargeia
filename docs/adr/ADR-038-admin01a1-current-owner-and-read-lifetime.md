# ADR-038: Current owner eligibility and workbench read lifetime

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** ADMIN01A1
- **Requirement ids:** REQ-P2-EPI-0001, REQ-P2-EPI-0005, REQ-P2-ELE-0007, REQ-P2-ONT-0008, REQ-P2-ADMIN-0001, REQ-P2-ADMIN-0002, REQ-P2-ADMIN-0004, REQ-P2-ADMIN-0021
- **Spec:** 115a, original 115 dated corrections, account-flow.md, G3 §4, E201 §§2/4/7/17 and correction R4, arch_c01_4, AccountError, H6 §§2/4/5, B22/B35/B43. Amends ADR-035, ADR-036 and ADR-037.

## Context

The round-two review found that an active membership could outlive the facts needed to sign in or reset a password. It also found that the registration reader could accept an incorrectly typed authority fact, and that a browser read could outlive a change in policy or visibility. The mounted layout, error rendering and two verification helpers had separate defects.

## Decision

1. FUND03 resolves the current principal, mailbox evidence and mailbox index under the authority lock. Exactly one active membership in a nonclosed tenant must belong to the supported owner role. An active membership referring to a missing tenant makes eligibility unknown. Login uses bounded dummy verification for an ineligible account and checks again before installing a password-hash upgrade or creating a session. Step-up rereads the credential and current principal after password work. Existing credentials and an already minted context bind to the same current owner, membership and tenant. Ordinary reset checks eligibility before hashing and before consumption. Public initiation keeps its generic accepted response. Restricted and public replay require the matching consumed challenge, its committed generation and current disclosure eligibility.
2. The reader validates the concrete grant, its exact string bindings, the operation and permission sets, expiry, current witness, and the deciding fields on a stored subject. FUND03 SecurityContext identifiers and E201 Wire_arch_c01_4.policy_epoch establish the 1–256-character bounds used for the candidate actor and epoch. Strings remain opaque. Grant membership uses typed exact strings and the existing closed permission and operation mapping. Initial projection, buffered release and each bounded chunk use the same current checks. A row-specific refusal omits that operation at discovery. Loss of a deciding fact after preparation refuses the buffered release or stops the iterator.
3. WorkbenchClient owns a shared read lifetime for registration and the typed capability GET. It coalesces ordinary reads of the same resource and query, including validation and observation. A policy epoch change retires previous reads and observations and tells subscribers to clear dependent display and selection. The first observed epoch establishes a lifetime. The client compares epochs for equality only. It checks the current session again after notifying a subscriber, since a subscriber may end the session. A superseded read within the same session permits a further authorized refresh. Session loss stops reads. A visible poll requests a fresh transport read after the known Retry-After deadline. Aborting that read has no durable effect. The typed capability GET takes error media from the generated operation declaration and requires the body status to match the HTTP status.
4. Registration results and the palette share wrapping, monospace identifier markup. Standalone account continuation and sign-in links use the 44-pixel action treatment. Each account adapter exposes its safe error code and generated request ID in the focused summary. A validated recovery intent identifies the corresponding form, and a lost session points to the present sign-in control. Middleware keeps its established transport-error format.
5. The B35 probe captures the exact container ID from the owning fixture's port lookup inside its cleanup lifetime. It observes the mount and writes the evidence after the fixture yields. An observation exception therefore unwinds through the registered fixture finalizer. F-032's two short-output probes share one text reader, start their five-second exit budget after readiness, and kill and reap a stalled child. The child programs, invocation paths, expected JSON, refusal strings and semantic validators retain their original bytes or expressions.

## Consequences

The browser fixture grants the original arch_c01_4 plus the real long identifier e201_semantic_operator_registries_post. The existing parity assertion now explicitly selects arch_c01_4 by ID so it still checks the same operation. Login continuation is activated by keyboard. The earlier 320-pixel assertion, measured enlargement, focus restoration, failure-status checks and source comparisons still run. Both DATA00F0 tests now call the shared output helper and keep their exact refusal assertions. These are the changes to existing test setup and invocation. No original outcome, source digest, dependency pin or fixture oracle was relaxed.

Real composed control, storage, budgets, jobs and receipts remain due under D-ADMIN01A1-1. Actual engineering-user and assistive-technology observation remains due under D-ADMIN01A1-2. D-FUND03-2 retains durable identity at ADMIN02. FUND05 owns the operational GET. This repair supplies isolated engineering and fixture evidence.

## Alternatives considered

Checking membership only on the next shell request leaves a credential or reset effect behind. Validating only when an HTTP response is assembled leaves later chunks dependent on stale facts. Sorting opaque epochs cannot establish their chronology. A browser promise shared across a visibility transition cannot prove a fresh read. A second subprocess reader can miss bytes already buffered by the first.

## Revisit trigger

Revisit at a change to account persistence, the current-control provider, the declared capability response, the client subscription contract, or the default PostgreSQL fixture lifecycle. A new producer or an actual human or runtime claim retains its own acceptance gate.
