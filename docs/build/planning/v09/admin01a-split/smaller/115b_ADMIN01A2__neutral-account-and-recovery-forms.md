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

Read smaller/shared.md in full with current worker-context recovery, original 115 and both dated clarifications. Read the complete `smaller_inputs.py ADMIN01A2 packet` and `smaller_inputs.py ADMIN01A2 ports` outputs from docs/build/planning/v09/admin01a-split (run python3 -B from the repository root). They select original prose, normative roots/bases, owned obligations, contributing clauses and current source ports. Reconfirm anchors before work. FUND03 identity.py:147 and :189, browser.py:89 and the mounted flow tests. Read A1’s actual session/route registration, tests and ADR before extending them. Read account-flow.md in the packet as the mandatory account lifecycle and acceptance contract. Read the selected original browser bindings, lifecycle clauses, schemas, maintained methods, ADR-008 and no-preclaim test in packet and ports. Keep the fixed HTML POST adapter distinct from the owner operation’s JSON method and request class (including endSession). This PR forks from and targets ADMIN01A1’s landed branch.

## Goal

Let a person use the original neutral account flows without JavaScript, through A1's registered views and single-process identity authority.

## In scope — deliverables

1. Own the neutral, accessible /signup, /verify and /recover views and same-path protected POST adapters. Resolve through A1's fixed route table. Use the two server-bound ordinary recovery forms. Consume A1's sign-in and step-up forms and their sole session binding. Preserve the public account schemas, permission/proof and exact statuses and expose no privileged or compromise/MFA path.
2. Implement the single same- and cross-browser policy in account-flow.md. Validate and discard the signup password within the initiating request. VerifyMailboxRequest carries only token and request_key. Commit the real mailbox-evidence, principal, tenant and owner effect with **no usable password** on this entry point. The verified holder chooses a password with a distinct ordinary reset proof and then signs in. Keep existing restricted callers and tests. One in-process IdentityAuthority supplies the shared atomic commit, effect replay, generation checks, credentials and fixture Delivery.
3. Provide the specific user-facing instructions, neutral failure/retry behavior, current privacy terms checks and metadata isolation in account-flow.md. Only a subsequent credential proof may rotate into an authenticated session. Document the extra legitimate first-use step and its reason in the implementation ADR.

## Tests to write and run

Run the complete account-flow.md mounted acceptance matrix, including the two-person cross-browser case, the legitimate same-person case, single-browser policy, exact current terms, distinct passwords, wrong/mixed purpose and stale transport, same-endpoint replay after generation advancement, concurrent consumption and a restricted/mounted race. Preserve all existing independent FUND03 regressions, including test_signup_cannot_be_pre_claimed_or_squatted. Compare the statuses, effects and allowed metadata of each real form against the selected source and test the positive login and actual session invalidation through A1. Use its existing step-up form unchanged.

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
