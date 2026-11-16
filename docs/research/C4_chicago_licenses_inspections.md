# C4_chicago_licenses_inspections — Chicago administrative populations and portability

Stream: C — source feasibility  
Researched: 2026-10-14 UTC  
Author: `/root/c4_chicago_sources`; safe accepted-method extraction by `/root/c4_chicago_sources/c4_methods`  
Ledger rows covered: C4 only  
Confidence overall: medium — current admitted source captures support bounded administrative profiles and real identity counterexamples; legal-party/site truth, historical publication, commercial use and buyer utility remain unresolved.  
Inputs: bounded C4 brief; accepted meta-plan/conventions/decisions; A3 US02; full A4 source-probe template; B1 exact Chicago R1/R2/R3 routes; B2/B3 comparison/time methods; C1/C2 lessons and accepted C3 note/addendum. Exact accepted identities are in `C4_artifacts/coordinator_input_manifest.json` and `input_verification.json`. The predispatch ledger identity is preserved; changed coordinator state is not an immutable analytical input.  
Allocated requirements: REQ-CHI-0001–0199; 0001–0010 proposed, unused slots reserved. No native product acceptance layer passed.

## Result, scope and method

Chicago supplies usable licence transaction/term records and inspection observations, with materially different identities from Florida. It does not yet supply a verified opening, ownership-change or timely buying opportunity. The historical licence source and current-active view share one underlying table; they must not be counted as independent corroboration. A full selected-field active-view capture contains future terms, repeated permissions and one calculated-ID collision. Inspection references can support candidate links while leaving site, term and business identity uncertain.

This is current internal business research under the bounded B1 R3 interpretation recorded **before row acquisition** in `C4_artifacts/source/admission.json`. The exact FAQ body, dataset metadata and linked dictionaries were read substantively. The FAQ invites filtered exports and API use; the portal invites analysis. The linked portal Terms of Use returned 403 and no bypass was attempted. This is a limited factual-analysis basis, not a comprehensive commercial licence. Public row redistribution, resale, owner/contact enrichment and external disclosure of restricted fields remain withheld or unknown. Account creation, payment, outreach, publication, schedules and production implementation were not performed. Root separately names reviewer/root actors and their exact local acts in coordinator admission records; the method helper saw only accepted notes.

Seven purposeful frames were specified before their records were requested. They are censuses of the selected query windows if the source remained stable, not a probability sample of businesses, buyer cases or all historical changes. September 2026 is the latest completed calendar month; September 2016 supplies a same-month historical contrast. June/July 2018 bracket the documented procedure-change date without claiming a causal effect. Active coverage was bounded at 100,000 rows; the observed 54,625 fit. No cap truncation or depth waiver was used.

| Frame | Exact selection | Rows / distinct native licence or inspection IDs |
|---|---|---:|
| H26 | r5kz-chrr; `date_issued >= 2026-09-01` and `< 2026-10-01` | 2,675 records / 2,658 public licence numbers |
| H16 | same source; September 2016 issuance | 3,059 / 3,051 public licence numbers |
| A26 | uupf-x98q; complete view at this observation | 54,625 / 52,737 public licence numbers |
| I26 | 4ijn-s7e5; September 2026 inspection dates | 1,127 / 1,127 inspection IDs |
| I16 | same source; September 2016 | 2,306 / 2,306 inspection IDs |
| I18pre | same source; June 2018 | 1,589 / 1,589 inspection IDs |
| I18post | same source; July 2018 | 1,207 / 1,207 inspection IDs |

Exact predicates, field selections, ordering, offsets, URLs, MIME types, headers, body clocks, byte counts and SHA-256 values are retained in `source/frame_plan.json`, `source/data_request_plan.json` and per-object receipts. Rows were ordered by `id,:id` or `inspection_id,:id`, with page size 20,000. A26 has offsets 0/20,000/40,000 and page sizes 20,000/20,000/14,625; other frames fit one response. Before/after counts agree for every frame, platform row IDs are unique across pages, and pre/post metadata bodies are identical. Counts and these short-interval checks do **not** establish snapshot isolation. Source string ordering differs from Python codepoint ordering around hyphens; the requested server ordering is retained, its observed primary IDs are nondecreasing when hyphens are ignored, and platform tie collation is not independently characterized. No disappearance or completeness-through-time claim follows.

After the main profiles, a prospectively recorded follow-up selected the numerically first five positive I26 licence references present in A26 and the first five absent from A26. Those ten numbers returned 130 historical rows (matching both counts), nine distinct referenced permissions, and one no-row result. Separately, the numerically first 20 H26 accounts with code 1006 and first 20 H26 accounts with other codes overlapped in six accounts: 34 unique accounts. A grouped account-number-only Business Owners query returned 34 groups containing 83 rows. The second stratum means **not retail-food code 1006**, not established nonfood businesses. Specific follow-up IDs were selected at 22:00:25.872174 UTC after main capture, before their requests; they were not fixed before initial observations. Selection and source clocks are in `source/followup_plan.json`.

All 66,588 main rows were structurally and logically checked before safe export: JSON object structure, exact projected keys, typed native anchors, numeric IDs, valid date representations, and source-specific application/status literals. Missing values remain missing. Unreviewed free-form facility/category labels are counted but not exported as literals; all licence-code frequencies remain available. Raw addresses are used only inside the local process for necessary equality/prefix diagnostics; names, contacts, owner titles and violation narratives were not requested in row queries. Metadata can contain cached personal values, so originals remain 0700/0600 and only admitted schema/policy projections are exposed. The complete safe profiles, 54 actual-source counterexample fixtures and 26 executable research checks (12 behavioral contract checks and14 source-counterexample/profile checks) are under `C4_artifacts/analysis/`. Fixtures are purposive challenges, not error-rate estimates.

## Findings

### F1 — Authority, lineage and documentary versions differ

Claim: BACP history/current licences share table lineage, whereas CDPH inspections and the owners table are separate record families.  
Status: VERIFIED for inspected metadata; PARTIALLY VERIFIED for semantic coverage.  
Observation type: documented statement and observed operation.  
Category / record origin: documentary statements are documented/no_record; numerical profiles and counterexamples are observed/actual_source_record; interpretations and future behavior remain inferred/proposed, not source truth.  
Evidence: official [history metadata](https://data.cityofchicago.org/api/views/r5kz-chrr), [active metadata](https://data.cityofchicago.org/api/views/uupf-x98q), [inspection metadata](https://data.cityofchicago.org/api/views/4ijn-s7e5), [owners metadata](https://data.cityofchicago.org/api/views/ezma-pppn); `source/*_meta.schema.json`. Both licence resources declare official provenance, BACP ownership, table ID 19789081 and publicationGroup 239836; active identifies modifyingViewUid r5kz-chrr and calculated/SoQL flags. Columns have different native column IDs and location types (`location` versus `point`), so derived lineage is not byte-identical representation. Inspections use table 19706948, owners 1711212.  
Retrieved: metadata body completions 21:53:22.739581–21:54:19.361832 UTC; licence/inspection metadata reread 21:57:22.613747–21:57:22.850540, same bytes.  
Limitations / counterevidence: historical metadata says 2002 onward but its linked PDF says 2006; inspection metadata says daily but PDF says Friday. Source-wide count/date queries observed 1,208,966 licence rows with issuance range 2002-01-02–2026-10-13 and 316,998 inspections dated 2010-01-04–2026-10-13. These aggregate results support horizons, not completeness of every real transaction. Metadata daily assertions are not observed cadence.  
Implication for the spec: retain source/view/version, issuing agency and conflicting documentation; deduplicate lineage before source ablation.  
Outline delta: CONFIRMS §9/§10.3 and OL-A2-0384/0403; CORRECTS any assumption that the attached dictionary is uniformly current.

### F2 — “Current Active” is a publishing predicate, not operating truth

Claim: The observed active view selects issued records with future expiration dates and does not require their terms to have begun.  
Status: VERIFIED for this view/capture; physical operation UNVERIFIED.  
Observation type: documented statement and measured experiment.  
Category / record origin: documentary statements are documented/no_record; numerical profiles and counterexamples are observed/actual_source_record; interpretations and future behavior remain inferred/proposed, not source truth.  
Evidence: active queryString selects `expiration_date > 2026-10-14T00:00:00` and `upper(license_status) = AAI`; it has no term-start predicate. A26 includes 1,839 rows starting after the observation date and two without a start date; all 54,625 have AAI. `analysis/profiles.json`, `counterexamples.json` (`future_term_start`, `missing_term_start`).  
Retrieved: A26 bodies completed 21:56:38.281539–21:56:40.092840 UTC.  
Limitations / counterevidence: the fixed query date is what metadata displayed, not proof of how or when the view refreshes. Expiration/current-status conditions are administrative. Neither active inclusion nor absence proves operation, closure or permanent departure.  
Implication for the spec: version the active predicate and retain permission/term state independently from physical business state.  
Outline delta: CONFIRMS §10.3/§14.4, OL-A2-0403; EXTENDS actual counterexamples.

### F3 — Record, permission, account, site and application identities cannot be collapsed

Claim: Chicago's public licence number, internal licence-record ID, calculated ID and account/site reference have distinct observed roles.  
Status: VERIFIED for documented roles and bounded collisions/reuse; legal-party and physical-site identity PARTIALLY VERIFIED.  
Observation type: documented statement and measured experiment.  
Category / record origin: documentary statements are documented/no_record; numerical profiles and counterexamples are observed/actual_source_record; interpretations and future behavior remain inferred/proposed, not source truth.  
Evidence: history column descriptions define `license_id` as per-record internal ID and `license_number` as the lifetime public licence reference; `account_number` links owner accounts; `site_number` identifies an owner's location. A26 has 54,625 distinct license_id/platform IDs but only 54,624 calculated IDs. Calculated ID `3010918-20250616` occurs in distinct license_id 3035720 (`C_SBA`) and 3010918 (`ISSUE`), same start/expiry and public number: `A26_p40000` JSON indices 1726/1727. Preserve both. Only 469 site-number values span 43,972 account/site pairs, and 254 site numbers occur under multiple accounts. A26 has 1,886 public licence numbers with multiple captured records.  
Retrieved: metadata and A26 clocks above; safe profile/fixtures author-generated before note review on 22:05:24 UTC.  
Limitations / counterevidence: no separate general application-ID column was exposed. Application reason/date is not a universal application key; RENEW records have no application by the dictionary. Account equality is a source account relation, not verified beneficial ownership. Site numbers should be scoped at least by account; account/site equality still needs period/unit evidence for physical continuity. The 34-account owner query proves row associations only, not 83 people or current ownership.  
Implication for the spec: retain native record keys, public permission references, account/site scope and term tuples; never overwrite by calculated ID or numeric equality across namespaces.  
Outline delta: CONFIRMS §14.4/§15, OL-A2-0403/0236/0264.

### F4 — Application and date meanings explain much of the apparent activity

Claim: Recent issued rows are dominated by renewals, while application reasons and date anomalies prevent a generic “new business” interpretation.  
Status: VERIFIED for observed administrative distributions; business transitions UNVERIFIED.  
Observation type: documented statement and measured experiment.  
Category / record origin: documentary statements are documented/no_record; numerical profiles and counterexamples are observed/actual_source_record; interpretations and future behavior remain inferred/proposed, not source truth.  
Evidence: H26 contains 2,008 RENEW, 622 ISSUE, 34 C_LOC, six C_EXPA, four C_SBA and one C_CAPA. All renewals lack `application_created_date` as documented. `application_requirements_complete` means record creation for renewal, document receipt for other types. AAI means issued, AAC cancelled during term, REV revoked, REA appealed; H26 currently has 2,669 AAI/six AAC; H16 has 2,815 AAI/225 AAC/19 REV. Same source explicitly distinguishes approval-for-issuance from actual issuance. H26 has 996 future starts and 20 nonpositive start/expiration intervals; H16 has seven such intervals. Example license_id 2872751 is ISSUE, issued/starts 2026-09-04 but expires 2022-10-02 (`H26_p0`, index1407).  
Retrieved: H26/H16 body completions 21:56:27.752879/21:56:28.267536 UTC.  
Limitations / counterevidence: statuses are observed now on historical records, not reconstructed 2016 status. Source anomalies are preserved, not silently repaired. ISSUE need not mean new establishment; change of location, capacity, expansion and activity remain separate. No actual owner-change sequence was adjudicated.  
Implication for the spec: use conservative administrative labels and application-specific date interpretation; route malformed intervals/unknown transitions to review or abstention.  
Outline delta: CONFIRMS §14/§17, OL-A2-0060/0272/0460.

### F5 — Inspection identity and purpose survive same-date/site repetition

Claim: Same licence/date or same address/date inspection rows can have distinct IDs, purposes and outcomes.  
Status: VERIFIED as observed source counterexamples; underlying visit equivalence UNVERIFIED.  
Observation type: documented statement and measured experiment.  
Category / record origin: documentary statements are documented/no_record; numerical profiles and counterexamples are observed/actual_source_record; interpretations and future behavior remain inferred/proposed, not source truth.  
Evidence: I26 has five same-positive-licence/date groups and 74 same-normalized-address/date groups with different licence references. Inspection IDs 2642159 and 2642182 share licence3065213/date2026-09-02 and Complaint Re-Inspection, but results are No Entry and Pass. IDs2642039/2642041 share exact normalized address/date2026-09-01 but reference licences3100073/2708868, with License/Pass versus Canvass/Out of Business. `counterexamples.json` retains locators, purpose/results and equality boolean; addresses are withheld. I16/I18pre/I18post likewise have 25/16/11 same-licence/date groups. Metadata expressly warns duplicate reports may remain.  
Retrieved: inspection frame bodies completed 21:56:38.937581–21:56:41.411772 UTC.  
Limitations / counterevidence: distinct IDs do not prove distinct physical visits, and equal site/date does not prove duplication or one business. The second pair is a candidate replacement/changed-use investigation, not established owner change or a verified opening/closure. September2026 results include 48 Out of Business and 48 No Entry; these are visit observations, not universal current business statuses.  
Implication for the spec: preserve inspection ID, licence reference, purpose, result and date separately; do not collapse callbacks or transfer historic health results onto a new operator.  
Outline delta: CONFIRMS §10.3/§14.5/§15, OL-A2-0060/0403; EXTENDS new permitted evidence without claiming A1 recovery.

### F6 — Native-number joins are useful candidates with strong temporal and formatting limits

Claim: Public licence numbers support candidate links, while current-view absence, historical terms and address formatting constrain interpretation.  
Status: VERIFIED for mechanical comparisons; true establishment linkage UNVERIFIED.  
Observation type: measured experiment.  
Category / record origin: documentary statements are documented/no_record; numerical profiles and counterexamples are observed/actual_source_record; interpretations and future behavior remain inferred/proposed, not source truth.  
Evidence: of 1,127 I26 rows, 680 match A26 public licence numbers (659 one-row,21 multiple-row candidates),446 have no candidate and one has zero/missing-positive reference. Among the680,593 have a captured term covering the inspection date under the explicit half-open test;87 do not. Those680 inspections produce701 candidate row pairs:233 pairs have exact address agreement, versus228 inspection rows having at least one agreeing candidate. Exact uppercased/whitespace-normalized addresses agree for228 inspections;452 fail that predicate. A separately recorded prospective prefix diagnostic finds429 of those452 have token-boundary address-prefix agreement. Original failures remain; no units are dropped or sites merged. I26↔H26 matches64 rows; I16↔H16 matches243, demonstrating how a monthly issuance window limits overlap.  
Retrieved: main frames as above; selected histories completed 22:00:27.422414 UTC.  
Limitations / counterevidence: expiration-date inclusivity is unresolved; the half-open compatibility test is a research diagnostic. An inclusive-expiry sensitivity check yields identical counts for all three declared joins and the ten selected histories: none of those inspection rows falls exactly on a candidate expiry date. This coincidence does not settle legal expiry semantics. L10 found historical rows for four of five active-absent references: licence1450 ends2012-03-15;1794 ends2026-01-15;1976 ends2013-12-15;3651 ends2025-06-15, yet each is referenced by September2026 inspection rows. Reference2035 returned no history rows in the exact query. This is not proof of illegal operation, wrong references or complete source omission. All five active-present examples have16 renewal rows each; original ISSUE is outside the captured published history or otherwise unobserved.  
Implication for the spec: preserve candidate/multiple/unmatched states and exact failed predicates; use explicit relation types and abstain from legal-party/site/episode merges without stronger evidence.  
Outline delta: CONFIRMS §15/§17, OL-A2-0236/0264/0403.

### F7 — Geographic labels and food permissions are separate coverage dimensions

Claim: Chicago-issued rows include other locality labels and a broad mixture of permissions; retail-food counts are not an all-food or all-business universe.  
Status: VERIFIED for source-label distributions; physical jurisdiction/customer yield UNVERIFIED.  
Observation type: measured experiment.  
Category / record origin: documentary statements are documented/no_record; numerical profiles and counterexamples are observed/actual_source_record; interpretations and future behavior remain inferred/proposed, not source truth.  
Evidence: A26 has50,515 rows labeled CHICAGO/IL and4,110 other city/state combinations; H26 has2,438/237; H16 has2,956/102 plus one missing city/state component. These are source-label classifications, not geocoded boundaries. Code1006 Retail Food Establishment contributes11,475 A26 rows/11,094 public permissions and397 H26 rows/395 permissions:332 renewals,62 ISSUE,one C_LOC,two C_EXPA. H26 also has nine Wholesale Food Establishment rows and27 shared-kitchen-user rows. The explicit Motor Vehicle Services License category contributes87 H26 rows:76renewal,nineISSUE,twoC_SBA. Limited Business License884 and Regulated Business License330 are broad/mixed, not automatically nonfood.  
Retrieved: licence frame clocks above.  
Limitations / counterevidence: site/address roles can include mobile/outside-city regimes; neither authority nor city string alone establishes local establishment presence. I26 includes611 Restaurant and256 School rows; other categories and27missing facility values remain. Unreviewed facility literals are withheld but their counts remain, preventing false completeness. No buying-case count, territory density, market ranking or current operation is inferred.  
Implication for the spec: retain geography role/uncertainty and separately defined permission seeds. D1 should test retail/other-food distinctions; D7 should test explicit nonfood permission populations without subtracting1006 from everything.  
Outline delta: CONFIRMS §9/§10/§25, OL-A2-0377/0192/0204.

### F8 — Deployed system fields work, but their clocks do not establish business events

Claim: The selected Chicago deployment accepts explicit hidden-system-field queries, and historical records carry much later platform timestamps.  
Status: VERIFIED for actual capability and captured clocks; publication history UNVERIFIED.  
Observation type: documented statement and measured experiment.  
Category / record origin: documentary statements are documented/no_record; numerical profiles and counterexamples are observed/actual_source_record; interpretations and future behavior remain inferred/proposed, not source truth.  
Evidence: `history_system`, `active_system`, `inspection_system` returned200 with `:id,:created_at,:updated_at` and `X-SODA2-Fields/Types` confirming row_identifier/fixed_timestamp. The public GET `/resource/{id}.json` path actually worked without an account/token. Current [system-field docs](https://dev.socrata.com/docs/system-fields.html) explain explicit selection and full-replacement timestamp changes; [limit docs](https://dev.socrata.com/docs/queries/limit.html) distinguish API versions. H16 licence records have platform creation dates in2026; I16 records all have2024-12-05 creation timestamps.  
Retrieved: system probes21:55:46.239130–21:55:46.509618 UTC; source docs21:53:23.050795–21:53:23.251183.  
Limitations / counterevidence: this tests SODA2-style deployment capabilities, not every platform API/version. It does not prove a specific full replacement occurred. Current SODA3 support-page original retrieval returned403; coordinator's separately read current documentary card reports SODA2 remains supported and newer query authentication differs. No authenticated path was used. Original A1 samples remain unrecovered; present historical-row captures cannot reconstruct prior availability.  
Implication for the spec: request system fields deliberately, compare semantic content, and retain occurrence/effective, metadata, observation, publication, delivery and buyer-deadline clocks independently.  
Outline delta: CONFIRMS OL-A2-0035/0256/0275/0286 and §17.4.

### F9 — Procedure-era differences are observable but not a causal or quality estimate

Claim: The two2018 inspection frames have different outcome distributions under a documented procedure-change boundary.  
Status: VERIFIED for descriptive counts; causal/severity equivalence UNVERIFIED.  
Observation type: measured experiment and documented statement.  
Category / record origin: documentary statements are documented/no_record; numerical profiles and counterexamples are observed/actual_source_record; interpretations and future behavior remain inferred/proposed, not source truth.  
Evidence: I18pre:884Pass,186Pass w/ Conditions,311Fail among1,589rows; I18post:146Pass,651Pass w/ Conditions,211Fail among1,207rows. Metadata flags a2018-07-01 procedure change. July's first observed inspection date is July3, illustrating that a full-month filter does not imply occurrences on every date. Linked legacy dictionary severity explanations are not silently applied to current procedures.  
Retrieved: I18pre/I18post21:56:41.411772/21:56:39.950241 UTC.  
Limitations / counterevidence: populations, inspection purposes, selection and calendar differ; no violations were acquired or severity conversion validated. These counts estimate no health trend or model error.  
Implication for the spec: version taxonomies by source/era and require adjudicated comparison before cross-era severity or performance claims.  
Outline delta: CONFIRMS §14.5/§17.5, OL-A2-0060/0272.

### F10 — An executable research portability contract can preserve these differences

Claim: The bounded replay retains contrasting actual Chicago/Florida identity cases in one typed administrative envelope and passes26 research checks without proving production reuse.  
Status: VERIFIED for author execution; independent acceptance pending at candidate freeze.  
Observation type: measured experiment.  
Category / record origin: observed local research execution; actual Chicago records, accepted C3 supplied-note observations and explicitly labeled synthetic mutations remain separate.  
Evidence: `replay.py`, `analysis/portability_checks.json`; actual Chicago collisions, future terms, scoped sites, inspection repetition and shared-view lineage; accepted C3 B002 caseBUS-1124682 has RESTAURANT and BAR/PACKAGE SALES rows under one receipt; accepted C3 observed Open/Closed differs from documented Issued/Invoiced/Other. The same envelope maps both Florida category rows to distinct source-row keys and one case reference, actual repeated Chicago inspections to distinct inspection keys with purpose/results, and Chicago licences to account-scoped site references. A deliberate site-only mutation loses two distinct account/site references; the scoped contract preserves both. A positive administrative-status mutation is retained while system-only mutation produces no semantic change; all business-event interpretations remain unknown. Synthetic system-only and partial/complete-view absence mutations are labeled separately.  
Retrieved: strengthened author replay finished22:09:31.446644 UTC; evidence inspected22:10:56.681943 UTC; separate author replay/freeze recorded separately.  
Limitations / counterevidence: 26 checks separately identify14 source-existence/profile assertions and12 behavioral contract guards, not production adapter tests, target-domain labels, no-fork implementation proof, operating work logs or revenue. C3 is accepted-note evidence, not newly reread restricted Florida bodies.  
Implication for the spec: E2/J2 receive present-tense researched contrasts and executable stress checks now; G6/I3/later build owners must still measure second/third-source implementation, quality, maintenance and incremental contribution.  
Outline delta: CONFIRMS OL-A2-0236/0264/0429; preserves all future empirical legs.

## Buyer comparisons, alternatives and recommendation

Proposed D1 comparisons: equipment suppliers evaluating still-actionable establishment changes; sanitation/maintenance firms evaluating changed permissions/sites; food-safety consultants prioritizing inspection follow-through. Proposed D7 comparison: vehicle-service/compliance suppliers evaluating specific nonfood permission activity. Separate discovery, identity/novelty and remaining possible action. These are buyer hypotheses, not performed experiments. ISSUE/renewal/C_LOC/other administrative candidates and inspection remediation/reinspection populations must stay distinct. The same-address new-licence/old-Out-of-Business inspection pair can justify further qualification even when a clean identity join fails; it cannot yet justify an opening or owner-change label.

Use B2's five exact arms: `Enargeia_candidate`, `official_files_spreadsheet`, `ordinary_AI_public_research`, `cheapest_task_suitable_API`, `specialist_incumbent`. Freeze buyer job, territory, case/event definition, legal fields, as-of horizon and buyer deadline before outputs; compare common coverage separately from natural package coverage. Chicago ablations should start with licences-only, inspections-only and their justified combination, treating active/history as shared lineage. Preserve each arm's actual availability/delivery, labels, missingness, costs and failures. Count incremental new-to-buyer cases, duplicates/already-known cases, abstentions, changed decisions and the joint relevant/material/timely/lawfully-contactable outcome. Keep empty/no-action cases, case/source/time clusters, censoring and temporal holdouts. No comparative arm was measured here; blocked/paid/rights-unknown arms remain unmeasured, not zeros.

The strongest alternative is the supported free portal plus ordinary tools: current structured sources may already satisfy many research jobs. Renewal-heavy licence activity may add little remaining buying time; food inspections can be late or about repeat compliance; lawful contacts and buyer purchasing authority are unmeasured. Source validity and a large row count do not overcome these limits. Conversely, repeated permission/site records and contradictory old/new inspections may create useful cases after careful qualification. Unknown manual review cost is material rather than assumed small.

Recommend preserving Chicago for D1/D7/D8 and E2 comparative work, with conservative administrative labels and source-specific identity contracts. No Chicago launch or Florida-first lock-in is selected. US alternatives and international screening continue under Q-6. Pending commercial rights, buyer timing, source cycles, ownership/site labels and work economics remain gated. Current bounded feasibility legs were executed; no material depth exception is asserted. A later claim needing unavailable additional evidence must state exact alternatives/consequences and reach the founder at the existing gate, not silently weaken depth.

## Resources, chronology and replay

`resources.json` records49 Python request receipts,47 retained bodies totaling50,555,260bytes, two Python failures (initial sandbox DNS, separately failed SODA3 documentation403), and a separate unavailable portal-policy web receipt. The current bounded bodies span21:52:40.236862–22:00:27.934523 UTC. Public source transactions cost$0 observed; model/tool/shared-subscription cash, human labeling/review minutes, production maintenance and cost/useful case remain unknown. Flexible hundreds-per-month total cash preference is not a hard cap; count recurring components and one-offs in their payment month, with founder noncash time separate. This wall-clock capture interval is not human effort or an operating-cost forecast.

`clock_semantics.json` preserves clock limitations. Body-read completion is the source retrieval clock. The receipt's `capture_written_at` was observed after both write and hash and is an upper bound on write completion; the original field is not relabeled as exact. Metadata update, source floating dates, fixed platform timestamps, derivative generation/read/review and unknown publication/delivery/deadline remain separate. A1's original small parsed samples and old clocks remain discovery only, not recovered or representative.

Run the compact offline replay with explicit roots and a new empty output directory:

```text
python3 /CANONICAL/docs/research/C4_artifacts/replay.py \
  --input-root /CANONICAL/docs/research/C4_artifacts \
  --canonical-root /CANONICAL \
  --manifest /CANONICAL/docs/research/C4_artifacts/replay_input_manifest.json \
  --output-dir /SEPARATE/EMPTY/C4-replay
```

No stage fallback or network is used. Original historical capture paths remain in receipts; resolution uses explicit input root and object identity. Replays must write outside accepted artifact trees. Reviewer access requires the same exact actor/field/act admission; no raw source copy is needed. Retention is bounded research/review use with root reassessment by2026-11-13 or earlier policy/purpose change, not a scheduled task or indefinite rights grant.

## Acceptance checklist and surviving obligations

- Actual historical/current/inspection profiles and justified contrasting frames: supplied; counts, pages, drift checks, shape/types, missingness, categories, keys, dates and geography limitations retained.
- A1 tiny samples never treated as representative or recovered: preserved; current cohorts explicitly non-equivalent.
- Current-active/history/source lineage, out-of-city labels, renewal and same-site/date cases: answered with current metadata and actual examples.
- Account/site/licence/term/application/inspection identity: differentiated; unproved real-world identity remains unresolved.
- Positive, negative and ambiguous joins; food and explicit nonfood permission activity: supplied with denominators and unknown buyer yield.
- Present OL-A2-0236/0264 portability research/test legs: executed; later production/economic evidence remains open.
- Source-only envelopes v1/v2/v3 frozen before candidate note sharing; originals restricted and hashes exact. Separate author replay and final freeze recorded in `author_replay_verification.json` / `candidate_manifest.json` after completion. Fresh independent review and coordinator acceptance remain separate.
- All15 original A2 objects remain byte-identical in `upstream_A2_obligations.json` (SHA25664c94e3d9f247c91df624a4a866bd49d9beb77c5b1ffad9d794e75b4dfdb2405). All nine native observations remain verbatim in `native_observations_verbatim.csv`. `obligation_routes.json` supplies each current contribution, exact remaining owners/evidence/gates; none is silently closed.
- No shared-state writes, automatic scope decision, product acceptance, acquisition/marketing experiment, schedule or production build.

## Open questions

1. **Commercial admission:** F1/B1 must resolve actual portal terms and each selected field/delivery/retention use before commercial serving. The narrower C4 R3 decision does not answer that question; Q-3/Q-4/Q-5 remain consequential gates.
2. **Identity and event truth:** F2/F3/F4/I1 need representative adjudicated account/site/permission/episode pairs, unit/formatting treatment, old/current reference exceptions, term-boundary semantics and review time. Observed source anomalies and no-matches remain visible.
3. **Publication/timing:** B3/C/I3 need repeated admitted frozen observations across meaningful cycles and source breaks; delivery and buyer decision deadlines remain unknown. OBS-A1-04 and OL-A2-0256 stay open. No future executor or schedule is created here.
4. **Buyer and alternatives:** B2/D1/D7/D8/E/I3 need actual matched arms, permitted contact routes, case novelty, actionability and measured acquisition/payment/retention economics. OBS-A1-05 stays open; Q-7 founder advantages remains optional/unanswered.
5. **Reuse and operations:** E2/J2/G6/I3/later build owner must measure actual second/third-source work, marginal quality/maintenance, incidents and incremental retained contribution. OBS-A2-02, OL-A2-0236/0264/0429 remain open for these legs.
6. **Legacy and completeness:** coordinator/A4/B3 retain original-chat/old-sample provenance, backup/restore and source completeness duties. New Chicago samples do not discharge original-sample reproducibility or population quality. All native observations retain their exact owners, readout conditions and blocked claims.

## Spec requirements emitted

All requirements below are **proposed**, with future spec anchors blank and all native layers unpassed; details/native CSV rows are in `register_proposals/`.

| ID | Proposed behavior | Principal evidence |
|---|---|---|
| REQ-CHI-0001 | Preserve issuer/domain/dataset/view/version and common lineage; do not count derived views as independent evidence. | F1/F2 |
| REQ-CHI-0002 | Separate record/permission/account/site/term/application references; preserve calculated-ID collisions and scoped site IDs. | F3/F4 |
| REQ-CHI-0003 | Interpret reason/status/dates by source and application type; preserve missing/invalid intervals and unknown business transitions. | F4/F5 |
| REQ-CHI-0004 | Request supported system fields explicitly; distinguish platform/record/publication/observation/delivery/deadline and suppress system-only commercial events. | F8 |
| REQ-CHI-0005 | Preserve inspection native identity, visit purpose/results and candidate/multiple/unmatched licence relations; never collapse by address/date alone. | F5/F6 |
| REQ-CHI-0006 | Retain issuer/site/locality roles and category-specific coverage; separate retail-food seeds, other food and broad/unknown permissions. | F7 |
| REQ-CHI-0007 | Retain ordered requests, page identities/counts, caps, duplicates/drift and snapshot uncertainty; incomplete absence cannot become closure. | Method/F2/F8 |
| REQ-CHI-0008 | Enforce actor/field/act/purpose-specific rights, restricted originals, minimized outputs and changed-use review. | Scope/F1 |
| REQ-CHI-0009 | Carry real contrasting identity cases through a shared typed envelope and executable stress contract; require later implemented reuse/operations proof. | F10 |
| REQ-CHI-0010 | Evaluate buyer-specific unique useful cases and incremental source value against matched free/AI/API/specialist arms with actual clocks, costs and uncertainty. | F7/comparison design |
