# C1_florida_food_lifecycle — Actual Florida food lifecycle source profile

Stream: source feasibility / Florida food-service lifecycle  
Researched: 2026-10-14 UTC  
Author: /root/c1_florida, sole writer; read-only scope helper; independent root-assigned acceptance pending  
Ledger row covered: C1 only  
Confidence overall: medium — high in captured byte identities and bounded counts; conditional positional mappings, incomplete history and unknown event/buyer semantics limit inference  
Inputs: assigned C1 brief; accepted A3/A4/B1/B3 and exact prescribed anchors; current decisions; original 19 A2 rows, SHA256 `af9f6fea5a4c75c0df6131bef96353b12d9e0e37e6a576c4df9d65c94666d6bf`; identities in `C1_artifacts/input_manifest.json`. B3 prerequisite commit `42201dc`.  
Allocated requirements: REQ-FLIFE-0001..0199; 0001..0004 proposed, all others unused/reserved.

This probe successfully captured and profiled actual current and historical files under a source-specific B1 R2 route. It supports a provisional branch for source-defined licensing activity. It does **not** establish newly opened businesses, complete Florida food coverage, measured weekly delivery, customer contact rights, paid demand or a selected market. Twenty-nine exact catalog resources were attempted; 28 had tabular payloads, one returned a homepage. Three catalog/content failures and mixed historical transactions materially limit longitudinal interpretation.

## Scope, authority and method

The source frame is the Florida DBPR Division of Hotels and Restaurants public food-service licensing program, reached through its official public-records catalog, exact download links, published layouts and food-category definitions. This is not all food-related businesses in Florida: separate DOH/FDACS and local jurisdictions, food retail, exempt/other-regulated establishments, and unlicensed operations are outside this frame. No corporate, permit, plan-review extract, inspection extract, outreach or contact-enrichment work was performed. COMBO transaction labels in these licensing files do not constitute a C2 plan-review probe.

All seven currently advertised food-license district objects were captured as a source-frame census. Current statewide initial-license and ownership files and every advertised fiscal archive from 2016–17 through 2025–26 were attempted. The first13-resource admission included two recent fiscal years; history sensitivity justified a dated expansion before the remaining16 requests. That extension was substantive: an arbitrary two-year stopping rule would have concealed additional prior administrative site associations. This exhausts the cataloged archive links in the inspected D003 scope, not every historical DBPR record or API. No historical active-stock census was established. Source files can be cumulative, mislabeled, incomplete or republished.

Sampling is census within each retained object; counterexamples are deliberately selected actual rows, not a representative truth-label set. Orange, Hillsborough and Dade are purposive contrasting large county strata (tourism, mixed metro, dense large metro hypotheses), compared to statewide totals. Those rationales are sampling judgments, not measured demand. The primary supplier-task hypothesis uses permanent 2010 seating/non-seating activity; mobile, catering, vending and other program categories remain separately counted. No county extrapolation or optimal territory ranking is made.

`manifests/*.json` preserve requests, exact URLs, redirect/HTTP details, response intervals, body bytes/hashes and original header paths. `profiles/R*.json` preserve observed or explicitly absent headers, worksheet/member hashes, encoding, widths, typed dates, field missingness, keys and category/date distributions. Per-file literal category frequencies exclude strictly rejected/unexpected-width rows and expose both included and quarantined denominators; raw-frame and cardinality diagnostics retain all rows. `profiles/field_types.json` adds actual Excel cell types/number formats and CSV lexical type distributions. `scripts/profile.py` v8 is deterministic for content metrics, reads originals without modification, and permits an alternate raw root/output directory. Normalization trims text for mapped values but retains original bytes and full native license prefixes; date-only values remain date-only. Site matching uses separately retained address lines, city and ZIP after case/whitespace normalization; a concatenated-line sensitivity is separately reported. No geocoding, unit removal, personal lookup or names-as-IDs is performed.

Raw data are restricted 0700/0600 and separate from the safe candidate manifest; minimum examples contain only native administrative IDs, category/date fields and row locators, with no holder names, street addresses or phone values. Public documentary HTML is separately captured. The safe packet is for private review, not public release. Root will manage the canonical ignored raw directory and retention across all author/reviewer/canonical copies. No schedule was started.

## Findings

### F1 — Exact designated-download route supports this bounded internal probe
Claim: Refreshed official notices and direct catalog links support the admitted local factual feasibility use, while customer redistribution/contact rights remain unresolved.
Status: PARTIALLY VERIFIED.
Observation type: documented statement; observed operation.
Evidence: [DBPR download disclaimer](https://www2.myfloridalicense.com/public-records-read-medisclaimer/) D002; [exact catalog](https://www2.myfloridalicense.com/hotels-restaurants/public-records/) D003; D004 layouts, D005 definitions, D006 site disclaimer; `rights_admission.json`, dated A1 expansion, A2 analysis clarification.
Retrieved: D002 2026-10-14T19:22:38Z; D003 19:22:57Z; D004–D006 19:22:58–19:23:24Z, exact instrumented intervals in receipts. Initial policy was recorded19:24:09.908110Z before data; expansion19:29:44.299122Z before older files.
Limitations / counterevidence: This is a documented B1 R2 assessment, not a legal opinion or universal reuse license. Copyright/site disclaimers do not establish comprehensive resale, embedding or customer-record distribution rights. No account, fee, outreach, publication or external raw upload was used. Initial D001 DNS failure was environment-local; ordinary authorized retry D002 succeeded. Raw contains unavoidable holder/contact fields; they remain restricted and excluded from shared fixtures.
Implication for the spec: Source attribution/date/nonendorsement and exact-use rights must accompany any selected adapter. Public/customer excerpts, contact use and long-term retention need their own resolved route. Review/erase or explicitly reassess raw retention by2026-11-13 across every copy; no perpetual evidence exception.
Outline delta: EXTENDS §13/§26 and OL-A2-0030/0220/0272 — current route is evidenced for the defined act, with downstream rights still gated.

### F2 — Current and historical bytes are accessible, with three exact-resource population failures
Claim: Twenty-eight tabular objects were profiled from29 attempted designated resources; catalog labels are not reliable enough to define every historical population.
Status: VERIFIED for retained bytes/counts; PARTIALLY VERIFIED for source-population coverage.
Observation type: measured experiment; observed operation.
Evidence: `resource_plan.json`, all29 data receipts, `restricted_dependency_manifest.json`, `source_contracts.json`, per-object profiles and this inventory.
Retrieved: Initial R001–R013 2026-10-14T19:24:25.642527–19:24:29.340425Z; R014–R02919:30:21.559835–19:30:29.063601Z. These are collection intervals, not source publication times.

| Resource | Catalog label | Actual format/schema | Data rows | Source approval-field date range | Observed row role |
|---|---|---|---:|---|---|
| R001 | District 1 | csv; 35 mapped fields | 10,406 | — → — | source active stock |
| R002 | District 2 | csv; 35 mapped fields | 10,698 | — → — | source active stock |
| R003 | District 3 | csv; 35 mapped fields | 12,363 | — → — | source active stock |
| R004 | District 4 | csv; 35 mapped fields | 15,114 | — → — | source active stock |
| R005 | District 5 | csv; 35 mapped fields | 7,975 | — → — | source active stock |
| R006 | District 6 | csv; 35 mapped fields | 5,338 | — → — | source active stock |
| R007 | District 7 | csv; 35 mapped fields | 8,018 | — → — | source active stock |
| R008 | New Restaurant Establishments – Current | csv; 38 mapped fields | 1,850 | 2026-07-01 → 2026-10-13 | current initial |
| R009 | New Restaurant Establishments – 2025-26 | xlsx; 22 mapped fields | 6,585 | 2025-07-01 → 2026-06-30 | initial 6585; owner approval 0; other 0 |
| R010 | New Restaurant Establishments – 2024-25 | xlsx; 22 mapped fields | 6,262 | 2024-07-01 → 2025-06-30 | initial 6262; owner approval 0; other 0 |
| R011 | Restaurant Owner Changes – Current | csv; 38 mapped fields | 1,641 | 2026-07-01 → 2026-10-13 | current ownership approval |
| R012 | Restaurant Owner Changes – 2025-26 | xlsx; 22 mapped fields | 5,083 | 2025-07-01 → 2026-06-30 | initial 0; owner approval 5083; other 0 |
| R013 | Restaurant Owner Changes – 2024-25 | xlsx; 22 mapped fields | 4,752 | 2024-07-01 → 2025-06-30 | initial 0; owner approval 4752; other 0 |
| R014 | New Restaurant Establishments – 2023-24 | xlsx; 22 mapped fields | 21,619 | 2023-07-05 → 2024-06-29 | initial 6534; owner approval 4852; other 10233 |
| R015 | New Restaurant Establishments – 2022-23 | csv; 36 mapped fields | 5,659 | 2022-07-01 → 2023-07-11 | initial 5659; owner approval 0; other 0 |
| R016 | New Restaurant Establishments – 2021-22 | csv; 36 mapped fields | 12,855 | 2021-07-01 → 2022-06-29 | 12,855 lodging rows; excluded food history |
| R017 | New Restaurant Establishments – 2020-21 | csv; 36 mapped fields | 5,747 | 2020-07-01 → 2021-06-27 | initial 5747; owner approval 0; other 0 |
| R018 | New Restaurant Establishments – 2019-20 | xls; 35 mapped fields | 4,550 | 2019-07-01 → 2020-06-30 | initial 4550; owner approval 0; other 0 |
| R019 | New Restaurant Establishments – 2018-19 | csv; 35 mapped fields | 4,730 | 2018-07-02 → 2019-06-28 | initial 4730; owner approval 0; other 0 |
| R020 | New Restaurant Establishments – 2017-18 | csv; 35 mapped fields | 4,514 | 2017-07-03 → 2018-06-29 | initial 4514; owner approval 0; other 0 |
| R021 | New Restaurant Establishments – 2016-17 | csv; 35 mapped fields | 4,455 | 2016-07-01 → 2017-06-30 | initial 4455; owner approval 0; other 0 |
| R022 | Restaurant Owner Changes – 2023-24 | xlsx; 22 mapped fields | 4,544 | 2023-07-29 → 2024-06-28 | initial 0; owner approval 4544; other 0 |
| R023 | Restaurant Owner Changes – 2022-23 | csv; 35 mapped fields | 4,484 | 2022-07-01 → 2023-06-30 | initial 0; owner approval 4484; other 0 |
| R024 | Restaurant Owner Changes – 2021-22 | csv; 36 mapped fields | 5,583 | 2021-07-01 → 2022-06-29 | initial 5583; owner approval 0; other 0 |
| R025 | Restaurant Owner Changes – 2020-21 | csv; 36 mapped fields | 3,912 | 2020-07-01 → 2021-06-26 | initial 0; owner approval 3912; other 0 |
| R026 | Restaurant Owner Changes – 2019-20 | csv; 35 mapped fields | 4,114 | 2019-07-01 → 2020-06-30 | initial 0; owner approval 4114; other 0 |
| R027 | Restaurant Owner Changes – 2018-19 | csv; 35 mapped fields | 4,609 | 2018-07-02 → 2019-06-28 | initial 0; owner approval 4609; other 0 |
| R028 | Restaurant Owner Changes – 2017-18 | csv; 35 mapped fields | 4,333 | 2017-07-01 → 2018-06-29 | initial 0; owner approval 4333; other 0 |
| R029 | Restaurant Owner Changes – 2016-17 | HTML homepage, rejected | — | — | No ownership data captured |

R016, advertised new food FY2021–22, contains lodging codes2001–2007 throughout; it is excluded from food history. R024, advertised food owner changes FY2021–22, contains5,583 initial-license transactions and zero owner-approval transactions. It is retained only as observed food administrative presence with its original mistaken catalog provenance. R029, advertised ownership FY2016–17, redirects to the website homepage with HTTP200; it has no tabular profile. Those are three distinct frame gaps, not a statewide outage. R014 is a fourth semantic complication:6,534 initial rows,4,852 owner-approval rows and10,233 request/verification/other rows. R015 includes one code2023 row of unresolved category meaning outside the mapped food-code set and dates through2023-07-11 despite a2022–23 fiscal label. Row-level transaction types and date meanings remain distinct.

Limitations / counterevidence: Full retained object bytes do not prove row-population completeness or consistent publisher versions across objects. No pagination was involved; one complete response object per exact link was attempted. Catalog coverage is bounded to the inspected page; no older, corrected or unlisted archive was assumed absent globally. Successful legacy XLS/XLSX retrieval defeats a blanket inference from past container failures but does not guarantee future access.
Implication for the spec: Preserve expected versus observed population, payload/format verification, per-object scope and failed receipts; require contract review on wrong format/category/fiscal contents. Historical presence from a mislabeled file does not repair its advertised missing stream.
Outline delta: CORRECTS any uniform historical-food assumption in §10/§13; EXTENDS OL-A2-0276/0390/0398 with actual counterexamples.

### F3 — Schema variation, short rows and malformed records require explicit quarantine
Claim: The files span four materially different layouts; missing fields and parser uncertainty cannot become silent empty values or authoritative mappings.
Status: VERIFIED structural observations; PARTIALLY VERIFIED inferred historical positional semantics.
Observation type: measured experiment.
Evidence: `profiles/R*.json`, `profiles/field_types.json`, `source_contracts.json`; D004 published layouts and current anchors; v1–v7 retained revision history and current v8.
Retrieved: Same actual captures as F2; final v8 profile completed2026-10-14T19:58:52.870541+00:00. Model inspection clocks were not separately instrumented; receipts leave first-read null rather than borrowing a hash/metadata time.

Active CSVs have35 observed header fields. Current new and owner CSVs advertise38 fields but every row has36: the two risk tails are unavailable, not known blank. Values through the seat field align with the documented/current anchors. Current ownership phone/county columns exhibit a different semantic problem: the phone-labeled values are2–3 digit county-like values, while the county-labeled values are predominantly phone-length. Both fields are withheld rather than silently swapped. Recent XLSX archives have22 actual columns, including separate License ID, Application ID, Application Number and Transaction Code. Older files are headerless35/36-field CSV or35-field BIFF8 XLS; their positional map is explicitly inferred from layout and current anchors, with mailing/contact mapping withheld. Actual observed headers remain null for these files. `field_types.json` retains native Excel type distributions and number formats. All62,495 observed Excel date cells have zero non-midnight/fractional-date values, supporting date-only normalization for these captures; no timezone instant is inferred.

A bounded safe-export audit identified one shifted status-shaped value in quarantined R016 data. Its literal value is excluded from all safe per-file categories; previous diagnostic summaries are restricted dependencies. The first strict parser failed. Diagnostic parsing identified8 active rows rejected by strict CSV reading: R005:4244 and R006:1688–1692,3872,3967. All are excluded from analytical joins. Three R016 rows also fail strict parsing, one with unexpected width; R016 is already nonfood. Sixteen historical rows have invalid license strings. These are overlapping flags, not additive exclusions:118,390 historical rows minus the exclusion union12,871 leaves105,519 usable mapped food records. Eight active rows leave69,904 usable analytical rows. Counts that describe the raw source frame retain69,912 and are labeled accordingly. No malformed row has authoritative entity mapping or event treatment. Missing site components receive unique unlinked sentinels and never form a shared empty-address site.

Limitations / counterevidence: Headerless mappings are conditional evidence, not publisher-confirmed schemas. Strict failure does not establish a corrupt entire file. A proposed parser may recover some rows later with justified evidence, but this packet excludes them. Workbook formulas were inspected as data, never executed. Transformation revisions fix analysis errors; they do not revise originals.
Implication for the spec: REQ-FLIFE-0003 proposes version/row quarantine and comparability checks. F2 must settle selected source contracts before implementation; no inference from missing risk/contact columns.
Outline delta: EXTENDS §13.3/§26.3 and OL-A2-0037/0272/0390 with observed failure fixtures.

### F4 — Active stock is a source-defined licensing frame, not a count of operating restaurants
Claim: The active-titled objects contain69,912 rows,69,891 distinct full native license keys and21 duplicate-key groups, with category and status mixtures that prevent a simple operating-business denominator.
Status: VERIFIED source counts; UNVERIFIED physical/legal operating population.
Observation type: measured experiment; documented statement for code meanings.
Evidence: R001–R007, `profiles/summary.json`, native duplicate/prefix fixtures; D004 status and rank definitions.
Retrieved: F2 initial interval.

There are no exact full-row duplicates. Permanent2010 seating/non-seating accounts for54,428 rows (47,574 SEAT;6,854 NOST). Other observed ranks include11,732 MFDV,1,811 CATR,682 VEND,622 HTDG,606 TEMP,23 PARK,5 TANN,2 TLIC and1 TECK. These counts are source category facts, not purchasing units. Status pairs include63,985 primary20/secondary20,4,918 primary45/secondary20, plus undocumented secondary18/45 and blanks. D004 identifies primary20 Current,45 Delinquent,46 Voluntary Relinquishment and secondary10 Inactive/20 Active. Thus the file title, primary legal status, secondary status and physical operation must remain separate. Undocumented secondary codes are unresolved, not invented labels or silently discarded rows.

Native current keys preserve `(License Type Code, full License Number)` including prefixes. Removing prefixes creates two ambiguous active bridges; actual NOS and SEA keys share a typed numeric suffix.21 native duplicate groups have differing record content and must not be first-row overwritten. Shared physical-address tuples can host multiple license numbers; they do not prove one enterprise, venue, purchasing unit or tenancy. No native term identifier was found; expiry is a date, not a unique term or renewal event. Current files lack an explicit holder identifier; names remain restricted comparisons, not identity keys.

Limitations / counterevidence: The count is a file frame with8 quarantined rows. Missing/inactive/unlicensed and other-authority populations are not represented. Current-source duplicate rows and source-defined site associations are unresolved relationships, not proven duplicate businesses. Prefix/rank changes may reflect category changes, separate licenses or historical policy; no automatic merge is admitted.
Implication for the spec: REQ-FLIFE-0001/0002 preserve native key scope and category/status truthfulness. F1/F2/F4 must retain unresolved holder/site/term relationships.
Outline delta: CONFIRMS distinct active stock role in §10.1; CORRECTS any active=row=operating establishment assumption, OL-A2-0394/0400.

### F5 — Initial-license and ownership activity are separate administrative streams
Claim: Current new files contain1,850 initial-license transactions and ownership files1,641 owner-approval transactions; neither establishes a physical business opening.
Status: VERIFIED administrative row/type counts; UNVERIFIED opening/business/buyer meaning.
Observation type: measured experiment; documented statement.
Evidence: R008/R011 and D003 fiscal cumulative approved-application description; current/native-join/temporal fields in summary and actual fixtures.
Retrieved: R008/R011 in initial F2 interval.

D003 describes the new file as fiscal-year cumulative approved license applications. That wording is stronger than the “New Restaurant Establishments” link title as a source-contract definition. Actual current approval dates span2026-07-01–2026-10-13. R008 has1,850 distinct application numbers and full native license keys; types are initial or plan-review-plus-initial combinations, with no explicit renewal-labeled row. R011 has1,641 distinct applications but1,631 native license keys, with10 repeated-license groups; all types say Approve Change Owner Request. Two exact native keys occur in both streams, with one recorded initial-before-owner order and one owner-before-initial order. Administrative order must not be forced into a single opening lifecycle.

Using exact native current keys,1,797 initial rows match the active files and53 do not;1,623 ownership rows match and18 do not. A suffix bridge would produce the same presence counts here, but full-key joins are necessary to avoid comparing the wrong NOS/SEA row in holder/site differences. Forty-eight of53 unmatched initial rows have approval dates labeled Oct12–13, while the active objects’ metadata are dated Oct12; the remaining five approval dates are earlier. Date-only October12 approvals cannot be ordered within that day against the metadata timestamp. Fifteen of18 unmatched owner rows are Oct12–13. This is consistent with different snapshot ages but is not proof of delay cause or exact publication timing. Existing license presence does not establish that an ownership change has propagated into the stock.114 current initial rows have inspection dates before their approval; inspection is not silently recast as opening.

Limitations / counterevidence: “No renewal-labeled rows” describes this extracted frame; it does not prove complete renewal exclusion by system policy, genuine novelty, physical opening or beneficial ownership. Current source titles provide no buyer action deadline. A no-food bar newly entering DBPR jurisdiction illustrates a documentary alternative to business formation, but was not verified as a particular source case here.
Implication for the spec: Keep transaction, license, business, physical site and commercial case distinct. C2 must establish any earlier plan-review signal; D1/B2/I3 must establish a buyer task and timing.
Outline delta: EXTENDS §10 and OL-A2-0395/0396; preserves OL-A2-0255 as C2 work.

### F6 — Expanded history changes novelty screens but cannot establish first-ever identity
Claim: Recorded prior administrative site associations materially increase with older captured history, while cross-format license matching remains candidate correspondence.
Status: PARTIALLY VERIFIED — descriptive matches under explicit mappings, not legal/physical identity.
Observation type: measured experiment.
Evidence: Historical profiles, `historical_key_tests`, `history_sensitivity`, `historical_bridge_ambiguity`, actual hashed fixtures.
Retrieved: Both F2 intervals; calculations v8.

The license-bridge history includes105,519 usable mapped food rows after overlapping exclusions. The separate site-history frame retains105,534 validly parsed food rows, including15 with invalid/missing license strings; two lack site components and remain unlinkable. Adding those15 rows changes no reported current permanent-site association in any stratum (statewide152, Orange29, Hillsborough6, Dade18).69,545 of118,390 raw history rows have no License ID or Application ID field in their format. In the48,831 usable recent rows with populated numeric IDs,34,219 License ID groups include18 groups associated with more than one typed numeric license bridge;2,742 bridges have multiple License IDs and91 have multiple rank labels. Application Number and Application ID map one-to-one in this bounded recent subset (44,067 groups), while4,764 repeated Application ID rows remain.215 `(Application ID, Transaction Code)` groups have more than one recorded date. These are same-code date conflicts, not proof of215 distinct legal events or stages; reapproval, correction and duplication meanings remain unresolved. D004 calls License ID owner-specific within its inspection layout. A same-named field in the22-column archives does not establish a shared namespace or globally stable holder identity. The actual archive multiplicities remain separate empirical evidence and require further interpretation.

No current initial record has a prior typed numeric license bridge in the captured usable food history.1,148 current owner records do;1,114 have at least one rank-compatible historical row,63 have at least one conflicting/unknown rank, and34 have only conflicting/unknown ranks. These are overlapping diagnostics. Every historical bridge remains a candidate relation, not an established prior legal license. Raw full identifiers and rank distinctions remain available for review.

Among773 permanent initial-license records, prior exact site-tuple association rises93→152 from the recent two-year screen to the expanded archive screen; concatenating address lines yields154.621 have no such exact tuple in captured history. The observed association is prior *administrative* site presence: historical request/verification rows may participate, so earlier physical operation or turnover remains a hypothesis. Prior-associated and unassociated segments both remain potential commercially useful new-business cases. A newly formed restaurant can open at a previously used site. Absence from this bounded and gapped history is not first-ever novelty. The range[0,773] is only an identification bound on true openings among these773 records without truth labels; it is not a confidence interval or bound on all Florida openings. The tighter[0,621] would describe only the retained no-association subset and must never replace the broader estimand.

Limitations / counterevidence: The expanded archive still has missing advertised ownership/new populations, mixed stages, invalid keys, fiscal spillover and no complete old active-stock census. There is no complete closure/reopening/renewal history, persistence guarantee or legal entity resolution. Exact text tuples can miss formatting changes or collapse parallel tenants despite preserving unit lines; concatenation sensitivity proves this dependence. No estimated false-positive rate is warranted without representative adjudicated labels.
Implication for the spec: Preserve source presence/history scope and ambiguity; require corroboration for stronger claims. The expanded window is adequate to falsify treating a current initial-license row as proof of no prior recorded administrative site association, and to show material history sensitivity. It is inadequate for a first-ever/new-operation guarantee; corrected/unlisted history or external adjudication may materially change counts.
Outline delta: EXTENDS OL-A2-0398; CORRECTS any silent conversion from historical absence to genuine new activity in §10/§14.

### F7 — Territory counts are source candidate denominators, not commercial case yield
Claim: Candidate permanent-establishment counts can be reproduced for three purposive counties and statewide, but unique commercial case counts remain unknown.
Status: VERIFIED source arithmetic; UNVERIFIED commercial yield.
Observation type: measured experiment; proposed design for task/category choice.
Evidence: `sample_charter.json` plus A2 estimand correction, `territories` and `history_sensitivity` in summary.
Retrieved: F2 captures; v8 profiles.

| Territory | Active all / permanent rows | Current initial all − category exclusions = eligible | Eligible native licenses / exact tuples | Prior tuple two-year → expanded | No prior exact tuple | Owner eligible transactions / native licenses |
|---|---:|---:|---:|---:|---:|---:|
| Statewide | 69,912 / 54,428 | 1850 − 1077 = 773 | 773 / 726 | 93 → 152 | 621 | 1457 / 1447 |
| Orange | 6,422 / 4,895 | 174 − 95 = 79 | 79 / 60 | 23 → 29 | 50 | 158 / 157 |
| Hillsborough | 4,740 / 3,353 | 145 − 112 = 33 | 33 / 32 | 3 → 6 | 27 | 105 / 104 |
| Dade | 9,544 / 7,139 | 266 − 165 = 101 | 101 / 100 | 11 → 18 | 83 | 186 / 183 |

There are zero parser-quarantined current initial/owner rows and zero explicit renewal-labeled eligible rows in each stratum. Eligible initial application keys are unique, so the duplicate-application subtraction is zero. Owner categories excluded statewide184 of1,641 rows;1457 eligible transactions reduce to1447 distinct native licenses, with1405 exact site tuples. These are alternatives for denominators, not validated unique sales cases. Initial and ownership totals must not be added without case/entity resolution and the observed cross-stream overlaps. Historical candidate bridges are shown separately, never used as automatic ownership exclusion. Unmatched active rows remain retained, including19 permanent initial and17 permanent owner rows statewide. All category counts and exclusion denominators are available in the machine-readable profile.

Limitations / counterevidence: This is a fiscal cumulative/backfill cohort at one capture, not weekly flow or future yield. Active counts include malformed rows/status mixtures and are not an operating-market denominator. Source-titled geography uses exact county codes; these three counties are not a probability sample, and no buyer fit or category universe is inferred for excluded mobile/catering/vending programs. Source documents and row labels do not measure demand, buyer contactability or willingness to pay.
Implication for the spec: B2/D1/E4 can use these as transparent source-candidate denominators, subject to mapping/history uncertainty; candidate territory selection and useful-case definitions remain Q3 work.
Outline delta: EXTENDS §1/§10/§14 and OL-A2-0460; no market-selection gate passed.

### F8 — A baseline supports bounded facts, not publication lag or an observed weekly promise
Claim: One actual current capture interval establishes the present source view; exact publication/first appearance and observed cadence remain unknown.
Status: VERIFIED capture clocks; UNVERIFIED observed cadence/lag/headroom.
Observation type: documented statement; observed operation.
Evidence: Original request/header receipts, `source_contracts.json`, B3 accepted instruments; D002 weekly-refresh statement with maintenance caveat.
Retrieved: F2 intervals; documentary D00219:22:38Z.

D002 explicitly says designated download data are refreshed weekly, subject to maintenance. D003 routes these exact files through that disclaimer, supporting a documentary applicability inference. That evidence is retained; it is not measured weekly compliance for every file or a transferable DBPR-wide cadence. Current active Last-Modified values are Oct12 around10:48GMT; current new/owner values are Oct14 around10:47GMT. Some archive metadata are later than their named fiscal period. Last-Modified is preserved as source-object metadata only. No body run-date field was observed. There are zero observed publisher transitions and no independent repeated source cycles. Collection completion, capture-write upper bound, hash computation, transformation interval and uninstrumented first-model-read nulls remain separate in the receipts.

Two active rows (R003:790 and5746) report inspection date12/07/2026, after collection on10/14/2026. They remain anomalies, not silently reformatted dates. The fiscal approval range does not establish when the records were publicly available or what the collector could have known earlier. There is no previous complete comparable absence, no episode bracket, no first-ever/public-anywhere clock and no actual delivery or buyer action clock.

Limitations / counterevidence: One snapshot cannot identify revision rates, omissions, rollover behavior, publication lag, late discoveries, usable weekly cases or review cost. Source dates and headers do not repair this. No wait or schedule was invented to label repeated observations.
Implication for the spec: Use B3 exact-resource unknown/scout→conditional P2 route if later authorized. Record comparable hashes/versions/completeness, actual gaps, source-specific cycle evidence, frozen as-of cases and duration units. Two complete comparable captures can support a narrowly described transition;42/56-day cards are proposed horizons, not a minimum delay for publishing this baseline. Keep discovery, delivery and buyer action headroom distinct. REQ-FLIFE-0004 proposes clock separation; all runtime/public promises remain unpassed.
Outline delta: CONFIRMS §13 warning and OL-A2-0030/0256; preserves actual weekly documentary evidence without upgrading it to performance.

### F9 — Florida remains provisional; the strongest commercial countercase is still open
Claim: This probe shows a possible administrative-activity input, not an economically defensible new-opening product or a preferred starting market.
Status: PARTIALLY VERIFIED source feasibility; UNVERIFIED demand/economics/comparative rank.
Observation type: measured experiment plus explicitly proposed interpretation.
Evidence: F1–F8; resource account; accepted A3/B2/B3 comparison and all19 original obligation routes.
Retrieved: Current C1 work only.

A defensible narrow option is an experimental supplier qualification workflow that explicitly displays recent initial-license or ownership administrative activity with source scope and uncertain identity. Another is source/record-change research without any opening label. The strongest countercase is that free public files are already accessible, administrative approvals may arrive after equipment/vendor decisions, mixed populations create review costs, and little buyer value may remain after correction and competition. Earlier plan-review or different jurisdictions/markets may dominate, but C2 and other branch work are needed; this unit cannot rank them using missing evidence. One-time acquisition was cheap in source fees, yet unmeasured review/maintenance/customer costs dominate any economics claim.

The source facts justify continuing comparison with explicit restrictions; they do not justify implementation, an automated contact funnel, delivery schedule or public promise. Stop/narrow stronger opening/first-ever claims now; keep the administrative branch provisional pending buyer evidence and source-contract repair. No founder exception or blanket new research approval was needed for these admitted ordinary public reads.

Limitations / counterevidence: No customer interviews, paid offer, conversion/retention, competitor matched-task trial, keyword measurement, legal opinion, production collection, restoration rehearsal, source correction sequence, other-authority linkage or physical-opening validation was performed. Existing original Chicago observations remain unreproduced by these new Florida bytes. Field failures are not commercial infeasibility findings.
Implication for the spec: Q3 scope, Q4 consequential design and Q5 ratification remain pending. Eight deep alternatives and materiality questions persist. Source order does not select Florida.
Outline delta: CONFIRMS OL-A2-0192/0204/0423/0460 and separates the newly evidenced C1 leg from all unperformed legs of0286.

## Component-level evidence classification

This map supplies A4's independent **category / record_origin** pair for F1–F9. It does not replace each finding's verification status or Observation type. `actual_source_record` refers to retained tabular records; `no_record` covers documentary notices, transport operations, rights judgments, proposals and absent customer evidence without an underlying dataset/event/customer record for that component. `supplied_research_inventory` identifies accepted upstream research/design material. No factual component relies on a synthetic source observation. Count observations remain conditional on the declared capture/parser/filter rules; their business and legal interpretation is classified separately.

Locators below are relative to `C1_artifacts/`; `summary#` means `profiles/summary.json#`, and D002–D006 mean the exact `documents/D00n.text` plus corresponding original capture receipt. The complete component IDs, exact locators, inference premises/rules, proposal dependencies and unresolved owners/evidence are in [finding_evidence_map.json](C1_artifacts/finding_evidence_map.json). Its annotation time is not a new source observation.

| Finding | Independent category / record_origin by component | Exact evidence and bounded claim scope |
|---|---|---|
| F1 | Notices: documented / no_record; R2 judgment: inferred / no_record; actual transport: observed / no_record; downstream rights: unresolved / no_record. | D002/D003/D006; rights_admission.json#/basis and /dimensions; A1/A2; manifests/D001–D002 and R001–R029. Scope: exact internal acts; no customer/contact grant. |
| F2 | Catalog labels: advertised / no_record; tabular payloads/counts: observed / actual_source_record; R029 failure: observed / no_record; completeness/code2023: unresolved / actual_source_record. | D003.links.json; profiles/R001–R028.json; summary#/history_resource_semantics; manifests/R029.json and source_contracts#/contracts/28. Scope: captured objects only; failed HTML has no dataset record. |
| F3 | Structure/types: observed / actual_source_record; publisher layout: documented / no_record; positional/mismatch interpretation: inferred / actual_source_record; product quarantine: proposed / no_record. | profiles/R*.json, field_types.json; D004; R011#/field_profiles; R015/R018#/mapping_notes; requirements_proposed#/rows/2. Scope: conditional mappings, not authoritative universal schema. |
| F4 | Frame/key/status counts: observed / actual_source_record; code definitions: documented / no_record; identity limits: inferred / actual_source_record; operating/holder/site truth: unresolved / actual_source_record. | R001–R007; summary#/active_rows, /active_license_keys, /active_type_rank, /active_status_pairs, /active_bridge_collision_examples; D004. Scope: source licensing frame, not operating businesses. |
| F5 | Catalog description: documented / no_record; transaction/date/native-join facts: observed / actual_source_record; snapshot-age explanation: inferred / actual_source_record; opening/buyer meaning: unresolved / actual_source_record. | D003; R008/R011; summary#/current, /current_cross_stream, /native_vs_bridge_active_join, /temporal_anomalies. Scope: administrative rows; age consistency does not prove publication lag. |
| F6 | Historical key/tuple counts: observed / actual_source_record; inspection-layout definition: documented / no_record; bridge/site interpretation: inferred / actual_source_record; first-ever/physical novelty: unresolved / actual_source_record. | D004; summary#/historical_key_tests, /historical_bridge_ambiguity, /history_frame_separation, /invalid_license_site_sensitivity, /history_sensitivity; fixtures.json. Scope: captured administrative association, not prior operation or business continuity. |
| F7 | Territory denominators: observed / actual_source_record; task/stratum choice: proposed / no_record; commercial yield/demand: unresolved / no_record. | summary#/territories and /history_sensitivity; sample_charter.json; A2#/estimand_correction; observation_reconciliation.json. Scope: chosen source candidates; no measured buyer records. |
| F8 | Weekly wording: documented / no_record; collection/HTTP clocks: observed / no_record; source date anomalies: observed / actual_source_record; disclaimer applicability: inferred / no_record; lag/headroom: unresolved / no_record; future B3 design: proposed / supplied_research_inventory. | D002/D003; manifests/R*.json; summary#/temporal_anomalies, /prospective_cycles; field_types.json; source_contracts#/cadence; input_manifest.json. Scope: documentary expectation and one actual baseline, not measured weekly performance. |
| F9 | Bounded source feasibility: inferred / actual_source_record; upstream comparison duties: documented / supplied_research_inventory; branch options: proposed / no_record; demand/differentiation/economics: unresolved / no_record. | summary.json; source_contracts.json; resource_account.json; input_manifest.json; obligation_routing.json; observation_reconciliation.json. Scope: provisional source option; commercial countercase remains a hypothesis. |


## Native identity and failure fixtures

`fixtures.json` contains actual record locators, native IDs, exact raw hashes, selection rationale and required abstentions. It includes unmatched current/active rows, prior administrative site/different-license relations, native duplicate licenses, NOS/SEA collisions, License ID changes across ownership, shared sites, same-application/same-code date conflicts and current stream overlap. They are counterexamples selected for logical failure modes, not a measured truth sample. No source observation is synthetic. Unobserved closure/reopening, genuine renewal false positive, rollover/truncation across versions, publisher correction and delivery cases are explicitly routed to later C2/F/I work; synthetic test cases may later test code but cannot become source evidence.

## Obligation and observation reconciliation

`obligation_routing.json` embeds all19 original A2 objects verbatim and supplies a separate C1 evidence leg, remaining compound legs/owners, timing gate and landing. No original obligation is globally closed. Plan-review0255 stays C2; latency0256 stays B3/C/I;0037 still requires implementation acceptance;0192/0204 retain deep alternative/contrasting-source work;0286 changes only the bounded C1 profile leg;0423 still requires comparator/buyer work. Original evidence-class limits in0275/0276 are preserved.

`observation_reconciliation.json` preserves all9 existing empirical rows with status open, original owner/readout/evidence/blocked claims and C1 contribution. OBS-A1-03 now has this actual source leg but unresolved source/rights/history work and all other sources remain; OBS-A1-04 has no repeated-cycle conclusion. Buyer, runtime, reuse economics, original-chat/sample lineage, backup and corporate-specific obligations are not discharged. No duplicate general observation row was created.

## Spec requirements emitted

Four proposed product requirements use the reserved range:0001 preserves native identifiers and unresolved cross-format links;0002 preserves administrative event/category truthfulness;0003 quarantines incomparable/mismapped versions before lifecycle emission;0004 separates clocks and unknown timing. See `requirements_proposed.json` and native `requirement_map_proposals.csv` for exact text, outline links, evidence and decision dependencies. They are proposals, not ratification. Native layers remain engineered, fixture-verified, staging-verified, live-executed, public and human-completed. **All product acceptance layers are unpassed.** Author source-profile checks verify research calculations only. Research retention, review, acquisition and measurement duties are not relabeled product requirements.

## Open questions

- Which corrected historical files repair FY2021–22 initial/ownership and FY2016–17 owner gaps, and what other archives exist? C2/F2/B3 consume; ordinary further research needs exact admission, publisher outreach would require separate authorization.
- What do undocumented secondary codes18/45, changing License IDs/ranks, repeated same-code dates, and current phone/county layout mean? F2/F4 source-contract owners; stronger labels and joins stay blocked.
- Can a selected current/historical native correspondence be verified beyond candidate rank-compatible bridges, including holder, term, unit and site continuity? F4/F5; no name-as-ID substitution.
- What is exact-resource actual update/first-appearance/lag behavior through fiscal rollover and correction? B3/C/I3; no cadence or headroom claim before repeated evidence.
- Are initial/owner events timely and useful for an identified buyer task compared with free files, earlier plan review and alternative markets? B2/D/E/I3 and separately authorized field work; no commercial case yield yet.
- What customer excerpt/contact/redistribution and longer retention uses are actually admitted? B1/F1/H2 before those acts; existing internal R2 route is not blanket product permission.

## Acceptance checks and resource use

All four must-answer questions are answered by bounded evidence with explicit residuals: actual populations/files in F2/F4/F5; native relations in F4/F6; territory/category denominators in F7; timing/fiscal/access/contact constraints in F1/F3/F8. Successful profiling claims rest on original bytes, hashes and per-file results. All19 original obligations and9 open empirical duties are preserved. Fresh independent source/profile acceptance remains root-owned and pending; the helper is an advisory audit, not that acceptance.

There were35 instrumented curl attempts (6 documentary including one DNS failure/retry;29 data, no data retries),28 profiled data payloads and one HTML false-positive response. Retained data body bytes: 52,366,920; total retained response body bytes: 53,306,004. Source fees charged were$0 under the designated free route. Model/network/compute/storage bills, active labor minutes, reviewer minutes and true marginal operating cost are unknown; wall elapsed time is separately reported and is not labor. Exact per-request durations and raw copy counts/retention ownership are in `resource_account.json`. Missing legacy XLS support required one isolated pinned xlrd2.0.2 installation; reader/version/tree hashes and provenance limits are in `environment.json`. No source workbook was edited.

The initial strict-reader failure and successive mapping/key repairs are preserved in revision history and `review_findings.json`. Superseded mass record derivatives were removed as unnecessary; raw originals and aggregate replay remain. Independent replay instructions, frozen candidate/raw manifests, actual check receipts and review entry are in `C1_artifacts/README.md`. Local hashes/Git do not establish independent backup; OBS-A1-06 remains open.
