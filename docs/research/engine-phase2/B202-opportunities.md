# B202 — Connected data opportunities: bounded author contribution

Stream: phase2 engine research/design; exploratory B202 contribution
Researched: 2026-11-15; documentary checkpoint 2026-11-15T20:10:02Z
Author: /root/b202_data_opportunities
Ledger rows covered: B202, contribution only
Confidence overall: medium for documentary semantic distinctions; low/unmeasured for admissible data, actual joins, maintenance economics and commercial demand.
Inputs: six exact local files and ten public primary documentary pages listed in B202-opportunities-inputs.json. Root's four-page documentary summary is separately attributed below, not independently re-read.
Allocated requirements: none; no requirements emitted, ontology adopted or source activated.

## Decision contribution

Advance three connected portfolios for comparison: **building change and operating performance**, **commercial-site service infrastructure**, and **regulated industrial assets and capital activity**. Keep the first as the leading construction/property hypothesis, with the second a serious competitor rather than a compulsory later stage. The third earns a place because it exposes operator/owner/site/equipment distinctions and authoritative program links beyond ordinary POI matching. This is a ranking of research value, not forecast profit or source readiness.

Eight independently researched candidate families follow. Root's POI/GERS and environmental-facility contributions supply two additional foundational families for the integrated atlas. Together they support a ten-family universe without pretending that all ten should activate. The valuable product is a maintained, attributable answer to a relational question; the number of connectors, records or ontology nouns is not the objective.

The strongest new finding is not a novel dataset name: **similar-looking location records systematically differ in their entity, temporal and measurement scope**. Annual building performance, service availability, physical assets, planning actions and project budgets become useful together only when those distinctions survive the joins. The best first proof should create one useful connection whose failure would be visible to an admin, then demonstrate a correction that changes the affected answer and preserves the prior evidence.

## Method and evidence boundary

Ten distinct primary pages were opened, including one NYC catalog page that returned no substantive body; its search-indexed description is explicitly weaker evidence. Searches were navigation only. No dataset download, API execution, actual source row collection, account, credential, paid/model/provider call, installation, product run, held/private content or source-rights renewal occurred. Documentation contains illustrative examples; they were not treated as observed production records, used as join labels or acquired as a dataset. No denied route was retried.

Status labels below describe documentation, not live source performance. **VERIFIED/documented** means the named page actually describes the fields or distinction. **PARTIALLY VERIFIED** means an indexed description or missing exact key limits the finding. All availability of required current rows, permission for intended collection/retention/redistribution, empirical match precision, recurring refresh cost and buyer benefit remain unverified unless explicitly stated otherwise. A data standard is evidence of representational possibility, not evidence that a publisher supplies conforming records.

Each proposed join needs independent relation labels at its later reliance gate. Same address, shared brand, provider ID, spatial containment and registry membership do not establish legal equality. A foreign key can establish a source-declared relationship without validating all physical, legal or commercial interpretations.

## Eight candidate families

### F1 / C1 — Building energy, water and performance reporting

Claim: this family combines annual measurements with reporting objects whose building/lot membership can change across reporting regimes.
Status: PARTIALLY VERIFIED; Observation type: official catalog description in search results plus directly read official reporting instructions.
Evidence: S01/S02. Retrieved within 2026-11-15T20:06:58Z–20:10:02Z. The NYC catalog's indexed description identifies EPA property IDs and possible multiple BBLs/BINs. Its page body did not render. Current DOB instructions explicitly put compliance/reporting at individual BIN level while the covered list uses BBLs, and describe this as a change from prior practice. This documents a semantic mismatch worth investigating, not proof of the actual effective migration date or row population. [NYC catalog](https://data.cityofnewyork.us/Environment/NYC-Building-Energy-and-Water-Data-Disclosure-for-/5zyy-y8am), [DOB instructions](https://www.nyc.gov/site/buildings/codes/ll84-benchmarking-law.page).

- **Native grain/key/time/relations:** reported property or building × reporting year; source property ID and declared BIN/BBL associations; measurement year differs from submission and publication. Exact revision key, membership epochs and whether all years are comparable require a later codebook/profile. Do not distribute a property's consumption across buildings without an allocation basis.
- **Useful query / beneficiary hypothesis:** retrofit analysts or portfolio operators could ask which supported buildings combine high reported energy intensity, a recent alteration/planning action, and a relevant current operating use. Return comparability and unknown membership, not a savings forecast or legally determined noncompliance.
- **Cross-family join:** C2 administrative action→building; root POI→supported occupant/site relation. NYC and England examples are semantic exemplars, not a proposed cross-country record join. A selected jurisdiction needs its own actual overlapping sources.
- **Engine test:** reporting-grain drift, units and denominators, annual revisions, nonadditive aggregation, correction fanout when a property-to-building association changes.
- **Countercase / burden:** self-reported or aggregated measurements may be too stale or incomparable to improve decisions; a direct benchmark table plus local permit lookup may suffice. Annual refresh is not automatically low work: resubmissions and membership changes can rewrite comparisons. Rights and usable current rows unassessed.
- **Disposition / horizon:** existing H2 building/site relations; a performance-observation/measurement module is an **optional extension**, not an implied expansion of H5 inspection. Keep as a leading property-portfolio hypothesis. Outline delta: EXTENDS B201 §§3/9 without changing H1–H8.

### F2 / C2 — Planning decisions, administrative logs and supporting documents

Claim: a published draft specification separates application, log entry and document, with distinct reference and date fields.
Status: VERIFIED for the draft's contents; UNVERIFIED for actual conforming publisher coverage. Observation type: official technical specification.
Evidence: S03, explicitly marked work in progress with no obligation to conform. It defines application references, responsible organization, UPRN/spatial fields, decision dates, related log events and document references. [Planning application decision specification](https://digital-land.github.io/specification/specification/planning-application-decision/). Retrieved within the checkpoint interval.

- **Native grain/key/time/relations:** authority-scoped application reference; separate log/document reference linked to application. Decision time, event time, entry/update time and document publication are distinct. The optional UPRN is a location reference, not a project identity.
- **Useful query / beneficiary hypothesis:** property researchers, architects or suppliers could retrieve supported changes of use/alterations associated with a building and distinguish approval from ongoing work. Pair with C1 to explore a maintained building history, or C4 to inspect proposed versus documented charging infrastructure.
- **Engine test:** one-to-many document/event relationships; evidence-located text interpretation; normative versus merely descriptive schema material; missing optional identifiers; source-profile discovery for nonconforming authorities.
- **Countercase / burden:** a beautiful draft has no value if target authorities do not publish needed records or attachments. High manual interpretation or weak building correspondence can dominate. A local planning portal may already answer the task. Publication of an application is not permission for any proposed reuse of personal/contact fields or attachments.
- **Disposition / horizon:** existing H3, with H6 action/document facets where appropriate. **Existing-horizon candidate**, not a newly mandated England launch or source. Counterevidence downgrades this exact example as first-source evidence; retain the family. Outline delta: CONFIRMS B201 native-grain distinctions, EXTENDS candidate discovery.

### F3 / C3 — Energy-generation equipment, plant configurations and ownership roles

Claim: EIA-860 documents multiple levels of physical assets and role-bearing relationships rather than one row per energy business.
Status: VERIFIED at catalog/file-description level; exact field-level keys PARTIALLY VERIFIED. Observation type: official dataset documentation.
Evidence: S04. The catalog distinguishes utility, plant, generator, ownership and environmental-equipment association files. Coverage includes existing/planned generators at plants with at least 1 MW combined nameplate capacity. Its current-cycle retired tab is explicitly not comprehensive. [EIA-860 documentation](https://www.eia.gov/electricity/data/eia860/). Retrieved within the checkpoint interval.

- **Native grain/key/time/relations:** plant, generator, reporting-year status and shared-owner/operator association. Candidate key is issuer-scoped plant+generator identifier with reporting epoch, but exact key fields and persistence were **not verified** without opening a layout file. Proposed, operable, retired and canceled categories are not one continuous business lifecycle.
- **Useful query / beneficiary hypothesis:** equipment-service or environmental analysts could ask which documented generator changes occur at sites with supported environmental program records, showing operator and owner separately. C5 project links would be useful only when an actual explicit project/asset relation exists.
- **Engine test:** component-of, many-to-many ownership, changing configurations, nonadditive capacities and incomplete historical populations. Root FRS site matching would be a contrasting cross-family relation, not generator equality.
- **Countercase / burden:** exclusions and reporting lag can miss the small commercial installations most relevant to a property business. Specialized energy data products may answer the whole task better. Neither name proximity nor common utility proves plant-site identity. Annual layout/code changes and historical completeness need maintenance; intended-use rights unassessed.
- **Disposition / horizon:** H1 party roles, H2 sites and possible H7 capital project context; **optional physical-equipment/configuration extension**. Do not stretch “institutions/capital projects” into a universal asset ontology. Outline delta: EXTENDS bounded candidate universe.

### F4 / C4 — EV charging and alternative-fuel service installations

Claim: station records distinguish access, infrastructure attributes and update/confirmation clocks; some apparent opening dates are observation dates.
Status: VERIFIED/documented. Observation type: official API field documentation, no API call.
Evidence: S05. A station has a source ID; network-assigned IDs require network scope. Access and restrictions are separate from status. The documentation distinguishes update and last-confirmed dates; for some network-fed EV records, open_date can be the locator appearance date. It also describes charging units/ports and host facility categories. [Station field documentation](https://developer.nlr.gov/docs/transportation/alt-fuel-stations-v1/all/). Retrieved within the checkpoint interval.

- **Native grain/key/time/relations:** station ID, optional network-scoped station/post/port IDs, nested equipment/counts, host facility type. Open/expected/update/confirmation are separate clocks; expected_date has a source-specific special meaning for some automated feeds. Preserve the documentation rule in a profile, not a universal date label.
- **Useful query / beneficiary hypothesis:** retail-property analysts or fleet planners could ask which supported sites offer specified charging service and access, which reported installations changed, and which hosts have relevant permits. A change in count is not a commissioning event without evidence.
- **Cross-family join:** POI/site→hosted installation, C2 action→installation/site, optionally C6 transit context. Hosted-at is not owned-by or operated-by. A hotel brand is not the charging network.
- **Engine test:** nested asset cardinality, issuer-scoped identifiers, semantic date exceptions, host/service-role separation, source corrections mistaken for openings.
- **Countercase / burden:** a good station finder already supplies simple nearby searches; building host relations may be ambiguous, and status is not a live uptime guarantee. Fast-changing networks can make stale knowledge costly. Public documentation is no completed rights or rate-limit assessment.
- **Disposition / horizon:** H2/H1 site and party relationships; charging-service/equipment types are an **optional extension**. Strong early challenger to permit-first selection because the meaningful commercial relation can be tested directly. Outline delta: EXTENDS §9 alternatives.

### F5 / C5 — Public infrastructure projects and their contracting processes

Claim: OC4IDS represents a project separately from its constituent procurement processes, with distinct budget and update scope.
Status: VERIFIED for standard semantics; UNVERIFIED for any chosen publisher's implementation or completeness. Observation type: primary standard documentation.
Evidence: S06. The standard defines a prefixed project ID, project-level updated timestamp, party roles and multiple contracting processes. Its project budget can exceed their sum because of other costs. Project updated need not change merely when a constituent process changes. [OC4IDS schema reference](https://standard.open-contracting.org/infrastructure/latest/en/reference/schema/). Retrieved within the checkpoint interval.

- **Native grain/key/time/relations:** project ID→many process records, with project and contracting updates distinct; budget request/approval, planned/actual execution and document dates have different roles. Publisher-native keys may not follow this standard: mapping is a hypothesis until a profile is supported.
- **Useful query / beneficiary hypothesis:** infrastructure suppliers or civic asset managers could ask which declared capital projects concern supported facilities, what process/package is documented, and what changed in scope or budget. Do not infer an open tender, committed spending or purchase timing from a project stage.
- **Cross-family join:** C3 physical plant or C4 installation→C5 documented project→contracting process; H7 institution/campus→project; H1 roles remain qualified. A shared name is insufficient.
- **Engine test:** parent-child scope, qualified money, versioned semantic joins and independent process/project corrections. Native references could support a high-quality relation baseline if an admissible publisher actually supplies them.
- **Countercase / burden:** the standard proves no actual populated corpus; incomplete project identifiers may reduce this to manual document research. Free procurement/project portals and direct adapters are strong alternatives. Attachments, amendments and role changes can make review expensive; no access or reuse entitlement is inferred.
- **Disposition / horizon:** **existing H6/H7**; activate only a small project/process slice if chosen. No universal Project merge across permitting, procurement and equipment. Outline delta: CONFIRMS and concretizes H6/H7.

### F6 / C6 — Scheduled transit service and place accessibility

Claim: GTFS schedule semantics link locations to service patterns through trips and dated calendars; they do not measure realized movement.
Status: VERIFIED for standard semantics; UNVERIFIED for any agency feed. Observation type: primary technical standard.
Evidence: S07. Stop, trip and service identifiers have different roles; stop_times uses trip_id+stop_sequence, calendar exceptions use service_id+date. A service-day time can exceed 24 hours. The standard also distinguishes stations/platforms and feed metadata. [GTFS Schedule reference](https://gtfs.org/documentation/schedule/reference/). Retrieved within the checkpoint interval.

- **Native grain/key/time/relations:** publisher/feed-scoped stop, route, trip, service calendar and stop-time sequence; the same stop can recur on one trip. Clock time needs service date/timezone and exception handling. Snapshot/version is part of the observation, not automatically the entity key.
- **Useful query / beneficiary hypothesis:** site-selection or multi-site operations teams could compare candidate places' scheduled service at declared times. C4 charging hosts or C1 buildings could be contextualized by access without pretending to measure footfall or demand.
- **Engine test:** recurring calendars, late-night time, typed location hierarchies, spatial relation versus identity, source version expiry. A geographical proximity association is weaker than a validated reachable entrance/path.
- **Countercase / burden:** journey planners already solve much of this; robust walking catchments require additional network/entrance evidence, while static schedules do not prove reliable service. Continuous feed replacement and cross-agency ID changes add work; agency-specific rights remain unassessed.
- **Disposition / horizon:** stops/stations fit H2; **optional transport-service extension**. Treat initially as contextual enrichment, not a compulsory ninth horizon or a full routing product. Outline delta: EXTENDS a contrast workload; defer absent a decision-changing query.

### F7 / C7 — Legal-entity relationships with a defined accounting basis

Claim: GLEIF relationship records are typed, directional and temporally qualified; consolidation is a particular relationship, not generic business ownership.
Status: VERIFIED/documented, with no claim of target-market coverage. Observation type: primary technical schema documentation.
Evidence: S08. RR-CDF distinguishes start/end identifiers, direct/ultimate consolidation and other relationship types, relationship/accounting/document periods, and validation/reporting information. Its consolidation relationships concern LEI registrants and parents with LEIs. [GLEIF RR-CDF 2.1](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-relationship-record-rr-cdf-2-1-format). Retrieved within the checkpoint interval.

- **Native grain/key/time/relations:** directional typed relationship between scoped identifiers with period and reporting metadata; do not invent a global immutable relationship ID if none is supplied. Canonical occurrence identity needs the actual publication/record contract.
- **Useful query / beneficiary hypothesis:** enterprise supplier or industrial-asset researchers could group only supported operator/supplier entities under the relevant accounting relationship at a stated time, while preserving subsidiaries and their distinct assets/contracts.
- **Cross-family join:** C3 owner/operator or C5 contracting party→legal entity only through supported identifier/crosswalk evidence. Neither name nor registered address establishes POI operator identity.
- **Engine test:** relationship type is not equivalence; separate evidentiary, validity and accounting clocks; missing parent/coverage is not independence; role-preserving correction of a party link.
- **Countercase / burden:** the intended smaller-business universe may have little useful LEI coverage, and the desired purchasing unit may not coincide with an accounting parent. A registry link adds no value if the key never occurs in the target sources. Crosswalk upkeep and relationship verification must be measured; rights unassessed.
- **Disposition / horizon:** H1 includes party identity, but the **broader parent/ownership layer remains deferred** under B201. Use as a semantic counterexample or optional enrichment, never a prerequisite for useful place knowledge. Outline delta: CONFIRMS H1's deferred ownership boundary.

### F8 / C8 — Fixed service availability and coverage claims

Claim: broadband coverage records describe provider-specific service availability under a reporting definition, distinct from actual subscription or measured performance.
Status: VERIFIED for reporting semantics and polygon attributes; live distribution/key/rights feasibility UNVERIFIED. Observation type: official FCC technical documentation.
Evidence: S09/S10 describe location-list or polygon reporting. Polygon attributes distinguish provider, brand, technology, advertised rates, latency and business/residential scope; overlaps can represent distinct technologies or customer classes. The overview describes availability in terms of existing infrastructure and a defined standard installation. [Availability overview](https://help.bdc.fcc.gov/hc/en-us/articles/5290946484763-Fixed-Broadband-Availability-Data-Overview), [Polygon format](https://help.bdc.fcc.gov/hc/en-us/articles/5291395792283-How-to-Format-Fixed-Broadband-Availability-Polygons). Retrieved within the checkpoint interval.

- **Native grain/key/time/relations:** publisher filing epoch × provider × service attributes × coverage geometry, not one polygon=one provider or one location. A location-list implementation instead depends on its declared location key and reference version; those exact contracts were not inspected here.
- **Useful query / beneficiary hypothesis:** commercial site researchers might ask which supported sites have a stated class of business service, with claim date and technology visible. A reported area intersecting a parcel does not prove service inside every building/unit or a purchasable price.
- **Engine test:** overlapping multi-valued spatial claims, provider-versus-brand roles, versioned geographic reference populations, challenge/correction effects.
- **Countercase / burden:** the location-reference dependency may make legally usable joins unavailable or uneconomic; reporting polygons may not be the distribution customers can obtain. The FCC navigation search flagged Fabric licensing as a dependency, but terms were not read and no rights conclusion is made. Availability claims can fail the site-level buying question without additional provider checks. Rights/redistribution, correction lag and customer increment are unresolved.
- **Disposition / horizon:** H2 spatial context and H1 provider roles plus **optional service-offer/coverage extension**. **Defer from first proof** unless a lawful usable reference and a material site-selection task are demonstrated. Outline delta: EXTENDS candidate universe while rejecting automatic activation.

## Root-attributed foundational complements

The root separately read four primary pages and supplied a summary; this worker did not duplicate those opens. Root should install exact retrieval scopes and evidence records in the integrated note.

- **POI/place and reference identity (H1/H2):** [Overture Places](https://docs.overturemaps.org/guides/places/) and [GERS](https://docs.overturemaps.org/gers/). Root reports existence confidence separate from operating status, residual duplicate/completeness limits, and a versioned identity bridge rather than universal real-world truth. Proposed shared test: POI, building, host site and operating episode are distinct, even when names/coordinates coincide. Useful for all three portfolios; not sufficient proof of any candidate join.
- **Regulated facility and program-interest records (H2/H4/H5):** [EPA FRS description](https://www.epa.gov/frs/frs-description). Root reports program-origin records linked through attempted site matching, with lag and authority limits. Proposed bridge for C3: generator→supported physical site→source-specific regulatory interest, retaining all separate IDs. FRS registry identity does not prove equipment identity, operator identity or current compliance. This is the strongest potentially useful supplied-link comparator to learned ER, pending actual evidence.
- **Building-audit schema as representation reference:** [DOE BuildingSync](https://www.energy.gov/cmei/buildings/buildingsync). Root reports energy-audit snapshots, measures and scoped model views, not public row availability. Treat as a counterweight to inventing another generic observation schema; do not add a ninth independently researched source family from this summary.

## Three connected portfolios and their falsifiers

### P1 — Building change and operating performance: leading property hypothesis

**Small core:** supported H2 building/site identifiers + C2 planning/permit actions + C1 annual performance. POI/operating presence is a valuable further relation if supported; an administrative occupancy/use label is not automatically a current tenant. Start with one geography that actually has overlapping, admissible sources, not the documentary example countries pasted together.

**Question:** “For this defined building population, which reported performance comparisons are meaningful, which alteration/change-of-use actions are documented, and what current site/use relation can be supported?” Candidate economic benefit is reduced research time or better triage for retrofit/site portfolios; neither willingness to pay nor realized savings is established.

**Why distinctive:** combines recurrent measurements, object-grain migration, one-to-many administrative records and site/entity relationships. A correction to a building association should update aggregate comparisons, affected queries and admin provenance without fabricating a physical change.

**Smallest decision-changing probes, later authorized:** select two candidate jurisdictions using documentary source/field overlap; then an admitted bounded relation-label sample spanning single/multiple-building properties and changed IDs. Compare the integrated answer against a competent direct two-table/portal workflow. Evaluate whether the third-family relation changes the user's actual decision or only adds decoration.

**Falsify/deprioritize if:** no lawful shared identifiers or independently supportable relation; measurement units/periods cannot be made comparable; admissible evidence cannot distinguish report correction from physical change; an inexpensive direct join answers the whole question; buyer-task tests find no incremental value. A large source population does not rescue any of those failures.

### P2 — Commercial-site service infrastructure: serious competing first portfolio

**Small core:** POI/site + C4 charging installations + one meaningful complementary permission/planning profile or documented host relation. C6 transit is optional context, not required for the first proof. Distinguish site host, brand, network, equipment and service access.

**Question:** “Which supported commercial sites offer a defined charging service and access, what changed in the source claims, and which installations are associated with documented site changes?” Possible users include multi-site property managers, charging-network planners and fleet-site researchers; these are hypotheses.

**Why distinctive:** tests entity versus hosted asset, nested cardinality, contradictory status/access and date-provenance rules. It is a credible challenger because useful place relationships are central, and a successful query could be narrower than generalized construction intelligence. Documentation alone does not establish cheaper acquisition or validation.

**Smallest decision-changing probes:** a bounded admitted truth set including mall/hotel co-location, private versus patron-only access, shared station/network names and observation-derived open dates; compare with the official station finder plus manual host verification. Test whether supported host/permit relations improve a declared task enough to justify maintenance.

**Falsify/deprioritize if:** only proximity can be supported; host relations are too ambiguous or volatile; most benefit is already in a free station finder; current availability is essential but maintained snapshots cannot serve it; permits add no reliable or timely information. Do not relabel proximity as hosted-at to make J01 pass.

### P3 — Regulated industrial assets and capital activity: strongest alternate semantic stress test

**Small core:** C3 equipment/plant records + root FRS program/site associations. Add C5 project/process evidence only where an explicit project-to-facility link is supplied. C7 can enrich a supported party link, but is not a prerequisite or a universal operator oracle.

**Question:** “Which declared equipment/configuration changes belong to a supported site with identified program interests and relevant documented capital activity, and who is named in each distinct role?” Possible users are industrial equipment/service researchers and facility portfolios; the engine does not infer compliance, distress, purchase intent or creditworthiness.

**Why distinctive:** an excellent adversary for a naive Organization–Place–Event graph. Plant, generator, regulatory interest, capital project, operator and owner can all be different objects, with different change clocks and coverage limits.

**Smallest decision-changing probes:** first locate documentary evidence for an actual published crosswalk or explicit plant→regulatory-site relation; if absent, do not assume name/address ER is feasible. Later sample ambiguous multi-unit campuses and ownership changes, and compare with direct specialist registries and a competent deterministic crosswalk.

**Falsify/deprioritize if:** the core crosswalk is absent or too stale; relevant assets lie outside source coverage; usefulness depends on unobservable procurement or maintenance demand; the project layer mostly produces unsupported narrative links; specialist tools dominate at lower total cost. This portfolio ranks third because exact keys/crosswalks and market increment are less substantiated here, not because industry is intrinsically less attractive.

## Elimination, conservation and ontology implications

Do not begin with standalone national parcels, assessments, liens or judgments solely because the founder mentioned them. This contribution neither researches nor activates them. A parcel is a useful location/reference object when a query needs it; comprehensive tax/legal-event collection is a different proposal with different evidence, rights and interpretation duties.

Do not make transit, broadband, parent-company linkage or full asset taxonomy compulsory just because they have good standards. C6 is optional context; C8 is deferred on reference/rights and usefulness grounds; C7 is optional and coverage-sensitive. C3 is an alternate portfolio, not a mandatory electrical ontology. The two standard-only examples, C2 and C5, need a publisher feasibility probe before being presented as ready data sources.

The eight existing horizons remain exactly: H1 organizations/operating presence; H2 places/property/spatial context; H3 development/planning/permits; H4 operating permissions/credentials; H5 reviews/inspections; H6 public decisions/procurement; H7 institutions/capital projects; H8 secured-financing filings. Optional measurement/equipment/service modules extend the discussion; they do not replace these horizons or silently classify every measurement as an inspection. H8 remains preserved/deferred; this exploratory shortlist does not manufacture a financing use case to fill a row. Existing H4/H5 proof alternatives remain valid; root's environmental facility discussion is a potential new application, not a renewal of any historical source permission.

Candidate first-class distinctions to discuss, not adopt: physical site/building/asset; legal party/operating episode/brand; observation/measurement with denominator; administrative action; service availability claim; time-qualified role; scoped project/process relation. A source profile should own codebooks and date exceptions. Derived proximity, accessibility and performance comparisons should carry method/version and inputs; they are not native facts or identity decisions. The competitor is a well-built direct adapter and maintained relational view, not an intentionally weak spreadsheet.

## Proof, admin and remaining obligations

Every chosen portfolio retains **full J01**: actual seed discovery and candidate admission, actual reviewed semantic-profile production, canonical population query, independently supported actual relation across complementary domains, correction and complete API/admin inspection/control/history. Schema examples, already supplied IDs, a hand-curated join or an unresolved-only population cannot replace that cumulative proof. A source-declared association can be the right relation, but must be supported at the actual gate and cannot be promoted to legal/physical equality.

Distinctive admin journeys should include: inspect why a report aggregates several buildings; separate source update from claimed opening; show all records behind a facility/operator match; reject/repair a host relation; compare a query before and after a correction; explain stale or unavailable relation evidence; pause a profile without silently changing historical truth. These are proposed portfolio test cases, not new capability requirements or an implementation claim.

No current-market ranking is proven. The next evidence should target the weak join and the incremental decision value, not another broad dataset catalog. Source owners need the exact collection/retention/redistribution envelope; semantic/evaluation owners need independently supported relation labels and reporting epochs; economics owners need measured human effort, refresh cost and direct-workflow comparison; user/task research needs observed usefulness. These block source activation, production claims and economic adoption separately.

Original112/552/OBS/RC/C16 and the full CAP/GATE/REC/DOC tail survive under their existing meanings and owners; this contribution did not audit those registers. Held C11 content/metadata, D2 private ZIP, IRS/held evidence and protected/denied routes were not touched. Historical accepted evidence is not refreshed by this reading. Root remains sole canonical writer; one different agent's integrated review follows synthesis.

## Open questions

1. Which candidate geography actually offers lawful overlapping records and independently supportable links for P1 or P2? This is a bounded evidence question, not a request for the founder to invent another universe.
2. Does the performance-report migration have a usable exact effective-date/codebook trail, or only mixed public descriptions? That determines whether C1 is a tractable first profile.
3. Can P3 obtain an explicit cross-source site relation, or would the first workload mostly be unverifiable ER?
4. Which task loses useful information when one portfolio family is removed? A source-family ablation should expose whether the relational product adds value.

## Spec requirements emitted

None. B202 is exploratory. No ontology, source-use right, first jurisdiction, customer, numerical target, architecture or production source is adopted.

## Contribution acceptance report

Delivered eight independently substantiated families, root-attributed POI/FRS complements, native grain/key/time/relationship distinctions, explicit query/value hypotheses, strongest countercases, source-level evidence limits, existing-horizon versus extension classification, three connected portfolios and falsifiers. Ten primary page opens stayed within the author budget. Actual data, joins, rights, costs, demand and runtime remain unperformed. This is an author completeness report, **not independent acceptance or self-certification**; root synthesis and the separately assigned review remain.
