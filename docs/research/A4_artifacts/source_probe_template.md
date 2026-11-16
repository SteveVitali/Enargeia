# Source-probe packet template — A4 protocol v1

Use for one bounded source regime and intended use. Replace placeholders; leave unknowns null with a reason and owner. A copied template is not executed evidence. B1/source owners determine permitted access, storage and use before actual collection. Do not interpret this template as authorization for paid access, accounts, outreach, publication or unattended collection.

## 1. Contract, scope and claim boundary

- Unit/probe/run IDs, owner, reviewer, actual UTC start/end, accepted upstream versions/hashes and allocated requirement range.
- Buyer × recurring job × event × geography × delivery proposition; exact must-answer questions and exclusions. Separate documentary qualification, actual feasibility, rights/use decision, prospective observation, target-domain quality, demand and production verification.
- Required regimes/strata and contrasting comparator; explanation for each unsampled cell; denominator/window justified by the intended inference. Minimum depth may be changed only by the responsible coordinator/founder process, not convenience.
- Question, expected discriminating evidence, stop condition, resource envelope and review checkpoint. A bounded failed acquisition may be a complete negative investigation; it cannot prove global unavailability. A disqualifier has a precise claim/use/population, evidence, owner and decision consequence.

## 2. Source and rights card

Source/version IDs; institution and issuing authority; authoritative first-party provenance path; catalog/harvest/alias lineage; platform/deployment; dataset; stream/view; record family; source-native namespace; original versus mirror. Record issuer, legal registration, mailing and physical/site geography separately. A location field's role may remain unknown.

Preserve landing/resource/layout/terms/archive URLs actually read or discovered and their separate retrieval state. A discovered URL is not a retrieved dataset. A search/model suggestion is a lead. A source card or parsed tool excerpt is a researcher artifact, not original-page bytes. Vendor self-description verifies only its advertisement; rival descriptions and white-label/repeated metadata are not independent corroboration. Cite only inspected material and identify author reports.

Rights object: intended use and delivery; access/automation; authentication/accounts/fees and separate authorization; raw caching/retention/deletion; factual extraction; derived output; record/excerpt redistribution; embedding/resale; contact/personal-field use; attribution/notices; prohibited fields/purposes; suppression/erasure; applicable policy/terms locators and allowed captures; evidence dates; reviewer/owner; status per dimension (`allowed_for_defined_use`, `conditional`, `withheld`, `unknown`, or `not_applicable` with rationale); conditions, recheck trigger/expiry and reference IDs. Unknown is never permission. B1 supplies the framework and responsible use-specific judgment; A4 makes no general legal conclusion.

## 3. Acquisition manifest

One immutable version per actual attempt; append later retry/version records rather than overwriting a failure. Required fields:

| Group | Required contents |
|---|---|
| Identity | manifest schema/version; run/source/stream/policy IDs; purpose; creator/reviewer; actual start/end; parent run and superseded-version relation. |
| Request | exact transport/method/resource URL or local path; query/body/filter/window; partition/page/cursor/order/limit; response status/media type/encoding; response headers that matter; auth mechanism only, no credentials; tool/runtime/parser/mapping versions and invocation. |
| Provenance | authority→catalog→resource edges actually inspected; original/harvest lineage; capture class (`original_response_bytes`, `parsed_response_excerpt`, `researcher_summary`, `supplied_inventory`, `synthetic_fixture`, `unavailable`); first-read time if known; actual fetch/observation interval; capture-write/hash times independently. |
| Objects | stable object ID; exact raw object storage reference; allowed access class; byte size; SHA-256 of bytes actually retained; hash scope; hashed-at; media type/encoding; archive/member identities; request/run/partition linkage. Missing bytes mean no invented raw hash. A semantic hash is separately named with canonicalization/mapping version; it cannot replace a raw hash. |
| Completeness | planned and completed partitions; every success/failure/error/retry; expected/observed row and distinct-key counts with their evidence basis; duplicate/overlap counts; page/cursor boundaries; schema revision; duration; truncation/login-page/unexpected payload checks; snapshot isolation or known lack of it; `complete_for_declared_frame`, `partial`, `unknown`, or `failed`. |
| Chronology | separate source effective/occurrence, documented publication/update, actual observation, input capture, derivative creation/inference, evidence first-read/reread, hash, claim review and claim recording clocks. Each has value/interval, precision, timezone, evidence and uncertainty. Null has reason. Date-only/month/year precision remains such; do not insert UTC midnight. Server Last-Modified/catalog update is not silently a record publication or business-event time. |
| Policy/replay | rights/retention references; allowed raw retention or reason unavailable; redaction/derivative links; replay commands and versions; tombstone rules; errors/unknowns and their blocked claims; output/check locators. |

Record a preceding clock as a lower bound, not the exact request/response time. If exact first-read time was not recorded, retain `first_read_at: null`, a bounded interval if justified, and actual later capture/hash clocks. Historical import is observed now; event/publication dates cannot backdate it. Record retries even if identical bytes deduplicate. If raw retention is forbidden, preserve only permitted locator/request/summary/metadata, disclose the reproducibility limit, and keep affected proof gated. Restricted hashes can leak linkage and must follow the policy too.

Derived artifacts cannot inherit an input's observation time as their own creation or inspection time. A claim records `input_capture_at` separately from per-evidence `artifact_created_at`, `first_read_at` (or unknown), actual later `reread_started_at`/`reread_finished_at`, and `claim_reviewed_at`/`claim_recorded_at`. To assert verification, the cited evidence must already exist and have been inspected; require known creation ≤ read start ≤ read finish ≤ claim review ≤ claim recording. Unknown earlier clocks remain unknown, not invented to pass this ordering. A preliminary assertion written before its supporting result is a proposal/expectation until a dated verification version is recorded. Validate both positive and deliberately inverted clock cases. Process lifecycle events use `checkpoint_saved_before_exit` when authored by the process before exiting; only the external caller may record an actually observed exit time. Do not label a checkpoint timestamp as an exit observation.

Do not infer disappearance from a failed/partial run. Even complete active-view absence establishes only “not in that declared view at this observation”; closure/revocation/repayment needs source-specific evidence. API count equality alone cannot establish a point-in-time snapshot for mutable pagination.

## 4. Profile and sample

Retain actual headers/encoding/types; byte/row/column counts; categories and frequencies; missingness per field with denominator and unavailable-versus-empty distinctions; candidate key uniqueness, duplicates, namespace and observed reuse; date precision/validity/ranges; geography/address roles; overlaps/joins and unmatched cases; retrieval/page/deletion/history behavior; extraction/review/repair effort; unresolved semantics. Profile assertions cite precise raw object/row/field locators. Current profile cannot establish stability through time.

Sample manifest: target population and estimand; frame/source/window/inclusion/exclusion; total frame count and how known; selected/attempted/retrieved/labeled/excluded/uncertain counts; stable record IDs and raw locators; method (census/random/stratified/purposive/convenience); strata/counts/weights and inclusion probability if applicable; random seed/order/version; unit of analysis (row/pair/cluster/case/buyer); dedup/overlap/grouping; nonresponse/censoring; selection before versus after outcome; permitted export/redaction; reproducible selection code or exact procedure. Unknown population counts stay null. Missing data and access failures are included in the accounting.

Keep distinct sets and denominators:

1. **Representative evaluation sample:** justified frame/selection for a stated target-domain quantity; ordinary and failure outcomes retained. Independence, clusters, geography and time limits disclosed. I1/B3 determine fit-for-claim design; no convenient universal sample size.
2. **Adversarial challenge fixture:** deliberately difficult synthetic or permitted real cases; verifies behavior or exposes failure, never estimates population error by itself.
3. **Source-specific observed counterexample:** actual record/transition with precise evidence, policy and date; separate from a hypothetical case inspired by documentation.
4. **Unavailable/disqualified:** no fabricated record. Preserve attempted scope/error or reason, evidence, owner and effect; unavailable access and negative feasibility judgment are different states.

Labels: rubric/version; label scope; reviewer/provenance and actual time; supporting/conflicting evidence; clear/uncertain/undecidable/unavailable/censored states; adjudication and independent review if actually performed; dispute history; uncertainty reasons; predeclared abstention/denominator handling; temporal/jurisdiction holdouts and leakage boundaries. A supplied label is an assertion, not unquestionable truth. A4's synthetic author labels are not target-domain labels. Keep unknown/uncertain items visible and report their count; do not silently exclude them to improve precision. Estimates include denominator, uncertainty method and dependence limitations.

## 5. Claims and evidence links

For every material finding use the conventions' F-number, Claim, Status, Observation type, Evidence, Retrieved, Limitations/counterevidence, Implication and Outline delta. Add independent category (`documented`, `advertised`, `observed`, `inferred`, `proposed`, `unresolved`), record origin (`actual_source_record`, `supplied_research_inventory`, `synthetic_fixture`, `no_record`), source/capture IDs, exact locators and claim scope.

Legacy `Documented`, `Advertised`, `Observed sample`, `Proposed`, `Unverified` remain verbatim when quoting the strategy; map to those categories explicitly rather than replacing the legacy text. `Unverified` legacy maps to unresolved or inferred only with rationale. Verification status stays `VERIFIED`, `PARTIALLY VERIFIED`, `UNVERIFIED`, `CONTRADICTED`, or `INACCESSIBLE`. A verified documentary/vendor statement is not an observed performance result. Inference records state premises and rule/version; proposal records state decision dependency; unresolved records state required evidence, owner and withheld claim. A model judgment cannot turn uncertainty into ground truth.

Every quantitative claim records numerator, denominator, units, population/window, selection, method, uncertainty and exclusions. Keep cost/design comparisons separate from labeled target-domain quality, documentary research separate from actual profiles, and research acceptance separate from native production layers.

## 6. Fixtures, restricted evidence and execution

Each fixture records ID/origin, source record/run or synthetic generator/version, exact inputs/hash, allowed storage/use, trigger, expected assertion/abstention/error, expected corrected output, actual result/time/command, linked requirement or protocol duty and limitation. Preserve golden real examples separately from challenge mutations; source-specific counterexamples retain source lineage.

Carry the strategy's cases forward: renewal/new license; changed owner/same site; entity/multiple branches; shared address/different units; callbacks; temporary closure; historical backfill; source replacement; partial snapshot; source correction; invalidated merge; event retraction; delivery retry. I2 owns full retained T01–T24 scope and actual implementation verification. Add A3 cases: title/population mismatch, selective administrative renumbering, stable/reused identifiers across registrations, active versus all-data ambiguity and excluded events, empty national catalog versus local sources, federal-file versus website coverage, late/changed procurement IDs. Documentation-inspired fixtures are synthetic until actual cases are captured.

Raw restricted storage is separately controlled, with no public/repository-secret URLs, credentials, raw personal fields or identifying mapping leaked in shared samples, logs, screenshots or filenames. Keep a policy-approved raw hash/locator, deterministic transform version and parameter manifest, derivative hash, field-level removals, actor/time, and a restricted reidentification map only when justified and permitted. Reviewer access uses the same admission envelope. If they cannot access the original, label checks possible on the derivative and proof unavailable; do not assert full reproduction. If lawful erasure is required, delete restricted bytes as authorized, retain only permitted tombstones, invalidate derivatives and explicitly mark replay limitations. Retention is not unconditional immutability.

## 7. Research acceptance, contradiction and resumption

Submit one note plus manifest/claims/profile/samples/fixtures/checks, exact trace routing, rights/use limits, alternatives/strongest countercase, resources and remaining observations. Coordinator verifies independent substantive/citation checks, each must-answer and gate, source identity/hash scope, uncertain labels/denominators, failure cases, all review landings, and exact downstream owners. File existence/checker success is insufficient.

Native work status remains `open → in-progress → done | blocked-on-operator | dropped(reason)`. `done` means the research contract was independently accepted. Claim validity, rights/use admission, requirement disposition and observation status are separate. Observation status remains `open | collecting | satisfied | waived`; only appropriate evidence or explicit waiver with reduced claims changes it. No duplicated obligation is created when an existing one already owns the question.

New contrary/stale/changed evidence: retain prior bytes and findings; append dated addendum or superseding version; link contradicts/supersedes; assess all affected obligations, claims, REQs, decisions, source use, contracts, public claims and downstream notes; record actionable finding severity/disposition/owner/landing; quarantine reliance where material; coordinator contracts a bounded repair and revises dependency/status truthfully. A former `done` note's historical acceptance survives; it does not make a now-invalid claim usable. Reaccept only after verified repair and actual review time. No original evidence or review finding disappears.

Interrupted run: checkpoint saved object hashes, completed/failed attempts, pending items, exact next read/command, tool/environment/version, owner, claim/rights/gate state and open questions. Coordinator records an observed heartbeat/interruption separately from acceptance. Fresh worker reads brief/current ledger/decisions, verifies predecessor and checkpoint hashes, resumes bounded uncompleted work, and records new clocks. It does not repeat a source fetch silently or infer a prior worker's completion. Repeated capture is a new observation even if bytes match.

The A4 chronology correction and additive checker (`chronology_addendum.md`, `chronology_addendum.json`, `verify_chronology.py`) demonstrate dated correction without modifying frozen evidence. Reconstruct the original exercise first, then its correction; do not present the original checker as if it had already enforced the new clock invariants.

## 8. Closeout and native acceptance-layer proposal

Separate research-document acceptance from future `engineered`, `fixture-verified`, `staging-verified`, `live-executed`, `public`, and `human-completed` evidence. For each proposed product behavior, later owners choose exact required layers and proof; one layer cannot substitute for another. A4 emits no product REQs. Research duties below remain protocol acceptance criteria.

Trace each original OL obligation → unit → finding/capture/sample/fixture → decision dependency → emitted REQ if warranted → exact canonical contract and native layer → later ticket/verification. Preserve companion contracts, original requirement IDs, proposed/adopted/amended/rejected/deferred disposition and rationales. A blanket “covered” or mapped unit name is not closure.

Return source and actionable finding rows in native column shapes; reconcile existing observation IDs without duplicate closures; give unknown/measured resources, downstream handoff, actual reviewer/coordinator acceptance or explicitly pending state. Only coordinator merges shared state.
