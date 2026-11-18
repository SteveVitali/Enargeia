# ADMIN01A2 — Neutral account and recovery forms

- **Sequence:** 115b · **Phase:** admin · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** FUND01.2, FUND02.1, FUND02, FUND03, FUND04, AMEND01, ADMIN01A1
- **Run:** `implement-spec spec=docs/tickets/115b_ADMIN01A2__neutral-account-and-recovery-forms.md`
- **Gate status:** proposed and held for fresh Phase 4, resource admission and adoption
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** full author and independent-review envelopes in smaller/fit.json. Remeasure current inputs before dispatch.

## Load (read these — do not re-read others)

Read smaller/shared.md in full with current worker-context recovery, original 115 and both dated clarifications. Read the complete `smaller_inputs.py ADMIN01A2 packet` and `smaller_inputs.py ADMIN01A2 ports` outputs from docs/build/planning/v09/admin01a-split (run python3 -B from the repository root). They select original prose, normative roots/bases, owned obligations, contributing clauses and current source ports. Reconfirm anchors before work. FUND03 identity.py:147 and :189, browser.py:89 and the mounted flow tests. Read A1’s actual session/route registration, tests and ADR before extending them. Read the selected original account-operations/OpenAPI/activation schema shapes for the existing owners. Keep the fixed HTML POST adapter distinct from the owner operation’s JSON method and request class (including endSession). This PR forks from and targets ADMIN01A1’s landed branch.

## Goal

Let a person use the original neutral account flows without JavaScript, through A1's registered views and single-process identity authority.

## In scope — deliverables

1. Mount no-store signup, mailbox verification, password recovery/reset and accessible reauthentication forms. Extend the fixed route table through A1, including neutral GET /verify and /recover and the distinct protected POST adapters. Step-up submits to A1's rotation path. No second route authority, token generator, account lifecycle, session binder or act classifier.
2. GET may establish anonymous preauthentication/CSRF bootstrap and render a form. Only protected POST submits the specified token/request-key or new-password payload. Use FUND03 neutral_link, begin_signup, verify_mailbox, request_password_reset and complete_password_reset with exact challenge purpose, mailbox/principal, generation, unused state and expiry. These are original application actions, never a new engine handler.
3. Use isolated Delivery capture. Only the protected fixture message contains the opaque code. No message is sent. Neutral URLs, redirects, history, Referer, logs and retained bodies contain no secrets/mailbox. Distinguish the session CSRF secret from the single-use challenge. Password recovery does not establish an authenticated session. Refuse compromise/MFA recovery and privileged operator/deployer access. Preserve status, safe field errors, keyboard order and accessible labels.

The existing library accepts a password at verify_mailbox(code, password, request_key, now), while the source puts the password in SignupRequest and only token/request_key in VerifyMailboxRequest. A2 owns adapting this seam inside the same restricted IdentityAuthority. Preserve existing callers. Bind a maintained password verifier from signup to the specific pending challenge, expire/invalidate it with that challenge, and consume it atomically on verification from a fresh browser. Preserve the original privacy_terms_ref, generic pending response, replay semantics and exact new-tenant creation. Never store or transfer the plaintext password between requests, place it in the code or a browser session, or extend VerifyMailboxRequest with another field. A superseding signup must never activate an earlier pending credential. Document the restricted in-process lifecycle and test that the correct credential alone works after activation, including concurrent replacement and same-key replay. This duty remains distinct from ADMIN02 durable identity.

## Tests to write and run

Mount actual forms with two browser sessions and enforce CSRF. Test valid cross-browser redemption with a fresh preauthentication token, refusal with an old CSRF token, wrong-purpose/user/generation, expired/replayed/replaced code, zero side effects from GET, concurrent double consumption and leaked identity/URL/log negatives. Compare public responses for unknown and enrolled identifiers. Exercise no-script password reset and step-up via A1, verify stale session material cannot resume. Check rendered field names, safe focus/error destinations and no successful login on reset. Accept a fixture Delivery only from IdentityAuthority flows.

## Acceptance criteria

- [ ] A2.1 All named account journeys reach their real fixed views with neutral GET and guarded POST and use the A1 binder. Normal, failed, repeated and concurrent transactions match FUND03. *(deterministic · layer: fixture-verified)*
- [ ] A2.2 Preserve the original challenge bounds, cookie/origin and safe non-disclosure outcomes. Capture redacted request/response and isolated sink evidence, with no credential in the ledger. *(deterministic · layer: fixture-verified)*
- [ ] A2.3 Append these observed account-path contributions to D-FUND03-1 and A1's H105/composed proof as applicable. H101/H105 retain their actual support/observer legs. *(deterministic · layer: engineered)*

- [ ] A2.U Complete the shared verification and closeout contract, with decisive tests, requirement stamps, achieved/required layers, dated debt, ADR/index, final-head full tests and tree/history/CI. *(agentic — the universal phase-gate AC)*

## Out of scope

The foundation retains all identity semantics. A4 owns frontend tooling. A7 composes the accessible UI library. No outbound provider, custody change, durable store or new permission.

## Requirement IDs to satisfy and stamp in the PR

No sole ownership. Stamp the contribution IDs below with their original accountable owners and achieved layer.

## Contributing requirement IDs

REQ-UX-0500
REQ-P2-ADMIN-0004
REQ-P2-ADMIN-0020
REQ-P2-ADMIN-0021

## Cross-cutting invariants

Apply every current manifest Cross-cutting invariant and smaller/shared.md. Preserve source and owner identity, fixed denominators, fresh current authorization and native evidence distinctions.

## Operating clauses

Apply the complete current manifest Operating rules and smaller/shared.md. Record a gap row for every clause, including the separately verified final-head and deferred human legs.
