# REPAIR01D — Mailbox proof and account transition integrity

- **Sequence:** 115d · **Phase:** foundation · **Kind:** ticket
- **base_branch:** current checkout
- **Branch:** stevenvitali/enargeia-v09-repair01d
- **PR base:** reconciled A1 planning/adoption tip while open, otherwise the verified operator-merged main. Record both actual base SHA and branch before work.
- **Depends on:** ADMIN01A1, FUND03
- **Run:** `implement-spec spec=docs/tickets/115d_REPAIR01D__mailbox-proof-and-account-transition-integrity.md`
- **Gate status:** proposed under B43. Root releases only the reviewed and adopted contract on verified infrastructure. The parent quality hold survives author close.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** B43 hard 700,000 or actual available context if smaller. Use role D-author in this package's fit.json, its mandatory rereads and a new exact preflight. No compaction.

## Goal

Bring pending activation, retained mailbox evidence, restricted password replacement and indexed challenge lookup into agreement with the original FUND03 account contract. Cover R6-01, R6-02, R6-05 and R6-06 in the same in-process authority.

## Load (read these — do not re-read others)

Read this whole contract, the shared verification and close contract at docs/build/planning/v09/admin01a1-repair-split/verification.md and all D-author inputs in that directory's fit.json. Read AGENTS, amended SETUP, build authorization, worker-context, full current DEFERRALS, current manifest and ledger selections, preserved 115 and adopted 115a including dated notes. Read complete account-flow and reference-variants, A1 normative/prose/requirement/contribution views, v0.5 §§15/19.2, G3 §4, H2 W04, browser-security, seven original account/proof/wire shapes and J1 MailboxVerification. The original numbered findings in reports/reviews/ADMIN01A1-r6/original-findings.md govern their scope and evidence limits. Retain the entire adjacent owner and test files in the inventory. Read current candidate contract again from disk during the gap pass.

## In scope — deliverables

1. R6-01. Resolve the same authoritative pending principal, pending mailbox, exact indexed proof and reverse mailbox owner at the decision to activate. Check under the lock that covers consumption and activation. The public token-only and restricted password-at-redemption paths use the same committing owner. A missing or disagreeing owner mapping refuses safely before the first account effect.
2. R6-02. Historical evidence for initial verification and change of mailbox resolves only when the actual consumption occurred within the proof's valid interval. Use the authority's comparable UTC clocks, the recorded issuance and expiry and the established purpose-specific maximum. Check the event against its own issue/expiry interval, independent of current wall time or a later password generation. Preserve the other evidence, identity, index and current-disclosure checks.
3. R6-05. Under the existing owner lock, finish fallible preparation of the restricted password change and its promised replacement credential, including secret, identifier, verifier, generation dependencies and return metadata, before shared account/session changes. Publish the one replacement with the committed generations and preserve the normal action record/actor binding. Check existing immediate-key rotation, step-up and sign-in callers when factoring session preparation. Route any separate defect outside the finding to root.
4. R6-06. Make the common exact indexed lookup total for the indexed row and the member types/identities it needs. Respect the existing purpose-keyed verifier, constant-time comparison, closed lookup result and distinct public/restricted safe error mappings. Validate the members that the normal fresh and replay callers will consume, including purpose-appropriate state, owner references and clocks, before unsafe dereference. Classify the required fields at their existing owning layer. Keep exact lookup independent of freshness, and keep the different requirements of genuine pending and consumed records. Show both fresh and historical callers use that owner. A stored acknowledgement alone cannot release a result.
5. Keep public method signatures, existing form routes, status/body shapes, effect identities and the mounted owner interface unchanged. Any shared helper governing pending/consumed proof or replacement preparation belongs in FUND03. REPAIR01E may consume only the public current-authority interface. Record the decision and any legitimate test extension in a new immutable ADR.

Integration anchors on the reviewed product, to reconfirm at dispatch: engine/foundation/fund03/identity.py at IdentityAuthority._verify_mailbox (341), _proof_row (394), _wire_challenge (410), _prior_account_effect (441), verified_mailbox (499), apply_account_action, _eligible_owner (1101), _new_session (1117), _prepare_credential (1137), _prepare_advance (1220), _mutate (1268), _challenge (1379) and _redeemable (1405). Check the normal entry through engine/admin/admin01a1/accounts.py act and urls.py _account. Reuse tests/engine/foundation/fund03/test_account_effects.py, test_generation_transitions.py, test_mailbox_evidence.py and test_identity.py, plus the mounted test_owner_eligibility.py and test_mount.py.

## Out of scope

R6-03/-04 belong to REPAIR01E. ADMIN02 owns durable identity. OPS01 owns the operating witness. CODEORG01 owns later naming and layout. Preserve the inherited boundaries in verification.md. The historical probes establish inconsistent internal state and ordering. They support no external exploitability, credential compromise or disclosure claim.

## Tests to write and run

| AC | Decisive negative at the owner | Positive control and integration |
|---|---|---|
| D1 | Individually exercise absent and conflicting reverse ownership and nonmatching pending identity at both commit entries. Use a first-write sentinel and compare proof state, evidence, verifier, principal/generations, tenant, membership, effect and acknowledgement inventory across refusal. Include change between precheck and the restricted commit lock where the path releases it. | Restoring the valid binding allows exactly one activation. Token-only activation yields no password/session. Restricted verification uses the redeemer's chosen password. Same/cross-browser and interleaved same-key entries keep one effect, no preclaim or credential upgrade. |
| D2 | Pure historical resolver and eligibility predicate for both purposes. Verify missing, malformed or incomparable event clocks, pre-issue, exact-expiry, post-expiry and outside the purpose ceiling refuse. Demonstrate the time predicates independently. | At issuance and immediately before a lawful deadline, genuine evidence resolves. It still resolves after expiry and later password/generation changes when current eligibility permits. Generic recovery initiation, fresh and same-key historical verification/reset retain their separate current checks. |
| D3 | Instrument the first shared write and fail replacement preparation before it. Preserve verifier, credential indexes, states, challenges, generations, action and prior effects. A post-write catch cannot pass this test. Check failure leaves a legitimate retry possible. | A valid step-up owner changes the password once, old sessions fail and the returned replacement authenticates at the recorded generations. Keep surviving API keys and unaffected neighbors correctly bound. Ordinary reset consumes its proof, revokes old sessions and issues no session. Existing rotation, replay and generation-conflict behavior remains. |
| D4 | Pure exact lookup refuses a non-record and each absent, wrong-type or inconsistent required lookup member. Check every new guard on its own. Use pre-effect/receipt-copy sentinels at the relevant fresh/replay caller boundaries. | Genuine verification/reset lookup with exact keyed verifier succeeds. Valid same-key replay retains original safe response after expiry subject to current eligibility. Changed key/purpose and missing current proof keep declared outcomes. Retain the original restricted no-preclaim test. |
| D5 | Test every new guard fail-before and by individual removal on an import-verified tracked copy. Instrumentation stops before a defective effect. Record the intended assertion, exit, positive control and module origin. | Drive genuine account flows through existing entry points. Run all common verification on the final code tree, including the original five-second case, full PG/Node/Chromium and real default teardown. |

## Acceptance criteria

- [ ] D1. Both activation entries satisfy the pending-owner and atomic single-effect controls in D1. *(deterministic · layer: fixture-verified)*
- [ ] D2. Retained evidence satisfies D2 for verification and change-email, including valid post-expiry reliance. *(deterministic · layer: fixture-verified)*
- [ ] D3. Preparation failure has zero account/session effects and valid restricted and ordinary operations satisfy their distinct outcomes. *(deterministic · layer: fixture-verified)*
- [ ] D4. Malformed exact lookup is closed and every existing fresh/replay caller preserves its own error and current-disclosure contract. *(deterministic · layer: fixture-verified)*
- [ ] D5. Complete verification.md at this head. Record current-claim/required-layer evidence, full matrix and copied-import controls. *(deterministic · layer: engineered)*
- [ ] D6. Verification green, every new behavior has decisive fail-before/removal proof, contribution IDs and local ACs appear in PR, unverified legs retain controlled DEFERRALS homes, ADR and generated index complete. Close own run/PR/BUILD_INDEX/CURRENT STATE with one done entry and the review block in the same commit. Apply every manifest operating clause, actual dates, verbatim gate records and actual harness. Root owns subsequent independent review, repairs, recheck and second primitive audit. *(agentic · universal phase-gate AC · layer: engineered)*

## Requirement IDs to satisfy and stamp in the PR

Stamp local D1–D6 and R6-01/-02/-05/-06. Cite contributions to REQ-SEC-0001/0002 (FUND03), REQ-P2-ADMIN-0004/0021 (ADMIN01A1), and the unchanged A1 requirements/UX contribution table. Neither these citations nor a local pass transfers any canonical ownership.

## Cross-cutting invariants

All nine current manifest invariants and the common verification contract apply. All account writes stay within the existing one-process authority.

## Operating clauses

Use the full current manifest Operating rules and record a gap-table row per clause. Follow the review hold and exact-head rules in verification.md. The parent remains at its original achieved and owed layers until root adjudicates the final integration.
