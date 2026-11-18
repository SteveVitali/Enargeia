# ADMIN01A1 — Django session and route binding

- **Sequence:** 115a · **Phase:** admin · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** FUND01.2, FUND02.1, FUND02, FUND03, FUND04, AMEND01
- **Run:** `implement-spec spec=docs/tickets/115a_ADMIN01A1__django-session-and-route-binding.md`
- **Gate status:** proposed and held for fresh Phase 4, resource admission and adoption
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** full author and independent-review envelopes in smaller/fit.json. Remeasure current inputs before dispatch.

## Load (read these — do not re-read others)

Read smaller/shared.md in full with current worker-context recovery, original 115 and both dated clarifications. Read the complete `smaller_inputs.py ADMIN01A1 packet` and `smaller_inputs.py ADMIN01A1 ports` outputs from docs/build/planning/v09/admin01a-split (run python3 -B from the repository root). They select original prose, normative roots/bases, owned obligations, contributing clauses and current source ports. Reconfirm anchors before work. engine/foundation/fund03/browser.py:89, :325 and :334, identity.py:189, context.py:31, catalog.py:145, authorization.py:47 and the named tests. B22 and ADR-008 control the binding. Read the account-flow contract, exact source lifecycle, fixed form/permission rows, no-preclaim regression, and the schema/operation closure included in the packet and ports. Keep the fixed HTML POST adapter distinct from the owner operation’s JSON method and request class (including endSession). This PR forks from and targets the current DATA00F1-r2 chain tip on B38’s admin01a-r2 branch.

## Goal

Make one single-process Django application bind the authenticated session and each permitted route to the existing FUND03 authority. This is the only route/session binding decision in the split.

## In scope — deliverables

1. Mount the maintained BrowserSecurityMiddleware, fixed RouteTable and DJANGO_SECURITY_SETTINGS. Compare each route with Django resolve() and its actual view, method, request class and operation. Own the sole accessible server-rendered /signin, reauthentication and logout forms and their views plus the authenticated HTML bootstrap used by the later shell. Declare the single extension point through which later fixed views are registered. No domain data enters bootstrap HTML. A direct/deep link and protected forms work without JS.
2. Maintain one restricted server-side session bound to the in-process IdentityAuthority. Seed accounts only through its flows. Rotate Django session key and CSRF secret on login and step-up, revoke the old authority session, call IdentityAuthority.logout and session.flush() on logout, and ensure old CSRF and cookies cannot resume access. Enforce configured realm/origin, current membership, generation and expiry on subsequent access. Never accept caller-supplied identity/authority.
3. Set the original __Host- cookie, masked escaped CSRF meta/hidden input, exact origin/Fetch Metadata and no-store/CSP/Referrer rules. Under unknown control every attempted mounted engine mutation gives a typed safe 503 with no effect or fabricated budget root. Session/account transactions remain the distinct B22 identity mount. Publish only the usable binder/URL extension interface with tests and ADR.

## Tests to write and run

Exercise mounted URL resolution and maintained middleware with enforced CSRF, no-JS unsafe form versus JSON request classes, simultaneous credentials, cross-origin, stale keys, realm change, missing/changed membership, impersonation, revoked session and direct HTTP. Prove real login, reauthentication and logout with original and rotated cookies/tokens across requests. Bind one case to an incorrect view with the same URL. Remove rotation, flush, route resolution and fresh principal checks separately. settings_problems must be empty. Compare the Django response against the safe bootstrap fields, headers and access state.

## Acceptance criteria

- [ ] A1.1 The real Django URL configuration and session lifecycle pass every test above under single-process isolated operation. The default current-control witness denies protected reads/actions. *(deterministic · layer: fixture-verified)*
- [ ] A1.2 D-FUND03-2 becomes PARTIAL only on actual mounted session/route/rotation evidence. Its durable implementation stays ADMIN02 after OPS03 and FUND04. Annotate D-FUND03-1 with actual probes and retain H101/OPS04/PROOF04. D-FUND03-3 and D-FUND02-1 remain open. D-AMEND01-2 stays with each first writer. *(deterministic · layer: engineered)*
- [ ] A1.3 Open one composed-proof D-row for real current control, service transaction, storage, original effect/job/budget roots and browser/API parity, owned by OPS01/FUND06/OPS02 then PROOF04. Open one kind-P H105 row with owner engineering-user/accessibility observer (H105) with build coordinator, trigger HUMAN-H105 readout then GATE-G103/PROOF04, withholding actual keyboard, AT and journey claims. Later successors append their specific evidence. *(deterministic · layer: engineered)*

- [ ] A1.U Complete the shared verification and closeout contract, with decisive tests, requirement stamps, achieved/required layers, dated debt, ADR/index, final-head full tests and tree/history/CI. *(agentic — the universal phase-gate AC)*

## Out of scope

A2 owns /signup, /verify and /recover, including the two fixed ordinary recovery form intents. It consumes A1’s step-up form without remounting it. A4 adds the React mount, A5 the fetch client, A6 the disclosure projection. No durable identity, writer grants or operational domain handler.

## Requirement IDs to satisfy and stamp in the PR

REQ-P2-ADMIN-0004

## Contributing requirement IDs

REQ-UX-0500
REQ-UX-0501
REQ-P2-EPI-0005
REQ-P2-ELE-0007
REQ-P2-ADMIN-0001
REQ-P2-ADMIN-0020
REQ-P2-ADMIN-0021

## Cross-cutting invariants

Apply every current manifest Cross-cutting invariant and smaller/shared.md. Preserve source and owner identity, fixed denominators, fresh current authorization and native evidence distinctions.

## Operating clauses

Apply the complete current manifest Operating rules and smaller/shared.md. Record a gap row for every clause, including the separately verified final-head and deferred human legs.
