# C5_chicago_permits — Chicago permit, application, value and party evidence

Stream: C · Researched: 2026-10-14 UTC  
Author: /root/c5_chicago_permits · Ledger rows covered: C5  
Confidence overall: medium — strong current administrative-source evidence; project identity, public timing, buyer usefulness and downstream rights remain unresolved.  
Inputs: bounded C5 brief; accepted conventions/meta-plan/decisions; full A4 probe template; B1 Chicago source-specific routes; B2 matched-arm and B3 temporal methods; A3 Chicago discovery; accepted C3/C4 notes and C4 coordinator companion. `coordinator_input_manifest.json` preserves dispatch identities; coordinator v2 adds Q-8 without rewriting that history. `input_verification.json` records the expected mutable-ledger difference.  
Candidate version: v2 — supersedes v1 after an independent export-scope correction; original history is preserved privately.  
Allocated requirements: REQ-CHIPERMIT-0001..0199; only 0001..0011 proposed; other slots reserved.

The public permit table supports dated permit activity, source-listed party roles, applicant estimates and selected administrative milestones. It does not provide a verified project count, construction-start feed, performer list or complete pending commercial-application universe. Actual current and historical profiles, reference/value counterexamples and executable research checks are supplied. A separate public-address application lookup has been prepared; its affirmative agreement is **unexecuted pending Q-8**. This is a remaining permission and coverage duty, not an accepted depth exception.

## Scope and method

This unit investigates City of Chicago Department of Buildings (DOB) records, with Department of Housing (DOH) ADU applications as an explicit narrow earlier-stage contrast. Chicago remains replaceable under Q-1/Q-2/Q-6; no second launch or Florida-first scope is selected. No purchases, accounts, outreach, schedules, publication or product build occurred.

Before records, `source/admission.json` named author, /root and /root/c5_review, exact fields, local acts, limits and exclusions. Selected permit street components, contact names and work descriptions remain in private original bodies. Only local equality, source-field validation, declared keyword predicates and typed native-reference extraction are admitted; outputs contain counts, booleans, categories and minimal native locators. The corrected v2 exports only declared safe measures and admitted diagnostics; no address/name/contact/narrative literals, identifying hashes or address/party maps are intended shared outputs. Candidate v1 erroneously included restricted address-component numeric summaries; the correction and retained history are detailed below. Applicant/owner/contractor classification is not inferred from a name. Originals use 0700 directory/0600 files. Cookies are not reused.

`source/frame_plan.json` preceded requests. Monthly censuses use issue_date in September 2006, 2016 and 2026, each ordered by native id; latest500 is a purposive issue_date descending/id ascending contrast. ADU current and historical selected-field censuses and September2026 PERMIT-category violation rows supply deliberately different universes. Counts precede/follow bounded pages, with metadata before/after. These are descriptive administrative frames, not representative business-outcome labels or error-rate samples. Same-month comparisons do not remove era, population or seasonal confounding. All acquired business outcomes remain unlabeled/uncertain.

| Frame | Actual valid rows | Selection and observed administrative horizon |
|---|---:|---|
| P06 | 4,164 | September2006 issued-date current-view census |
| P16 | 4,362 | September2016 issued-date current-view census |
| P26 | 3,179 | September2026 issued-date current-view census |
| PL | 500 | Latest500, issue dates October7–13,2026; truncated purposive frame |
| ADU | 540 | Current DOH applications, submissions March31–October13,2026 |
| ADUold | 1,038 | Retired DOH applications, submissions May1,2021–March16,2026 |
| V26 | 322 | September2026 violation rows associated with PERMIT-category inspections |

The thirty-reference follow-up is purposive challenge sampling: ten distinct native references each from revision-keyword, separate-keyword and neither strata, sorted by source permit/reference, globally deduplicated. The reference rule and separate plan preceded requests; 29 records returned and one reference remained unmatched. It cannot estimate the prevalence of parent links or duplicate valuations. The B-prefix parser amendment is prospective and does not strip prefixes to manufacture a match.

## Findings

<a id="f1"></a>
### F1 — Exact policies support only the defined research use

Claim: Current exact City policy bodies and official download/API instructions permit a documented bounded research interpretation while leaving consequential customer use and affirmative lookup acceptance separately gated.  
Status: PARTIALLY VERIFIED — source wording verified; scope is researcher R3 interpretation, not legal opinion.  
Observation type: documented statement and observed public access.  
Category / origin: documented/no_record; admission proposed/defined internal use.  
Evidence: [Data Terms](http://www.cityofchicago.org/city/en/narr/foia/data_disclaimer.html), [Privacy](http://www.cityofchicago.org/city/en/general/privacy.html), [Disclaimer](http://www.cityofchicago.org/city/en/general/disclaimer.html), exact original bodies and receipts; [FAQ](https://data.cityofchicago.org/stories/s/Data-Portal-FAQ/iy9c-7e89/) embedded invitation projection. These exact linked HTTP requests succeeded; redirects, headers and body/hash clocks are retained. Terms disclaim accuracy/completeness, permit termination of use, require a prescribed disclaimer for derivative applications and applicable agency terms, reserve IP and impose indemnity/defense on **any user**. Internal research is not an indemnity exemption. Privacy describes City collection from visitors, not consent to contact record subjects.  
Retrieved: policy body reads completed 22:29:50.705856–22:31:04.821714 UTC; invitation projection was created later from retained embedded JSON, with its own provenance.  
Limitations / counterevidence: Historical C4 HTTPS403 captures remain true attempt-specific observations. New C5 access does not rewrite them. The first FAQ plain-text projection was shell-only; it is not citation support for the invitation. Current rendered FAQ was read before admission, and its embedded original text is now retained in a safe projection. Original cookie-bearing receipts are private dependencies despite source/ paths; safe projections strip session headers. No distributed app exists here; downstream serving/resale, precise attribution placement, agency conditions, IP and consequential liability need F1/operator review.  
Implication for the spec: Preserve source-specific policy dimensions, named actors/acts and termination/retention review; do not advance internal capture to public row-feed permission.  
Outline delta: CONFIRMS §§13/26 and OL-A2-0272/0384; EXTENDS current reachable policy evidence.

<a id="f2"></a>
### F2 — Earlier application access has sharply different populations and conditions

Claim: Actual ADU preapproval data include pending/denied/cancelled states, but neither they nor the issued permit table establish a general earlier commercial-application universe.  
Status: VERIFIED for captured populations; general commercial earlier coverage UNVERIFIED.  
Observation type: documented statement and measured source profile.  
Category / origin: observed/actual_source_record and documented/no_record.  
Evidence: `adu_meta`, `adu_old_meta`, ADU/ADUold pages and profiles; [current ADU](https://data.cityofchicago.org/d/j4h8-ug9m) and [retired ADU](https://data.cityofchicago.org/d/xbwc-ntpx). Current540 has491 Pre-Certified,10 Pre-Certified: admin adjust,15 Canceled,5 Denied and19 other pending/input states. Old1,038 has816 Issued,82 Denied and140 documents-requested. DOH expressly requires a separate DOB building permit after ADU preapproval. The current schema distinguishes applicant mailing address, project address and property owner; these identifying fields were excluded. Historical and current resources have different columns and no inspected universal crosswalk.  
Retrieved: current bodies 22:33:17.180313 UTC; historical body 22:38:13.177164 UTC.  
Limitations / counterevidence: ADUs concern dwellings; they cannot substitute for commercial construction coverage. [Application lookup help](https://webapps1.chicago.gov/buildingpermit/help) documents applications started within36months, limited public address searches, fuller applicant/authorized-representative views and a separate ProjectDox report. Entry requires an affirmative agreement incorporating Data Terms/Disclaimer. No acknowledgement, query or advanced tab was executed. `application_lookup_proposal.json` and `application_lookup_selection.json` prepare three deterministic candidate sites through native permits101057932,101058720,101061581, drawn from144 lexical commercial new/renovation candidates. Q-8 awaits founder disposition. Even three successful lookups would demonstrate only limited site lookup, not bulk pending completeness or earlier publication.  
Implication for the spec: Distinguish source stages and exact eligible universes; D2/E4 retain the missing general-commercial application leg and founder materiality/depth decision if needed.  
Outline delta: CONFIRMS §§10/14/25, OL-A2-0204/0460; CORRECTS any all-application claim based on the permit title.

<a id="f3"></a>
### F3 — Current historical rows contain migration changes and contradict a stale description

Claim: The current table includes revoked/cancelled historical records and migrated identifiers/classifications, despite the main description still saying these permits are excluded.  
Status: VERIFIED for observed contradictions and documented change; historic visibility UNVERIFIED.  
Observation type: documented statement and measured source profile.  
Category / origin: observed/actual_source_record; documented/no_record.  
Evidence: `permit_meta.schema.json`; [September2024 notice](https://data.cityofchicago.org/stories/s/xrh5-hrqf), its September19 update explicitly adds suspended/expired/revoked/cancelled after issuance. The notice documents electrical migration with B added to permit numbers, Express reclassification, retained IDs for migrated records and N-marked new-system IDs. P06 has4 REVOKED and4 CANCELLED; P16 has1 REVOKED and4 CANCELLED. P06/P16 contain1,616/1,556 Express-category rows, showing today's classifications on older dates. All four permit frames have unique id, permit_ and platform:id within each frame; P26 includes2,133 N-prefixed IDs and2,192 B-prefixed permit numbers.  
Retrieved: main schema 22:30:06.555466; notice body22:35:12.508198 UTC; actual frame clocks in receipts.  
Limitations / counterevidence: The [May2024 notice](https://data.cityofchicago.org/stories/s/2mfe-wq8d) separately adds status/milestone/work/fee/PIN fields and moves street suffix into street_name. [2019 changes](https://data.cityofchicago.org/stories/s/vxcc-r2vz) rename contractor to contact and estimated_cost to reported_cost. Current old rows are not contemporaneous archives and cannot prove that the same fields/values were visible in2006/2016. No separate universal parent/project/revision key is present in the inspected122-column schema, including computed columns. Source-native prefix differences are retained, never stripped indiscriminately.  
Implication for the spec: Version schema/meaning and reconcile current source notices against stale metadata; namespace record and application/permit references separately.  
Outline delta: CORRECTS A3's inherited exclusion description for this current resource; CONFIRMS §§11/13/14 and OL-A2-0035/0384.

<a id="f4"></a>
### F4 — Readiness, fee payment, administrative completion and start are different facts

Claim: Captured issue dates and milestones cannot be used as construction-start dates or uniform evidence that the permit is fully paid.  
Status: VERIFIED for administrative distinctions; physical progress UNVERIFIED.  
Observation type: documented statement and measured source profile.  
Category / origin: documented/no_record and observed/actual_source_record.  
Evidence: Schema defines application_start_date as City review start; most issue dates mark ready-to-issue subject to fees, whereas Express issue dates follow full payment. P26 contains50 PERMIT ISSUED (FEE DUE),159 rows with positive subtotal_unpaid,169 Administrative Change and46 REINSTATE REVOKED PMT. PL has46 FEE DUE among500. P26 statuses are2,574 ACTIVE,255 COMPLETE,2 SUSPENDED and348 missing; category-specific unavailable status is not an inferred state. P26 application-to-issue differences span0–1,568days, median6days, with711zero intervals. They match processing_time where supplied; they are administrative durations, not public lead time.  
Retrieved: P26 bodies22:33:11.466944–22:33:11.846958 and PL22:33:13.125475 UTC; deterministic profiles inspected after execution.  
Limitations / counterevidence: No actual construction commencement, procurement deadline, cancellation outcome or buyer opportunity was labeled. Old records can now be COMPLETE while their historical milestones differ. Permits with no issue or no public inclusion are outside these issued-date frames.  
Implication for the spec: Preserve type-dependent date semantics and independent stage axes; do not sell administrative changes as new projects or readiness as work begun.  
Outline delta: CONFIRMS §§11/14/17 and OL-A2-0272/0460.

<a id="f5"></a>
### F5 — Native references and repeated sites support candidates, not automatic projects

Claim: Actual repeated addresses and description-linked permit references require uncertain, typed grouping rather than row or address equality.  
Status: VERIFIED for source predicates; project/parent truth UNVERIFIED.  
Observation type: measured source profile and bounded local extraction.  
Category / origin: observed/actual_source_record; grouping inferred/uncertain.  
Evidence: P26 has3,179 complete primary-address tuples but2,570 distinct lexical tuples,357 multirow groups,82 groups with multiple permit types and maximum35rows in one tuple. The source uses primary address for ranges and does not expose a universal unit-level site key. The30-reference follow-up returns29 records, including27 exact address matches and two mismatches; reference101078582 has no exact returned record. Missing is not nonexistence. These29 follow-up pair observations are purposive, with4 equal-positive-value pairs. The expanded trade/reference scan records10 capture-pair observations and10 distinct native candidate pairs in this capture; repeated retrievals are deduplicated by source-native pair before any relation count and never independent corroboration. `analysis/relations.json` retains exact native locators and booleans, with no address map. An actual captured trade-reference example is B200508701 (Nonstructural Interior Work, estimate12,000) referencing101083646 (Renovation/Alteration,300,000), with equal primary address; actual work/project/additivity remain unknown. Administrative Change B200510546 references101065762 with missing versus140,000 estimate.  
Retrieved: original frames22:33:06–22:33:13 UTC; reference follow-up22:35:37.528516 UTC.  
Limitations / counterevidence: A description can mention a separate permit, earlier authorization, revision or condition; an explicit numeric mention is not a structured parent key. Broad revision/separate keywords used to stratify examples are not relational ground truth. The parser preserves unprefixed1 and B-prefixed1/2 references, rejects unsupported unprefixed2, bare and too-long numbers and does not convert unmatched legacy identifiers. Shared address can conceal multiple buildings, units, scopes or successive projects; even differing addresses need not prove different projects.  
Implication for the spec: Retain source records, typed candidate edges, reason/uncertainty and unmerged cases; require stronger evidence for project/parent assignment.  
Outline delta: CONFIRMS §§11.3/14.3/15, OL-A2-0236/0264/0429.

<a id="f6"></a>
### F6 — Repeated estimates and party multiplicity make naïve value aggregation unsafe

Claim: The captured source contains repeated positive estimates on referenced or same-address permits and extensive party multiplicity, so project value cannot be obtained by summing permit/contact rows.  
Status: VERIFIED for observed repetition and calculation behavior; true duplication/additivity UNVERIFIED.  
Observation type: measured source profile and executable research guards.  
Category / origin: observed/actual_source_record; economic interpretation unresolved.  
Evidence: Metadata formats reported_cost and fee values as USD; reported_cost is an applicant-provided estimated work cost, not final expenditure. P26 has388 missing and72zero costs, separately retained. Its same-address groups include82 repeated-positive-cost groups. Four of29 reference-follow-up pairs share a positive cost. Permit101081706 and referenced101065762 each report140,000, with matching address and a revision keyword on the source record; no280,000 project claim is made. Same-address101081360 (New Construction) and101084232 (Renovation/Alteration) each report21,000,000. These are overlapping-value candidates, not proof of duplicate scope. P26 has13,994 named role slots on3,179 permits; joins can multiply an unchanged permit value. `portability_checks.json` blocks unspecified additivity and distinguishes missing from zero, fees from applicant estimates, and synthetic explicitly additive controls.  
Retrieved: schema/value-format projection from original22:30:06 metadata; actual frames/follow-up as above.  
Limitations / counterevidence: Different trade/revision amounts may be incremental, overlapping, corrected or nominal; equal amounts can also reflect distinct work. No whole-project total or expected contract revenue is estimated. All seven documented fee equations are checked using exact decimal arithmetic after review-informed expansion; P16 permit100669348/id2787523 reports total_fee225 against component sum50. Preserve the source inconsistency, not a fabricated repair. Other retained primary-frame fee equations match; that is no global accuracy guarantee.  
Implication for the spec: Store value basis, USD display evidence, source scope, missingness and observation version; require evidence of additivity before project totals and aggregate permit values before any one-to-many party expansion.  
Outline delta: CONFIRMS §§11.3/14.3 and OL-A2-0236/0272/0429.

<a id="f7"></a>
### F7 — Source-listed parties are roles, not verified organizations or performers

Claim: Typed contact slots support permit association while failing to establish legal-party identity, actual performance, purchasing authority or contactability.  
Status: VERIFIED for role structure and equality diagnostics; identities/actions UNVERIFIED.  
Observation type: measured source profile and documented statement.  
Category / origin: observed/actual_source_record and documented/no_record.  
Evidence: Fifteen contact slots carry source-native role/name/city/state/ZIP schemas; identifying location/contact fields beyond necessary local names were excluded. P26 has3,138 permits with multiple named contacts;1,569 rows have an identical normalized name in different roles. Its5,794 distinct lexical names include1,615 associated with multiple permits; these are strings, not counts of firms or people. Roles include OWNER, TENANT, WEB APPLICANT, APPLICANT’S REPRESENTATIVE, design professions and multiple contractor classes. `actual_counterexamples.json` and profile locators preserve only safe facts. [Contact-column removal notice](https://data.cityofchicago.org/stories/s/a9ab-ved3) explains bulk address/phone removal following misuse and incomplete submissions; the title/body refer to 2019 while displayed publication and edit labels are in 2026; this chronology ambiguity is not silently repaired.  
Retrieved: role frames22:33:06–22:33:13; notice22:35:13.917736 UTC.  
Limitations / counterevidence: A name can identify a person, firm, owner or representative; equality/punctuation sensitivity cannot adjudicate legal identity. DOB issuing authority and the property's primary address differ from contact mailing locality. No licence-validity join, actual performance label, buyer role, organization dedup or lawful recipient route was measured. No contact enrichment was acquired.  
Implication for the spec: Preserve role and geography provenance; D3 must distinguish observed association from credential/performer claims, and F1/F4 must separately admit any contact product.  
Outline delta: CONFIRMS §§9/11/14.6/15, OL-A2-0377/0403/0429.

<a id="f8"></a>
### F8 — Working system fields and stable counts do not establish publication history

Claim: Anonymous deployed GET queries return explicit system fields and bounded selected frames, but neither platform timestamps nor count/metadata agreement proves business change, first publication or snapshot isolation.  
Status: VERIFIED for actual capability; longitudinal timing/stability UNVERIFIED.  
Observation type: observed operation, documented statement and measured profile.  
Category / origin: observed/actual_source_record and documented/no_record.  
Evidence: Actual `/resource/{id}.json` requests explicitly select :id,:created_at,:updated_at; response X-SODA2-Fields/Types identify row_identifier/fixed_timestamp, with floating_timestamp for source calendar dates. Current [system-field documentation](https://dev.socrata.com/docs/system-fields.html) explains explicit selection and full replacement effects. Every declared frame's selected count agrees with observed distinct IDs and before/after counts; metadata bodies match within this episode. Current universe query observes850,236 rows, issue-date bounds2006-01-03–2026-10-13, and application-start bounds2000-10-06–2026-10-13. These are current source bounds, not a historic observation series. P06/P16 platform creation clocks are in2025–2026, long after their source issue dates.  
Retrieved: records22:33:05–22:38:13; universe22:35:46.504051; documentation22:35:14.117259 UTC.  
Limitations / counterevidence: PL's500rows do not cover all850,236. Mutable pages have no snapshot token; counts/metadata stability do not exclude cancelling insert/delete changes. Strict schemas, headers/types, anchors, dates, numeric fields, selected-field alignment, duplicate IDs and source-type-aware order are checked before output; zero acquired frame rows were quarantined. One initial DNS-failed attempt is retained without a response hash. No retries bypassed authentication/challenges. Date-only source values remain calendar dates, not manufactured UTC event instants. The source's daily claim and 2024 pause/resumption notice are documentary, not measured recurring cadence.  
Implication for the spec: Keep source occurrence, platform, metadata, observation, inference, delivery and buyer clocks separate; detect selected semantic content changes, not timestamps alone.  
Outline delta: CONFIRMS §13/§17 and OL-A2-0035/0272/0384; OBS-A1-04 remains open.

<a id="f9"></a>
### F9 — Public violation rows are not a complete permit-inspection or completion feed

Claim: The inspected building-violation population has one-to-many inspection grain and cannot establish successful inspection coverage or physical completion.  
Status: VERIFIED for source population and grain; completion coverage UNVERIFIED.  
Observation type: documented statement and measured source profile.  
Category / origin: observed/actual_source_record and documented/no_record.  
Evidence: [Building Violations](https://data.cityofchicago.org/d/22u3-xenr) describes violations associated with inspections and cautions against treating historical information as current property condition. V26's322 violation rows represent163 inspection numbers;27 inspections have multiple violations, maximum20. The rows report50 COMPLIED/272 OPEN violations and54 PASSED/268 FAILED inspection statuses. The general schema lacks an inspected native permit-number join; address inference was not substituted. Catalogue-listed MMRP violations/inspection resource explicitly excludes inspections without violations and is geographically restricted; it was discovery-only here.  
Retrieved: V26 body22:33:19.809109 UTC; metadata22:31:39.995768 UTC.  
Limitations / counterevidence: Category PERMIT states inspection reason, not its issuing permit, final signoff, occupancy or project completion. Current permit milestones include certificate-related categories and source COMPLETE, but no validated completion-date history or all-clean-inspections universe was obtained. Non-observation is not no inspection or failed project.  
Implication for the spec: Preserve violation/inspection grains and scope; D2/D8 may test status monitoring while withholding completion and construction-outcome claims.  
Outline delta: CONFIRMS §§11/14/17 and OL-A2-0272/0460.

<a id="f10"></a>
### F10 — Source activity provides candidate work, not measured buyer yield

Claim: The source supports hypotheses for construction, contractor-association and developer workflows, while unique useful cases, buyer timing, contactability and economic superiority remain unmeasured.  
Status: UNVERIFIED for buyer/economic claims; documented research design.  
Observation type: proposed design informed by actual source profile.  
Category / origin: proposed/no_record; upstream B2/B3 supplied_research_inventory.  
Evidence: P26 includes157 new-construction and482 renovation/alteration rows, plus2,124 Express rows and other types; these include residential, administrative and trade work. A declared narrative predicate marks195 commercial-keyword candidates and608 residential-keyword candidates; overlap and unclassified records remain, and neither is an adjudicated business population. Repeat sites and roles prohibit interpreting3,179rows as3,179projects or sales leads. Accepted B2 branch contracts identify D2 HVAC/electrical suppliers, tenant-improvement specialists and building-product representatives; D3 GC vendor managers/trade distributors; D8 construction workflow/CRM developers.  
Retrieved: actual frames as above; accepted B2/B3/C3/C4 method reads during this unit, exact original per-file first-read instants uninstrumented.  
Limitations / counterevidence: Free official filtered files/API plus spreadsheet or ordinary AI may satisfy the buyer. Permits often appear after design/specification or contractor selection, and contact procurement may dominate workload. No matched task, source-delivery deadline, purchase, customer acquisition, retention, support burden or price experiment occurred.  
Implication for the spec: Freeze exact job/territory/case/as-of/deadline/rights and compare `Enargeia_candidate`, `official_files_spreadsheet`, `ordinary_AI_public_research`, `cheapest_task_suitable_API`, `specialist_incumbent`. Separate common coverage from natural package coverage; unavailable/paid/unmeasured arms are not zeros. Keep empty tasks, duplicates/already-known cases, abstention, unresolved labels, failed attempts, clusters and censoring. Measure relevant∩material∩timely∩lawfully-contactable cases for contact jobs; contactless monitoring uses a distinct task definition. Permit-only versus applications versus inspections/party enrichment requires matched ablations. Founder cash/time remain flexible; no source-count ranking substitutes for E4.  
Outline delta: CONFIRMS §§10/17/25, OL-A2-0192/0204/0460.

<a id="f11"></a>
### F11 — Executable research guards preserve contrasts without proving a production factory

Claim: One portable offline research contract exercises actual Chicago value/reference cases and accepted Florida/Chicago identity contrasts with positive and negative controls, while every product acceptance layer remains unpassed.  
Status: VERIFIED for bounded author execution; independent acceptance pending.  
Observation type: measured research execution.  
Category / origin: actual_source_record C5; supplied_research_inventory C3/C4; synthetic_fixture mutations explicitly separated.  
Evidence: `replay.py`, immutable `replay_input_manifest.json`, `analysis/portability_checks.json`. The shared envelope retains source namespace/key, native administrative reference, kind and facts; project/legal-party/start remain unknown absent stronger evidence. Accepted C3's BUS-1124682 retains two category rows under one receipt, with explicitly labeled surrogate fixture-row keys and original B002 index locators; accepted C4's3035720/3010918 records survive calculated-ID collision. C5 actual referenced equal estimates are blocked from automatic totals, and distinct permit references survive same-address evidence. A synthetic party expansion using an actual source value and actual named-slot count preserves one permit estimate, and a conflicting-version control is rejected. Positive synthetic explicit-project/additive-value controls demonstrate that the safeguards do not merely reject everything. System-only changes are suppressed while positive cost/status changes survive. Prefix/number negative controls, partial-versus-complete absence and valid/inverted chronology are exercised. There are 33 research checks: 25 behavioral controls and 8 observation/contract assertions, separately distinguished from source-profile assertions and 14 additional export-contract controls. The export controls reject restricted numeric summaries, name/narrative/address fields, aliases, malformed admitted values and late invalid payloads before any shared file is written; a synthetic restricted-input change leaves the declared numeric projection unchanged.  
Retrieved: actual author run/result clocks and evidence identities appear in the final replay verification receipt.  
Limitations / counterevidence: This is not a production adapter, measured no-fork implementation, business-event truth label, platform work log, maintenance record or revenue experiment. The C3/C4 examples use accepted notes, not newly accessed restricted upstream bodies. A tiny typed research function cannot establish architecture generality. Later implementation must test all required retained cases, relevant source changes, quality and marginal economics.  
Implication for the spec: E2/E4/J2 receive current researched portability stress now; G6/I3 and the later O6-assigned build owner retain implementation/operations/value proof.  
Outline delta: CONFIRMS OL-A2-0236/0264/0403/0429 without closing their empirical legs.

## Alternatives, recommendation and what remains unexamined

Retain Chicago as a comparative candidate for D2/D3/D8, using narrowly labeled administrative monitoring and uncertain project/party associations. The strongest simple alternative is the same official free data, filtered for the actual buyer's task with ordinary tools. Earlier general commercial applications may be more useful than permits but currently have a separate Q-8 and population problem. ADU preapprovals prove a narrower structured earlier-stage option; they do not solve the commercial gap. A specialist may already supply timing, contacts or curated projects that change the comparison; no cheapest or superior vendor claim is made.

Not examined: full-city historical snapshots, original strategy sample reconstruction, all permit revisions/parent chains, units/parcels, plan documents, authorized-applicant detail, independent construction starts/completions, lawful contact routes, corporate identity, actual performance, buyer truth, acquisition/retention, repeated publication cycles, production reuse or live source economics. Access and source selection cannot quietly waive a material depth duty. Q-8 and D2/E4 must preserve or explicitly disposition the pending earlier-commercial leg before relying on a completeness claim. No founder exception has been accepted.

## Resources, chronology and replay

There were51 request attempts,50 retained successful responses and one initial DNS failure, totaling19,580,455 original response bytes. Source request episode:22:29:42.885439–22:38:13.467920 UTC. Source fees paid:0USD; no purchase/account. Model cost/tokens, author active minutes, founder time, recurring operations and future support cost are unknown. Acquisition wall interval is not labor. `resources.json` and native resource proposals preserve unknowns.

Original response body-read/write/hash clocks reside in receipts; hashes name exact retained bytes, not live webpages. Failed response has no response hash; a failure-receipt hash identifies the receipt only. Source-only v1/v2/v3 freeze clocks precede review of author analysis. Raw cookie-bearing receipt dependencies are restricted even when stored under source/. Final installation must preserve that classification and permissions. `source/provenance_controls_addendum.json` retains the earlier classification/projection errors, and `review_informed_amendments.json` records the later seven-equation extension after root/reviewer disclosure. This author replay is not blind independent review.

Independent review of frozen v1 found that a generic numeric profiler included a restricted address component in four permit-frame summaries. The old output exceeded admission; its blanket `raw_values_exported:false` assertion was incorrect. V2 selects numeric measures only from `permit_safe`, keeps restricted type/null/alignment validation local, and checks profiles/fixtures before publication. `export_scope_correction_v2.json` records exact affected author-copy paths, hashes and permission changes without repeating values. The original 223 manifest entries resolve to identical private copies or unchanged hashed dependencies through `history/candidate_v1/resolution_map.json`; old profiles are private history, not ordinary shared evidence. Source-only freezes, source bytes and the independent source-first review remain unchanged. No erasure or universal zero-exposure claim is made.

Run the offline entry with explicit canonical root, artifact root, immutable manifest and a separate empty output directory:

```text
python3 C5_artifacts/replay.py --canonical-root <canonical_repo> --artifact-root <installed_C5_artifacts> --input-manifest <immutable_replay_input_manifest.json> --out <separate_empty_output_directory>
```

No stage fallback or writes to accepted input paths are allowed. Source profiles/relations/fixtures/checks are deterministic; execution/inspection clocks belong to separate receipts. Root records an all-copy retention review by2026-11-13 or earlier policy/notice/purpose/access change, in addition to acceptance/commercial-promotion review; no background schedule was created. Root's separate `coordinator_close/root_header_handling_correction.json` preserves its earlier display of three anonymous cookie-bearing response headers; no erased-history or credential-reuse claim is made.

## Acceptance checklist and surviving obligations

| Contract | Candidate evidence and state |
|---|---|
| Current admission and actual profile | Executed selected-field current/historical/contrasting frames; independent acceptance pending. |
| Permits, applications, projects, party, valuation semantics | F2–F9, source schemas and actual counterexamples; general earlier commercial lookup pendingQ-8. |
| Issuance/start and contractor/performer separation | Explicitly withheld unsupported interpretations; executable safeguards and source dates retained. |
| Parent/trade valuation and project grouping | Actual reference follow-up, trade references, repeated values and uncertain grouping; no summed project estimate. |
| Timing, stability, density, identity burden | Current administrative observations and descriptive counts; repeated cycles, useful cases and workload remain owed. |
| Cross-regime executable stress | 25 behavioral controls, 8 observation/contract assertions, 14 export-contract controls and separate profile assertions; no product-layer passes. |
| Exact duties, owners and gates | `obligation_routes.json` embeds all11 original compound A2 objects verbatim; `observation_routes.json` embeds all9 native rows verbatim, allopen, with exact remaining evidence/owners/readouts/blocked claims. |
| Native proposals and portability | Sources/findings/resources/requirements supplied in native CSV headers; Q-3/Q-4/Q-5 and pendingQ-8 preserved; canonical installation/replay remains coordinator-owned. |

The unit is a candidate, not self-accepted. Q-8 remains an explicit unexecuted leg. All eleven compound obligations and nine native observations remain open; C5 contributes bounded source evidence and research controls, not blanket closure. All `engineered`, `fixture-verified`, `staging-verified`, `live-executed`, `public`, `human-completed` product layers remain unpassed.

## Open questions

1. **Q-8 / C5 / founder:** Authorize or decline the exact affirmative lookup agreement and three public-address searches, then preserve the outcome and its coverage consequence. No action inferred while pending.
2. **D2/E4 / Q-3:** Which buyer job needs earlier general commercial applications, and can an admitted route supply enough distinct timely cases? If unavailable depth is material, obtain an explicit founder exception with alternatives and consequences.
3. **F1 / operator / Q-3–Q-5:** Resolve exact downstream record serving, derivative disclaimers, agency restrictions, retention/termination, IP and any-user liability obligations before promotion.
4. **F2/F3/I1:** Establish source-version-native IDs, typed parent/revision/project/party relationships and value additivity with permitted evidence; do not collapse candidate strings or sites.
5. **B3/C5/I1/I3/G6:** Observe actual publishing/update cycles, repair minutes, frozen as-delivered evidence and buyer deadlines; no inferred public lead time from record dates.
6. **B2/D2/D3/D8/E/I3:** Execute authorized matched alternatives and measure unique useful cases, actual contact rights, customer action, costs, demand and retention; current design executes none.
7. **E2/J2/G6/I3/O6 owner:** Measure implemented reuse, quality, incremental burden and retained value on later selected sources/products. Research controls do not discharge OL-A2-0236/0264/0429 or OBS-A2-02.
8. **Coordinator/A4/B3/C13:** Preserve original-chat/sample provenance, independent backup/restore, runtime and corporate-linkage duties in the nine unchanged observations; C5 does not discharge them.

## Spec requirements emitted

REQ-CHIPERMIT-0001..0011 are **proposed**, with future spec_anchor blank and Q-3/Q-4/Q-5 dependencies. Exact text, outline links and native semicolon-separated acceptance-layer proposals are in `C5_artifacts/requirements.json` and `register_proposals/requirement-map.csv`: source admission/lineage; population boundaries; migration and semantic change; administrative clocks/stages; uncertain project links; valuation basis/additivity; party/geography roles; complete-frame/clock behavior; inspection grain; matched buyer comparison; and measured later portability. IDs0012..0199 remain reserved. No proposal, test or research acceptance passes a product layer or answers an operator decision.
