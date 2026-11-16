# C6_seattle_austin_permits — Seattle and Austin permitting source comparison
Stream: source_feasibility
Researched: 2026-10-14 UTC
Author: /root/c6_seattle_austin
Ledger rows covered: C6
Confidence overall: medium — high confidence in retained bounded source facts; customer rights, historical public timing, project truth and commercial value remain unresolved.
Inputs: C6 bounded brief and coordinator_input_manifest.json; accepted A3, A4, B1, B2, B3; strategy §§8/9/10/13/14/17; C3 F3–F7, C4 F1–F5, C5 F2–F8/F11 and coordinator/reviewer addenda; CONVENTIONS.md; register README; current DECISIONS.md; original twelve A2 obligations.
Allocated requirements: REQ-SEAAUS-0001..0199; 0001..0009 emitted, unused IDs reserved.

Both regimes support actual, narrowly admitted administrative research. Seattle exposes current applications and permit review summaries, but its separate detailed review table has a materially older horizon. Austin's issued construction table has real earlier-stage companions: building plan-review cases and site-plan cases. None supplies a complete, historically observable project lifecycle. Native links, repeated estimates, differing classes and rights conditions materially change the comparison. This note does not select an entry market or establish a paid advantage.

## Scope, method and evidence boundary

The purpose is commercially motivated research into construction, contractor activity and normalized-data jobs. Named actors are the author, independent reviewer `/root/c6_review`, and coordinator `/root`. The prospective admissions are `C6_artifacts/source/admission_v1.json`, `admission_amendment_1a.json`, `followup_plan_v1.json` and `final_frames_plan.json`. These exact field/actor/act lists control; neither “internal use” nor a public-domain badge creates a noncommercial exemption or blanket downstream permission.

Only public anonymous supported metadata/document/API reads were used. No account, contact, purchase, consequential form agreement, plans request, publication or production implementation occurred. Names, parties, addresses, coordinates, narratives and contact fields were excluded from record projections. Seattle development-site values were admitted only for private equality/count checks; no literals or derived site tokens are exported. Contractor role categories are not party identities. Actual contractor/company identity, performance, contactability, site-to-person joins and customer redistribution remain outside this admission, with their remaining evidence routed below; no commercial claim relies on them.

All original response bytes, full receipt headers and cached metadata examples remain in private 0700 directories/0600 files. Safe schema/receipt projections are separate. Incidental search snippets were excluded. A metadata diagnostic exposed a publisher team-account contact while inspecting dataset ownership; `source/handling_scope.json` records the exact limited occurrence. No assertion of zero whole-session exposure is made. Full response receipts distinguish request start, body-read completion and capture write. First semantic inspection was not separately instrumented; native source-register retrieved_at cells remain blank where exact semantic inspection is unknown; transport clocks remain in receipt references and limitations. Profiles are current snapshots acquired during one episode, not independent observations across update cycles.

The immutable source-first packages were v1 (173 identities), v2 (275) and v3 (306; SHA256 `345947d5b129ff3969d9c31932ab3de3e680eceeab72f11494c1ff03b7967339`). They excluded author code, analytic output, note and WIP. The reviewer froze its independent interpretation/code/results at 23:35:53.797841Z in `C6_artifacts/independent_review/source_first_freeze.json` before candidate code review. Root's separate implementations followed disclosed reviewer headlines; they are additional implementations, not blind discoveries or independent publishers. Root's documentary cards and companion are explicitly researcher summaries, not original HTTP captures.

The initial plan fixed September 2026 and September 2016 event-month windows, exact selected fields, count checks, page limits and native ordering. Historical cohorts are records currently carrying old dates. Supplemental parent/fee/review selections were declared before their queries. No frame is a random sample of market opportunities. Full queried-month censuses, purposive relationship selections and global aggregate queries retain separate denominators.

| Frame | Population and selection | Observed rows | Completeness of declared query |
|---|---|---:|---|
| S26A | Seattle applied September 2026 | 502 | Count exhausted |
| S26I / S16I | Seattle issued September 2026 / 2016 | 507 / 755 | Count exhausted |
| SIV | Entire current Issued-and-New view | 2,118 | Count exhausted |
| A26I / A16I | Austin issued September 2026 / 2016 | 5,130 / 5,743 | Count exhausted |
| APR26 / APR16 | Austin PR applied September 2026 / 2016 | 771 / 1,076 | Count and object-ID census exhausted |
| ASP26 / ASP16 | Austin site-plan applications September 2026 / 2016 | 39 / 46 | Count exhausted |
| SLINK | First 100 parent-bearing Seattle permits in declared order | 100 | Deliberately partial |
| SPARENT | First 30 distinct lexical parent references from SLINK | 30 | All 30 selected parents found |
| SFEE / SREV | Fees / detailed reviews for 18 selected current nonresidential permits, first two native permits per status | 149 / 0 | Exact linked query exhausted |
| APARENT / ASIB | PR parents / issued siblings and children of 20 selected commercial BPs with parent references | 16 / 35 | Exact linked query exhausted |
| SREVL | Latest 100 detailed-review rows by application date, permit and native row order | 100 | Deliberately partial; 12 permits |

Count-before equals count-after and unique native row keys do not establish snapshot isolation. Socrata requested native `:id` ordering; displayed opaque IDs are not lexically ordered strings. ArcGIS used OBJECTID order, 1,000-record pages and an exact ID census. Record caps were 10,000 per supplement, 10,000 Seattle/20,000 Austin initial frames; no full-query frame exceeded its cap. The final four aggregate queries are counts/date extrema, not additional row samples.

## Findings

<a id="f1"></a>
### F1 — Seattle admission is purpose and field specific
Claim: The retained current Seattle policy supports this bounded assessment only after reconciling its commercial individual-list restriction with the exact nonidentifying projection.
Status: PARTIALLY VERIFIED
Observation type: documented statement; observed operation
Evidence: `source/seattle_data_policy.text` and private original SHA256 `f33a02da0e8aa1b4ab91b2caa1ca10cd086450f86afba70ea0cc4213332b1e8a`; current [Seattle Data Policy](https://data.seattle.gov/stories/s/Data-Policy/6ukr-wvup/), [RCW 42.56.070](https://app.leg.wa.gov/RCW/default.aspx?cite=42.56.070), 2016 Open Data Policy PDF, current terms/privacy; admission v1 and exact root/reviewer dispositions.
Retrieved: Current policy body read 2026-10-14T23:17:12.295251Z; statute 23:14:47.110968Z; other clocks retained per receipt.
Limitations / counterevidence: The current restriction includes data readily sorted, filtered or configured into lists of individuals, not just a preexisting named list. The older policy's economic/research goals and dataset Public Domain metadata do not supersede it. RCW's agency-disclosure rule is not universal reuse permission. No individual sorting, personal enrichment, contact or identifying joins are admitted; administrative locators are not dereferenced to people. Root's later policy-browser request was denied by an administrative verification control; it reviewed our independently planned, earlier retained capture without a workaround. This is a bounded research judgment, not legal certainty or customer-serving approval.
Implication for the spec: F1/B1 must disposition each proposed downstream field, actor, purpose and act; no blanket Washington exclusion and no automatic admission. REQ-SEAAUS-0001.
Outline delta: EXTENDS OL-A2-0370 — actual current purpose/field assessment replaces a generic Washington warning.

<a id="f2"></a>
### F2 — Austin's dataset invitation and website terms both matter
Claim: Austin's particular data-resource invitation supports narrow factual administrative analysis under preserved conditions, while general site restrictions and later-use questions remain material.
Status: PARTIALLY VERIFIED
Observation type: documented statement; observed operation
Evidence: [Open Data Terms](https://data.austintexas.gov/stories/s/ranj-cccq), `source/austin_terms_substantive_0.txt`; [Legal Notice](https://www.austintexas.gov/legal-notice), `source/austin_legal.text`; current privacy notice and linked substantive English JSON; admission 1A; processing/followup history files.
Retrieved: Terms body 2026-10-14T23:14:47.835145Z; legal notice 23:19:59.148972Z; exact additional receipts retained.
Limitations / counterevidence: Portal terms describe free public-domain reuse while prohibiting reidentification and contact with represented individuals; breach duties remain material. The general website notice contains replication, modification and personal-use language. The resource-specific route supports unmodified private captures and original factual summaries, not a personal-use exemption, website replica, modified republication, resale, embeddings or customer API. Credit City of Austin and the responsible department. Local city data are not automatically federal government works. The general notice was discovered after initial issued acquisition; 1A and reviewer/root concurrence are subsequent, not backdated. A diagnostic during the declared processing hold is an admitted process error; the authorized rerun and bounded clocks are preserved. The nine-frame supplement had an author prospective assessment before acquisition, with later root/reviewer concurrence; root's hold arrived after acquisition began. Final frames waited for both reviews. No retroactive concurrence is claimed.
Implication for the spec: Preserve the exact route, conditions and chronology; F1 must separately resolve serving and outreach. A successful public query is not sufficient evidence of every commercial act. REQ-SEAAUS-0001/0008.
Outline delta: EXTENDS OL-A2-0405/0272 — source availability and use scope are distinct.

<a id="f3"></a>
### F3 — Seattle's issued view is a narrower same-lineage population
Claim: Seattle's main construction dataset contains current applications and history; its named issued view currently filters Issued AND New and provides no independent corroboration.
Status: VERIFIED
Observation type: observed operation; documented statement
Evidence: [76t5-zqzr metadata](https://data.seattle.gov/api/views/76t5-zqzr.json), [8tqq-u7ib metadata](https://data.seattle.gov/api/views/8tqq-u7ib.json), schemas, S26A/S26I/S16I/SIV originals; `analysis_v5/profiles.json` and `contrasts.json`.
Retrieved: Main metadata 2026-10-14T23:14:35.069946Z, issued metadata 23:16:16.003442Z; query-specific clocks in source receipts.
Limitations / counterevidence: The view's generic description suggests all issued/in-progress records, but its actual predicate restricts current status and type. Shared table 20571439/publication group 14312577/modifying view 76t5 establish lineage. All 2,118 view rows satisfy the exact predicate; its 106-record overlap with S26I equals that month's eligible predicate subset. S26A has 121 Non-Residential rows and 95 nonresidential rows without issue dates; all-class rows without issue dates total 352. These are administrative candidates, not unique actionable projects. S26I is 104 nonresidential/403 residential; S16I includes historical expired/cancelled states. Old issue dates survive current status changes. Seattle active business-license history is a different source not investigated here; C8/B1/E1/E2 retain that compound question.
Implication for the spec: Retain domain, source/table/view, exact predicate, current population and history semantics. Never count this filtered view as an independent source. REQ-SEAAUS-0002.
Outline delta: CORRECTS OL-A2-0404/0384 — the observed issued view is narrower than its label.

<a id="f4"></a>
### F4 — Austin has distinct earlier-stage sources
Claim: Austin's issued construction source does not cover complete pending applications, but actual PR and site-plan samples establish separately available earlier administrative stages.
Status: PARTIALLY VERIFIED
Observation type: observed operation; documented statement
Evidence: [3syk-w9eu](https://data.austintexas.gov/api/views/3syk-w9eu.json), [official Plan Review Cases layer 9](https://maps.austintexas.gov/gis/rest/Shared/Permits/MapServer/9?f=pjson), official PropertyProfile connection in `source/austin_pr_lineage.json`; site map mz62-7gp7, underlying [2u4n-hmgw](https://datahub.austintexas.gov/api/views/2u4n-hmgw.json), authoritative ArcGIS item ac5451ccd8e84fb9b70aa938a6a101a2; APR/ASP frames and profiles.
Retrieved: Issued metadata 2026-10-14T23:14:47.462776Z; PR 23:15:33.568045Z; site table 23:16:16.388182Z; supplement body reads 23:24:54–23:25:17Z.
Limitations / counterevidence: A26I has 1,366 Commercial and 3,764 Residential records across 993 BP, 1,634 EP, 1,097 MP, 1,296 PP and 110 DS. APR26 has 771 cases, 244 without issued dates: statuses include In Review 72, In E-Review 8 and Awaiting Update variants, as well as Approved 516/Approved and Released 9. APR16 has 1,076 current Approved records; that does not prove all 2016 submissions survived. ASP26 has 39 cases, all lacking approval dates, with completeness-check and review states; ASP16 has 46 including expired and withdrawn cases. Site-plan applications include extensions, docks and land-use/site work; they are not all pending building permits. Shared AMANDA origins and map/table/service lineage are not independent corroboration. Site table 19907869/publication group 14649554 underlies the map. The official tracker documents active reviews from 2020 onward, while the underlying current table retains some older dates; different universes must remain separate. No source-wide pending completeness claim is made.
Implication for the spec: Model PR, site plan, building and trades as distinct stages and source populations. Preserve exact joins rather than flattening labels into a project funnel. REQ-SEAAUS-0002/0005.
Outline delta: EXTENDS OL-A2-0405 — issued-only limitation remains, while actual earlier-source evidence changes the alternatives comparison.

<a id="f5"></a>
### F5 — Seattle's detailed-review table has an old observed horizon
Claim: A recent metadata update does not establish current detailed-review coverage.
Status: VERIFIED
Observation type: measured experiment; documented statement
Evidence: tqk8-y2z5 metadata; SREV exact current-permit query; SREVL; SRUNI original aggregate; `analysis_v5/contrasts.json`; official construction timeline documentary card ROOT-C6-D01.
Retrieved: Review metadata 2026-10-14T23:16:15.333883Z; whole-source aggregate 23:29:44.695305Z.
Limitations / counterevidence: None of 18 selected current nonresidential permits matched. The entire review table reports 127,090 rows, latest application 2025-05-22, issue 2025-06-30 and reviewer finish 2025-06-26 despite a 2026 metadata update. The latest 100 application-ordered review rows cover 12 permits, applications 2025-04-17 through 2025-05-22, and all are Residential in this purposive selection. The official timeline page describes construction coverage back to 2018; that does not establish this table's current completeness. The cause of the observed gap is unknown. The main permit table has current review summary fields and is a separate source contract. Zero match is not evidence of no review or no project.
Implication for the spec: Gate current review-event use on a source-specific coverage test; retain zero match, denominator and horizon separately. F2/B3 own diagnosis before production or buyer headroom claims. REQ-SEAAUS-0002/0003.
Outline delta: CORRECTS OL-A2-0272/0384 — update metadata and source label cannot substitute for actual date coverage.

<a id="f6"></a>
### F6 — Deployment contracts and clocks require explicit validation
Claim: Actual system fields, types and paging work in these bounded queries, with material interpretation limits and a response-type exception.
Status: VERIFIED for bounded queries; UNVERIFIED for recurring ingestion
Observation type: observed operation; documented statement
Evidence: All selected response bodies and header receipts; [Socrata system fields](https://dev.socrata.com/docs/system-fields.html), current query-limit docs; ArcGIS layer capabilities and current feature-layer query documentation; `analysis_v5/validation.json`, `source_checks.json`, `contrasts.json`.
Retrieved: Per-request start/body/write clocks in 90 original body-version receipts; final aggregate read ended 2026-10-14T23:29:45.453347Z.
Limitations / counterevidence: Socrata `:id`, `:created_at`, `:updated_at` were explicitly requested and returned. Main Seattle records share a current October replacement-like clock even for old events; that alone does not prove a replacement or business change. SIV reorders advertised fields and advertises numeric `:id` while actual IDs are opaque text; named JSON alignment and explicit mismatch handling preserve the source. Text/string and row_identifier aliases are distinguished from this genuine mismatch. No lexical ordering claim is made for opaque IDs. Austin MapServer layer 9 exposes Query/Map/Data, record cap 10,000, pagination/statistics/order support, no archived historic moment, and CRS 102739/latest 2277; field domains are null and formal relationships empty. Actual count/ID/page equality was checked within small frames. Current feature-service documentation gives a one-million ID ceiling; it is not a load test or guarantee for this MapServer. Source extrema include Seattle 1900 dates and Austin 1921 applied/issued dates and 1900 completion: these are reported values, not authenticated retention bounds. All four aggregate date ranges are retained. Business date strings, epoch representation, portal update time, capture time, public availability and physical construction start are distinct.
Implication for the spec: Preserve deployed types, lexical values, limits, population predicates and clocks; use content changes for semantic events and partition large queries under tested deployment rules. REQ-SEAAUS-0003/0004.
Outline delta: CONFIRMS and EXTENDS OL-A2-0035/0036/0385 — actual bounded capabilities and exceptions supplement platform documentation.

<a id="f7"></a>
### F7 — Native links do not establish a universal project hierarchy
Claim: Native references support real administrative linkage but preserve missing endpoints, exceptional types and unresolved physical-project identity.
Status: VERIFIED
Observation type: measured experiment; documented statement
Evidence: Native-key schemas, APARENT/ASIB, SLINK/SPARENT, `analysis_v5/relations.json`, duplicate diagnostics and exact selection assertions; root companion's independently implemented main-frame check.
Retrieved: Supplemental query clocks in source receipts; final parent response captured after both final-plan reviews.
Limitations / counterevidence: Austin project_id is the permit's FolderRSN, not a universal physical-project ID. masterpermitnum is a parent reference, normally described BP→PR/trade→BP. The main two issued frames contain 1,095 observed permit-to-permit links including 22 exceptional BP→BP, DS→DS, EP→MP/PP and PP→EP combinations. The expanded captured union has 10,879 unique issued IDs, 1,863 PR IDs and 1,988 candidate parent edges across both endpoint populations; 5,048 nonempty parent references lack an endpoint in that bounded union. “Missing” means absent from captured sources, not invalid/cancelled. The exact selected 20 commercial BPs with parents map to all 16 queried PR parents. Seattle's expanded union has 1,768 unique permit numbers, 167 parent-bearing records, 114 linked parent edges and 53 missing parents; the selected 30-parent lookup found all 30. Fifty-two SLINK children point to those selected parents. A source edge does not prove phase identity, contractor work, successor identity or whole-project equivalence. Actual source statuses include Inactive Pending Revision; official revision guidance distinguishes some new applications from revisions, but suffix inference was not validated. All 155 duplicate native-key representation groups were retained; no differing semantic fields were observed. The deterministic first frame/page/row is only a comparison baseline, never called latest. The expanded union also preserves an exceptional PP→PR link: permit 2026-116251 PP (project_id 13767041) points to PR 2026-128131 PR (FolderRSN 13780697). That pair also has an observed issue-before-application date inconsistency; neither date nor edge is repaired.
Implication for the spec: Search admitted native namespaces, retain observed endpoint family and ambiguity, abstain on unresolved physical grouping. Unknown site equality remains null. F2/F3/F4 and D2/D3 must adjudicate physical cases before deduplication or procurement use. REQ-SEAAUS-0005.
Outline delta: EXTENDS OL-A2-0272/0405 — actual linkage challenges simplistic project and hierarchy assumptions.

<a id="f8"></a>
### F8 — Estimates, fees and duration fields are not interchangeable totals
Claim: Linked values can repeat and administrative duration components need not sum to a published total.
Status: VERIFIED
Observation type: measured experiment; documented statement
Evidence: Valuation/fee schema definitions, actual fixtures, APARENT/ASIB/SFEE, `analysis_v5/contrasts.json` and `fixtures.json`; root phase/revision documentary cards.
Retrieved: Source receipts and source-first v3; definitions captured before selected record interpretation.
Limitations / counterevidence: Three BPs 2026-030863/030864/030865 each report 10,067,000, also reported by PR 2024-106612. Austin's total_job_valuation describes a single BP including its trade values, excluding other BPs on the same project; source documentation does not establish that repeated BP/PR estimates may be summed. Nine selected BP/PR pairs share positive values, including nominal 1 values; “positive” alone is not useful project size. Seattle has ten equal positive estimates among 114 expanded-union parent edges, including five in the selected final parent lookup. SFEE has 149 fee rows for 18 permits, up to 15 per permit; invoices, amount paid, fee charges and fair-market project estimates have different units. A 93.01 Technology Fee is not construction expenditure. No paid-over-fee discrepancy occurred in this small sample; that does not validate all fees. ArcGIS declares measures as strings; historical FolderRSN 11607620 retains lexical `58,100`, with a separately declared grouped-thousands interpretation of 58100. Seattle total review days differ from city plus correction days in 7/22 eligible applied-cohort rows and 107/286 issued-cohort rows. Causes remain unresolved, and no values were repaired. Review result Approved is task/cycle scoped; Austin certificate_of_occupancy means required, not issued, and statusdate may change for status or expiration.
Implication for the spec: Preserve units, source definitions, lexical types and nulls; require explicit additive scope and human adjudication for project economics. REQ-SEAAUS-0006.
Outline delta: EXTENDS OL-A2-0272 — safe numeric fields still require semantic controls.

<a id="f9"></a>
### F9 — Authority, site boundaries and commercial classes differ
Claim: Dataset host and familiar city labels do not define comparable territory or buyer-relevant commercial populations.
Status: VERIFIED for observed categories; PARTIALLY VERIFIED for authority mapping
Observation type: observed operation; documented statement
Evidence: A26I jurisdiction profile, Seattle development_site definition/private equality counts, root commercial-review authority card ROOT-C6-D04 and site tracker card.
Retrieved: Main query receipts; coordinator documentary reads bounded 2026-10-14T23:13:02–23:15:21.939700Z.
Limitations / counterevidence: A26I includes AUSTIN FULL PURPOSE 4,419, AUSTIN LTD 406, Austin ETJs 256 combined, and other cities/ETJs plus SB 2038 ETJ RELEASE. Authority varies by zoning, utility and MUD arrangements; categories alone do not adjudicate legal authority for each case. No postal or contact geography was used. Seattle's development-site code boundary can span tax parcels and is not a unique project. Private equality counts found 174 nonempty boundaries in the captured union, 42 with multiple native permits, maximum four; no boundary literal is exported and missing values never become observed inequality. Seattle Non-Residential is not the same population as Austin Commercial, whose process includes multifamily; PR subtype strings are truncated source categories and were not expanded into invented meanings. Formal current authority/effective-date mapping and parcel/project adjudication remain open.
Implication for the spec: Keep effective administrative authority, permit site, source coverage and contact geography separate. D2/D3 comparisons must align buyer-relevant classes rather than divide raw city totals. REQ-SEAAUS-0007.
Outline delta: CONFIRMS OL-A2-0377 — real categories demonstrate the territorial distinction.

<a id="f10"></a>
### F10 — Replay and output controls are bounded research evidence
Claim: The final offline replay reproduces the retained comparison with protected input paths and explicit derivative schemas, while preserving failed assumptions and prior outputs.
Status: VERIFIED for final local replay
Observation type: directly inspected implementation; measured experiment
Evidence: `replay.py`, `replay_input_manifest_v1.json`, `analysis_v5/`, `replay_boundary_checks.json`, `method_corrections.json`, private method history and known-copy inventory.
Retrieved: Replay clocks are in analysis_v5/replay_receipt.json; code review followed the independent source-first freeze.
Limitations / counterevidence: Final replay requires explicit canonical root, artifact root, input manifest, actor and empty separate output outside/above neither accepted root. It verifies 307 input identities plus three stable canonical protocol files, disallows canonical symlink escape, makes no network calls and writes no accepted inputs. Two runs have eight byte-identical substantive output files; receipts correctly differ by output path/time. There are 62 source/selection assertions, eight synthetic controls plus three contract assertions, eleven export checks and five path-boundary checks. None is production acceptance. Output numeric/category/locator allowlists reject unknown fields, restricted numeric address/name/narrative/site injections and nonnumeric text in an admitted monetary slot. Initial header-order, comma-numeric, missing-category, selected-list, native-parent and unknown-site assumptions were corrected with history retained; no source bytes were rewritten. Original analyses v1/v2/v3 and temporary v4 are superseded, not erased. Metadata ownership and incidental snippet handling remain disclosed. These finite checks do not establish universal privacy, authorization, security or all possible malformed-source handling.
Implication for the spec: F2/I2/G owners must implement and verify the selected production contract later; private inputs and explicit safe output allowlists are required at every derivative path. REQ-SEAAUS-0008.
Outline delta: EXTENDS OL-A2-0272 — the C5 numeric-output lesson is exercised, including a text-in-money negative control.

<a id="f11"></a>
### F11 — Concrete buyer jobs remain hypotheses with strong free alternatives
Claim: The observed differences support meaningful D2/D3/D8 comparisons but do not establish buyer actionability, lawful contact or marginal economic advantage.
Status: UNVERIFIED for commercial advantage
Observation type: documented statement; inference from measured source contrasts
Evidence: B2 five-arm protocol; this note F1–F10; official Seattle timeline, Austin review/tracker/metrics documentary cards; original observations in observation_routes.json.
Retrieved: Current source episode and disclosed coordinator documentary bounds; no buyer observations collected.
Limitations / counterevidence: Activity counts are not unique purchasing opportunities. A plan-review stage may precede issuance but arrive after relevant supplier decisions; site planning may be too early or unrelated. Applicant waiting, review cycles and filtered dashboard averages do not establish buyer deadlines or public lead time. The official Austin formal-review dashboard description removes negative and over-150-day anomalies from averages; those averages are not the raw pending universe. The strongest free countercase is a buyer using the official source files/timeline/tracker with ordinary spreadsheets and a small native-key join: much of the observed organization may already be achievable cheaply. No representative timed task or paid comparison was performed.
Implication for the spec: Preserve these three jobs for matched dossier work; no recommendation to buy/build/launch follows. REQ-SEAAUS-0009.
Outline delta: EXTENDS OL-A2-0192/0204/0460 — source feasibility changes the comparison evidence without selecting the entry market.

| Dossier and proposed job | What this study actually contributes | Critical remaining evidence |
|---|---|---|
| D2: supplier or specialty trade screens a declared territory for projects at a decision-relevant stage | Native PR/BP/site stages, current applications, revision/status and repeated-value counterexamples | 2–3 concrete trades and procurement deadlines; unique-project labels; earliest public observation; lawful reachable contacts; useful cases versus official workflow |
| D3: supplier/software analyst tracks contractor-associated activity and credentials | Trade-role and permit-type categories, parent multiplicity and explicit no-performance inference | Admitted party/credential identities under C8/B1; observed association versus actual performance; recurring buyer workflow and saturation |
| D8: developer reconciles permit/PR/site feeds into stable record/change delivery | Real schemas, type/view drift, native graph conflicts, old review horizon and safe replay | Exact serving rights; 2–3 named application jobs; maintained adapter/change history; support/review workload; actual recurring paid use |

B2's five matched arms remain separate: (1) a proposed Enargeia offer, (2) official sources with ordinary tools, (3) ordinary general AI, (4) cheapest suitable API, (5) specialist incumbent. Only source feasibility and the documentary basis of arm 2 were examined here. No paid or signed-up API/incumbent trials occurred; cheapest suitable API, current competitor pricing/coverage, actual AI-task quality and buyer comparison times are unknown. General AI may reduce integration effort but cannot supply missing historical observations or grant rights. D2/D3/D8 own the matched cases before E1/E2 reliance. Florida/Chicago remain replaceable; international screening continues in its assigned branches, with no Seattle/Austin-based exclusion or ranking.

<a id="f12"></a>
### F12 — Measured research resources do not establish operating economics
Claim: This episode provides a bounded capture cost footprint and wallclock record, not measured marginal maintenance or monthly business cost.
Status: PARTIALLY VERIFIED
Observation type: measured experiment
Evidence: `resource_accounting.json`, original receipts and native `register_proposals/resource-log.csv`.
Retrieved: Actual recorded checkpoint in resource_accounting.json, October 2026.
Limitations / counterevidence: Ninety original body versions total 18,965,656 bytes, including policies, metadata and queries. Wallclock runs from dispatched 23:13:02Z to the recorded checkpoint; it is not summed agent/model/reviewer/founder labor. Model usage, cash, shared subscriptions, source access cost attributable to this task and noncash founder time are unknown; no purchase was initiated. Missing meter data are not zero. Recurring monthly subtotal and one-off payments must be recorded separately in the payment month, counting shared subscriptions once. Acquisition, review, rights assessment, maintenance and customer support remain separate components; these scripts are research artifacts, not production build effort.
Implication for the spec: G6/I3 and dossier owners must measure actual implementation/operations and retained buyer contribution before reuse or economic claims.
Outline delta: CONFIRMS OL-A2-0460 and OBS-A2-02 — observed feasibility is not a factory-cost proof.

## Alternatives, unequal depth and recommendation

Retain both regimes as research-supported alternatives. Seattle offers a directly observed current application cohort and useful main-table review summaries; Austin offers large issued/trade activity plus separately observed pending PR and site planning. Seattle's Washington use constraint and review-table horizon are material; Austin's terms reconciliation, multi-authority categories and native graph exceptions are material. Neither limitation establishes commercial infeasibility. No founder depth exception is asserted.

Depth is deliberately explicit: both have current/historical calendar-month contrasts, actual native links, cost/type/null profiles, exact policies and bounded replay. Seattle adds selected fees, parent references and a failed current detailed-review join followed by a whole-source horizon diagnostic. Austin adds two earlier-stage populations, parent/sibling/trade linkage and ArcGIS deployment behavior. We did not examine actual plans, all related land-use/MUP records, every revision workflow, complete corporate/party identity, inspection histories, every source view, or any customer contact. Those omitted populations cannot be inferred from this packet. Selected source depth is not equal buyer-market depth; D2/D3/D8 still owe the common B2 standard.

The recommendation is to carry these exact source contracts and counterexamples into D2/D3/D8, E1/E2 and F1/F2/F3/F4. Keep official-file workflows as the strongest unresolved free alternative. Do not force identical schemas or rank jurisdictions by raw counts. Material workflow or rights exceptions must return to the founder at the established gates, not be inferred from elapsed time or source friction.

## Open questions

- F1/B1 with founder, before any customer serving/contact: what exact fields, recipients, derived records, redistribution and identity acts are permitted under current Seattle and Austin conditions? Existing local admission answers only this episode.
- F2/F3/F4 with D2/D3, before project/grouping claims: what do noncanonical native links, missing parents, revisions, repeated values and site boundaries mean in adjudicated real cases? Party association/performance and credentials need separately admitted C8 evidence.
- F2/B3 with I1/I3/G6, before current review, freshness or workload claims: why does Seattle detailed review stop at the observed 2025 horizon; what do repeated actual publication cycles establish? The cause is not guessed.
- D2/D3/D8 with B2, before E1/E2 recommendations and Q-3: which 2–3 jobs, buying deadlines, matched five-arm cases, reachable purchasing units, saturation and lawful contact/serving paths support an advantage?
- G6/I3/E2/J2, before reuse/economics claims: what are actual implementation, review, maintenance, incident, support and retained-contribution costs? No monthly budget limit or founder-role ceiling was inferred.
- Coordinator and appropriate source owners: Seattle active business-license/inactive history is still distinct from this permit study; original recovery and backup/restore observations remain open.

All twelve original compound objects are preserved unchanged in `upstream_A2_obligations.json` and nested unchanged in `obligation_routes.json`, with C6 contribution and exact remaining owner/gate. All nine original native observation rows are copied verbatim/open in `register_proposals/observation-obligations.csv`; `observation_routes.json` preserves evidence/owners/blocked claims. No broad observation was duplicated or discharged. Q-3/Q-4/Q-5 remain pending; Q-8 is the separate Chicago lookup and was not executed. No exclusion is authorized.

## Spec requirements emitted

All are proposed, not ratified; future spec anchors are blank. Native layer proposals are in `requirements.json` and `register_proposals/requirement-map.csv`; every passed-layer list is empty. Engineered, fixture, staging, live, public and human proof are separate, and this research review passes none of them.

| ID | Proposed requirement and exact proof owed | Layers proposed |
|---|---|---|
| REQ-SEAAUS-0001 | Exact prospective source/actor/field/purpose/act admission; human disposition for each selected downstream act and enforced use boundary | engineered; human-completed |
| REQ-SEAAUS-0002 | Source/view/population lineage and exact predicate; fixtures for filtered-view overlap/issued versus pending; deployed drift check | engineered; fixture-verified; staging-verified |
| REQ-SEAAUS-0003 | Explicit system fields and distinct semantic/publication/capture clocks; replacement fixtures and repeated live source observations | engineered; fixture-verified; staging-verified; live-executed |
| REQ-SEAAUS-0004 | Typed count/ID/page manifest and bounded partitions; malformed/type/offset fixtures and selected deployment checks | engineered; fixture-verified; staging-verified; live-executed |
| REQ-SEAAUS-0005 | Native grain/endpoint/ambiguity retained; exceptional/missing-parent fixtures and human-labeled physical project truth | engineered; fixture-verified; human-completed |
| REQ-SEAAUS-0006 | Measure units/lexical values/nulls preserved; nonadditive fixtures and explicit human economic scope adjudication | engineered; fixture-verified; human-completed |
| REQ-SEAAUS-0007 | Effective authority/site/mail/source geography separated; cross-boundary fixtures and actual jurisdiction adjudication | engineered; fixture-verified; human-completed |
| REQ-SEAAUS-0008 | Private originals and explicit numeric/category/locator export allowlists; forbidden-field/text-in-money tests at every deployed derivative path | engineered; fixture-verified; staging-verified |
| REQ-SEAAUS-0009 | Two or three concrete jobs and matched five-arm cases; human comparison and authorized actual buyer/value observations | human-completed; live-executed |

Every requirement depends on applicable Q-3 scope, Q-4 consequential design and Q-5 ratification. Exact original outline IDs are mapped in the native proposal CSV. IDs 0010..0199 remain unused/reserved.

## Acceptance and handoff

- Actual minimally admitted evidence exists for both regimes, with source-specific restrictions and commercial motivation explicit. No automatic Washington ban or full commercial grant is asserted.
- Current/historical/contrasting frames and actual keys/types/statuses/values/links are inspected; issued-only and pending populations remain distinct. Mirrors/filtered views are not independent corroboration.
- Original bytes, failures, clocks, private modes, safe projections, source-first independent review and all known analysis/code versions are retained. Root acceptance remains conditional on final review and installed replay.
- Must-answer questions are answered by F1–F11 or routed in Open questions/obligation_routes; unequal depth and strongest countercase are explicit.
- Native sources/findings/resources/requirements proposals and unchanged nine observation rows are returned. Twelve compound obligations retain all remaining evidence/owners/gates.
- The final deterministic offline replay and bounded negative controls pass locally; no production layer, market hypothesis, source-to-customer capability, empirical duty, founder decision or shared ledger row is marked complete by this author.

Replay with explicit installed canonical/artifact roots and immutable input manifest to a new directory outside both roots. `analysis_v5` is the intentionally copied authoritative result; earlier analyses are retained as superseded history. The coordinator owns adoption, installation, register reconciliation and unit closure. Stop after C6.
