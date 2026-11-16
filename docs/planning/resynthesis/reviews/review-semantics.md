# Semantic and experience review — frozen v0.5

Candidate SHA256: `6318167eab03cf6e4aa5d0dee700a9cae98f2e38a7a103c1eb9643e76ced5eb6`. Verdict: **material corrections required**.

One integrated review lens: §§1–3,5–14, joins4/15–19, plus0/24–25. Original intent criteria, exact selected F/H contracts, current platform schemas/wire/storage; no research or runtime re-audit.

## Criteria and bounded preservation

The founding intent is a standard, self-service case work queue that discovers unknown activity, distinguishes normalized records/evidenced events/forecasts, preserves buyer-specific timing, maintains corrections and costs, and reuses source/domain machinery without choosing an actual source or buyer. The strategy was read as original intent only, not current source/competitor facts. The review used synthesize-spec review discipline and did not reopen research.

- No-ID discovery is the primary customer path; Toronto/native lookup optional.
- Native/source, domain and product contracts remain independent; synthetic permission cannot flip production.
- Native occurrence, typed entities, semantic occurrence, projection, time roles and evidence identity remain separated.
- Exact semantic+projection retrieval and current policy are explicit.
- All18 operations match the exact retained OpenAPI methods/paths/request/response/auth alternatives.
- All28 M-duty table rows are byte-identical to the original H5 full rows; added platform adaptations preserve their effect authority and work measurement.
- Eight CSV tables plus mandatory lossless companion and injective text escaping remain explicit.
- Permit P41 and licence A9/L9/term2/A10 preserve contrasting native meaning.

## Grouped material findings

### SE-1 — P1: A completed change window is not the complete snapshot promised to export

Location: `docs/2_canonical_design_spec_v0.5_draft.md` §§11.4 / 11.6 / 13.1 / 17.3; lines 867, 884, 890, 1083, 1442.

Origin: Inherited interval/snapshot ambiguity newly relied on by v0.5 comprehensive client and whole-copy export promise; unchanged accepted shape/identity assurance is not reopened.

Expected duty: A customer exports one coherent complete selected snapshot, with all previously unchanged members preserved; a change checkpoint advances an interval without pretending its delta is the whole population. Founding strategy 4.2 and H4 developer D5-D8/export duties; REQ-EVENT-0003 synchronization versus transport distinction.

Failure: Baseline W1 contains case A. W2 is a successfully completed empty change interval with no eligible publication in (oldH,newH]. The UI and client now treat W2 terminal checkpoint as exportable. W2 selection has zero members; SQL check_export requires record_count<=W2.selected_count. Exporting A fails that guard, while exporting zero cases and atomically replacing the prior copy loses A. The spec supplies no separate materialized current-membership authority/count for W2 and no predecessor reconstruction algorithm.

Minimal correction: Choose and specify an explicit snapshot contract. Either materialize and authorize complete current query membership separately from interval groups and bind export to it, or limit snapshot export to completed baseline windows, reject change-window export deterministically, and expose a deliberate fresh-baseline export action in UI/client. Reconcile storage, wire semantics, operation contract and tests. A full current snapshot must never be silently computed from interval-only selected_count.

Exact companion joins:
- `docs/design/platform_v0_4/storage/transactions.md`: [57, 105, 107]
- `docs/design/platform_v0_4/storage/platform_overlay.sql`: [240, 268, 309, 525, 530]

Acceptance:
- Nonempty baseline -> empty complete changes -> export retains A under the chosen full snapshot mechanism, or returns the specified baseline-required error and obtains A through an explicitly fresh baseline.
- Nonempty baseline -> changed B while A unchanged -> complete snapshot includes latest allowed A and B exactly once.
- Withdrawal/current-policy change during rebuilding/export cannot resurrect predecessor content.

### SE-2 — P1: Ordinary query-membership exits lack a deterministic selection and delivery contract

Location: `docs/2_canonical_design_spec_v0.5_draft.md` §§11.3 / 11.5 / 13.1 / 17.3; lines 849, 850, 851, 880, 1105, 1140, 1442.

Origin: Inherited selection gap newly exposed by the v0.5 maintained-case client algorithm and current-copy promise. The retained closed types remain valid for their existing semantics; they do not encode this missing query-only transition.

Expected duty: The default territorial/activity work queue and repeated integration maintain current relevant cases without confusing changed query membership with factual retraction, policy withdrawal or a new event. Founding strategy 4.2, 16.2, 16.5; REQ-EVENT-0001 and REQ-EVENT-0003.

Failure: A permit case initially has supported project_site area A and is delivered by query A. An ordinary newly observed administrative update supplies supported current area B, not a correction of the prior observation. The new case fails unchanged query A, so interval selection of eligible groups may omit it. The upsert-only client retains old area-A case forever. A semantic retract would falsely retract the still-supported case; a RepairNotice would invent a required correction and its independent recipient authority. There is no query-member removal/reset shape. Independently, observed_since/until says observation time but never fixes case.first_observed_at versus matching event.first_observed_at or native evidence clocks, nor whether activity matching is existential over events or only current/latest; these can select different cases from identical valid inputs.

Minimal correction: Define the exact bounded membership interpreter (snapshot, field/clock, interval endpoint/unknown handling, activity quantification, current geography role). Define previous-selected -> current-selected transitions and an exact currently authorized query-only exit/remove/reset representation, persistence and client operation. Keep correction delivery independently owed, and keep semantic truth/history intact. If using reset, add/identify a truthful query-membership reset reason and specify baseline replacement/attention behavior; do not misuse a semantic retract or independently gated correction notice.

Exact companion joins:
- `docs/design/platform_v0_4/core.schema.json`: ['/$defs/Page', '/$defs/PublicationGroup', '/$defs/Event/properties/operation', '/$defs/RepairNotice', '/$defs/Error/properties/reset']
- `docs/design/platform_v0_4/storage/transactions.md`: [105]
- `docs/design/platform_v0_4/storage/platform_overlay.sql`: [309]

Acceptance:
- Previously matching A changes ordinarily to B: query A loses current membership deterministically while case/event truth remains supported and retained where allowed.
- A case first observed outside the chosen bound has a new event inside it: explicit interpreter determines exactly one expected result.
- Latest event outside the narrow selected activity family with earlier event inside it follows the declared quantification.
- Membership exit racing pagination follows frozen window state, retries idempotently, and leaves required corrections deliverable.

## Cold extraction — bounded implementation contracts, not tickets

### Scenario 1 — BOUNDED_PASS

Producer/consumers: Acquisition/source validator proposes; actual accept executor invokes G2/J1 validated writer; broker owns actual lease/root; controller owns current control.

Inputs:
- F2 RunPlan, PartitionPlan, FetchAttempt, ParseResult/NativeObservation and durable permitted EvidenceObject
- F2 CompletenessAssessment, AcceptanceDecision, actual PolicyBinding and expected prior head
- G4/J1 actual job/fence/cancellation/root and G2 TransactionGuard/effect fingerprint

Types/selectors: F2 /design_schema/$defs/{RunPlan,CompletenessAssessment,AcceptanceDecision,AcceptedBatch}; G2 /module_boundaries acquisition_store; §§7,16,17.

Transaction/algorithm: Validate every required partition and frozen frame; partial required partition cannot promote the intended batch or retroactively narrow it. Obtain controller reservation before effect transaction. Lock deployment/control -> cancellation -> lease -> current executor/root/outbox -> expected source/native heads. Recheck actual current permission, retention, fence, expected head and logical fingerprint. Commit accepted manifest, exact observations, assessment/decision, coverage, accepted source head and outbox atomically. Before COMMIT failure exposes nothing; lost COMMIT acknowledgement reconciles same effect under current guards.

Adverse tests:
- missing required partition
- stale fence after staging
- policy changes before accept
- same key/different fingerprint
- crash immediately before/after commit
- no absence/event from incomplete capture

External prerequisites: Synthetic local acceptance requires actual implementation/standards/runtime proof but no real-source choice. Real acquisition separately needs exact source/use/fields/transport/processor/retention admission, verified native contract, finite adopted budgets and current deployed controls. No additional generic design choice is needed for this bounded transaction.

Ordinary design invention: None for this bounded contract.

### Scenario 2 — FAIL_PENDING_SE_1_SE_2

Producer/consumers: Interpretation/resolution and F5 occurrence adjudicator propose; G2/J1 writer accepts; publication writer releases; discovery/export/client consume exact projections.

Inputs:
- permitted original accepted evidence and old/new mapping/rule or identity decision
- F3 IdentityChangeSet/StagedIdentityOverlay where identity changes, F5 EventChangeSet and occurrence equivalence
- exact old semantic refs, expected heads, full bounded impact/lineage/current policy, independent publisher job/fence

Types/selectors: §§5.4,8.4,9.2,10.2,11,13,17; platform semantic_version/record_version; core ProjectedRef/EventProjection/EvidenceProjection; F5 /occurrence_identity_owner and /design_schema; authority-joins /exact_projection_reads.

Transaction/algorithm: Establish same original family/initial transition, preserve occurrence/event ID, append event/case versions and knowledge closures in TX-A with complete impact. TX-P uses publisher own current authority and creates exact new publication/projection. Query groups and exact retrieval use semantic+projection tuple; correction survives filters/attention/quota through its admitted route; client applies complete group and durable checkpoint atomically. Export verifies all 9 files including lossless companion before replacement. Policy-only withdrawal changes availability, not semantic truth.

Adverse tests:
- same claim repair retains ID versus genuinely split claims allocate successors
- stale head commits none
- policy changes between TX-A/TX-P
- wrong exact projection rejected without latest substitution
- case exclusion does not suppress required repair
- equal-length corrupt export rejected
- SE-1 and SE-2 acceptance examples

External prerequisites: Real repair needs current retained-input and output-use rights, semantic review where required, finite impact/work budget, current runtime controls and independently admitted recipient/notice route. No real buyer/price/source can be fabricated.

Ordinary design invention: Which full snapshot a terminal changes checkpoint exports, or explicit baseline-only export restriction (SE-1).; Exact query membership and ordinary membership exit/remove/reset semantics (SE-2).

### Scenario 3 — BOUNDED_PASS

Producer/consumers: Trusted authenticator creates SecurityContext; gateway dispatches exact operation; private writer owns preferences; discovery reader owns current data result.

Inputs:
- current owner session plus allowed Origin and CSRF for every session platform request
- or issued API key with explicit platform read/discover/export permission and active owner membership
- WriteAttentionRequest/DeleteAttentionRequest with expected ETag/case/publication and RequestMeta, or filter expected revision; readEvidence exact semantic/projection tuple

Types/selectors: platform-security.schema /$defs/SecurityContext; permission-bindings /operation_permissions; core WriteAttentionRequest/AttentionRead/Attention/MutationReceipt; platform.openapi /paths; §§11.2,12,15.1,17.2.

Transaction/algorithm: Authenticate before existence. Tenant comes only from trusted principal. Intersect issued scope, current membership/role, enabled realm, source/field/use/retention/control and ordinary paid entitlement. API key never gains private preference permission. Owner session checks Origin/CSRF even GET. TX-private locks current tuple including absent-head advisory key; compares full fingerprint and actual binding/case/publication/head; appends immutable revision/closure, head and result. Absence read inserts nothing; delete writes tombstone/new absence ETag. Completed replay repeats current guards; stale head returns409 rather than old success. Data reads never alter preference/shared facts.

Adverse tests:
- API key carrying forged preference scope rejected
- owner GET missing CSRF/Origin rejected
- cross-tenant opaque IDs safe404
- concurrent absent preference creates
- write reviewed against changed publication409
- delete/recreate ABA rejected
- lost response same-key/current-head reconciliation
- revocation after cached success stops release

External prerequisites: Actual session/key/token libraries, cryptography, middleware/SQL/RLS/concurrency and browser proof remain implementation duties. Production credential issuance additionally requires activated real profile/service/current permissions; synthetic realm remains separate.

Ordinary design invention: None for this bounded contract.

## Limits

- No runtime/parser/SQL/browser/source/human/public/commercial success is claimed.
- This lens did not repeat all112/552 original evidence research; other integrated lenses own global conservation and policy/runtime/dependency details.
- Unchanged accepted v0.4 typed assurance reused; findings concern missing behavior now relied on by the v0.5 maintained discovery/client contract.

Affected recheck should load only the corrected query/membership/export/client clauses and changed exact typed/storage companions, then rerun the two counterexamples and scenario2 extraction. No redundant full review is needed.
