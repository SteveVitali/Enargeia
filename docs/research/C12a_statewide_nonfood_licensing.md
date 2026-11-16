# C12a — Texas TDLR establishment licensing

Stream: C — source feasibility research  
Researched: 2026-11-10 UTC  
Author: `/root/c12a_current_author`; independent source-first investigator/reviewer: `/root/c12a_current_review`  
Ledger rows covered: C12a  
Confidence overall: medium for the observed file, status and identity-pair facts; low for broader lifecycle completeness and buyer usefulness.  
Inputs: [current brief](../planning/briefs/C12a.md), original C12a contract, accepted A3/A4/B1/B3 and full B2/B3 case instruments, current execution protocol and exact retained obligations.  
Allocated requirements: REQ-TDLR-0001 through REQ-TDLR-0199; none emitted.

**Bounded source-feasibility candidate for independent review; root owns unit acceptance.** The probe obtained 57,521 current data records across full-service, mini and mobile establishments, six dated status/detail cases and two distinct predecessor/successor licence pairs. It establishes usable source facts for further administrative account qualification, with actual negative and ambiguous cases. It does not establish an opening feed, complete history, verified retained-ID continuity, buyer demand or permitted sales contacts.

The earlier 16,648-byte checkpoint is preserved exactly in [P01_prior_primary.md](C12a_artifacts/P01_prior_primary.md), SHA-256 `371562feef270e6ddc8eaf5ef2fa63c3944e8ab71a368c64be40572368d6032e`. It retains all earlier evidence, failures and expenditure. Its historical browser restrictions and pending-decision descriptions do not override current procedure or later founder rulings.

## Scope and method

The A3-selected nonfood regime is Texas TDLR barbering/cosmetology establishments. The concrete hypotheses are a salon consumables/equipment distributor's territory qualification task and, separately, an existing-account licence-expiration watch. Neither is validated demand. C12 combines the Texas and NYC probes; D7 owns the complete market comparison. Required C12a source depth cannot be moved into those downstream units.

The investigator used the official catalog, policy, layout and public form links, then obtained three current CSV files through an isolated ordinary browser under `C12a-P01-B1-family-v1` and root concurrence. The actual admitted request manifest, policy dimensions and deviations are in [P01_evidence.json](C12a_artifacts/P01_evidence.json); [P01_extract.py](C12a_artifacts/P01_extract.py) is the disposable transformation. [P01_source_facts.json](C12a_artifacts/P01_source_facts.json) retains the permitted native projection, profiles, selected source rows and query facts. [P01_results.json](C12a_artifacts/P01_results.json) contains the author interpretations, complete case-instrument defaults, all 46 source-record cases and original obligation objects. No production collector or recurring schedule was built.

The structural frame is the complete received content of these three files, not every Texas business or every historical licence. Cases were selected prospectively: first eight valid data rows per file, earliest/latest expiration, first blank or anomalous business-phone shape, empty business address, repeated complete-address pair, unequal mailing/business address and past expiration. Overlapping selections retain all reasons. This yields 15 full-service, 13 mini and 12 mobile records. It is an exploratory source-order/challenge sample, not a representative quality or market sample. The mobile frame had no match for nonempty invalid phone shape or repeated complete address; those negative cells remain visible. After the initial query outcomes, a separately disclosed maximum-observed-ID inquiry and a local `BARBER` name-token challenge frame added six source records, for 46 total. The latter selected two full-service, one mini and one mobile ID by ascending SHA-256 of `C12a-P01-BARBER-v1|family|native_id`, from 5,786/729/48 eligible rows. These are supplemental exploratory cases; no name, type or chronology inference follows from the selection token or numeric ordering.

The investigator froze source-first current-file interpretation at 09:27:42 UTC. The author independently interpreted the permitted native projection and froze at 09:30:54 UTC before reading reviewer judgments. Type/number counts, date bounds and phone counts were independently recalculated from the projection. The author did not inspect raw names, street addresses or phone strings. Exact trimmed equality groups preserve comparison facts, not real-world identity. Original-byte verification and excluded-field transformation checks belong to the investigator/root. The query facts were independently frozen by the investigator at 09:42:26 and by the author at 09:45:41 UTC. A later raw-response check corrected six projected null placeholders to an absent native result key with the message “No records found.” The initial interpretations remain preserved with a dated correction; current conclusions use the corrected native distinction.

## Findings

### F1 — Ordinary supported retrieval supplies all three current strata

Claim: Three actual files contain 57,521 establishment-labelled data rows and an observed common 23-column header.  
Status: VERIFIED for the received files. Observation type: measured experiment; category: observed; origin: actual source records.  
Evidence: `P01_evidence.json` actions 21–23; `P01_source_facts.json#/files`; independently recomputed profiles in `P01_results.json`.  
Retrieved: mobile 09:25:44.413–09:25:44.682 UTC; full-service 09:26:19.108–09:26:20.133; mini 09:26:20.145–09:26:20.600, 10 November 2026.

| File / actual category | Bytes | Data rows | Type + number keys | Expiration range, native civil dates | Dates before 10 November 2026 |
|---|---:|---:|---:|---|---:|
| `ltcosshp_cs.csv` / Full Service Establishment, subtype CS | 9,562,154 | 35,605 | 35,605 | 2025-05-10–2029-01-09 | 6,464 |
| `ltcosmns.csv` / Mini Establishment, subtype ME | 5,624,296 | 21,747 | 21,747 | 2025-05-10–2029-01-08 | 4,186 |
| `ltmcsshp.csv` / Mobile Establishment, subtype CS | 43,638 | 169 | 169 | 2025-05-18–2028-11-15 | 51 |

All 57,524 CSV records, including three headers, have 23 fields; no within-file duplicate type/number keys or exact duplicate data rows were reported. Every data-row expiration parsed at its native day precision. The projection preserves opaque licence numbers. Full original hashes are in the evidence and source-facts files; they identify original bytes, not a source-completeness guarantee. The investigator checked CSV record counts against physical lines and found no multiline records.

Limitations / counterevidence: Three separately fetched current files are not an atomic historical census, and unique keys in one snapshot do not establish persistence or nonreuse. Practitioners were excluded by resource selection and actual establishment type. Source `Last-Modified` values on 9 November describe the files; they do not establish record publication times, source cadence or business-event dates.  
Implication: These observations support a bounded current-file source contract; adapter stability and longitudinal claims remain gated.  
Outline delta: EXTENDS §§9, 14 and 26.3 with actual source evidence.

### F2 — Current records preserve material identity and geography countercases

Claim: The actual files contain past-expiration records, shared addresses, absent addresses and out-of-state geography labels that prevent automatic opening/site/company interpretations.  
Status: VERIFIED for the stated field observations; real-world relationships UNVERIFIED. Observation type: measured experiment; category: observed.  
Evidence: `P01_source_facts.json#/files/*/profile` and the precise case rows below. Retrieved: same three file intervals as F1.

| Actual source case | Observation | Consequence |
|---|---|---|
| Full-service 511605, row 12; 884556, row 31,882 | Same complete trimmed business-address group; different IDs and name groups | Address equality cannot merge them into one establishment, company or purchasing unit. |
| Mini 752269, row 2; 757532, row 461 | Same complete address group; different IDs and name groups | No gallery, suite, legal-party or buyer identity follows from co-location. |
| Full-service 509992, row 6; mini 752279, row 6; mobile 803688, row 7 | Expiration dates precede observation | Current download membership is not proof of an unexpired licence; expiration alone is not closure or misconduct. |
| Full-service 515247, row 35; mini 839517, row 7,085; mobile 848336, row 33 | Business address/city absent with source ZIP `00000` | A filled ZIP cell need not supply usable geography. |

The full-service and mini files have 692 and 1,547 repeated complete-address groups, involving 1,425 and 20,795 rows respectively. Mobile has none under this exact comparison. Business-address line 1 is blank in 43/35,605 full-service, 3/21,747 mini and 19/169 mobile records. Native business-county values include `OUT OF STATE` in 32, four and one records respectively. No automatic state or service-territory normalization is imposed on the combined city/state/ZIP strings. The three files have no number-only or type/number overlaps. Exact nonempty address groups overlap across full-service/mini in 2,168 groups and full-service/mobile in three; this is lexical overlap, not a corporate or site join.

The projected `NAME` and `BUSINESS NAME` strings compare equal in every row. That supports only equality of the published fields; neither label establishes a distinct legal owner or corporate identity. Keep practitioner, licence, term, organization, site/unit, establishment episode and transaction separate. A mobile business address can be a base rather than its service area; the files do not identify that area.

Limitations: Exact equality misses formatting variants and does not prove common premises or different companies. The source's day-only dates have unknown timezone and are not manufactured UTC instants.  
Implication: Retain unresolved identity and address roles, native dates and all failed joins; never count source rows as buyers or openings.  
Outline delta: CONFIRMS §14.4 and EXTENDS §§9/26.3 with observed counterexamples.

### F3 — Business-contact presence is high, but permission and usefulness remain separate

Claim: The source exposes business-phone structure for most records, including actual missing and anomalous cells, without establishing reachable purchasing contacts.  
Status: VERIFIED for presence/shape; usability and permission UNVERIFIED. Observation type: measured experiment; category: observed.  
Evidence: native projected contact facts and all-case interpretations in `P01_results.json`; file intervals in F1.

| Stratum | Nonempty business phone / rows | Ten digits / rows | Blank | Other nonempty shape |
|---|---:|---:|---:|---:|
| Full-service | 35,590 / 35,605 | 35,589 / 35,605 | 15 | 1 |
| Mini | 21,745 / 21,747 | 21,744 / 21,747 | 2 | 1 |
| Mobile | 168 / 169 | 168 / 169 | 1 | 0 |

Full-service 845974, row 15,483, and mini 863903, row 9,851, each have eight digits after removing nondigits. Full-service 519966, mini 839517 and mobile 894479 are selected blank-phone cases. No digits or street/name strings are reproduced here. Ten digits are a format screen, not validation of a working line, appropriate recipient or lawful campaign. There was no outreach, call, message, enrichment or customer delivery.

For the supplier task, these records support further account qualification only. Category/geography/contact structure can be useful inputs, but buyer fit, prior knowledge, purchasing authority, remaining decision time, permission, action and incremental outcome are unknown. For an existing-account expiration watch, a new prospecting contact may not be required; that is a different job and has no observed customer here. The B2 case instrument retains all five comparison arms as not executed buyer comparisons, with unknown labels rather than zero scores. D7 owns that full market comparison; actual C12a source-contact evidence is provided now.

Limitations: Field publicity does not establish permission, and a business-labelled phone may still concern a person. The native `PHONE NUMBER` column is blank in all but two rows; its role is not established and it cannot substitute for `BUSINESS PHONE`. The projection's `holder_*` names are positional working labels, not proof of legal-holder or person roles.  
Implication: Preserve route existence, format, recipient role, permission and actual use as separate states.  
Outline delta: EXTENDS §4 and §25 without establishing demand or an operating product.

### F4 — Actual historical identity pairs expose false opening and failed-join cases

Claim: The official conversion search returns two distinct nonzero predecessor/successor pairs, while its other selected results do not establish an old identity.  
Status: VERIFIED for the returned assertions; full conversion coverage and retained-ID continuity UNVERIFIED. Observation type: measured experiment; category: observed.  
Evidence: `P01_source_facts.json#/query_facts`, `P01_evidence.json` actions 26–31, 34–36, 50–53 and 56; all outcomes retained in `P01_results.json`.  
Retrieved: initial six queries 09:29:30.077–09:29:30.787 UTC; supplemental maximum-ID queries 09:32:47.643–09:32:47.984; token-frame queries 09:38:26.628–09:38:27.013; reverse response completed 09:39:06.446, 10 November 2026.

| Query evidence | Native observation | Supported interpretation |
|---|---|---|
| Full-service 855431, row 19,983 | Previous DUAL SHOP/SALON 816860, expiry 02/02/2025; new FULL-SERVICE ESTABLISHMENT 855431, expiry 02/02/2027 | Actual source identity pair; the new number cannot by itself represent a new business. |
| Full-service 849139, row 16,391 | Previous BARBER SHOP 200531, expiry 07/05/2024; new FULL-SERVICE ESTABLISHMENT 849139, expiry 07/05/2028 | Actual source identity pair. Reverse query of the observed old ID returned the same pair; it is consistency evidence from the same publisher. |
| First two selected IDs in each stratum | Six `success=true` responses say “No records found.”; native `result` key absent | Actual negative query results, not a failed transport, literal native null or proof of retained numbers. |
| Full 894597; mini 894596/875509; mobile 894479/869377 | Five result objects report previous ID `0`, previous expiry `01/01/1900`, previous type DUAL SHOP/SALON | Preserve the suspicious values as published; they establish no usable prior ID/date or historical type. |

There were 14 crosswalk responses for 13 distinct current candidates, including one reverse query; three responses describe the two nonzero pairs. Neither the old nor new expiration is a conversion date or renewal-transaction date. The 2024 notice supplies the administrative context, not the exact date of either observed conversion. No genuine mini/mobile old/new pair was returned in these selected queries.

The notice specifically renumbers barber shops, dual shops/salons, mini-barber/mini-dual shops, mobile barber/dual shops and mobile specialty salons; beauty salons retain numbers. Type renaming is not universal renumbering. Full-service 508016 is an **inferred retained beauty-salon control**, not verified historical continuity: premises are the actual ID, current `CS` type and legacy COSSHP/cosmetology-salon context, original issue date in 1991, no-record conversion result and the documented beauty-salon no-change rule. An alternative is migrated lineage carrying an earlier issue date without proving that this exact ID and category existed then. The inference supports a conservative comparison with actual changed-ID pairs; it does not establish conclusive pre-2024 category/number continuity. All eight result objects have query-name equality with the current CSV name fields after trimming, checked locally without exposing names; equality does not repair a zero prior ID.

Limitations: Post-outcome supplemental selection does not estimate conversion prevalence, and numeric ordering does not date records. Query hashes identify retained UTF-8 encodings of browser-decoded response text, not guaranteed original wire bytes.  
Implication: Preserve scoped native namespaces, real old/new pairs, zero/sentinel and no-record outcomes. Withhold complete crosswalk or retained-category continuity claims.  
Outline delta: EXTENDS §14.4 and the specified C12a conversion/retained-ID distinction with actual positive and negative source evidence.

### F5 — Historical issue/status facts are available, while lifecycle transactions remain unproved

Claim: Six selected establishment records provide current retrospective issue-date/status evidence, and the actual lookup outcomes expose misleading filter and numeric-ID assumptions.  
Status: VERIFIED for the inspected fields and markers; complete history and business transitions UNVERIFIED. Observation type: measured experiment plus documented statements.  
Evidence: `P01_source_facts.json#/active_lookup_facts`, evidence actions 33, 37–49; current official [location-change guidance](https://www.tdlr.texas.gov/barbering-and-cosmetology/establishments/change-of-location.htm) and [ownership-change guidance](https://www.tdlr.texas.gov/barbering-and-cosmetology/establishments/change-of-ownership.htm), actions 54–55.  
Retrieved: search/detail observations 09:31:03.801–09:36:53.966 UTC; lifecycle pages read by 09:39:05.474 UTC, exact individual response times unknown.

| Record | Original issue date asserted now | Current expiration | Actual status evidence |
|---|---|---|---|
| Full-service 508016 | 01/08/1991 | 02/28/2027 | `License Status: Active` |
| Mini 752269 | 10/14/2014 | 10/14/2028 | `License Status: Active` |
| Mobile 762911 | 08/27/2015 | 09/23/2027 | `License Status: Active` |
| Full-service 771052 | 07/06/2016 | 05/10/2025 | `Expired!` marker; no License Status field |
| Mini 777237 | 03/02/2017 | 05/10/2025 | `Expired!` marker; no License Status field |
| Mobile 840645 | 05/18/2023 | 05/18/2025 | `Expired!` marker; no License Status field |

All dates above are native month/day/year civil dates, observed now. They are historical administrative assertions, not contemporaneous captures, opening dates or earlier availability. Longer current expiry than original issuance does not identify a particular renewal transaction.

The first category-filtered searches returned no records for 508016/752269/762911; the observed unrestricted type option returned matching establishment results. No-record outcomes therefore cannot establish licence absence. Number-only searches also returned other namespaces, including practitioner credentials: for example 752269 had COSMNS and SAPELE results, while 762911 had APPELE, COSMOS and MCSSHP results. Only the matched establishment details were followed. Namespace and type must qualify the number; unrelated credentials cannot be joined into an establishment case.

No transaction-history table was observed in the 14 selected search/list/detail responses. That is a scoped observation, not proof that the publisher has no history. Current guidance says non-mobile relocation and ownership/type changes can require a new licence; same-gallery mini suite changes, gallery-owner changes and mobile parking-location notices have different treatment. These rules supply concrete competing explanations for a new licence. They do not prove that any sampled establishment moved, changed owner or renewed.

Implication: Current/historical facts, administrative conversion and actual negative cases support bounded feasibility. Actual new/renewal/location/ownership events, publication timing and complete history need further evidence before those positive claims. A completed longitudinal panel or verified positive example of every event type is not invented as a universal research-acceptance condition.  
Outline delta: EXTENDS §§9/14/25 with actual status/history and failed-join evidence while preserving B3's separate prospective obligations.

## Rights, custody and method limits

The current source decision separates ordinary access, explicit file download/storage, factual extraction and minimal internal derivatives from customer redistribution, embedding/resale, contact campaigns and new external processing. The catalog invites saving CSV files locally and importing them into a database; the policy's copying provisions require source/web address/date, nonmisleading presentation and nonendorsement. This is a bounded internal commercially motivated research decision, not universal commercial permission. Wider API/export applicability remains unresolved.

Whole files necessarily included the native `NAME`/`BUSINESS NAME`, mailing/business addresses and contact strings. Their local presence was expressly assessed; only necessary native licence/geography and local equality/presence/shape facts were released to the author. This preserves actual contact evidence without copying private/practitioner contacts or declaring all business contacts unusable. The amended admission requires raw-object removal after root verification at session close, no later than 10 November 2026 at 12:00 UTC; minimal evidence is to be reassessed on 10 December or earlier material change. Tool/browser copies outside verified local control remain a stated limitation. Root closed the browser and removed its exact new isolated profile at 09:43:37 UTC; the separate raw receipts still await final verification/removal. This is not a secure-erasure or platform-cache claim. Root records the final custody outcome.

Historical M01 failures occurred before HTTP and M02 failed at the tool's unsupported content type. Neither was an established publisher refusal. In P01 an initial full-service browser transfer failed; the retained manifest preserves it. The mobile capture used a post-receipt size check instead of the assessed streaming cap; its 43,638 bytes were within the limit, but that deviation is not erased. Full-service/mini used streaming caps. An unpublished header-as-data parser error was corrected before the source-first freeze; no header enters current data denominators. During one local inspection, a published business-phone value was exposed transiently to the existing model/tool output; a blank-form inspection also exposed an ephemeral antiforgery token. Neither value is repeated in retained artifacts. The investigator stopped those output patterns and applied exact field allowlists. These were handling deviations, not retroactive permission or perfect containment; platform logs are outside verified local erasure control.

The author also performed one prohibited broad traversal: `rg --files docs/planning docs/research` before a filename filter. Filtered output cannot establish that held metadata was unexposed. No deliberate held-file body read/stat/reacquisition/deletion was reported. The deviation was immediately disclosed; subsequent work used exact declared paths. There is no claim that all held metadata was untouched and no new exposure inventory was attempted. All original source/private holds remain binding.

## Alternatives, timing and workload

The strongest countercase to an opening-signal product is already visible: the list includes past-expiration and long-existing licence records, and observed administrative renumbering, distinct licences can share addresses, and current identifiers need not mean new businesses. A current account-research product may remain viable even if opening discovery fails; a renewal watch may be administratively useful while adding little purchasing value. Free official downloads and search are genuine substitutes. Neither their sufficiency nor Enargeia's superiority was measured. A small mobile file does not represent full-service/mini feasibility, and a shared CSV parser does not demonstrate semantic or economic reuse.

The unstarted source-specific B3 arrangement in `P01_results.json#/prospective_study` proposes a 42-day resource-review horizon, attended source observations at the permitted cadence, named continuity before activation and retained missed/failed/no-change slots. It is not a required 42-day wait for descriptive feasibility. A first complete comparable pair can support one scoped transition; publication lag, stable rates, quality and workload need justified repeated exposure and independent labels. No actor is promised beyond the current session and no automation was created. Current historical facts cannot be backdated into earlier availability or buyer delivery.

Work remains separated into source acquisition/parsing/rights/review/repair, product contact qualification/quality/delivery/support and company research/build/acquisition/administration. One-time failures and setup remain in first-cycle cost; recurring observations and repairs need later measurements. Shared tool costs are allocated once. The root execution record measures elapsed and allocated role windows, not active labor. Active minutes, tokens, billed cash, founder noncash time and future cost per useful case are unknown. No zero-cost or mature-hours claim follows from a successful download. Prior costs remain in the preserved checkpoint; root supplies cumulative P01 accounting. P01 used 56 source acts and two search-engine queries; the latter count does not omit the 14 crosswalk and 14 search/list/detail responses within the source-act total. Root prospectively increased the initial 40-act allowance to 56 at 09:30:53 UTC. The source envelope is now exhausted; this does not itself determine acceptance.

## Acceptance and retained obligations

| Original acceptance clause | Current candidate disposition |
|---|---|
| Nonfood category named before profiling | Met as research scope: TDLR barbering/cosmetology establishments. |
| Individual credentials not treated as openings | Actual resource/type selection excludes practitioner files; no opening claim. |
| Actual sample depth or operator-accepted evidenced disqualifier | Actual three-file profiles, 46 source-record cases, historical issue/status facts, two identity pairs and negative outcomes supplied. Reviewer/root assess bounded depth against the original contract; no market disqualifier or depth waiver claimed. |
| Privacy and higher-stakes boundaries constrain claims | Exact admitted projection and withheld uses recorded, including method deviations; no eligibility, safety, distress or wrongdoing claim. |
| Practitioner/establishment, full-service/mini/mobile and specified 2024 conversion versus retained IDs | Actual families and namespace countercases separated; nonzero converted pairs, documented retained rule, uncertain retained-ID control and mini/mobile negative/sentinel results remain distinct. No blanket continuity claim. |

All five deliverables remain tracked: named regime and rationale, admitted source profile, current/historical samples and semantic counterexamples, buyer-relevant case/contact evidence, and transferability/unresolved source-contract requirements. The current result supplies each deliverable at its stated bounded evidentiary scope, including conservative retained-type inference and actual negative cases. The original frame permits type/expiration/name linkage with uncertainty; it does not require an archival certificate of unchanged identity or a positive transaction for every event class. The recommendation is acceptance as bounded source-feasibility research, subject to independent review and root adoption. Stronger continuity, event and buyer claims remain gated. C12a's unit status is owned by root.

The complete unchanged four A2 objects and six packet acceptance duties are retained with routes in `P01_results.json#/obligation_routing`. OL-A2-0192 preserves deep replaceable alternatives; 0204 requires real feasibility and contrasting regimes, with founder-owned depth exceptions; 0272 requires actual source verification before schema/adapters; 0460 requires bounded viability evidence and an explicit stop/narrow decision. Parent OL-SEC-09/14/25/26, OL-HANDOFF-04 and OL-USER-03 remain open at their original compound scope. No research contribution closes their downstream design/field legs.

AC-A2-01–06 preserve separate initial versus expansion scope, evidence/decision classes, comparable alternatives, source/product/company economics, self-service/support/exclusions and separate research/runtime/buyer/launch/reuse verdicts. CC-A2-01 remains with C13; D7 adds that prerequisite only if it relies on corporate linkage. A licensing record is not company, beneficial-owner or site proof.

All nine original observations retain their exact question, owner, evidence, readout, blocked claim and open state in the results. In particular OBS-A1-03 owns actual source/use capabilities, OBS-A1-04 repeated timing/quality/work, and OBS-A1-05 buyer actionability/economics; no duplicate observation is created. Original lineage, restoration, runtime, reuse and corporate duties also survive. RC-1–4 remain claim-specific reliance duties: review material legacy findings, resolve exact evidence/current use, disposition requirements, and consult original detailed contracts. This note is not an archive-completeness certificate.

## Open questions

The current research does not establish a complete historical transaction chain, an actual move/owner-change/renewal event, positive mini/mobile conversion pairs or conclusive retained beauty-salon pre/post identity. Those limitations constrain the respective source/product claims; they are not invented universal completion prerequisites. Any actual review finding against the original bounded contract still requires disposition. Current-only negative outcomes are retained rather than promoted to global unavailability. Before relying on the stronger claims, C12a/source owners need admitted dated native versions/transactions or exact publisher history evidence; B3 owns repeated observation under OBS-A1-04, and D7/B2/I3 own buyer timing/contact/action/economics under OBS-A1-05. No duplicate duty or invented readout date is created.

The recommendation is to retain the bounded source facts and their limitations for C12/D7, without selecting an opening-feed product or a market. Wider product rights, real site/company identity, appropriate permitted contacts and operating economics remain unknown. Documentary failure or exhausted effort alone can neither complete the unit nor reject the market.

Q13 remains optional founder access help, unanswered and not repeated; supported ordinary retrieval does not invent an answer. Texas SOSPortal remains deferred. Exact C8/Q9, C9/Q11, C10/Q15/Q16 and C15/Q17 limitations, C11/D2/Q12 holds and other source restrictions remain. Florida/Chicago remain provisional. Q3 at E4, Q4 at J3, Q5/exact-version O5 ratification and explicitly accepted mandatory O6 are unchanged. No decomposition, tickets, implementation, account, payment, outreach or publication is authorized by this result.

## Spec requirements emitted

None. REQ-TDLR-0001 through REQ-TDLR-0199 remain reserved. Findings are research evidence and proposed constraints, not ratified implementation requirements.

Source: Texas Department of Licensing and Regulation, [official download catalog](https://www.tdlr.texas.gov/LicenseSearch/licfile.asp) and [website policies](https://www.tdlr.texas.gov/disclaimer.htm). Observations dated 10 November 2026. Neither Enargeia nor this presentation is endorsed by the State of Texas or any state agency.

## Coordinator acceptance — 2026-11-10T10:02:15.770869+00:00

Accepted as complete bounded C12a source-feasibility research after [independent original-contract review and affected recheck](C12a_P01_review.md). All five acceptance clauses and five deliverables are addressed with actual current/historical source evidence, conservative comparisons and explicit uncertainty; no founder depth exception is used. Candidate-time pending acceptance/cleanup statements above are superseded by this disposition. Actual transaction causality, conclusive retained-ID continuity, buyer value, contact permissions, wider rights and operating performance remain unproved at their named gates. All original compounds, OBS/RC and founder gates survive.

All31temporary captures were rehashed and removed after raw-dependent verification at09:57:46UTC; the new isolated browser profile was removed09:43:37UTC after process exit. OriginalCSV and decodedresponse-text replay are unavailable. Permitted projection, methods, representation hashes and cases remain subject to December10/earlier-trigger reassessment; no platform-cache or secure-erasure assurance. The recorded traversal/token/phone and method deviations remain, including unknown earlier metadata exposure. Cleanup involved only this task's new objects.

Q13's optional manual-download assistance is now unnecessary because ordinary supported acquisition succeeded; no founder answer, source waiver or TexasSOSPortal authorization is inferred. C12 may now synthesize the two accepted probes; D7 retains the complete market comparison. No requirements emitted or implementation authorized.
