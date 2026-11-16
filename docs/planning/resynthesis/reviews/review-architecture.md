# Architecture / activation / service independent review

Candidate: `6318167eab03cf6e4aa5d0dee700a9cae98f2e38a7a103c1eb9643e76ced5eb6`. **CHANGES_REQUIRED**. One disjoint lens of the integrated review.

Main §§0,4,15–20,23–25 and used cross-section interfaces; six assigned new companions; exact selected G3/G4/G5/G6/J1/Q4 duties; relevant J1/platform storage/security joins.

Read-only semantic and relational review; JSON parsing and frozen-file SHA checks only. No SQL install/parser/runtime/browser/provider/schema-engine execution; no network or research.

## Original duties used

G3 requires current authenticated tenant/credential scope, real proof, generation revocation, restricted secrets and separately current account/correction authority. G4 requires immutable logical effects, finite cumulative original-root budget, fencing, retained unknown reservations and guarded completed paths. G5/Q4-1 require deny-before-write current control, pinned original-primary frontier and honest reset-only recovery. G6 requires once-only cash/work and unknown cost accounting. J1 supplies exact physical identities, provider reconciliation/refund/current authority seams. Historical Q4 source/buyer/price values remain scoped; they are not general-product defaults.

## ARCH-01 [P1] Immutable activation evidence prevents recovery incarnation rotation

**Exact locations:** docs/design/platform_v0_5/activation.sql:172-180 (current_check composite FK); docs/design/platform_v0_5/activation.sql:198-211,375-378 (retained transition/check immutability); docs/research/J1_artifacts/P01_schema.sql:660-679 (sole current incarnation and mutable mirrors); docs/2_canonical_design_spec_v0.5_draft.md:1487-1496 (§18.3 RB1/RB6/RB7)

**Original duty:** G5 /control_protocol/current_intent_proof and /recovery_lock_ownership; J1 /sql and /storage_semantics; Q4 clause 1; REQ-OPS-0001/0002: a new fenced incarnation must be installable while permitted prior evidence remains immutable.

**Concrete failure:** Activate profile P in deployment D/incarnation I1. Its immutable current_check(D,I1) is referenced by the committed transition. RB1 or RB6 then updates recovery_incarnation.active_incarnation to I2. The new FK requires (D,I1) to remain in the sole current-incarnation table, so the update fails. Unlike control_mirror, this historical check cannot be rewritten to I2 without falsifying its proof; deleting the referenced transition/check is not the specified recovery path. This is a direct relational consequence, not an executed SQL result.

**Minimal fix:** Reference an immutable deployment/incarnation history identity, or reference deployment alone and keep the existing current-incarnation equality check at activation/use. Preserve historical check identity and add an actual install/rotate/recovery test proving I1 evidence remains while I2 becomes current and I1 replay stays denied.

**Affected verification:** Install exact composed DDL in PostgreSQL at the future runtime layer. Commit activation under I1; retain check and transition; execute guarded I1→I2 rotation and canary. Old check/replay cannot activate or reopen I1; stale restored state and unknown refund remain denied.

## ARCH-02 [P1] The sole activation head cannot validate and adopt a successor version

**Exact locations:** docs/design/platform_v0_5/activation.sql:190-225 (head key/CAS); docs/design/platform_v0_5/activation.sql:262-272,336-337 (transition graph and version update); docs/2_canonical_design_spec_v0.5_draft.md:1515-1534 (§19.1 immutable version lifecycle)

**Original duty:** G3 /semantic_invariants current scope/generation and lifecycle; G4 /semantic_invariants exact logical request; J1 /storage_semantics immutable evidence/current heads; current §19/20 promise that changed bytes get a separately validated/adopted version and old purchased terms remain exact.

**Concrete failure:** P/v1 is active at revision 3. Register P/v2 as a candidate. Inserting another head fails the PK (kind,id,realm); candidate→validated for v2 fails because the only head is active. Retiring v1 is terminal, so it does not help. Suspending v1 then asking active for v2 can change target_version without any v2 candidate→validated transition; the function compares state/revision but never requires h.target_version=the transition target. Thus the normal successor lifecycle is either unavailable or borrowed from another version.

**Minimal fix:** Separate per-version validation/adoption lifecycle from the sole serving activation pointer, or specify an equally explicit replacement protocol with source-version checks and complete new-version validation/adoption evidence. Keep old active version serviceable until the guarded switch where permitted; make retirement terminal for that version rather than permanently exhausting the product/profile identity. Apply CAS/current-control checks to the final pointer switch.

**Affected verification:** Activate v1, independently validate/adopt v2, switch atomically under current controls. Retired v1 cannot reopen, but a properly validated v2 can become current. Direct active/suspended-v1→active-v2 without v2 validation/adoption refuses. Concurrent replacements have one CAS winner; prior Offer/Assent/refund bindings remain v1.

## ARCH-03 [P1] Mandatory Origin on browser GET makes the new account read unusable

**Exact locations:** docs/design/platform_v0_5/account.openapi.json:871-892 (/account/credentials GET security and Origin); docs/2_canonical_design_spec_v0.5_draft.md:1315 (§15.1 every owner-session GET); docs/2_canonical_design_spec_v0.5_draft.md:810,924-934 (§11/12 data GETs and server-rendered deep links)

**Original duty:** G3 /endpoint_permissions and /semantic_invariants: actual current authenticated owner flows with CSRF protection; Q4 clause 1 server-rendered UI and clause 3 usable account service; §25.2 service/account extraction must be implementable in a real browser.

**Concrete failure:** After successful login, the browser opens /app/account/keys and its same-origin GET to /console/platform/v0.1/account/credentials. Normal same-origin browser GET does not supply Origin; JavaScript cannot manufacture this forbidden request header. Supplying X-CSRF-Token in fetch does not cause a same-origin GET to carry Origin. A normal navigation also cannot attach the custom CSRF header. The exact new OpenAPI requires Origin, and the main spec explicitly requires both on every GET, so the intended authenticated route is rejected even with valid session/proof.

**Minimal fix:** Define a feasible split between HTML navigation, authenticated safe reads, and state-changing requests. For example, use session/current authority and no-store for navigations; safe JSON GET uses a specified same-origin proof strategy that accepts legitimate absent Origin (with exact Referer/Fetch Metadata/fallback policy as chosen); unsafe methods require actual CSRF plus Origin/Referer validation. Alternatively choose a POST read adapter with an explicit wire successor. Amend every affected exact operation/security binding rather than instructing JS to set Origin.

**Affected verification:** Real supported browser direct/deep link and same-origin fetch GET succeed with valid owner session. Cross-site request/mutation and missing/invalid unsafe-method CSRF fail. No API key receives preferences/account authority; account responses remain no-store.

## ARCH-04 [P2] Activation hashes lack the deterministic codec and logical fingerprint field set

**Exact locations:** docs/design/platform_v0_5/activation.schema.json:$comment,/$defs/ActivationTransition/properties/request_fingerprint; docs/design/platform_v0_5/policy-validation.md:5-13 (PPJ-1 applies to new policy documents; profile delegates back to activation); docs/design/platform_v0_5/activation.sql:245-258 (caller fingerprint drives conflict/replay); docs/2_canonical_design_spec_v0.5_draft.md:1513,1530 (§19.1 profile digest and request fingerprint)

**Original duty:** G4 /semantic_invariants and /release_guard/serialization; G5 /control_protocol/request_context/fingerprint; J1 exact immutable identity seams; §25.2(5) requires deterministic profile/policy activation without inventing a central identity contract.

**Concrete failure:** PPJ-1 serializes non-ASCII scalars literally, while inherited G5 fingerprints use ensure_ascii=true. The new ProductionProfile says only to omit ref.digest and to canonicalize, without selecting either codec. A profile claim such as café therefore admits two plausible digests. ActivationTransition similarly defines a SHA-shaped request_fingerprint but no exact preimage: an unknown-result retry creates fresh current_check_id/nonce/time, and implementations must guess whether those attempt fields change the same logical request fingerprint. The SQL trusts that field for same-key conflict handling.

**Minimal fix:** Name the exact codec for ProductionProfile (e.g. PPJ-1 serialization with only ref.digest omitted) and specify the ordered logical ActivationTransition fingerprint preimage and excluded transient/current-check fields. Bind every semantic target/version/digest, requested transition, expected revision, actor and realm as intended; freshness evidence is checked independently. Add deterministic Unicode/reference/order and same-key retry/conflict vectors.

**Affected verification:** Independent implementations produce the same profile digest for non-ASCII/escaping cases. Same logical retry with fresh current evidence has the declared identical fingerprint. Changing target, transition, expected head, actor/realm or other declared logical input conflicts before completed-result reuse.

## Bounded sound paths

- G4 original-root cumulative budgets, finite retries, lease/current fences, unknown reservation retention and completed-result current checks are restated with concrete order and outcomes.
- G5 original-primary frontier, pinned original exclusive session, deny-before-external-write T1/CAS/T2/CAS/T3, fresh current reads, reset-only on lost context and unknown refund reconciliation remain specified; ARCH-01 is the new physical regression.
- Paid access and refunds retain exact J1 unit/generation/token/invoice/Offer/Assent/Price/realm joins; invoice-wide R/C/F/P bounds, one command per decision, no webhook-order entitlement, same identity on unknown effects.
- Policy references use closed integer-version PolicyRef separately from native/profile string-version ArtifactRef. Ten required root policy edges plus compatibility maintenance budget are typed. Trusted controller must re-evaluate actual current decisions/evaluations; FK presence is not asserted as full authority.
- Synthetic profile registrations remain closed and synthetic_only; production installation is separately registered and cannot be selected merely by toggling the synthetic flag. Actual first native schema/source and buyer/price/loss values correctly remain factual activation inputs.
- Platform credential discriminator is added to existing J1 credential projection with current owner membership and old-type/platform-scope separation; original current-generation and service-purpose checks remain.

## Cold extraction: §25.2 scenario 4 — restore and unknown refund

**landings:** §§16.1–2,17.2,18.2–3,19.4; J1 /sql, /reconciliation_protocol, /refund_authority_binding; G5 /control_protocol/current_intent_proof, /recovery_lock_ownership, /request_context

**producer_consumers:** Recovery custodian/controller fences and reconciles; billing reconciler alone applies provider observations; gateway and executor consume current controls. Work coordinator only observes owed work.

**symbols:** recovery_incarnation, control_mirror, control_intent, IntentFrontierEvidence, recovery_floor; reconciliation_unit/attempt, invoice, g2 provider_command, refund_authority; current_refund_invoice/check_refund_capacity; original root_budget/outbox/executor binding.

**ordered_behavior:** Original-primary deployment-exclusive pinned session and durable deny; reconcile all registered-scope cumulative prepare/settled frontier with nonce<=2s. Candidate isolated denied; reconcile ceilings/auth/cancel/usage and actual provider state. Missing original/context means RB7 reset/readmission or offline. Refund retains business key/request/root/full reserve; new current unit generation/token makes all refundable balances unknown before GET; coherent apply only under same current incarnation/fence/root/deadline. No blind submit, old active-status grant, negative lookup while prior request can finish, or completed shortcut.

**locks:** Deployment/control/job/root/outbox then unit/subscription, sorted invoices, decision/command. Controller ceiling reservation before executor TX. No mutating controller callback under executor locks; same original recovery session retains exclusive lock across cutover.

**failure_tests:** Lost original frontier/session, stale candidate, open intent, changed refund token, wrong realm/invoice/price, partial provider set, unknown refund retry and duplicate decision. ARCH-01 prevents fully deriving the physical incarnation rotation until corrected.

**external_prerequisites:** Actual trusted original primary/frontier, independently held recovery authority, permitted backup/retention, actual provider observation and mounted recovery proof; none supplied by fixtures.

## Cold extraction: §25.2 scenario 5 — full activation

**landings:** §§19.1,20.1–2; activation.schema.json ProductionProfile/ProductPolicyBinding/ProductionInstallation/ActivationPrerequisites/CurrentAuthorityCheck/ActivationTransition; product-policy.schema.json and policy-validation.md; activation.sql target/head/transition/advance/policy_document/policy_edge/assert_policy_closure

**producer_consumers:** Controller alone advances activation; service owns exact original policy/offer binding, installation owner supplies actual installation evidence; all ongoing producers/releases recheck current profile/policy heads and F1/G3/G5/retention.

**ordered_behavior:** Closed decode and exact reference/digest/type/set checks; complete prospective policy and finite same-root currencies/budgets; exact adoption and installation evidence; mode D-ENG+D-EXPERIMENT or D-LAUNCH plus paid/public gates; G5 deny-first protocol; fresh one-use <=2s CurrentAuthorityCheck bound to exact T3 mutation scope vector; CAS head and mirror/intent finalization same transaction. Never infer admission from synthetic or FK presence.

**uncertain_ordinary_design:** ARCH-02 successor lifecycle and source-version comparison; ARCH-04 profile/activation fingerprint codec

**tests:** Wrong type/version/digest/currency/root/mode/adoption, missing installation/scope, synthetic substitution, stale current decision/actor/control and conflicting/replayed transition must refuse; current source-native schema chosen later is an appropriate real activation prerequisite.

## Cold extraction: service/account path

**landings:** §§15,19.2–5; account.openapi.json/account-operations.json; activation credential_metadata_dispatch; J1 Offer/Assent/ProviderCommand/reconciliation and current refund predicates

**path:** Signup challenge→actual mailbox verification→owner session→recent reauth→one-time platform key or exact Offer/Assent→bounded provider command→current reconciliation. Login/verification is not paid entitlement. Keys cannot mutate private preferences/account; generation revocation/current checks precede all old-result reuse. Cancellation, closure, erasure, source suppression and necessary correction are distinct.

**issue:** ARCH-03 prevents the new owner-session GET from being a feasible browser path until its origin/CSRF transport policy is corrected.

**tests:** Concurrent single-use redemption, wrong-generation recovery, no OTP bypass, lost one-time key response, old schema carrying platform scopes, API private scope, wrong provider realm/price/event digest, current revoke between chunks and known/unknown refund outcomes.

## Review boundary

Root fixes only; this reviewer should perform affected-only recheck of accepted corrections. No accepted unchanged v0.4 assurance is reopened.

Canonical and all six assigned companion hashes matched review-candidate.json when read. No candidate was mutated; only these assigned review reports were written. The review does not claim a complete actual PostgreSQL or browser pass.
