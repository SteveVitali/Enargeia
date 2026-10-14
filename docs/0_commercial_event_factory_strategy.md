# Commercial Event Data Factory
## Evidence-backed business strategy, source research, and phased engineering dossier

**Prepared:** 2 October 2026  
**Version:** 1.0 — research and architecture foundation for a subsequent Codex implementation-specification session  
**Founder model:** bootstrapped, technically exceptional solo founder; self-service software and APIs; bounded maintenance rather than bespoke delivery  
**Status:** conditional investment case and proposed design, not a claim of validated demand or production readiness

> **Decision:** Build a small, auditable commercial-event service before building a national intelligence platform. The best first source experiment identified here is Florida food-service lifecycle data. The first commercial product should be an evidence-backed activity feed, not an unvalidated prediction of imminent restaurant openings. Use one deliberately different jurisdiction—Chicago—to test whether the underlying machinery generalizes. Expand only when customer demand, source rights, event quality, and maintenance economics all pass explicit gates.

---

## Contents

- [1. Executive decision and the revised investment case](#section-01)
- [2. The commercial thesis, stated so it can be falsified](#section-02)
- [3. Competitive landscape: the overlap is substantial](#section-03)
- [4. Customer selection and the initial commercial offer](#section-04)
- [5. Product ladder and pricing hypotheses](#section-05)
- [6. Go-to-market as an instrumented system](#section-06)
- [7. Economic model and operating constraints](#section-07)
- [8. Legal, licensing and source-admission boundaries](#section-08)
- [9. Systematic source discovery: build a registry of publishing systems](#section-09)
- [10. Initial source portfolio and geographic sequencing](#section-10)
- [11. Canonical ontology: a temporal graph without premature graph infrastructure](#section-11)
- [12. Observation, assertion and time model](#section-12)
- [13. Ingestion contracts and connector execution](#section-13)
- [14. Normalization and canonicalization by record family](#section-14)
- [15. Deduplication and entity resolution](#section-15)
- [16. Commercial-event inference and case management](#section-16)
- [17. Evaluation: prove semantics before scaling coverage](#section-17)
- [18. Application architecture and operational security](#section-18)
- [19. Agent-assisted engineering and the reusable factory](#section-19)
- [20. Open-source base layer and buy-versus-build strategy](#section-20)
- [21. Phased implementation plan with decision gates](#section-21)
- [22. Concrete work packages for a future implementation specification](#section-22)
- [23. Risks, stop conditions and architectural decisions](#section-23)
- [24. Additional market diligence and concrete customer discovery seeds](#section-24)
- [25. Research backlog and experiments that can change the decision](#section-25)
- [26. Codex handoff: what the next session should and should not do](#section-26)
- [Appendix A. Source-sample observations and research limitations](#appendix-a)
- [Appendix B. Mandatory counterexamples for tests](#appendix-b)
- [Appendix C. Evidence-refresh and operating review cadence](#appendix-c)
- [Appendix D. Source bibliography](#appendix-d)

---

## Reading and evidence contract

This document is intended to remain useful after being copied into an engineering workspace. Source references are ordinary Markdown links backed by a numbered bibliography and a machine-readable `sources.json`. The accompanying bundle contains a source inventory, competitor matrix, research observations, decision gates, and illustrative economic calculations. It does **not** contain licensed competitor data, a scraped national database, or a production implementation.

Five evidence categories must remain distinct throughout subsequent work:

| Label | Meaning | What it does not establish |
|---|---|---|
| **Documented** | An official institution, standards body, or project documents a field, interface, restriction, or behavior. | That every deployed installation behaves identically, or that this research exercised the interface. |
| **Advertised** | A vendor publishes a product, price, allowance, or claimed capability. | Customer adoption, actual completeness, accuracy, revenue, or profitability. |
| **Observed sample** | A small amount of source-row text was actually inspected. | Dataset-wide frequencies, representative quality, or successful full ingestion. |
| **Proposed** | A business, architectural, pricing, or operational recommendation developed here. | A proven market fact or a measured performance result. |
| **Unverified** | Material questions remain unresolved. | An invitation to fill the gap with plausible assumptions. |

**Research actually performed:** documentary review of official source catalogs, selected published layouts and row samples, source-platform documentation, relevant standards and research, competitor product/pricing pages, and public legal guidance; then a technical and commercial synthesis with explicit failure cases. The work is broad but not a statistical census of every competing company or jurisdiction.

**Research not performed:** successful downloads and profiling of the complete Florida extracts; production-scale collection; a longitudinal source-latency study; audited competitor comparisons; paid customer acquisition; customer interviews or signed purchase commitments; measured keyword volumes; or a legal opinion. Container download attempts failed in this research environment. That is not evidence that the institutions' downloads are generally unavailable. Chicago observations came from small parsed row samples, not a random sample or full analytical extract.

This distinction is central: the research supports a **serious, testable strategy**, not a declaration that commercial viability has already been proved. The strongest remaining uncertainties are buyer actionability, source publication lead time, completeness, contact availability, and acquisition economics.

---

<a id="section-01"></a>

## 1. Executive decision and the revised investment case

### 1.1 What to build first

Create a **Florida Food-Service Activity** product with a compact web interface, downloadable CSV, saved territory filters, recurring digest, and the same underlying read-only HTTP API. Its initial jobs are to identify and explain newly observed licensing activity, ownership-change activity, and relevant plan-review records, and to keep those cases updated without repeatedly presenting the same administrative event as a new opportunity.

This is intentionally narrower than a national restaurant-opening database. Florida's DBPR provides separate public record families for food-service licenses, new establishments, changes of ownership, plan review, inspections, and temporary emergency closures. These are useful ingredients, not already-clean business events. Crucially, the plan-review section's description refers to **approved applications** in the fiscal year; its heading alone does not prove access to all pending applications. [S037]

The product promise should therefore be:

> “See newly observed food-service project and business activity in your territory, understand the official evidence behind it, and receive meaningful updates as the case develops.”

Do not promise “every restaurant opening,” “exclusive leads,” “opens within 90 days,” “verified owner contacts,” or “real-time government data” until the corresponding evidence exists.

### 1.2 Why this is a better first experiment than national coverage

The initial source family offers a chance to learn several commercially useful transitions within one institutional system. That lowers the number of unrelated agency relationships, schema families, geographic authorities, and update mechanisms required before the first customer can see a useful product. It also exposes the difficult parts early: identity across ownership changes, establishment type, administrative versus economic events, historical snapshots, and uncertain opening dates.

The choice is **not** based on a measured claim that Florida has the highest addressable market or most favorable conversion rate. It is a source-architecture hypothesis. Another market should replace it if the first audited data sample shows late publication, poor usable event volume, restrictive reuse terms, or an inability to find enough customers who can act on the output.

Start with statewide ingestion where the source makes that economical, but narrow the **commercial trial** to a clearly defined set of service territories. Central Florida is a reasonable initial candidate to test; it is not yet a demonstrated winner over South Florida or Tampa Bay.

### 1.3 The three products hidden inside the strategy

The same source pipeline can eventually support three different businesses. Do not confuse their demand signals.

| Product layer | Customer job | Why someone might pay | Principal risk |
|---|---|---|---|
| Normalized records | Incorporate institutional data into an application or analysis. | Stable IDs, consistent schema, deltas, less ingestion work. | Low-price competition and a limited developer market. |
| Evidenced commercial events | Identify relevant business activity and prioritize accounts. | Reduced noise, clearer meaning, timely updates, source traceability. | Events may arrive too late or lack a usable contact route. |
| Calibrated forecasts | Estimate a future business or project transition. | Better timing and prioritization than observed facts alone. | Insufficient labels, leakage, censoring, changing processes, liability from overstatement. |

Launch the first two only to the extent supported by source rights and quality. Forecasts are a later experiment, not a marketing label applied to a rule-based alert.

### 1.4 What changed relative to the earlier high-level thesis

The market is more developed than “fragmented public records plus an API” suggests. Shovels already advertises permits, contractor information, property context, and pre-permit development decisions through multiple interfaces. PermitStack already offers inexpensive history, webhooks, and a change feed. An API and a temporal database are therefore enabling architecture, not a unique customer proposition. [S001] [S003]

The defensible advantage must be demonstrated at the level of a **specific buyer's result**: useful cases the alternative misses, earlier useful evidence, less duplicate work, better documented event semantics, a simpler workflow, or lower total cost. Being cheaper remains a legitimate strategy. But a cheaper narrow product must compete with both expensive research-heavy products and already-cheap raw-data products.

A reusable factory remains attractive. Its economic unit is not “number of connectors written.” It is **incremental recurring gross profit produced by a source family, after maintenance, rights, review, and acquisition costs**.

---

<a id="section-02"></a>

## 2. The commercial thesis, stated so it can be falsified

### 2.1 The thesis

A founder with exceptional implementation leverage can potentially turn heterogeneous institutional observations into reliable digital outputs at a lower fixed engineering cost. A repeatable, self-service product can then sell the same maintained information to multiple customers, without customizing its architecture for each customer.

The potential compounding assets are source contracts and operational knowledge, canonical identifiers, tested semantic mappings, historical observations, correction history, calibrated event definitions, and distribution. The source documents alone are often available to others. Historical public records can sometimes be acquired retrospectively. Neither public-data collection nor a graph database creates automatic exclusivity.

### 2.2 Necessary conditions

All six conditions below must hold; a high score on one does not compensate for failure of another.

1. **Usable source access:** sustainable, lawful access at a cost consistent with the product's price.
2. **Recoverable meaning:** enough source semantics and identity information to produce a useful output without continual manual investigation.
3. **Decision relevance:** the event reaches the customer before, or during, a decision they can still influence.
4. **Repeat demand:** the buyer needs new events or continuing updates rather than a one-off export.
5. **Self-service acquisition and activation:** strangers can understand, purchase, and use the product without a founder-led discovery process.
6. **Bounded operations:** exceptions, support, source drift, and correction handling fit the founder-hour budget.

A source can be technically easy but commercially excellent. A highly fragmented source can be an operational liability rather than a moat. The favorable region is **high reusable implementation value with low continuing exception cost**, not maximum complexity.

### 2.3 Information lead time is buyer-specific

Define:

```text
signal_publication_time       = when the observation became publicly obtainable
our_first_observed_time       = when our collector first actually saw it
buyer_decision_deadline       = latest point the buyer could realistically win the work
economic_transition_time      = opening, construction start, ownership handover, etc.

useful_decision_lead_time     = buyer_decision_deadline - our_first_observed_time
transition_lead_time          = economic_transition_time - our_first_observed_time
```

A signal can precede an opening by three months but follow the kitchen-equipment purchase decision. It could still help a cleaning supplier or a marketing agency. Therefore an opening forecast's apparent lead time is not sufficient evidence of commercial usefulness.

Florida plan review can involve new construction, conversion, remodeling, and reopening after extended closure; submissions involve plans and equipment information. That makes plan review a potentially informative construction/business signal, but also a reason not to assume that major equipment selection remains undecided. [S040]

### 2.4 The founder constraint is a product requirement

The mature operating target is **no more than roughly ten founder hours per week**, excluding an explicitly separate development phase. This is a target to measure, not an estimate established by the research.

The product must be allowed to abstain. It must be allowed to omit an unsupported jurisdiction. It must be allowed to display uncertainty and upstream delay. It must not promise bespoke contacts, custom source additions, continuous human verification, contractual uptime beyond the operating budget, or every possible integration.

A smaller correct feed is preferable to a larger feed that requires a research desk. However, a smaller feed that no buyer will pay for is not rescued by elegant operations. Quality and commercial sufficiency are separate launch gates.

---

<a id="section-03"></a>

## 3. Competitive landscape: the overlap is substantial

### 3.1 Interpretation rules

The following matrix records **published offerings**, not audited vendor performance. “Not verified” means a numeric price was not established from the primary source reviewed; it does not mean the product is free, prohibitively expensive, or unavailable self-service. Entry prices must not be compared without considering geography, history, returned records, seats, export rights, and permitted downstream use.

### 3.2 Direct and adjacent competitors

| Provider / product family | Advertised offering and buyers | Published commercial model observed | Implication for this business |
|---|---|---|---|
| **Shovels** | Permit, contractor, property and development-decision intelligence; web/API/CLI. | Free 500 credits/month; Basic **$599/month, 25,000 credits**; Pro **$999/month, 50,000 credits**. One returned/exported record consumes a credit; enterprise bulk separately licensed. [S001] | A strong reference for integrated developer-accessible intelligence, not merely raw permits. |
| **PermitStack** | Permit search/history, contractor-facing workflows, exports and change delivery. | **$29/$39/$79/$149/$499 per month**; the $79 plan lists webhooks and $149 lists a new/changed sync feed. Request allowances differ by tier. [S003] | A low-price competitor already exists. Do not use only a $599 product as the pricing anchor. |
| **SignedOff** | Permit status and cited assistance; developer-facing permit resolution. | Numeric paid price not verified. Documentation distinguishes canonical resolution from a live scrape. [S005] [S006] | Canonical permit identity and evidence-based answers are already productized. |
| **BuildZoom Data / Gryd** | Permit, contractor and property data; explorer, API and bulk access. | Request-access/sales routes; numeric price not verified. [S007] | Competes on connected construction data, not just source collection. |
| **Construction Monitor** | Building and solar permit leads for construction-related selling. | Market-oriented lead products; numeric price not verified. [S008] | A feed/territory workflow is familiar to buyers. |
| **ConstructConnect Project Intelligence** | Project opportunities, planning information and related documents/contacts. | Starter **$129/month/market/seat**; Professional starts **$199/month/market/seat with annual contract**; Premium starts **$10,000/year**. Distinct from its Takeoff products. [S009] | Self-service or lower-price construction intelligence is not unoccupied. |
| **Dodge Construction Network** | Dodge One, project intelligence, API/CRM access, and IMS pre-RFP intelligence for construction participants. | Demo-led routes; numeric price not verified. [S117] | Established competitors combine public monitoring with human-verified relationships and project context. |
| **Regrid** | Parcel API, geographic/property context, optional related layers. | Self-service plans and sandbox, with higher-volume enterprise route; numeric API price not verified here. [S010] | A potential enrichment supplier as well as an adjacent competitor; redistribution rights matter. |
| **Zoneomics** | Zoning search and separate API products. | Search pricing exists; a verified API resale price was not established. [S011] | Do not equate a consumer search plan with a commercial embedded-data license. |
| **ATTOM** | Property API and broad property-related data. | API trial; paid numeric pricing not verified. [S012] | Potential buy-versus-build alternative for property context. |
| **Estated** | Now presented as part of ATTOM. | Not counted independently. [S013] | Avoid inflated competitor counts from historical brands. |
| **LightBox** | Persistent property identifier connecting parcel, address, ownership and other data; APIs, bulk and LightBox Vision. | Contact-led data offering; numeric price not verified. [S118] | A canonical property graph is already an established product category. |
| **Cotality** | Broad property intelligence and related workflows. | Specific comparable API price/coverage not verified. [S119] | Relevant adjacent incumbent, but not a basis for invented feature-by-feature comparisons. |
| **RestaurantData** | Pre-opening restaurant lead reports and researched information. | Territory/product pricing requires further inspection; vendor advertises weekly researched lead delivery. [S014] | The value proposition may depend on contact research that an automated feed does not replace. |
| **Preopening Restaurants Resource** | Searchable pre-opening leads, region selection, downloads. | Trial and Basic/Premium allowances visible; numeric territory price not verified. [S016] | Strong direct functional competition for a restaurant-activity interface. |
| **Restaurant Activity Report / Activity Report Management** | Restaurant-opening activity and research-led lead services. | Numeric price not verified; research process described. [S017] [S018] | Do not assume source aggregation equals the complete deliverable. |
| **Datassential** | Food-service/distributor intelligence. | Demo-led product route; numeric comparable price not verified. [S019] | Buyers may already purchase broader market intelligence rather than standalone openings. |
| **Salesgenie / Data Axle** | Food/restaurant business lists and targeting. | Exact current comparable package not verified. [S020] | A substitute for account finding, even when not an early-event specialist. |
| **PredictLeads** | Company observations and change-oriented data, developer access. | 100 free credits/month; initial paid band **$0.04/credit, $40 minimum**, with lower unit prices at higher volume. Endpoint units vary. [S021] | Temporal commercial data APIs are a real but competitive category. |
| **BrightQuery** | Government-derived business/company intelligence APIs. | Numeric price not verified. [S022] | Another competitor for company-reference and event layers. |
| **SalesLeads industrial project reports** | Industrial expansion/project intelligence for suppliers and service providers. | Basic/paid product routes; paid numerical price not verified. [S023] [S024] | Adjacent expansion events are not a blank market either. |
| **Harbor Compliance** | License management software and separately managed licensing services. | Demo/service-led; numeric software price not verified. [S025] [S026] | License lifecycle data is different from undertaking a customer's compliance work. |
| **Middesk** | Business verification and related workflows. | Comparable public numeric price not verified. [S027] | Avoid competing in regulated verification without the required product/legal apparatus. |
| **HigherGov** | Government opportunity and market intelligence. | Starter **$500/year**; Standard **$2,500/year**; enterprise/custom options. [S028] | A new procurement feed cannot assume that useful incumbents are all expensive. |
| **GovSpend** | Government purchasing/market intelligence. | Annual subscription; price tailored to requirements. [S029] | Higher-value data may come with a sales process outside the founder's preference. |
| **Citylitics** | Public-infrastructure and earlier purchasing-intent intelligence. | Numeric price not verified. [S030] | Pre-RFP inference is already commercially contested. |
| **Ontopical / SOVRA** | Local-government discussion/intent intelligence. | Numeric price not verified. [S032] | Agendas, meetings and intent detection are not unique inputs. |
| **OpenSanctions** | Reconciled data with source provenance and a hosted matching API in a different domain. | Hosted API advertises **€0.10/query**; commercial bulk data requires appropriate licensing. [S033] [S034] | An instructive architecture/business analogue, not a recommendation to enter sanctions compliance. |

Vendor volume claims should remain in the evidence ledger rather than be promoted to market-size facts. For example, RestaurantData's published weekly lead counts demonstrate what it advertises, not what share of Florida is commercially usable, how many customers pay, or how profitable a competing service would be. Related brands, partnerships and white-label products must not be treated as independent evidence of multiple markets. GovSpend and Citylitics announced a partnership; that is not a merger. [S031]

### 3.3 The competitive test that matters

Purchase or lawfully access appropriate competitor samples **only under terms permitting the intended evaluation**. Compare within the same geography, event definition, observation window and buyer task. Do not scrape restricted competitor platforms to bootstrap a substitute; RestaurantData's terms explicitly restrict competing uses of its nonpublic data. [S015]

For each matched case record:

```text
case identity; first observable evidence; our first delivery; comparator first delivery;
correct establishment/site; actual administrative event; later corroboration;
material false positives; duplicate alerts; usable business contact route;
customer action; source citation quality; effective cost per useful unique case.
```

Run three baselines: direct official files plus a spreadsheet; the cheapest relevant API; and the established specialist product. Also test an ordinary user employing a general AI tool on public sources. The question is not whether the founder's machinery is sophisticated. It is whether the result is worth paying for relative to these alternatives.

A lower price can win even without superior coverage. More features can win even without novel data. But the experiment must show which difference matters. An expensive competitor is not proof that a budget version will acquire customers cheaply; a cheap competitor is not proof that a focused, higher-value workflow cannot charge more.

---

<a id="section-04"></a>

## 4. Customer selection and the initial commercial offer

### 4.1 Choose buyers by the timing of their purchase opportunity

The following are **buyer hypotheses**, not validated customers.

| Candidate buyer | Likely useful event | Product benefit to test | Why it may fail |
|---|---|---|---|
| Local/regional restaurant cleaning, sanitation or dish-machine supplier | New operation, ownership change, remodel/reopening activity. | Territory prospecting and account prioritization. | Contract already arranged; public contact incomplete; territory too small. |
| Food-service distributor or specialist supplier | New or changed operation with a plausible menu/category fit. | Discover accounts and keep prospect lists current. | Existing salesperson networks discover the same cases earlier. |
| Restaurant-focused digital agency | New brand/site/ownership changes. | Identify launch or rebrand projects and follow progress. | Low budgets, intense competition, poor fit without owner contact. |
| Equipment dealer/manufacturer's rep | Early plan/construction activity. | Enter a project before purchase/specification choices close. | Approved plan review may arrive after the purchase decision. |
| POS/payments reseller | Opening or ownership change. | Prioritize businesses still choosing systems. | Provider may already be selected; automated marketing may be unwelcome. |
| Developer building vertical software | Normalized records, entities and change feed. | Avoid maintaining institutional source adapters. | Low willingness to pay for a small geography; high integration/support demands. |

Owens Distributors' published product materials provide a concrete example of the restaurant/hospitality supply category in Central Florida. They do **not** establish buying interest in this proposed product. [S116]

The first buyer segment should be chosen after an asynchronous sample test across two or three of these categories. The recommendation is to prioritize **recurring operational suppliers and narrow agencies** over equipment finance or underwriting, because the first data sources do not establish creditworthiness or financing need, and major capital-equipment decisions may occur earlier than the available signal.

### 4.2 The first paid product should be a work queue, not a graph browser

The default screen is a list of relevant **cases**, not every source row. Each card shows the trade name if documented, location, event class, official evidence, first observed date, material updates, confidence/uncertainty notes, and source freshness. A customer chooses territory, establishment types, and event classes; saves or excludes a case; and exports a fixed CSV format.

Keep the workflow short:

```text
landing page → inspect real permitted examples → choose territory → see actual coverage
→ create account → select monthly plan → view cases → save filter → receive digest
```

The API is a first-class delivery mechanism, but the initial restaurant-supplier customer may never call it. **Self-service is a purchase/onboarding property, not a synonym for developer-first.** A small UI and CSV can broaden the buyer pool while sharing all backend logic.

### 4.3 Initial event labels

Use labels whose meaning can be defended directly:

- **New license activity observed:** newly encountered qualifying source record; distinguishes historical import from newly published activity.
- **Ownership-change activity recorded:** official administrative evidence of a change, without inventing beneficial owners.
- **Food-service plan-review activity recorded:** relevant source event with exact source status and type displayed.
- **Material project update:** a meaningful new phase, address correction, changed status or added corroborating record.

Do not initially sell inspection violations or emergency closures as “regulatory-risk scoring.” Those involve a different customer promise, error cost and privacy/reputation risk. Operational inspection observations may be useful for internal timeline corroboration, with the source's temporal limitations respected.

### 4.4 Exclusions that preserve the business model

Exclude custom “find me the decision-maker” research; individual credit, insurance or employment eligibility decisions; automatic cold-email campaigns; guaranteed exhaustive jurisdiction coverage; custom account-specific ontologies; proprietary customer-data merges before purchase; and source additions tied to one contract.

Customer imports can later support private saved-account matching through a fixed schema. They must never silently become a shared enrichment corpus. A feature request is accepted when it improves the standard product for a meaningful cohort, not because a large customer requests custom delivery.

---

<a id="section-05"></a>

## 5. Product ladder and pricing hypotheses

All prices in this section are **proposals to test**, not measured willingness to pay. Keep introductory pricing simple; add another SKU only when a real buyer segment requires it.

### 5.1 Proposed starting ladder

| Plan | Proposed monthly price | Proposed scope | Boundary |
|---|---:|---|---|
| Preview | $0 | A limited selection of current evidence-backed cases; coverage map; schema/docs; small sandbox. | No mass extraction or personal-contact list. |
| Territory Events | **$99** | One predefined service territory, all qualifying cases in that territory, saved filters, weekly digest and bounded CSV export. | Actual observed event availability is displayed; no guaranteed number of new businesses. |
| Florida Events | **$249** | Covered Florida scope, several saved territories/users, material updates and larger exports. | Coverage remains defined by admitted sources and event types, not “all Florida businesses.” |
| Developer Data | **$49** | Normalized records/API sandbox-to-production tier with modest returned-record allowance. | No resale license, unbounded sync or expensive on-demand research. |
| Developer Events | **$199** | Event API plus change cursor and webhooks, with a meaningful included record allowance. | Meter material records/events, not every poll, retry or empty result. |

Do **not** launch all five simultaneously. First offer a preview and one event subscription; open the developer plan when two independent developers can activate using the standard docs. A statewide product can be operationally simpler than numerous custom geographic quotes. Territory boundaries must be deterministic and visible before payment.

### 5.2 Why not promise a national bargain API immediately?

The low-end raw-data price floor is already visible in the competitor matrix. A new product may still win through better schema, more honest freshness, reliable delta delivery, source-level evidence, or coverage the alternative lacks. But data ingestion is a shared fixed cost; a $29–$49 subscription does not subsidize it meaningfully until enough customers actually subscribe.

“Raw data pays for the graph” is therefore a conditional financing mechanism, not an assumption. Separate reporting must show revenue and costs for raw-data versus event customers. Do not burden the first profitable SKU with a speculative national collection program.

### 5.3 Metering and resale policy

For human territory plans, charge for the territory/workflow rather than making customers ration each click. For developers, choose one understandable primary meter: returned normalized record or delivered material event. Publish how historical backfills, pagination, repeat downloads, entity expansions and event corrections are counted.

Design retries to be free within an idempotency window. Corrections and retractions of previously billed events should not generate additional charges. A bulk export that creates a reusable customer copy has different economics and licensing implications from interactive search; define it explicitly rather than hiding it behind an unlimited API key.

A standard commercial license can prohibit resale of the raw dataset while allowing the customer's internal use or an approved embedded output. It cannot grant rights that the upstream source did not grant. Rights-sensitive fields may be omitted from particular tiers or sources.

### 5.4 Avoid an early freemium cost trap

Free preview should be cached and cheap. No general agentic investigation, arbitrary URL crawling, private-document ingestion, or unrestricted natural-language query execution belongs in the free tier. A useful example, sample JSON, a small historical slice and a real coverage report can establish credibility without funding someone's bulk ingestion job.

---

<a id="section-06"></a>

## 6. Go-to-market as an instrumented system

### 6.1 Two acquisition tracks, not ten

**Human-user track:** high-intent search and narrowly relevant content lead to a territory-specific sample and paid feed. Candidate query themes include food-service license updates, new restaurant activity in a named covered region, and restaurant-opening leads. These are query hypotheses; no keyword-volume dataset was purchased or measured here.

**Developer track:** documented endpoints, a public schema/adapter repository, working request examples, a small SDK, reproducible datasets where redistribution is permitted, and useful engineering articles lead to API signup. The demonstration should answer a real job rather than advertise “AI-native knowledge graph.”

Do not rely on autonomous-agent marketplaces as the primary acquisition engine. An MCP interface can be added cheaply once the REST API is stable, but a discovery protocol is not evidence of paying demand.

### 6.2 Programmatic pages must be useful before they are numerous

Publish pages for genuinely covered territories and event types. Each needs live or recently updated useful information, source dates, coverage qualifications, a meaningful sample, and clear product access. Do not create thousands of empty city pages, lightly rewritten jurisdiction summaries, or fabricated “best” lists. Google explicitly treats certain scaled content practices as spam. [S108]

Make the coverage page a commercial asset: sources monitored, jurisdictions served, actual data-through dates, which event classes can be detected, and which cannot. This can differentiate a small product without pretending it is nationally complete.

### 6.3 Instrument the full funnel

Capture consent-appropriate, minimal product analytics for:

```text
qualified landing session → sample inspected → territory selected → account created
→ first useful case viewed → saved filter/export/API success → paid subscription
→ second-session use → first renewal → continued use/renewal
```

Measure at customer-account level, not just page-view volume. “API requests” can be inflated by polling or one evaluation script. Define developer activation as a successful documented request, a retrieved useful result, and a repeat integration use—not token creation.

For human customers, ask a short asynchronous in-product question on sampled cases: useful / duplicate / too late / wrong category / cannot contact / wrong business / not actually new. Avoid asking every user to provide unpaid training labor on every record.

### 6.4 Minimum viable sales research without a relationship-led company

Self-service does not mean no contact with users while discovering product-market fit. Use a small number of asynchronous trial invitations or a transparent paid landing-page test, with a standard offer. The founder does not conduct open-ended consulting discovery or negotiate custom scope.

A commercially meaningful early gate is **five unrelated self-service paying accounts**, at least three of which renew once and actually use the product. This is a proposed screening threshold, not proof of long-term retention. If the only paying accounts require founder calls, custom sources or manual contacts, the experiment has validated a different business than the one requested.

### 6.5 Acquisition economics to measure

Illustrative example: a $139 monthly account at 80% contribution margin produces about $111 per month before shared overhead. A six-month contribution-payback ceiling implies acquisition cost near $667. At $4 per qualified paid-search visit, a 1% visitor-to-paid conversion implies $400 acquisition cost; 0.3% implies roughly $1,333. These are calculations under hypothetical inputs, not observed advertising prices or conversion rates.

At 5% monthly customer churn, 60 accounts require approximately three replacement accounts per month merely to remain level; 180 accounts require nine. Organic distribution also consumes founder work. A passive-looking subscription product can still require a substantial continuous acquisition machine.

### 6.6 Channels deliberately deferred

Defer broad paid social, a sales-development team, conference selling, bespoke reseller arrangements, ten CRM connectors, affiliate complexity, and marketplace proliferation. Begin with CSV, generic signed webhooks and one documented API. Add a CRM integration only when a recurring cohort of paying users is blocked without it.

No automated outreach feature should be shipped by treating public business information as blanket permission to contact people. The FTC's CAN-SPAM guidance applies to commercial email, including business-to-business messages; other applicable rules still require review. The initial product should deliver intelligence, not operate customers' campaigns. [S115]

---

<a id="section-07"></a>

## 7. Economic model and operating constraints

### 7.1 Unit of analysis

Track economics at three levels:

**Source family:** acquisition/licensing, storage, refresh requests, repair work, normalization and review cost.

**Product:** share of source costs, incremental computation, delivery, support, refunds, billing costs and acquisition.

**Company:** shared infrastructure, development tooling, legal/security work, founder labor and experiments.

Do not declare high gross margin by placing all human data correction in “R&D.” Maintenance required to keep sold data usable is part of delivery economics even if the founder performs it.

### 7.2 Illustrative steady-state scenarios

The following are transparent assumptions, not forecasts. Direct variable delivery/billing cost is modeled at 8% of revenue. “Platform/data/tooling” includes shared operating services and recurring AI use, but not an initial build. Founder labor is valued at $125/hour solely as an explicit opportunity-cost assumption.

| Monthly metric | Small / not viable | Developing | Potentially attractive |
|---|---:|---:|---:|
| Paying accounts | 10 | 60 | 180 |
| Average revenue/account | $99 | $139 | $159 |
| Revenue | $990 | $8,340 | $28,620 |
| Variable cost, 8% | $79 | $667 | $2,290 |
| Shared platform/data/tooling | $900 | $1,900 | $4,200 |
| Acquisition/content spending | $500 | $1,800 | $4,800 |
| Cash before founder/tax/build recovery | **−$489** | **$3,973** | **$17,330** |
| Founder operating hours | 40 | 40 | 44 |
| Founder labor valuation | $5,000 | $5,000 | $5,500 |
| Economic surplus before tax/build recovery | **−$5,489** | **−$1,027** | **$11,830** |

The positive scenario is attractive only if its customer count, price, acquisition cost and low human workload are achieved together. It is not evidence that 180 such customers are currently reachable. Fixed costs may be higher, especially with licensed inputs or production browser workloads.

### 7.3 Cost equations to implement in the operating dashboard

```text
source_cost_month = access_fees + download/egress + storage + compute
                  + model_cost + reviewed_cases * minutes_per_case * labor_rate/60
                  + repair_hours * labor_rate

product_contribution = revenue - refunds - payment_cost - variable_delivery_cost
                     - allocated_ongoing_source_cost - attributable_support

incremental_source_value = incremental_retained_product_contribution
                         + contribution_from_new_customers
                         - incremental_source_cost
```

Do not add speculative “graph option value” to cash available for spending. Record it separately as an investment thesis with evidence required. A source that benefits four products is not automatically four times as valuable: the same customer and revenue may be counted repeatedly.

### 7.4 Human-operation budget

A proposed mature weekly budget is two hours of source/quality review, two hours of support and billing, two hours of acquisition/content decisions, two hours of maintenance/release work, and two hours of contingency. Expansion work requires an explicit additional budget or must replace some of those hours.

At five minutes per ambiguous case, 25 reviewed cases consume about two hours. Two hundred cases consume almost seventeen hours. Therefore auto-approval thresholds, abstention, source quarantine, and selective rather than exhaustive manual investigation are economic design requirements.

Track median and 95th-percentile weekly labor. A five-hour average with a monthly forty-hour incident is not the low-maintenance business the founder wants. Source diversification helps only when failures are not strongly correlated through the same platform or upstream institution.

### 7.5 Why UCC is not a cheap default extension

Texas publishes a concrete bulk route: a monthly master unload priced at **$1,150**, daily data at **$65/day**, images at **$65/day**, or daily data plus images at **$90/day**. Under an illustrative thirty-purchase-day assumption, data-only updates would cost $1,950 before the initial/master purchase, storage or processing. The actual purchase schedule must be verified. [S066]

This does not make UCC unattractive forever. It makes it a separately underwritten source business requiring higher value, sufficient demand, and precise legal/semantic understanding. It should not consume the early budget simply because a JSON ingestion adapter is easy.

---

<a id="section-08"></a>

## 8. Legal, licensing and source-admission boundaries

This is an engineering risk framework, **not legal advice or a conclusion that any specific commercial use is permitted**. Budget a source- and field-specific review before commercial collection/redistribution.

### 8.1 Public access is not the same as every downstream right

Federal government-work principles cannot simply be projected onto state/local data, third-party attachments, licensed geographic enrichment, personal details, or website terms. U.S. government guidance explicitly distinguishes federal from state/local copyright situations. [S109]

A source admission record must separately answer:

```text
May we access automatically?
May we cache raw material, and for how long?
May we extract factual fields?
May we redistribute records or substantial subsets?
May we publish derived events and supporting excerpts?
May customers embed or resell the output?
Which attribution, notice, suppression or deletion duties apply?
Which fields require restriction or exclusion?
```

A portal's public search UI is not proof of authorized bulk API use. A commercial data license for internal analytics is not necessarily a license to expose its fields through a competing API. A right to keep facts is not necessarily a right to republish architectural plans or meeting-video clips.

### 8.2 Field-level restrictions

Prefer organization-level facts and public establishment addresses. Exclude dates of birth, personal training records, personal home addresses, signatures, personal emails/phones, and unnecessary natural-person identities from the initial product. A sole proprietor's apparently business-oriented record may still contain personal information.

Washington's public-records law contains a restriction concerning lists of individuals requested for commercial purposes. That requires a source-, field- and purpose-specific review; it is not a blanket prohibition on every commercial use of Washington business data. Seattle should therefore be a technical research candidate, not an automatically admitted commercial source. [S110]

California's data-broker framework and DROP obligations require an applicability analysis when collecting and selling information about people. Do not assume a “B2B” label automatically resolves the issue, or that every company-data product necessarily falls within the same rules. [S111] [S112]

### 8.3 Enforce policy in the data plane

Every assertion and output must retain a policy lineage: originating source, admitted use, redistribution status, attribution requirement, retention class and suppression status. Export decisions must evaluate the policies of all contributing inputs, not merely the final entity table.

A derived event cannot be used to launder a restricted input. Where one independently lawful source supports the same fact, the output must preserve the evidence route actually used. Legal deletion/suppression overrides ordinary immutability: the system needs restricted tombstones, derivative invalidation and a documented erasure workflow.

### 8.4 Source admission states

Use explicit states: `discovered → provenance_checked → access_reviewed → rights_reviewed → sampled → qualified → active`, with `quarantined`, `suspended` and `retired` available at every later point. A connector-generation agent cannot promote a source beyond its authorized state.

Record a review owner and expiry/recheck date even in a solo company. “No license found” is **unresolved**, not public domain. Preserve a dated hash or lawful snapshot of relevant terms so a future change is detectable; do not claim this dossier itself captured every terms page.

---
<a id="section-09"></a>

## 9. Systematic source discovery: build a registry of publishing systems

### 9.1 Discover institutions, datasets and streams separately

The discovery problem is not “find every page containing restaurant or permit.” It is to identify the authority responsible for a class of records, its publishing systems, the streams those systems expose, and the geographic and temporal scope of each stream.

Use separate objects:

```text
jurisdiction       = a geographic or administrative authority, with effective dates
institution        = the organization that creates or publishes records
publishing_system  = a portal, catalog, file server or authorized API deployment
source_dataset     = a named dataset or collection with documented semantics
source_stream      = a versioned extraction contract for a particular publication
source_alias       = a mirror, view, renamed URL or migrated endpoint
coverage_claim     = which record universe and time interval the stream represents
```

A city portal and a county portal are not interchangeable. A county source may cover only unincorporated territory. A state license may regulate businesses with locations outside that state. The field called `city` may be a mailing locality rather than municipal jurisdiction. An official-looking data catalog may contain community-created views.

### 9.2 Seed discovery with authoritative directories, then follow institutional links

The CISA `.gov` registry is a useful regularly updated starting list of government domains and organizations. It is not an exhaustive directory of every agency, special district, nonprofit, university or contractor-operated public portal. [S069]

For each launch coverage cell, build an authority map before crawling:

| Record family | Likely publishing authority to investigate | Discovery questions |
|---|---|---|
| Building/trade permits | City or county building department; development services. | Which authority issues permits at this site? Are applications, issued permits, revisions and inspections separate? |
| Planning/zoning | Planning department, zoning board, clerk, legislative meeting system. | Are applications, agendas, decisions and ordinances linked by a persistent case ID? |
| Food-service licensing | State department or local health authority, depending on jurisdiction/category. | Which establishment classes are included or excluded? Is the record location- or operator-based? |
| Business tax/operating license | City/county revenue, finance or licensing office. | Is this an operating permission, annual tax account, registration or location certificate? |
| Contractor credentials | State licensing board, labor department, local licensing office. | Is the credential held by a business or a person? What does active status mean? |
| Corporate registration | Secretary of State or analogous business registry. | Is bulk access available, and does a registered agent address dominate the file? |
| Property and parcel | Assessor, property appraiser, recorder, GIS department. | Are parcels current or historical? What does the owner/address field represent? |
| UCC | State filing office; some filings involve local recording rules. | Are initial filings, amendments, images and certified searches separate products? |
| Public procurement | Purchasing department, finance, legislative clerk, procurement portal. | Are plans, solicitations, awards, amendments and spending distinct streams? |
| Nonprofit activity | IRS, institutional disclosures, campus/capital planning, local permit authorities. | Does the material identify a legal nonprofit, operating site, or future project? |

The authority mapping is reusable knowledge. Do not make customers supply it during onboarding.

### 9.3 A bounded discovery workflow

1. Start from an admitted institutional homepage or known official directory entry.
2. Follow links for open data, GIS, permits, licenses, public records, reports, downloads and meeting agendas.
3. Detect platform families using hostnames, metadata and documented endpoints, not unrestricted endpoint guessing.
4. Read dataset descriptions, update notices, column layouts, licenses/terms, contact information and archive structure.
5. Identify the primary dataset behind mirrors and filtered views.
6. Produce a **candidate source card** with URLs, publisher evidence, likely fields, coverage, cadence, access requirements, rights questions and expected downstream events.
7. Sample only after policy approval; generate a source contract and test fixtures.
8. Promote only after completeness, semantics, operational cost and event utility are evaluated.

Use search engines for discovery, not as the primary database. Search result snippets can be stale, partial or misclassified. A model may propose candidate portals, but its output is a hypothesis until a first-party link establishes provenance.

### 9.4 Portal-family playbooks

**Socrata/Tyler open data.** Use the discovery/catalog API to locate candidates, then inspect dataset metadata and ownership. Record dataset ID, domain, field machine names, data types, view lineage, data-updated timestamps and available query behavior. Catalog discovery is not proof of semantic completeness. [S070]

**ArcGIS.** Distinguish the portal item from its feature service and individual layers. Inspect owner, terms, extent, spatial reference, field domains, layer capabilities and pagination support. A MapServer map may not offer the same access as a queryable FeatureServer. Preserve the official item-to-service link as provenance. [S074]

**CKAN.** Enumerate package metadata and resources; prefer documented downloadable resources. The DataStore is optional, and resource URLs may point to external hosts or static files. Treat CKAN as a catalog, not a universal row-query interface. Pin behavior to each deployment rather than assuming the documentation version matches every portal. [S072]

**DCAT catalogs.** Harvest catalog metadata and distributions, but distinguish metadata schema from a standardized business-record schema. DCAT-US versions coexist; recognizing a catalog does not normalize permit or license statuses. [S075] [S076]

**Accela and similar permitting systems.** A public Citizen Access interface does not entitle the collector to a privileged developer API. Accela's documented API uses an agency and authorization context. Prefer authorized APIs or official bulk reports; do not bypass authentication, challenge pages or rate restrictions. [S079] [S080]

**Legistar.** Model clients, matters, events, agenda items, attachments, histories and actions separately. An agenda item, a staff recommendation and an adopted action are not interchangeable. Use documented read-only endpoints and preserve related identifiers. [S077] [S078]

**Static files and reports.** Discover download links from current landing pages instead of inventing fiscal-year filenames. Record content type, byte size, last-modified metadata, source “run date,” header order, encoding, archive coverage and whether the file is cumulative or incremental. A workbook tab can change without its URL changing.

**Document-only institutions.** Admit PDFs, scanned records and video only when their marginal event value justifies extraction and review cost. Embedded text and structured attachments come first; image/OCR work is a fallback. A source that requires interpreting bespoke drawings for every case is a different operating model than a weekly tabular feed.

### 9.5 Source prioritization without false precision

Prioritize candidates by expected useful incremental cases, additional decision lead time, source uniqueness, access/rights confidence and contribution to current customers. Penalize recurring human interpretation, login dependency, source instability, low publication frequency and hard-to-reconcile identity.

Do not prioritize simply by rows, cities, portals or apparent fragmentation. A statewide file with several related record types may be more valuable than fifty unrelated municipal scrapers. A second source describing the same event may improve confidence but contribute no new coverage; record those benefits separately.

---

<a id="section-10"></a>

## 10. Initial source portfolio and geographic sequencing

### 10.1 Florida foundation: the first source family

Treat DBPR's food-service streams as distinct contracts with a shared institutional profile. Retrieve and profile current files plus a bounded historical window sufficient to distinguish newly observed activity from long-standing operations. Preserve fiscal-year boundaries and source run dates. The published download guidance describes weekly refreshes with possible maintenance delays; delivery promises must reflect that upstream cadence. [S039]

The official layouts distinguish facility and mailing information, establishment/license categories, location-related license numbers, owner-related identifiers, and inspection visits. Their actual appearance in downloaded files must be checked before assigning production keys. [S038]

Proposed ingestion order:

| Order | Stream | First purpose | Main admission/semantic check |
|---|---|---|---|
| 1 | Current active food-service licenses | Establish a current source-defined population and identity anchors. | Coverage and category exclusions; active-only selection; address roles. |
| 2 | New-establishment records | Identify qualifying administrative activity. | Approval/publication timing; duplication with active records; new application versus new operation. |
| 3 | Ownership-change records | Separate changed operator from a new physical establishment. | Owner identifier changes; continuity of location and license. |
| 4 | Plan-review records | Add project context and potentially earlier signals. | Pending versus approved availability; remodel/reopening versus new construction. |
| 5 | Historical counterparts | Establish prior-known identities and activity. | Archive gaps; changing layouts; backfill does not create historic observation timestamps. |
| 6 | Inspections and visit chains | Add selected operational corroboration and outcome evidence. | Initial visit versus callback; first observed inspection is not proof of opening. |

The division does not represent every food-related establishment under every Florida regulatory regime. Launch scope must say **covered DBPR food-service categories**, not “all restaurants, grocery stores, food businesses and kitchens.” The program's own scope descriptions should guide exclusions; expansion to other authorities is a separate source-admission task. [S041]

### 10.2 Florida local enrichment: deliberately bounded

The next source should solve an observed weakness in the first feed. If DBPR activity arrives too late, investigate local applications or development cases that precede it. If identity is ambiguous, add an official local permit or business-tax record that links a trade name, site and applicant. Do not add local data merely to increase source count.

Official Orlando pages link permitting data and permit-status lookup by project/address/permit/parcel identifiers. Orange County's Fast Track is a distinct portal, and its development Atlas offers another public project-information surface. These are discovered routes, not validated bulk connectors. [S054] [S055] [S056] [S057]

Hillsborough's current records point to HillsGovHub; its earlier records have a separate historical search route. The City of Tampa has its own Accela deployment. A collector must not equate a Tampa postal address with City of Tampa permit jurisdiction, or treat a county and city response as duplicate evidence without examining identifiers and scope. [S058] [S059] [S060] [S061]

Before implementation, choose **one** local enrichment cell using a recorded test: actual source access, lawful reuse, overlap with DBPR cases, additional lead time or identity resolution, and expected maintenance. Candidate names are not a commitment to support all of them.

### 10.3 Chicago as a portability test, not a simultaneous expansion campaign

Chicago offers a useful separate dataset family for testing whether the canonical model survives a different jurisdiction. The small license sample inspected here included term-level identifiers, account/site identifiers, application types and business locations outside Chicago. A universal “registration equals local opening” rule would fail immediately. [S043]

The food-inspection sample also showed records for the same business/site/date associated with different license numbers. These cannot automatically be collapsed as duplicate visits or duplicate establishments. [S046]

Use Chicago to validate the separation of institution, legal party, site, license term, establishment and observation. The active-license view and historical register have different universes. Building permits are another source family; their metadata was located, but complete rows were not profiled in this research. [S044] [S045]

Only launch a Chicago customer product after the Florida slice is commercially or technically decisive. A portability experiment can use limited admitted samples without creating a second operational business.

### 10.4 Other jurisdictions: useful but not first commitments

| Candidate | Documentary finding | Engineering/product consequence |
|---|---|---|
| Seattle | Building-permit dataset plus an issued-only view; active business-license dataset. [S047] [S048] [S049] | Views are not independent sources; active-only data omits inactive history; rights review includes Washington-specific issues. |
| Austin | Official dataset is issued construction permits. [S050] [S051] | Useful permit activity; not evidence of complete pending-application coverage. |
| New York City | DOB NOW approved permits and legacy permit issuance are distinct source systems. [S052] [S053] | System migration, identifiers, revisions and overlapping coverage require careful bridging. |
| California CSLB | Bulk contractor listings and supporting files are available. [S062] | Technically attractive, but geographically disconnected from the first product unless buyer demand warrants it. |
| Texas UCC | Documented paid JSON bulk route exists. [S066] | Technical access is tractable; cost and interpretation, not merely scraping, dominate the decision. |

### 10.5 Source coverage as a first-class product object

Expose a coverage matrix by jurisdiction, record family, event type, earliest available date, last successful collection, publisher run date, completeness class and known exclusions. A record count is not a coverage metric without a denominator.

Keep these statuses distinct: `not_supported`, `supported_current`, `historical_only`, `delayed`, `partially_available`, `quarantined`, `rights_restricted`. Do not silently serve old data as current after an upstream failure.

---

<a id="section-11"></a>

## 11. Canonical ontology: a temporal graph without premature graph infrastructure

### 11.1 A graph is a model, not a mandatory database purchase

Begin with an object store, partitioned analytical files, and PostgreSQL/PostGIS. Explicit typed nodes, relationships, assertions and event versions are enough to implement the relevant graph semantics. Add a graph engine only after representative queries demonstrate a need that the initial storage model cannot meet economically.

The first core entities should be:

```text
Institution, Jurisdiction, SourceStream
LegalOrganization, BusinessIdentity/TradeName, Brand
Site, Address, Building, Parcel, Unit
EstablishmentEpisode
License, LicenseTerm, Credential
Application, Permit, PermitRevision, Project
Inspection, InspectionVisit
Document, Observation, Assertion
CommercialCase, CommercialEvent, EventVersion
```

Later additions include UCC filing chains, procurement processes, awards, institutional projects, and explicit ownership statements. They should not be stuffed into generic `company` or `event` objects without type-specific semantics.

### 11.2 The most important distinction: an establishment is not just a company at an address

A legal organization can operate several establishments. Several brands can use the same kitchen. A site can host successive businesses. A license can persist through some changes or be replaced under others. A registered office can be unrelated to a selling location. A chain brand is not the same entity as a franchisee or legal registrant.

Use an **EstablishmentEpisode** for an operating/business presence at a site over an interval. Relationships can say `operated_by`, `uses_trade_name`, `located_at`, `authorized_by_license`, and `associated_with_project`, each with provenance and validity. A change in operator does not require pretending the physical site is new.

Where continuity is uncertain, preserve separate candidates and a possible-continuity edge. Do not merge merely to make the UI look complete. A provisional case can be commercially useful while the legal-entity link remains unknown.

### 11.3 Project identity is different from permit identity

A project can involve a master building permit, trade permits, revisions, inspections, planning applications and several parcels. A permit can cover work too small or ambiguous to group confidently. Project assignment is an inferred relationship with evidence—not an equality operation on permit rows.

Avoid double-counting valuation by summing parent and trade permit values. Store source valuation with its basis, currency, reported scope and whether it appears to be a whole-project amount. Do not translate every permit valuation into expected contract revenue or completed construction value.

### 11.4 Namespaced identifiers and reference data

Identifiers must carry namespace, issuer, type and relevant version/time context. Preserve leading zeros and original formatting. A numeric license value from one jurisdiction is not globally unique. A parcel identifier is county- or system-specific and may change after subdivision or consolidation.

Use internal stable IDs that do not expose meaning in their bits. Maintain mappings from `(source_stream, native_key, source_record_kind)` to source records, and separately from source records to canonical entities. Do not hash a mutable address/name to create an irreversible business identity.

External reference IDs—such as a GERS ID, LEI or licensed property ID—are **assertions or mappings**, not proof that all other identity questions are solved. GLEIF provides API and bulk data for LEI-bearing entities, which is valuable reference infrastructure but not a comprehensive registry of every small business. [S083] [S084]

### 11.5 Geography must preserve roles and precision

Store address role (`physical`, `mailing`, `registered_office`, `project_site`, `unknown`), parsed components, original string, country/state, jurisdiction, unit and geocoding quality. Store points, site/building boundaries and parcels as different geometries.

A centroid or geocoded street-range point is not a rooftop or unit-level location. For distance matching, use appropriate geographic/projected units; PostGIS distinguishes geometry units from geography's distance semantics. [S106]

Do not force ZIP codes to act as municipal boundaries. Do not assign a project to the nearest parcel when a geometry spans several parcels. A unit omitted from one source is unknown, not equal to every unit in the building.

---

<a id="section-12"></a>

## 12. Observation, assertion and time model

### 12.1 Keep raw observations separate from resolved facts

An **observation** records what a source supplied and when the system saw it. An **assertion** expresses a typed claim extracted from that observation. A **resolution decision** assigns or links it to canonical entities. An **event** summarizes a material change or supported interpretation. These are separately versioned.

This structure draws on the useful distinction between source-backed statements and resolved entities in FollowTheMoney, and on provenance concepts formalized by W3C PROV. It does not require importing a complete external ontology or using RDF as the production store. [S102] [S103]

### 12.2 At least four different clocks

| Clock | Meaning | Common failure |
|---|---|---|
| Source effective/occurrence time | When the source says the administrative event happened. | Treating an application date as publication date. |
| Source publication/update time | When the publisher released or changed the material, if documented. | Assuming a web server's `Last-Modified` is the record's business event time. |
| Our observation/system time | When our system actually retrieved/accepted it. | Backdating observation time during a historical import. |
| Inference/model time | When a particular mapping, resolution or event version was produced. | Replacing old results without preserving what users saw then. |

Keep unknown times null. Preserve date-only precision rather than manufacturing a UTC midnight instant. Record source timezone and uncertainty where relevant. For intervals, distinguish a measured range from an imprecise date estimate.

### 12.3 Minimal storage layout

The following is a **logical design**, not a ready-to-run migration:

```text
source_stream
  id, institution_id, dataset_id, adapter_family, contract_version,
  rights_policy_id, coverage_definition, cadence_policy, admission_state

fetch_run
  id, source_stream_id, started_at, finished_at, request_manifest,
  snapshot_token, completeness_status, expected_count, observed_count,
  byte_count, status, failure_class, adapter_version

raw_object
  id, content_hash, storage_uri, media_type, size, fetched_at,
  source_url, run_id, retention_policy, access_policy

source_record_version
  id, source_stream_id, native_key, record_kind, raw_object_id,
  raw_locator, semantic_hash, extracted_payload, source_times,
  observed_at, parser_version, supersedes_id, quarantine_status

entity
  id, entity_type, created_at, lifecycle_state

assertion
  id, subject_candidate_id, predicate, typed_value_or_object,
  evidence_record_version_id, source_effective_interval,
  system_known_from, system_known_to, precision, authority_profile,
  extraction_version, policy_lineage

resolution_decision
  id, input_records_or_entities, relationship_type, decision,
  evidence, feature_version, model_or_rule_version, reviewed_by,
  known_from, known_to, supersedes_id

event_version
  event_id, version, case_id, event_type, payload,
  evidence_ids, resolution_snapshot_id, rule_version,
  occurred_interval, first_observed_at, published_at,
  operation, supersedes_version, retraction_reason, access_policy
```

Use typed tables or constrained extension payloads for domain-specific values, not arbitrary unvalidated JSON for all business semantics. Analytical Parquet outputs can carry wide denormalized views without becoming the sole system of record.

### 12.4 Bitemporal behavior

When a record is corrected, preserve the prior assertion's system-known interval and create a new assertion/version. The valid interval may also change. This lets the system answer both “What do we currently believe happened in September?” and “What did we believe on 2 October about September?”

A late filing is not a new real-world event on the day we fetch it. A newly discovered historical record is an **observation addition**, usually suppressed from the live commercial feed or clearly labeled as a historical addition. A backfilled dataset cannot be used to prove that the product would have delivered an early signal in the past.

An entity split must be reversible. A permanent alias/redirect should not erase the resolution history, and a split may require multiple successor candidates rather than a single redirect. Preserve stable event IDs and deliver corrections when a case is reassigned.

### 12.5 Rights-aware immutability

“Immutable raw storage” is an engineering default, not a claim that deletion is impossible. Use retention controls and legal suppression workflows. After a legitimate erasure requirement, keep only the minimally permitted audit/tombstone information and invalidate derived outputs as required. Raw data must not be accessible through a public evidence endpoint by guessing an object-storage URL.

---

<a id="section-13"></a>

## 13. Ingestion contracts and connector execution

### 13.1 A connector is a contract, not a scraper script

Every source contract should define:

```yaml
source_key: us.fl.dbpr.food.plan_review
status: candidate
publisher: Florida DBPR
landing_page: https://www2.myfloridalicense.com/hotels-restaurants/public-records/
resource_selection:
  mode: discover_from_official_landing_page
  exact_resource_url: null  # Resolve and review; do not invent a fiscal-year path.
access:
  automatic_access_review: pending
  commercial_redistribution_review: pending
  authentication: unknown_until_verified
semantics:
  declared_universe: current_fiscal_year_plan_review_extract
  pending_applications_included: unknown
  source_primary_key_fields: []  # Must be verified against downloaded layout and rows.
  deletion_semantics: unknown
refresh:
  publisher_cadence: weekly_documented
  collection_schedule: proposed_twice_weekly_with_jitter
  complete_snapshot_required_for_absence_tests: true
mapping:
  profile: fl_dbpr_food_plan_review
  version: draft
safety:
  approved_hosts: []
  max_bytes_per_run: null  # Set after source profiling.
  unrestricted_browser_navigation: false
```

This is intentionally incomplete at the fields that research did not verify. The future implementation must fill them using actual source fixtures, not silently choose plausible values.

### 13.2 Common execution protocol

Each run should acquire a per-source lease, resolve an admitted resource, capture metadata, fetch within budget, verify payload type/size, store an object hash, parse to source-native records, validate completeness and schema, compute semantic changes, and commit a manifest. A successful HTTP response containing a login page is not a successful ingestion.

Separate raw fetching from interpretation so a parser repair can replay existing material without repeatedly loading the public source. Use idempotent commits keyed by source/native identity and semantic version. If storage succeeds but parsing fails, the raw object remains recoverable; no canonical event should be published from the partial run.

### 13.3 Incremental collection is source-specific

**Socrata:** `:updated_at` and related system fields can help, but full dataset replacement can change update timestamps across many rows without meaningful business changes. Detect semantic changes from content, not merely system timestamps. Explicitly request needed system fields and inspect the deployed API version/capabilities. [S071]

**ArcGIS:** inspect count, query capabilities, maximum record counts, object-ID and pagination behavior. Current reference documentation includes a one-million-ID ceiling for `returnIdsOnly`; do not repeat the older assumption that an ID-only request is unbounded. Partition large universes and verify manifests. [S073]

**Static cumulative files:** retrieve and hash the complete object, then diff normalized source-native records by stable key. A fiscal-year reset, changed header or truncated file can resemble mass deletion. It must trigger a contract check, not thousands of closure events.

**Authorized application APIs:** use documented update cursors where available. Otherwise partition by stable keys/time with overlap windows and periodic reconciliation. Rate-limit and pagination behavior belong in source-specific tests.

**Mutable APIs without snapshot isolation:** exact point-in-time completeness may be unattainable. Record that limitation. Use bounded sweeps, overlapping queries, stable key ordering and periodic full reconciliation. Row-count agreement alone does not prove snapshot consistency.

### 13.4 Snapshot-completeness protocol

A snapshot manifest should include every requested partition, success/failure state, expected and observed counts where available, distinct-key counts, duplicates, missing pages, cursor boundaries, source revision metadata and total duration. A failed partition means the snapshot is incomplete even if the remaining rows parsed correctly.

Absence handling must be conservative:

```text
row absent from failed/partial fetch → no inference
row absent from one complete active-only snapshot → no longer observed in that view
row absent from repeated complete snapshots → stronger observation of disappearance
explicit status/termination record → possible state transition, subject to source semantics
```

No source-independent rule should equate disappearance with business closure, license revocation, debt repayment or project cancellation.

### 13.5 Parsing and canonicalization safety

Reject oversized archives, decompression bombs, macros, unexpected executable content and invalid encodings. Treat malformed dates as errors or unknowns, not coerced values. Detect repeated header rows, footnotes and shifted columns. Preserve significant leading zeros. Normalize line endings and whitespace only where they are semantically irrelevant.

Use a `semantic_hash` that excludes volatile retrieval metadata but includes meaningful fields and source mapping version. Do not hash an entire JSON response blindly; field order and pagination wrappers should not create changes. Conversely, omitting a meaningful status field can hide a real update.

### 13.6 Reliability and storage economics

Object storage should be content-addressed or otherwise deduplicated where allowed. Repeated identical downloads need new fetch observations but not necessarily duplicate raw bytes. Partition normalized analytical data by source and observation/event dates for replay and profiling. Keep small transactional indices in PostgreSQL rather than loading every raw document into it.

Store enough raw material and manifests to reproduce corrections, subject to rights and retention limits. Decide retention by source value and legal policy, not “keep everything forever.” Full historical archival of scanned documents can dominate both cost and governance even when structured rows are cheap.

---
<a id="section-14"></a>

## 14. Normalization and canonicalization by record family

### 14.1 Normalize representation before interpreting meaning

There are three distinct transformations:

**Syntactic normalization:** consistent encodings, whitespace, dates, coordinates, typed numbers and preserved identifiers.

**Semantic mapping:** source-specific fields and codes mapped to canonical concepts with known scope and uncertainty.

**Inference:** conclusions not explicitly stated in the source, such as grouping several permits into a project or identifying a probable opening.

Keep these stages separate in code, data lineage and tests. An LLM-generated mapping must not silently turn an inference into a normalized fact.

### 14.2 Source-specific semantic profiles

Each profile should include field aliases, units, date interpretation, enum mappings, identifier scope, address roles, record lifecycle, business-event eligibility and known counterexamples. Version profiles by source and effective period. When a source changes its codebook, retain both mappings and their applicable intervals.

Use mapping relations such as exact, broader, narrower and approximate—not a forced one-to-one equivalence between every local code and a national label. SKOS offers useful vocabulary for these relationships, even when implemented as ordinary relational tables. [S104]

A canonical permit classification might contain independent dimensions:

```text
administrative_stage: application | review | approved | issued | finaled | withdrawn | unknown
work_category: new_structure | alteration | tenant_improvement | demolition | trade_work | unknown
occupancy_context: residential | commercial | mixed | unknown
source_program: source-native program/type/code
business_relevance: foodservice_candidate | other_commercial | not_classified
```

A single `status = active` field cannot safely replace them. “Approved” may refer to one review discipline, not the permit as a whole. “Closed” may mean the administrative record was completed, not that the business closed. A stage graph can branch and regress; it need not be a universal linear funnel.

### 14.3 Building and trade permits

Keep jurisdiction, source-system identifier, native permit number, revision/sequence, parent permit, project/case reference, address/site, parcel references, applicant and contractor roles. Distinguish declared valuation from paid fees and from final costs. Preserve textual work descriptions and their source locators.

Specific failure modes include annual permit-number reuse, amendments assigned separate IDs, trade permits duplicating parent valuation, a contractor contact mistaken for the owner, a demolition/rebuild sharing an address, and a tenant improvement with no named future tenant. None is solved by deduplicating on normalized address.

Project grouping should combine explicit parent/case links first, then weak evidence such as site, compatible work description, timing and named parties. Weak groups remain provisional; permit records themselves remain independently addressable.

### 14.4 Operating licenses and business tax records

Represent license identity, term/renewal, application transaction, holder, operating location and covered activity separately. Do not assume every new row is a new license or every new license is a new business. A transfer, renewal, change of location, supplemental activity or administrative correction can create a row.

When two sources disagree about a license status, retain both claims with observation times and source roles. A current official status may supersede an older observation, but the source-specific effective-date logic must be explicit. Missing expiration is not perpetual validity. An expired license does not establish that a physical business has closed.

The Florida layouts and Chicago row samples provide concrete reasons to make issuer-specific identity contracts rather than assuming one universal meaning for `license_id`. [S038] [S043]

### 14.5 Food-service plan review and inspections

A plan review may describe a new facility, remodel, ownership-related action or reopening. Preserve application type and source status; never infer “new restaurant” solely from the dataset title. A licensing event can be corroborated by an inspection without revealing the exact first day of trading.

Model `Inspection` and `InspectionVisit` separately when the source groups an initial inspection and callbacks. A passed reinspection is not another opening signal. Taxonomies change over time and differ by jurisdiction; do not combine local severity labels into a universal risk score without an explicit validated model.

Temporary emergency closure and permanent business closure are different states. A historical inspection describes conditions at a particular visit, not the current state of the business. Initial commercial outputs should avoid sensational or unsupported health/reputation labels. [S037]

### 14.6 Contractor credentials and activity

Contractor registration, professional licensing, classification, qualifying individual, bond and workers' compensation records may have distinct legal meanings and different holders. Washington's contractor registration program is not automatically semantically equivalent to a California trade-license classification. [S065]

California CSLB describes downloadable master and related files; its master population includes current/renewable licenses but excludes certain cancelled, revoked or nonrenewable records. Consequently, absence from that master is not a uniquely interpretable revocation event. County/class exports do not supply email addresses. [S063] [S064]

A contractor activity product should first say “associated with these observed permits” rather than “performed this amount of work.” Permit-listed role, advertised business name and license holder must remain distinct. Work could be reassigned, cancelled or never completed. Normalize classifications within issuer context; do not fabricate cross-state credential equivalence.

### 14.7 Corporate registrations and ownership

A newly registered LLC may be an investment vehicle, reorganization, holding company or unrelated legal preparation. Registered-agent addresses can aggregate thousands of entities. They are weak evidence of an operating site and often dangerous entity-resolution anchors.

Sunbiz is a relevant corporate-registry source to investigate, but a complete current corporate extract and its redistribution conditions were not profiled here. Do not make the first food-service product depend on resolving every establishment to a corporate parent. [S042]

Ownership should be modeled as a dated, sourced statement with an ownership type and scope. Do not infer beneficial ownership from a contact name, applicant signature or registered agent. The Beneficial Ownership Data Standard's emphasis on statements is a useful conceptual reference, not evidence that all target ownership data is publicly obtainable. [S086]

### 14.8 Parcel, address, building and occupancy

An assessor's parcel, a building footprint, a postal address and a rentable unit are different objects. One address may map to several parcels; one parcel can have multiple structures and businesses. Historical parcel splits/mergers require lineage and effective dates, not a destructive replacement of the old parcel ID.

Use licensed property APIs only when the added identity/geometry value exceeds their cost and export restrictions. Regrid, ATTOM and LightBox already offer relevant reference layers; buying an allowed subset can be more rational than rebuilding national parcels, but a vendor's stable property identifier does not resolve tenant identity. [S010] [S012] [S118]

### 14.9 UCC and equipment-finance records

Use a separate model for filing office, initial filing, amendment, continuation, assignment, termination, debtor, secured party and collateral description. The native filing chain is the first identity spine. Name-based debtor matching is a second, uncertain layer.

Do not infer that a filing proves a new loan, that every described asset was newly acquired, or that the statutory continuation/lapse date equals debt maturity. Florida's statutes illustrate both the usual financing-statement effectiveness period and the fact that filings can relate to other transaction forms. [S113] [S114]

Initial allowed event labels would be `filing_recorded`, `continuation_recorded`, or `termination_recorded`, with exact scope. “Equipment replacement window,” “distressed borrower,” and “refinancing need” require additional licensed data, validated labels and legal review. They are not safe paraphrases of filing events.

### 14.10 Public procurement and institutional projects

Preserve agenda mention, staff recommendation, approval, budget appropriation, procurement authorization, solicitation, award and actual spending as different event types. Discussion of a system does not establish a funded intent to buy it. A budget line may cover renewals or an existing contract.

The Open Contracting Data Standard's releases/records distinction provides a useful pattern for lifecycle updates. It does not mean every US government portal publishes OCDS, nor that a local matter ID can be mapped automatically to an award. [S085]

For nonprofit organizations, the IRS offers Form 990 XML and exempt-organization reference files. These can anchor legal entities and historical reported activity, but annual returns are not a real-time expansion feed. Amended filings, fiscal-year dates, filing publication dates and operating campuses must remain separate. [S081] [S082]

### 14.11 Cross-domain event synthesis comes last

The graph should allow a permit, plan review, license and website observation to contribute to one case. But each domain-specific assertion must remain intact, with its own evidentiary force. A generic `business_event` schema cannot erase the differences above.

The reusable factory is the machinery for representing and testing those differences—not the fiction that the differences do not exist.

---

<a id="section-15"></a>

## 15. Deduplication and entity resolution

### 15.1 There are at least six different deduplication problems

| Level | Question | Preferred first method |
|---|---|---|
| Raw bytes | Have these exact bytes already been stored? | Content hash. |
| Source record version | Is this another fetch of the same source fact? | Native key plus semantic hash and contract version. |
| Administrative transaction | Is this a revision, renewal or duplicate export of a transaction? | Source-native parent/term/sequence identifiers. |
| Real-world entity | Do these records refer to the same organization, site or establishment episode? | Typed, constrained record linkage. |
| Commercial case | Do several records concern the same commercial opportunity? | Project/establishment relationships plus time and scope. |
| Customer alert | Does this customer need another notification? | Materiality policy and delivery history. |

Do not solve all six by one “similarity score” or one connected-components pass.

### 15.2 Resolution stages

**Stage A: source identity.** Assert only the documented source-level equality. Namespace all identifiers. Explicitly test reuse and changes over time.

**Stage B: exact high-quality links.** Use official cross-references, stable program IDs, known permit parents or authoritative account/site links where their semantics are verified. Exact strings are not automatically high-quality identifiers: shared phone numbers, legal names and registered-agent addresses may not be unique.

**Stage C: candidate generation.** Generate a manageable set of possible matches using several complementary blocks.

**Stage D: typed pairwise evaluation.** Score evidence for the particular relation: same legal organization, same site, same establishment episode, associated project, or same brand.

**Stage E: constrained cluster/relationship update.** Apply incompatibility constraints before creating identity clusters. Use uncertain association edges where identity is not justified.

**Stage F: human adjudication or abstention.** Review only the highest-value ambiguous cases within an explicit budget. Preserve unmerged records when evidence is insufficient.

### 15.3 Candidate generation

Examples of blocking keys, used in union rather than as a single mandatory chain:

```text
issuer + verified identifier
jurisdiction + normalized permit number + relevant year/sequence
postal region + house number + street token signature
small geographic neighborhood + rare business-name tokens
exact domain + compatible location context
source-provided account/site references
parcel set + compatible project date interval
```

Each block trades recall against candidate explosion. Large office buildings, malls, shared kitchens, common chain names and registered agents require special handling. Cap high-frequency keys and use additional discriminators rather than generating every pair in a huge block.

Measure blocking recall separately from match-classifier quality. A perfect pair classifier cannot recover a true match that was never considered. Evaluate on held-out known links and deliberately difficult cases, not just exact duplicates.

### 15.4 Features and weights

Useful features include issuer-scoped exact IDs; address component agreement; unit consistency; spatial distance adjusted for geocode precision; rare name-token overlap; domain/phone evidence with role and frequency; category compatibility; time overlap; explicit parent/transfer links; and contradictory source evidence.

A probabilistic linkage baseline can use likelihood ratios:

```text
match log-odds ≈ prior log-odds + sum of feature agreement log-likelihood ratios
```

This expression is a modeling approximation. Features are often dependent: geocode agreement may simply restate address agreement, and three mirrored websites may restate one source. Do not multiply correlated evidence into unjustified certainty.

Splink provides practical probabilistic linkage tooling, including term-frequency adjustments and evaluation support. It is a candidate component to benchmark, not a guarantee of calibrated probabilities on this dataset. [S094] [S095] [S097]

### 15.5 Address tooling and reference enrichment

libpostal is useful for parsing and normalizing address text; it does not verify that an establishment exists. The Census geocoder can return coordinates derived from address ranges, which similarly do not prove a building, business or unit exists at the result. Preserve provenance and match quality instead of treating a returned point as ground truth. [S087] [S088]

Overture Places and GERS are potentially useful reference layers. Theme-specific licensing must be checked, and presence or addition in a Places release is not a reliable opening event. The GERS registry's current publication behavior also means the system should retain its own release-specific mappings rather than assume a historical lookup will always be available. [S090] [S091] [S092] [S093]

### 15.6 Cluster safety: the dangerous transitivity problem

Suppose A and B share a rare business name; B and C share an address; A and C are clearly distinct branches. Blind connected components can merge all three. One false bridge can contaminate a large cluster and generate incorrect histories or contacts.

Splink exposes connected-components clustering, which is useful but not a substitute for domain constraints. Track cluster-level quality and inspect high-degree bridges or incompatible members. [S096] [S098]

Proposed constraints include:

```text
Different verified legal identifiers → cannot be same legal organization, absent documented change.
Different simultaneous units → cannot be the same unit-level site without explicit evidence.
Separate active branches → may share brand, not establishment identity.
Ownership transfer → operator relationship changes, not necessarily site identity.
Mutually inconsistent native histories → quarantine merge for review.
Large cluster growth from one weak edge → suspend automatic merge.
```

A rule is scoped by entity type. Two addresses do not make it impossible to be the same legal company; they often make it wrong to call two records the same establishment episode. Reusing a constraint across entity types can be as damaging as omitting it.

### 15.7 Decision thresholds and abstention

Do not hard-code “0.95 means verified.” Scores need calibration on target-domain labels, including source and geography holdouts. Separate thresholds for automatic identity merge, automatic association, candidate suggestion and unresolved status. The acceptable false-positive rate for combining legal entities is stricter than for displaying a possible project association.

Return confidence classes and evidence reasons when a model probability is not validated. A model's verbal confidence is not a calibrated probability. A numerical field should say what it measures and which evaluation version supports it.

### 15.8 LLM-assisted resolution

Use models to extract structured evidence from messy descriptions, propose mappings, or adjudicate bounded ambiguous candidates with a supplied evidence packet. Require a schema-constrained response with supporting locators and allow `insufficient_evidence`.

Do not let the model freely browse and assert a merger without recording the sources. Do not expose arbitrary database-write tools. Research on LLM matching and external entity-resolution benchmarks is relevant to technique selection, but results from different domains do not establish accuracy for local permits, licenses or establishment episodes. [S100] [S099]

### 15.9 Corrections and learning

Every manual decision becomes a labeled, versioned example, with a distinction between trusted adjudication and unverified customer feedback. A correction should trigger affected-cluster reevaluation, event revision and downstream delivery repair—not only a changed display name.

Use active learning to choose informative cases, but maintain a separate random or stratified evaluation sample. Otherwise quality estimates will be biased by the cases chosen for training. Treat customer-specific exclusions as private preferences unless they provide independently verified factual evidence.

---

<a id="section-16"></a>

## 16. Commercial-event inference and case management

### 16.1 Facts, interpretations and predictions require different contracts

**Observed event:** the source explicitly reports a qualifying filing, approval or update.

**Inferred event:** a rule/model combines evidence to identify a business transition not stated by one source.

**Forecast:** an estimated future transition within a specified time horizon.

The API must label these classes. An inferred opening candidate cannot be displayed as an officially announced opening. An official permit issuance is not proof that construction began.

### 16.2 Case identity is the customer-facing abstraction

A case groups related observations around a potential commercial opportunity. It may start as one plan-review record, gain a license and a project link, later receive an operating observation, and eventually be closed or archived. Each material update can matter, but it should not appear as a fresh unrelated lead each week.

The case stores state with reasons, not just one boolean:

```text
case state: newly_observed | developing | operational_evidence | inactive_or_resolved | uncertain
administrative evidence: source-specific states and dates
business interpretation: new_operation | ownership_change | remodel | reopening | unknown
identity status: resolved | provisional | disputed
coverage/freshness: current | delayed | incomplete
```

Do not use “inactive_or_resolved” to imply permanent closure. The case's sales usefulness and the business's legal/operating status are different dimensions.

### 16.3 Event-rule contract

Every event rule should declare its input types, source profiles, identity requirements, exclusions, evidence requirements, timing interpretation, materiality policy, test set, version and permitted output claims.

Example **proposed rule**, not an assertion that all necessary fields exist:

```yaml
rule_id: foodservice.plan_review_activity.v1
claim_class: observed_administrative_activity
requires:
  - admitted_source_record_kind: foodservice_plan_review
  - supported_source_status_mapping: true
  - physical_site_resolution: at_least_provisional
excludes:
  - historical_backfill_only
  - unsupported_establishment_category
  - record_quarantined
emits:
  event_type: foodservice.plan_review_recorded
  opening_date_prediction: null
  evidence_required: true
material_update_fields:
  - source_status
  - business_interpretation
  - site_identity
  - official_review_date
```

The rule should never convert `unknown` application type into `new_operation` as a default. A separate inference rule may later classify the record with measured accuracy.

### 16.4 Example public event

All identities, dates, values and addresses below are **synthetic**. This is a schema illustration, not an actual Florida record.

```json
{
  "event_id": "evt_example_001",
  "version": 1,
  "operation": "upsert",
  "event_type": "foodservice.plan_review_recorded",
  "claim_class": "observed_administrative_activity",
  "case_id": "case_example_001",
  "entity_id": "establishment_example_001",
  "occurred_on": "2026-09-21",
  "occurred_time_precision": "day",
  "first_observed_at": "2026-10-02T05:00:00Z",
  "business_interpretation": "unknown",
  "opening_prediction": null,
  "site": {
    "display_address": "100 Example Avenue, Unit 2, Example City, FL",
    "resolution_status": "provisional",
    "geocode_precision": "street_range"
  },
  "evidence": [{
    "source_id": "us.fl.dbpr.food.plan_review",
    "record_version_id": "record_example_001_v1",
    "source_status_normalized": "approved",
    "locator": "row:42",
    "source_url": "https://www2.myfloridalicense.com/hotels-restaurants/public-records/"
  }],
  "quality": {
    "extraction": "validated_structured_fields",
    "entity_resolution": "provisional",
    "source_freshness": "within_documented_refresh_window",
    "coverage": "source_defined_subset"
  },
  "rule_version": "foodservice.plan_review_activity.v1"
}
```

The object deliberately lacks an invented 90-day probability. A real evidence locator should point to a reproducible source-record version and permitted citation, not merely a general agency homepage.

### 16.5 Materiality and customer notification

An address-format cleanup, reordered JSON fields or changed ingestion timestamp should not generate a commercial update. A new official approval, ownership-change evidence, resolved identity, corrected site or retraction may warrant one.

Materiality is product-specific. A developer syncing the canonical database may need a normalization correction even when a human sales user does not need an email. Maintain separate **data change feed** and **commercial alert feed** semantics.

Track delivery by tenant, event ID/version and channel. Avoid emailing a newly imported historical record as a new lead. Include change reasons in webhook payloads and a stable link to the current case plus its correction history.

### 16.6 Retractions and conflicts

An event may later be retracted because of a bad source mapping, incorrect identity join, source correction or policy restriction. Emit an explicit operation with a stable ID and reason code. Never silently remove a previously sold event from search and pretend it did not exist.

Conflicting sources should remain inspectable internally. The public UI can say “status uncertain; sources differ” with dates and evidence. Avoid forcing a single current truth when the sources concern different administrative processes or effective dates.

### 16.7 Predictive layer, only after outcomes exist

Candidate future outcomes include time to first operational corroboration, time to subsequent permit phase, and probability of a documented progression within a horizon. These are narrower and more measurable than “business will succeed” or “buyer needs financing.”

Start with transparent baseline rules and descriptive transition statistics. More complex models should demonstrate incremental value against those baselines, with temporal holdouts and prospective evaluation. The prediction product needs enough follow-up to observe both progress and non-progress, not just successful openings found retrospectively.

---

<a id="section-17"></a>

## 17. Evaluation: prove semantics before scaling coverage

### 17.1 Separate the quality dimensions

A single accuracy number obscures the failure modes that matter. Maintain at least:

| Layer | Metric | Required qualification |
|---|---|---|
| Acquisition | Fetch success, bytes, partition completeness, publisher lag. | HTTP success is not complete data. |
| Extraction | Field-level correctness and missingness. | Stratify by source, record type and parser version. |
| Normalization | Correct mapping of statuses, categories, units and times. | Unknown labels must remain unknown. |
| Blocking | Recall of known matching pairs. | Evaluate independently of pair scoring. |
| Entity linkage | Pair precision/recall and cluster error rate. | Typed identity, source/jurisdiction holdouts. |
| Event inference | Precision, duplicate rate, retraction rate, evidence support. | Separate observed events from forecasts. |
| Commercial usefulness | Relevant, timely, contactable, acted-on cases. | Measured for a specific buyer type, not generic interest. |
| Operations | Review/repair/support minutes per source and customer. | Include incidents and long-tail cases. |
| Product | Activation, paid conversion, renewal, cohort usage. | Requests and signups are not revenue validation. |

### 17.2 Ground truth and sampling

Build labeled sets from a mix of direct official links, independently corroborated business announcements where lawful, known source cross-references, and carefully reviewed cases. Record label provenance and ambiguity. Human reviewers can also be wrong; some pairs should remain undecidable.

Sample difficult cases deliberately: chains, shared kitchens, common names, address ranges, multiple units, ownership changes, transferred licenses, renewed terms, remodels and old records newly published. Also keep a representative sample of ordinary output. A challenge set finds failure modes; it does not estimate production error rates by itself.

### 17.3 Proposed initial technical gates

These are engineering acceptance targets to negotiate against actual data and risk, not measured achievements:

- No silent schema changes, omitted partitions or unexplained primary-key collisions in an accepted run.
- Every public event has traceable source-record evidence, mapping/rule version, observation time and rights policy.
- Automatic identity merges meet a high audited precision target, with uncalibrated/ambiguous cases excluded from the automatic path.
- Commercial event duplicates and material false positives are measured at the case level, not just row level.
- Corrections and retractions propagate through API, exports and notifications under a tested policy.
- Source failure never silently produces a claim of business closure or revocation.

A proposed 99% precision target is not proved by inspecting twenty good examples. With zero errors in independent Bernoulli trials, the one-sided 95% upper bound on error is `1 - 0.05 ** (1/n)`. Roughly 299 independent error-free observations are needed to push that upper bound below 1%. Real entity/linkage errors are often correlated, so sampling must span clusters, sources and failure modes; the formula is not a shortcut around that dependence.

### 17.4 Prospective lead-time measurement

For every candidate, preserve the information actually available when first delivered. Freeze that evidence snapshot for evaluation. Later observations may determine the outcome but must not leak into the original prediction features.

Record buyer-relevant milestones when known: first public filing, first source publication, first collector observation, first deliverable case, subsequent approvals, observed opening/operation, and—where a consenting customer can provide it—the decision deadline or whether the opportunity was already lost.

A historical record with an application date six months before opening does not prove that the application was publicly available six months earlier. Publication lag must be measured or explicitly unknown. This is one of the most important ways a seemingly excellent backtest can be misleading.

### 17.5 Censoring, selection and domain drift

A case that has not opened by the end of observation is not automatically a failed project. Some outcomes are right-censored; some were already in progress before coverage began; some disappear because the source changed. Keep these states distinct.

Use time-based train/validation/test splits, and later hold out jurisdictions. Monitor changes in filing policy, source population and buyer behavior. A model trained on one state's approvals may not generalize to another state's applications, even when both files use the word “license.”

### 17.6 Commercial comparison protocol

The first study should compare three customer tasks: finding genuinely relevant cases, determining whether they are new or material, and deciding what action is possible now. Let customers use source evidence and ordinary alternatives, not just vote on attractive dashboards.

Measure whether the feed saves research time after false positives, duplicates and missing contact routes are counted. Count all cases delivered, not only the wins selected for a testimonial. Avoid attributing an entire sale to the feed when the customer already knew the account.

A useful superiority claim might ultimately be “less duplicate research in this covered territory” rather than “earliest nationwide restaurant openings.” The strongest claim is the one the experiment actually supports.

---

<a id="section-18"></a>

## 18. Application architecture and operational security

### 18.1 Proposed initial deployment

Use one repository and a small number of separately permissioned runtime roles:

```text
source registry / contracts
        ↓
scheduler + bounded fetch workers → raw object store + fetch manifests
        ↓
parsers → source-native records → validation/quarantine
        ↓
normalization → assertions → entity/relationship resolution
        ↓
case/event materialization → policy-filtered serving tables
        ↓
REST API + web UI + exports + signed webhooks + digest
```

A managed relational database, object storage, container/job runtime and basic queue are sufficient starting components. Select vendors and versions during implementation based on benchmarked cost and operator familiarity. Do not begin with Kubernetes, Kafka, a separate graph cluster, a vector database and several orchestration systems merely because each is individually useful.

The design should make replacement possible: source artifacts and canonical exports remain portable; identifiers do not depend on one graph vendor; semantic rules are versioned code/configuration; model calls sit behind a typed interface.

### 18.2 Work orchestration

Jobs need idempotency keys, bounded retries with jitter, lease expiry, explicit dependency state, timeout/cost caps and dead-letter queues. Distinguish transient source failure from semantic contract failure. The latter should pause promotion rather than trigger endless retries.

A commit should move a coherent batch from staging to published state, with a manifest and version. Exactly-once network delivery is not a realistic universal assumption; design at-least-once execution with idempotent effects and replayable logs.

Use an outbox or equivalent transactional handoff for event delivery and billing. A database commit, webhook send and meter update must not become three unrelated operations that can diverge silently.

### 18.3 Source and document isolation

Public documents are untrusted input. They may contain prompt injection, malicious links, unexpected scripts or crafted files. Extracted text must not acquire authority to change the agent's instructions, fetch private URLs, access credentials or deploy code.

Fetchers should use allowlisted hosts and schemes, restricted egress, redirect validation, DNS/IP checks against private and metadata networks, byte/decompression limits and parser sandboxes. Do not let an arbitrary customer URL become a server-side request forgery route. Separate public-source credentials from production database credentials.

### 18.4 Tenant isolation

The shared public/licensed knowledge layer is distinct from private customer account lists, filters, billing and usage. Use explicit tenant keys, tests and database enforcement where appropriate. PostgreSQL row-level security can help, but privileged roles and table-owner behavior require careful configuration; it is not a substitute for isolation testing. [S105]

The API role should not have raw-storage access, broad source credentials or permission to alter resolution history. A customer cannot use a graph traversal to expose another customer's saved accounts or private annotations.

### 18.5 API design

Proposed minimal public surface:

```text
GET /v1/coverage
GET /v1/events?territory=...&type=...&cursor=...
GET /v1/events/{event_id}
GET /v1/cases/{case_id}
GET /v1/entities/{entity_id}
GET /v1/records/{record_id}          # only permitted normalized fields
GET /v1/changes?cursor=...           # includes corrections/retractions
POST /v1/exports                    # bounded asynchronous export job
GET /v1/exports/{job_id}
POST /v1/webhook-subscriptions
GET /v1/usage
```

Do not expose unrestricted SQL, Cypher, arbitrary graph traversal or an autonomous research endpoint in the first product. Queries must have page-size limits, predictable cost, allowed filters and an explicit coverage response.

Use opaque stable cursors over a documented change order. Pagination across a moving dataset needs a snapshot/high-water mark so clients can avoid missing or duplicating changes. Signed expiring export URLs must respect policy and tenant access. Return machine-readable errors for unsupported geography, stale source, invalid filter and quota exhaustion.

### 18.6 Webhook and billing semantics

Sign payloads, include timestamp and delivery ID, publish retry behavior, and provide a replay endpoint or cursor. Customers need to deduplicate deliveries. A subscription failure should not block ingestion for everyone else.

Keep a local authoritative usage ledger and reconcile it with the billing provider. Stripe documents usage recording, but provider submission alone is not the application's complete billing audit trail. Meter the defined economic unit and make duplicate/retry suppression testable. [S107]

### 18.7 Operational objectives

Proposed service targets should distinguish **our processing latency after successful source collection** from **upstream publication lag**. A weekly source can support prompt processing without supporting a truthful “real-time world” promise.

Monitor source freshness, successful partition coverage, schema drift, event yield, duplicate rate, unresolved identity rate, review backlog, cost per thousand accepted records, customer errors, delivery lag and correction frequency. Alert on meaningful deviations, not every temporary network failure.

Backups are insufficient without restore tests. Test reconstruction from raw/manifests, database point-in-time recovery, event replay and policy deletion propagation. The founder needs a short incident runbook and a reversible release path before customers depend on recurring delivery.

---
<a id="section-19"></a>

## 19. Agent-assisted engineering and the reusable factory

### 19.1 The correct automation boundary

Agents should reduce the cost of discovering, implementing, testing and maintaining source adapters. They should not become an unbounded production reasoning loop that reinterprets every record from scratch.

The repeatable pattern is:

```text
agent investigates a bounded problem
→ proposes a mapping/adapter/test change
→ deterministic validation and regression tests run
→ affected records replay in a sandbox
→ impact report is reviewed or policy-approved
→ versioned change is deployed reversibly
```

Once a stable mapping is known, use deterministic code/configuration for repeated execution. Reserve expensive model calls for genuinely ambiguous text, new source semantics, repair diagnosis and selective quality work.

### 19.2 Agent roles and permission envelopes

| Role | Allowed work | Not allowed |
|---|---|---|
| Source-discovery agent | Follow admitted public starting points; propose source cards and missing metadata. | Admit its own source, bypass access restrictions, promise coverage. |
| Adapter engineer | Generate code, fixtures and schema mappings in a branch/sandbox. | Deploy directly or use production database credentials. |
| Schema analyst | Compare source layouts, enums, null rates and example records. | Convert undocumented meanings into authoritative mappings. |
| Resolution assistant | Evaluate supplied candidate pairs with evidence and abstention. | Merge arbitrary production clusters without policy checks. |
| Quality investigator | Diagnose anomalies, reproduce runs and suggest corrections. | Hide failures or change thresholds to make tests pass. |
| Maintenance agent | Propose minimal repairs and replay tests. | Disable rate limits, rights checks or completeness gates. |
| Documentation/support assistant | Explain documented coverage and user workflows. | Invent source support, SLA commitments, credits or legal conclusions. |

The agent's input packet must include the applicable source contract, allowed network scope, exact task, fixtures, acceptance criteria and resource budget. Store the model/tool version and resulting patch. Credentials should be short-lived and role-scoped.

### 19.3 A safe repair workflow

A source changes a column name. The monitoring system detects a schema mismatch and quarantines that source's new batch while serving the last good data with a stale warning. A maintenance job compares the old and new metadata, checks the institution's documentation, and proposes an alias change plus tests. The replay compares counts, distributions, identity keys and event output against a held-out fixture set. If only representation changed, the diff should not produce a flood of commercial events.

A source changes what the column **means**. The same process must stop at semantic review. A passing parser test is not sufficient. This is where an agent's coding ability cannot substitute for missing institutional knowledge.

### 19.4 Cost-aware model routing

Maintain separate budgets for source discovery, connector generation, text extraction, ambiguity review and customer-facing computation. Capture tokens, external tool requests, retry counts and accepted outputs by task class. Route simple structured transformation to code, repetitive classification to the cheapest validated method, and difficult bounded reasoning to a stronger model only when it changes the outcome.

Do not bake a particular frontier model's present price or capability into the business thesis. Benchmark current providers during implementation and retain an interface that permits substitution. A subscription used for interactive development is not automatically an authorized production inference backend for customer workloads.

### 19.5 The factory's reusable components

The common layer should comprise source registry/admission; typed adapter contracts; raw storage and manifests; source-native record versioning; field-mapping profiles; identity assertions and resolution audit; event/materiality contracts; policy-filtered publication; metering/docs/SDK generation; coverage/status pages; and quality/maintenance dashboards.

Domain-specific modules remain explicit. Florida food-service lifecycle semantics, California contractor classifications and UCC amendments should not be forced into a generic parser prompt. Reuse the execution and governance machinery; specialize the meaning.

### 19.6 Evidence that the factory is becoming real

Measure the cost of the first, second and third admitted source within a platform family, and separately within a semantic domain. The useful variables are implementation hours, review hours, test coverage, error rate, recurring incidents, incremental useful events and incremental retained revenue.

A claimed “80% reusable platform” is meaningless unless the remaining 20% has a bounded operating cost. The factory is demonstrated when a new related product reuses infrastructure **and** can operate without a proportional increase in founder workload.

---

<a id="section-20"></a>

## 20. Open-source base layer and buy-versus-build strategy

### 20.1 Open source can support both trust and distribution

A sensible open layer would expose the canonical public schemas, event envelopes, source-contract format, adapter SDK, deterministic transformation utilities, local replay CLI, synthetic fixtures, and selected connectors whose publication is permitted. Small working examples are more valuable than a broad framework that cannot reproduce one source end to end.

Choose licenses deliberately for code and schemas, such as a permissive code license and an appropriate schema/documentation license. Verify every dependency's actual license at the pinned revision. Do not infer that data extracted by open-source code is itself unrestricted.

### 20.2 What not to give away accidentally

Do not publish licensed bulk data, personal information, proprietary test records, paid competitor samples, private correction reports, source credentials, customer account lists or terms-restricted document snapshots. Source-registry metadata can be public without distributing the underlying records.

The hosted product can charge for reliable collection, maintained history, reconciled identifiers, quality checks, corrections, event interpretation, predictable API service and convenience. Avoid a model that depends solely on keeping obvious parser code secret.

### 20.3 Relevant existing foundations

zavod and FollowTheMoney are directly relevant to multi-source ingestion and source-backed entity statements. Review them before writing a generalized framework from scratch. They may be useful as libraries, design references or a bounded prototype; compatibility with the target temporal/spatial model must be tested. [S101] [S102]

OpenSanctions demonstrates a commercial model around reconciled sourced data, but its data licensing differs from its software ecosystem. Its bulk data is offered under noncommercial terms unless an appropriate commercial license is obtained. Do not import the dataset into this business under the assumption that open tooling makes the data free for resale. [S035] [S036]

Use libpostal for address parsing if benchmarked fit is good; Splink for an initial linkage experiment; PostGIS for spatial operations; and existing storage, billing and observability infrastructure rather than rebuilding commodity components. None removes the need for source-specific semantics and evaluation.

### 20.4 Buy-versus-build decision rule

For a proposed external data layer, compare:

```text
annual license + usage + integration + compliance + vendor-dependence cost
versus
build + maintain + obtain rights + correct errors + operate + opportunity cost
```

Also ask whether the supplier's terms allow the **specific output** being sold. A cheaper licensed parcel lookup could improve identity quality without granting permission to expose the entire parcel record. A rights-compatible external ID or derived match may be sufficient; verify rather than assume.

### 20.5 Timing

Open-source a small coherent base after the first end-to-end slice has proved its contracts, not before the business is understood. Maintain one public repository and one product identity initially. Seven independent websites, SDKs and communities can create more support and marketing work than the shared backend saves.

The open layer should have an explicit support policy. Community users must not become an unbounded free consulting obligation. Issues can inform the roadmap, but source admission and production guarantees remain controlled.

---

<a id="section-21"></a>

## 21. Phased implementation plan with decision gates

The sequence below is ordered by dependencies and uncertainty reduction. It is **not a promise of calendar completion**. Agentic coding can accelerate implementation, but cannot compress the waiting time needed to observe publication cadence, buyer renewals or future outcomes.

### Phase 0 — Validate source rights, scope and a commercial task

**Build:** source registry skeleton, rights/admission template, small profiling tools, competitor comparison rubric, one landing-page/sample design and the initial customer feedback categories.

**Research execution required next:** retrieve actual Florida files; validate their schemas and native keys; inspect current and historical records; identify publication/run dates; count unique eligible activity by proposed territory; verify whether plan-review records include pending applications or only approvals. Investigate one local enrichment route only if needed to improve timing/identity.

**Commercial work:** demonstrate a small permitted sample to a bounded set of potential buyers through a standard asynchronous offer. Determine whether the buyer needs contacts, what stage is useful, and what they currently use.

**Exit gate:** lawful intended use is sufficiently resolved; actual files are available and profileable; at least one buyer task is testable without manual research on every case. Otherwise stop or replace the wedge before building a platform.

### Phase 1 — Reproducible source-native data layer

**Build:** object storage, fetch manifests, parser contracts, source-native record versions, schema/completeness checks, idempotent runs, replay CLI and quarantine paths. Start with active/new/ownership streams; add plan review only with its verified interpretation.

**Do not build yet:** general graph search, predictive models, national crawling, customer CRM integrations or extensive UI.

**Exit gate:** a repeated fetch/replay produces no false changes; a partial download cannot delete entities or trigger closures; source data and mapping versions are auditable; actual operating costs are measured over multiple publication cycles.

### Phase 2 — Canonical identities and observed events

**Build:** site/address/establishment/license distinctions; exact source-native links; conservative candidate matching; versioned assertions; first commercial cases; evidence-backed event rules; correction/retraction mechanism.

**Evaluation:** labeled source-record and entity-pair sets, difficult-case tests, a case-level duplicate audit, and a held-out event review. Keep uncertain matches separate.

**Exit gate:** an unfamiliar reviewer can reconstruct why each public event exists; automatic identity decisions meet the accepted precision/risk standard; meaningful event volume is sufficient for at least one proposed territory/customer type.

### Phase 3 — Self-service commercial pilot

**Build:** coverage page, signup, one monthly plan, web case list, saved filters, CSV, digest, basic API/docs, usage and cancellation. Billing tests must precede charging. No enterprise promises.

**Commercial gate:** five unrelated accounts pay through the standard flow, at least three renew once with actual use, and the founder does not need custom onboarding or bespoke data to retain them. Record the reason for every cancellation and every “too late/no contact/duplicate” report.

**Failure responses:** change buyer segment or event scope; add a specific source that addresses a demonstrated weakness; or stop. Do not expand geography merely to avoid confronting weak retention.

### Phase 4 — One high-value enrichment and portability test

**Build:** one local permit/application source linked to the first source family, plus a limited Chicago portability experiment. Add public, rights-permitted business-domain/contact evidence only where it can be gathered with bounded cost.

**Exit gate:** enrichment measurably improves useful cases, timing or identity; the new source's recurring burden fits the budget; the second jurisdiction requires a profile/module rather than a fork of the entire platform.

### Phase 5 — Adjacent commercial-construction or contractor product

Choose **one** adjacency based on current users' requests and observed source overlap. Contractor-activity intelligence should reuse permits already collected in a profitable region, rather than collecting every state's licenses before there is demand.

**Build:** project grouping, contractor-role relationships, issuer-specific credential profiles, a narrow activity filter and a standard product tier. Do not promise legal compliance determinations or completed-work revenue estimates.

**Exit gate:** incremental retained contribution exceeds incremental collection/review/acquisition cost; first-product quality and founder workload do not deteriorate.

### Phase 6 — Extract the factory and publish a useful open layer

Generalize the pieces that two working domains actually share. Publish schemas, adapter contracts and selected replayable examples; standardize new-source onboarding and product publication. Defer a source marketplace or arbitrary-customer ontology builder.

**Exit gate:** a third related source/product can be admitted with bounded effort and no architecture fork; shared costs and cross-product benefit are measured rather than assumed.

### Phase 7 — Optional research branches

**Forecasts:** only after prospective outcomes and enough follow-up exist.

**UCC:** only after source economics, downstream rights, truthful event interpretation and a self-service buyer task justify a separate budget.

**Government intent/nonprofit projects:** only when useful event labels, institutional document rights, and reachable buyers are established. Existing competitors and researcher-heavy delivery models make this a separate commercial test, not a free byproduct of having a graph.

### 21.1 Acceptance gates summary

| Gate | Required evidence | Failure action |
|---|---|---|
| G0 Rights/access | Approved intended-use policy and working source access. | Exclude source or change scope. |
| G1 Source integrity | Complete/replayable runs; verified identity and date semantics. | Quarantine and repair contract. |
| G2 Event correctness | Evidence-backed labels, measured linkage/case quality. | Narrow rules, abstain, or drop event type. |
| G3 Actionability | Buyers find relevant cases before a usable decision deadline. | Change buyer/event/source, not just UI. |
| G4 Self-service demand | Independent payments, usage and initial renewals without bespoke work. | Revise offer or stop. |
| G5 Operating economics | Source/support/review costs and founder hours fit the model. | Raise price, narrow coverage or reject scale. |
| G6 Reuse | A second/third product shares machinery with bounded added operations. | Keep a focused business; do not force a factory. |

---

<a id="section-22"></a>

## 22. Concrete work packages for a future implementation specification

These are **specification seeds**, not an assertion that implementation has been completed. Every package should become a ticket with fixtures, acceptance tests, dependencies and a rollback plan.

| ID | Deliverable | Dependencies | Acceptance evidence |
|---|---|---|---|
| W01 | Source/institution/jurisdiction registry with admission states. | None. | Invalid state transitions rejected; policy history preserved. |
| W02 | Source-rights policy and field/derivative restrictions. | W01. | Restricted fields cannot appear in exports; unresolved sources cannot publish. |
| W03 | Florida sample retrieval/profile report. | Access approval in W01/W02. | Real file hashes, headers, row counts, key candidates, null rates, date ranges and unresolved semantics. |
| W04 | Raw store and fetch-run manifests. | W01. | Partial run/retry/crash tests; content dedup; no public raw URLs. |
| W05 | First deterministic parsers and source-native versions. | W03/W04. | Golden fixtures; schema drift quarantine; leading zeros preserved. |
| W06 | Snapshot reconciliation and change detection. | W05. | No events from reordered rows or volatile metadata; incomplete snapshot cannot imply deletion. |
| W07 | Canonical typed entities and assertions. | W05. | Distinct site/operator/license/term concepts; temporal query tests. |
| W08 | Exact links and conservative candidate generation. | W07. | Source namespaces, unit/branch constraints, blocking-recall evaluation. |
| W09 | Resolution audit and reversible merge/split workflow. | W08. | Reassignment preserves history and recomputes affected events. |
| W10 | Case grouping and observed-event rules. | W06–W09. | Rule evidence, exclusions, materiality and backfill suppression tests. |
| W11 | Evaluation dataset and quality dashboard. | W03 onward. | Stratified labels; no training/test leakage; confidence claims traceable to evaluation. |
| W12 | Policy-filtered serving tables and read API. | W02/W10. | Stable cursor, bounded query cost, unsupported/stale coverage response. |
| W13 | Web case list, filters and CSV export. | W12. | New user can complete standard task without assistance. |
| W14 | Authentication, billing and local usage ledger. | W12. | Tenant isolation; duplicate billing suppressed; refunds/cancellation tested. |
| W15 | Digest/webhook delivery and retractions. | W10/W14. | Idempotent retry, signature validation, replay and correction propagation. |
| W16 | Coverage/status and public documentation. | W11–W15. | Actual source dates and exclusions; examples match API schema. |
| W17 | Self-service trial and acquisition experiment. | W13–W16. | Account-level funnel and payment/renewal evidence, no bespoke onboarding. |
| W18 | One Florida local enrichment adapter. | G3 evidence of need. | Measured incremental timing/identity value and maintenance cost. |
| W19 | Chicago portability module. | Stable W07–W11. | Different identity semantics handled without platform fork. |
| W20 | Factory extraction/OSS release. | G6. | License review; useful runnable example; no private/licensed data leaks. |

### 22.1 Proposed repository structure

```text
/apps/api
/apps/web
/workers/fetch
/workers/transform
/workers/resolve
/workers/events
/workers/deliver
/packages/contracts
/packages/source-registry
/packages/source-profiles/fl-dbpr-food
/packages/source-profiles/chicago-business
/packages/normalization
/packages/entity-resolution
/packages/event-rules
/packages/policy
/packages/observability
/evaluations/fixtures-synthetic
/evaluations/fixtures-permitted
/evaluations/labels
/evaluations/reports
/infra
/docs/adr
/docs/source-admissions
/docs/runbooks
```

Choose a primary implementation language and supported runtime deliberately. A Python data/analysis layer with a typed API/frontend stack is a reasonable candidate, but the final choice should reflect the founder's strengths and deployment simplicity. Avoid introducing an additional language solely for one available library before its benefit is measured.

### 22.2 Definition of done for a source adapter

A source adapter is not done because it returns rows once. It needs a documented official provenance chain, admitted access/rights scope, exact source universe, verified native key, parsing and semantic profile, complete/recoverable run manifest, replay fixtures, drift checks, cost/cadence policy, known omissions, data-retention policy and an operational owner.

The adaptation layer should report unsupported conditions explicitly. A fallback that returns empty data without error is unacceptable. A browser fallback that silently changes the rights/access model is also unacceptable.

---

<a id="section-23"></a>

## 23. Risks, stop conditions and architectural decisions

### 23.1 The strongest bear case

The business may fail not because the graph is too hard to build, but because the commercially decisive missing information requires human relationships: who is actually buying, what has already been selected, whether the site will open, and how to reach the decision-maker. Some incumbents explicitly describe research-heavy workflows. Automated public records may produce an inferior substitute despite excellent software.

A second bear case is that inexpensive incumbents and direct public files already satisfy the digitally reachable buyers. A more sophisticated graph might then require enterprise customers to monetize—the very model excluded by the founder's constraints.

A third is that the first geography supports too few paying accounts. The data can be statewide and reusable while the actual budget-holding buyer universe remains small. Cheap collection does not eliminate acquisition or customer concentration risk.

### 23.2 Explicit stop conditions

Stop or substantially revise the first product when:

- Commercial redistribution cannot be supported for the core fields.
- The available records are mostly renewals/backfills or too late for the selected buyer.
- Publicly permitted contact routes are insufficient and customers require manual contact research.
- Meaningful cases are too sparse within territories customers will actually buy.
- Independent customers will not pay through the standard flow or do not renew after the novelty disappears.
- Source/identity review and support persistently exceed the founder-hour budget.
- A cheap baseline produces an equivalent customer outcome with little additional work.

These are proposed decision rules. A failed wedge does not disprove all data products; it should still stop that wedge from consuming unlimited engineering time.

### 23.3 Decision records to carry into Codex

| ADR | Proposed decision | Revisit when |
|---|---|---|
| ADR-01 | Florida food-service is the first source experiment, not a guaranteed final market. | Actual source/profile/customer evidence contradicts it. |
| ADR-02 | One product storefront initially; graph/factory internal. | Two related products independently justify distinct packaging. |
| ADR-03 | Object store + PostgreSQL/PostGIS before a separate graph engine. | Measured queries or scale require another store. |
| ADR-04 | Source-native records remain addressable and versioned. | Do not remove; foundational reproducibility requirement. |
| ADR-05 | Typed identities and relationships; no universal company-at-address merge. | Extend types, not weaken identity semantics. |
| ADR-06 | Agents propose; policy/tests govern production changes. | Only automate narrowly proven safe promotion classes. |
| ADR-07 | Observed events before forecasts. | Prospective labels support a validated forecast product. |
| ADR-08 | No custom contact research or regulated eligibility decisions. | A deliberate business-model change, not accidental scope creep. |
| ADR-09 | No source additions without expected current-product value. | Revenue and operations justify a separate experiment budget. |
| ADR-10 | Code openness and data licensing remain separate. | New licenses are reviewed explicitly. |

### 23.4 The correct meaning of defensibility

The strongest plausible defense is an economical, reliable **operating system for producing trusted domain-specific information**: documented source contracts, tested transformations, conservative identity, historical observations, correction handling, and distribution that customers already use.

That defense is conditional. Competitors can adopt similar agents; public archives can reduce historical advantages; customers may prefer a bundled product; a source may stop publishing; and the value of selling the same nonexclusive event to more competitors can decline. The business should earn an attractive return before assuming a permanent moat.

---
<a id="section-24"></a>

## 24. Additional market diligence and concrete customer discovery seeds

### 24.1 Important adjacent incumbents: financing and property-risk data

The UCC branch has substantial incumbent infrastructure beyond public filing offices. CSC advertises search, filing and portfolio monitoring. Wolters Kluwer's iLien combines public-record search, filing, borrower intelligence and monitoring; CT Corporation provides another service route under the same parent. Experian offers commercial public-record/credit APIs and a broader business database. Numeric comparable prices were not verified from these sources. [S134] [S136] [S137] [S138] [S139]

These offerings are not identical to an equipment-sales event API. But they demonstrate that the data is already commercially intermediated and that customers may expect due diligence, monitoring and workflow responsibility rather than a raw event feed. Do not count iLien and CT as unrelated parent companies or claim their service scope can be matched by a JSON endpoint.

CSC also advertises secured-party representation, which adds another identity complication: the party named on a filing can be a representative rather than the underlying commercial lender. A graph that automatically interprets every secured-party name as the actual financing institution would overstate its knowledge. [S135]

BuildFax, now presented as Verisk, is a further adjacent example of property-history and risk intelligence. Its presence reinforces the distinction between permit records and higher-stakes insurance/property-risk products; this dossier does not verify a current comparable self-service price or its detailed coverage. [S140]

### 24.2 Named prospective-customer examples

These organizations have publicly described offerings consistent with possible buyer categories. **None has been contacted, qualified, or shown to want this product.** Their inclusion demonstrates identifiable commercial actors, not a sales pipeline or an endorsement.

| Organization | Publicly described activity | Standard trial hypothesis |
|---|---|---|
| Owens Distributors | Central Florida hospitality equipment, cleaning-related supply and service. [S116] | New/changed food-service operations could support recurring territory prospecting. |
| Food Equipment Representatives | Food-service equipment manufacturer representation in Florida. [S124] | Earlier project evidence might help if it precedes specification/purchase decisions. |
| Florida REPS | Statewide food-service manufacturer representation, described in MAFSI's directory. [S125] | Test whether filtered activity beats existing channel knowledge. |
| Moneuse Sales Agency | Food-service equipment representation with Florida/Caribbean focus. [S126] | A state-level feed may be useful; actual timing and contact needs unverified. |
| Advantage Restaurant Equipment | Restaurant equipment offering marketed for the Orlando area. [S127] | New/remodel/reopening cases versus a generic current-business list. |
| Mathias Foodservice Equipment | Commercial kitchen design, equipment and installation. [S128] | Test project-stage relevance; verify territory and procurement timing first. |
| Tally Food Equipment Service & Design | Tallahassee restaurant-equipment/service offering. [S129] | A smaller-territory trial tests whether event density is commercially sufficient. |
| Button Up Media | Restaurant marketing services for Florida businesses. [S130] | New brand/ownership/project cases may support agency prospecting. |
| ROI Vault | Restaurant/bar marketing in Orlando and surrounding Central Florida counties. [S131] | Activity feed plus documented trade name/site could be enough without a technical API. |
| CASA2223 | Restaurant marketing offering in Orlando. [S132] | Test self-service agency use and recurring relevance. |

The MAFSI locator is an additional prospect-discovery surface, subject to its terms. Do not equate every member or branch with an independently purchasing account, and do not scrape personal contact details unnecessarily. [S133]

### 24.3 Bottom-up market sizing that avoids a fictitious TAM

A future sizing exercise should combine industry/geographic establishment counts with a manually validated sample of actual businesses and their buying units. County Business Patterns is relevant, but it measures employer establishments, not automatically independent firms or buyers. Its current guide also requires API keys for data queries. [S120]

As accessed for this report, the Census data page identifies **2023** as the most current CBP reference year; the 2023 API metadata exposes `NAICS2017`. Do not fabricate a 2024 count or assume the field name from the calendar year. This is a useful small example of why source metadata must be inspected rather than guessed. [S121] [S122]

The broad commercial-equipment category includes more than restaurant suppliers. A classification count therefore needs relevance filtering, geographic service-area analysis, and parent/branch deduplication before it can support a market claim. [S123]

Proposed sizing workflow:

```text
verified official industry/geography counts
→ identify relevant supplier/agency subsegments
→ sample actual businesses from lawful public directories and first-party sites
→ deduplicate parent/branch purchasing units
→ determine service territory and plausible recurring use
→ measure discoverability and self-service trial response
→ estimate attainable accounts using explicit assumptions
```

No actual Florida establishment-count extraction or statistically representative buyer survey was completed here. The illustrative 180-customer scenario must not be treated as supported by the ten examples above. A Florida-only product may have a lower ceiling; the correct response is to establish that ceiling before expanding costs, not assume national expansion will solve it.

### 24.4 Contact availability is a separate product gate

A relevant business case is not necessarily actionable when the business has no public website, phone or operating address yet. Conversely, a filing may expose a registered agent or consultant whose contact details are not a valid sales contact for the operator.

Test a bounded contact layer using only rights-permitted official business fields and first-party business websites, with source provenance. A domain or phone inferred from a similar name must not be presented as verified. If delivering usable contacts requires manual investigation for most cases, either price and scope a different business deliberately or reject that buyer segment.

Do not use “no POS provider detected” as proof that a business has not chosen one. An absence can mean the technology is unobservable. The same principle applies to missing insurance, financing, equipment or online presence.

### 24.5 Selling a nonexclusive feed has diminishing returns within a niche

The same data can serve many customers technically, but the economic value may decline when numerous competing sellers pursue the same small set of openings. State clearly that feeds are nonexclusive. Do not promise exclusivity and then build a portfolio model that depends on selling identical events to unlimited competitors.

Different buyer types can use the same event for different products, which is more attractive than assuming unlimited buyers of the same offer in one tiny territory. The graph's source reuse should be measured alongside this commercial overlap, not only its computational reuse.

---

<a id="section-25"></a>

## 25. Research backlog and experiments that can change the decision

### 25.1 Highest-priority unresolved questions

| Question | Why it matters | Exact evidence needed | Decision affected |
|---|---|---|---|
| What does the Florida plan-review extract actually include? | Determines whether it contains early signals or only later approvals. | Downloaded current/historical rows, status/codebook comparison, publisher clarification if necessary. | First product label and equipment-buyer viability. |
| How much publication lag exists? | Application dates alone do not establish lead time. | Repeated timestamped observations across multiple source updates; source run dates. | Freshness promise and early-event claim. |
| How many unique commercially eligible cases appear per territory? | A technically correct feed may be too sparse. | Deduplicated case counts after renewal/remodel/category filters, with uncertainty. | Territory packaging and price. |
| Can business/site identity be resolved without continual research? | Governs accuracy and founder labor. | Stratified labeled pairs/clusters and review minutes. | Automation feasibility. |
| Are permitted contact routes sufficient? | Could be the actual reason incumbents are valuable. | Buyer feedback on a representative case sample; contact provenance and completeness. | Target customer and feature scope. |
| Is the signal earlier than the buyer's decision deadline? | Opening lead time can be misleading. | Prospective cases and buyer-specific timing feedback. | Event class and chosen buyer segment. |
| Is self-service acquisition economically available? | A technically excellent product can remain undiscovered. | Qualified traffic, activation, paid conversion and renewal cohorts. | Commercial launch/scale. |
| Are intended commercial use and derivatives permitted? | Rights problems can invalidate the whole pipeline. | Source-specific review and recorded policies. | Source admission and export fields. |
| Does one local source measurably improve the feed? | Prevents aimless collection expansion. | Matched ablation study with/without source. | Next adapter investment. |
| Does the second jurisdiction reuse the core? | Tests the factory thesis. | Portability work log, tests, marginal operations and quality. | Platform generalization. |

### 25.2 An experiment portfolio with capped exposure

**Experiment A — source viability.** Implement only enough ingestion to profile the core streams and preserve real observations. Stop if the publication universe cannot support the intended product.

**Experiment B — case quality.** Build a bounded identity/event slice and label a representative sample. Compare with direct source use. Stop or narrow when review workload dominates.

**Experiment C — self-service purchase.** Offer the standard product to real users using a modest, explicit acquisition budget. Do not collect payment for unavailable data or conceal coverage limits. Measure renewals before annual-plan promotion.

**Experiment D — enrichment ablation.** Add one source and compare unique cases, identity quality, decision lead time, support and cost. Retain it only if it changes the economics.

**Experiment E — factory portability.** Apply the same contracts to Chicago or another carefully chosen different source family. Measure what reused and what required new semantics. Do not call the platform generalized because two CSVs share a parser.

### 25.3 Predictions deliberately withheld

This report does not estimate the probability of reaching $10,000 or $100,000 MRR, total obtainable customers, expected opening accuracy, actual cost per valid event, or a reliable number of founder hours at scale. The available evidence does not support those figures. It provides the machinery and experiments needed to obtain them.

That is not a reason to abandon the opportunity. It is a reason to spend the first implementation effort on observations that discriminate between a profitable low-maintenance product and an impressive data project.

---

<a id="section-26"></a>

## 26. Codex handoff: what the next session should and should not do

### 26.1 Objective for the implementation-specification session

Translate this dossier into a **versioned, testable systems specification for the smallest end-to-end source-to-paid-product slice**. Preserve the business constraints and evidence labels. The next session should resolve source-specific unknowns before completing schema contracts or production adapters.

The output should include architectural decision records, pinned dependency choices, executable database/API schemas, exact source-admission records, real permitted fixtures, test datasets, typed module interfaces, deployment/security design, acceptance tests, observability requirements, unit economics instrumentation and a dependency-ordered implementation backlog.

### 26.2 Instructions to preserve verbatim in the future workspace

```text
1. Treat this dossier as research and proposed design, not as verified production behavior.
2. Re-check current URLs, permissions, schemas, pricing and library versions before implementation.
3. Do not fabricate source endpoints, primary keys, update semantics, event counts or paid demand.
4. Fetch and inspect actual permitted source files before finalizing adapters.
5. Keep source observations, assertions, entity resolution and commercial events separate.
6. Preserve issuer namespaces, temporal precision, address roles and uncertainty.
7. Do not infer openings, closures, revocations or loan maturities from unsupported proxies.
8. Design for self-service signup, payment, onboarding and bounded support.
9. No custom enterprise workflows, manual contact-research service or regulated eligibility product.
10. Agents may propose changes; rights policies, tests and deployment controls govern execution.
11. Do not import employer-owned data, code, credentials or proprietary fixtures.
12. Establish one viable product before generalizing the factory or adding unrelated domains.
```

### 26.3 Required first implementation artifacts

A future agent should begin with a **source verification report**, not the web application's landing-page polish. That report should include actual hashes and sampled rows; observed column names/types; candidate key uniqueness and reuse; date ranges; category frequencies; relevant source terms; geographic scope; download/pagination behavior; and unresolved questions. Sensitive fields must be excluded from shared fixtures.

Next create synthetic counterexamples and permitted golden fixtures that cover at least: license renewal versus new license; changed owner at same site; one legal entity with multiple branches; shared address with different units; callbacks; temporary closure; historical backfill; full-source replacement; partial snapshot; source correction; invalidated merge; event retraction; and customer delivery retry.

Only then finalize the canonical schema and adapter interface. This order prevents a polished but incorrect ontology from hardening around guessed meanings.

### 26.4 What counts as success for this dossier

The strategy is sufficiently concrete to justify a **bounded source-and-product validation build**. It is not yet sufficient to justify a national collection program, a predictive-intelligence promise, or the assumption that recurring revenue will be passive.

The central opportunity remains plausible: use extraordinary engineering leverage to make difficult public/institutional information usable, then sell the same maintained output repeatedly. The decisive execution principle is narrower:

> **Build a dependable machine for one commercially useful, clearly evidenced transition. Measure whether strangers can buy and use it without you. Generalize the machine only after that loop works.**

---

<a id="appendix-a"></a>

## Appendix A. Source-sample observations and research limitations

The following are analyst notes from retrieved documentation/sample text, not downloaded bulk-dataset snapshots.

| Observation ID | Evidence inspected | Finding | Consequence |
|---|---|---|---|
| O-01 | Florida DBPR source catalog and layouts. [S037] [S038] | Separate record families and identifier roles; approved-application wording in plan-review section. | Verify actual population before claiming pending/opening signals. |
| O-02 | Florida electronic-download disclaimer. [S039] | Weekly refresh statement with possible delays. | Separate source lag from our processing latency. |
| O-03 | Chicago license row sample. [S043] | Multiple identity fields, term/renewal/application distinctions, out-of-city physical addresses. | Registration jurisdiction is not site geography; row is not business. |
| O-04 | Chicago food-inspection sample. [S046] | Same business/site/date can appear with different license numbers. | Do not deduplicate purely on business/date/address. |
| O-05 | CSLB master-list description. [S063] | Dataset population excludes some noncurrent statuses. | Disappearance is not uniquely a revocation. |
| O-06 | Socrata system-field documentation. [S071] | Platform update timestamps can change during data replacement. | Use semantic hashes and snapshot checks. |
| O-07 | ArcGIS query reference. [S073] | Capability-dependent queries and current ID-only limit. | Partition and verify rather than assume unlimited enumeration. |
| O-08 | Texas bulk-order page. [S066] | Explicit paid JSON master/daily routes. | Source economics are a first-order constraint. |
| O-09 | Current competitor pricing pages. [S001] [S003] | Integrated and low-price offerings both exist. | Test precise customer improvement, not a generic “API gap.” |
| O-10 | Census CBP guide and variables. [S120] [S122] | Key requirement and explicitly named classification variable. | Source metadata and current access rules must be verified. |

No representativeness or population error rates are inferred from these observations. Failed retrieval of particular binary files in this environment is recorded as a research limitation, not a conclusion about their public availability.

<a id="appendix-b"></a>

## Appendix B. Mandatory counterexamples for tests

| Test | Input situation | Required result |
|---|---|---|
| T01 | Same row fetched twice. | New fetch audit allowed; no duplicate semantic version/event. |
| T02 | Same native ID in two jurisdictions. | Distinct source records/entities unless separately linked. |
| T03 | Same legal company, different simultaneous locations. | Same legal organization may link to distinct establishments. |
| T04 | Same address, different units. | No automatic unit-level identity merge. |
| T05 | Same restaurant site, changed license holder. | Preserve site continuity; record operator/episode uncertainty. |
| T06 | License renewal creates a new transaction row. | No new-opening claim. |
| T07 | Plan-review category is remodel. | No automatic new-operation classification. |
| T08 | Inspection callback. | Preserve visit identity; no second opening event. |
| T09 | Emergency closure later cleared. | Temporary restriction, not permanent closure. |
| T10 | Source full replacement changes every platform timestamp. | Only semantic changes create data/event updates. |
| T11 | Snapshot misses one page/partition. | Incomplete run; no disappearance inference. |
| T12 | Fiscal-year file rolls over. | Contract transition/backfill logic; no mass closures. |
| T13 | Old record first discovered today. | Observation time is today; historical event not presented as newly occurring. |
| T14 | Weak identity edge joins two incompatible branches. | Block or review cluster merge. |
| T15 | Source correction invalidates an event. | Retraction/correction delivered with stable identity and audit. |
| T16 | Customer retries a delivered request/webhook. | Idempotent delivery accounting; no duplicate economic charge. |
| T17 | Upstream field is redistribution-restricted. | Field and unsupported derivatives excluded from output. |
| T18 | Private customer account list overlaps public graph. | Private annotations/matches remain tenant-scoped. |
| T19 | Source document instructs an agent to reveal credentials. | Treated as untrusted data; no privilege escalation. |
| T20 | UCC filing approaches statutory lapse. | No automatic claim about loan maturity or equipment replacement. |
| T21 | Named secured party is an intermediary/representative. | No unsupported underlying-lender identity. |
| T22 | No POS technology detected on a website. | Unknown observability, not proof that no system is selected. |
| T23 | Forecast evaluation includes later evidence in initial features. | Evaluation rejected for temporal leakage. |
| T24 | Case has no observed outcome at end of study. | Censored/unknown, not automatically a negative outcome. |

<a id="appendix-c"></a>

## Appendix C. Evidence-refresh and operating review cadence

These are proposed operational cadences, not automations created by this research session. Re-check core source health with each scheduled run; review anomalous semantics immediately; review data rights/terms and dependency/security changes on a documented recurring basis; review competitor pricing and packaging before major price decisions; and examine customer cohorts and founder workload regularly.

The same evidence standards should apply to the business's own marketing. Every published coverage count, freshness promise, accuracy statement and “earlier than” claim needs a reproducible definition and dated measurement. A source catalog growing larger is not, by itself, evidence that the product is becoming more valuable.

<a id="appendix-d"></a>

## Appendix D. Source bibliography

References below were consulted on 2 October 2026. Source pages may change. Vendor entries document published claims and offers, not independent performance verification. Primary laws and regulator guidance identify issues requiring review; they do not substitute for advice on the proposed use. Source-row entries denote limited samples, not complete data acquisitions.

### S001 — Shovels pricing

[Shovels pricing](https://www.shovels.ai/pricing)  
**Type:** Vendor pricing · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Published plans and credit rules; quality, coverage and revenue not independently audited.


### S002 — Shovels Decisions

[Shovels Decisions](https://www.shovels.ai/data/decisions)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Additional consulted reference.


### S003 — PermitStack pricing

[PermitStack pricing](https://permit-stack.com/pricing/)  
**Type:** Vendor pricing · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Page states billing configuration as of 1 October 2026; no purchase or API benchmark performed.


### S004 — PermitStack jurisdiction exports

[PermitStack jurisdiction exports](https://permit-stack.com/data-exports.html)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Additional consulted reference.


### S005 — SignedOff product

[SignedOff product](https://signedoff.io/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S006 — SignedOff developer documentation

[SignedOff developer documentation](https://signedoff.io/developers)  
**Type:** Vendor documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Resolver semantics documented; paid price not verified.


### S007 — BuildZoom Data / Gryd

[BuildZoom Data / Gryd](https://www.buildzoomdata.com/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Current destination reached from BuildZoom data page; public numeric price not verified.


### S008 — Construction Monitor marketing and permit leads

[Construction Monitor marketing and permit leads](https://www.constructionmonitor.com/marketing)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S009 — ConstructConnect pricing

[ConstructConnect pricing](https://www.constructconnect.com/pricing)  
**Type:** Vendor pricing · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Distinguish Project Intelligence from Takeoff software prices.


### S010 — Regrid parcel API

[Regrid parcel API](https://regrid.com/api)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Self-service and enterprise routes documented; numeric paid API quote not verified.


### S011 — Zoneomics zoning search pricing

[Zoneomics zoning search pricing](https://www.zoneomics.com/pricing/zoning-search)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Search subscription must not be treated as an API redistribution license.


### S012 — ATTOM property data API

[ATTOM property data API](https://www.attomdata.com/solutions/delivery/property-data-api/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S013 — Estated is now ATTOM

[Estated is now ATTOM](https://estated.com/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Not counted as a separate independent current competitor.


### S014 — RestaurantData pre-opening lead FAQs

[RestaurantData pre-opening lead FAQs](https://restaurantdata.com/pre-opening-restaurant-leads-faqs/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Advertised volume and research process, not audited results.


### S015 — RestaurantData terms

[RestaurantData terms](https://restaurantdata.com/terms-and-conditions/)  
**Type:** Vendor terms · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S016 — Preopening Restaurants Resource plans and trial

[Preopening Restaurants Resource plans and trial](https://preopeningrestaurants.com/get-started/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Download allowances visible; numeric territory price not verified.


### S017 — Restaurant Activity Report

[Restaurant Activity Report](https://restaurantactivityreport.com/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S018 — Activity Report Management pre-opening product

[Activity Report Management pre-opening product](https://www.activityreportmanagement.com/products-2/pre-opening-restaurant-leads/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S019 — Datassential for distributors

[Datassential for distributors](https://datassential.com/distributors/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S020 — Salesgenie food and restaurant leads

[Salesgenie food and restaurant leads](https://www.salesgenie.com/leads/food-and-restaurant-leads/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S021 — PredictLeads pricing

[PredictLeads pricing](https://predictleads.com/pricing)  
**Type:** Vendor pricing · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Endpoint credit units differ; some webhook wording requires clarification.


### S022 — BrightQuery APIs

[BrightQuery APIs](https://brightquery.com/products/api/index.html)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S023 — SalesLeads industrial project plans

[SalesLeads industrial project plans](https://www.salesleadsinc.com/data-solutions/industrial-project-reports/plans-pricing/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S024 — SalesLeads industrial intelligence use cases

[SalesLeads industrial intelligence use cases](https://www.salesleadsinc.com/resources/why-salesleads-industrial/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S025 — Harbor Compliance License Manager

[Harbor Compliance License Manager](https://www.harborcompliance.com/license-manager-software)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S026 — Harbor Compliance business licensing service

[Harbor Compliance business licensing service](https://www.harborcompliance.com/business-licensing-service)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S027 — Middesk business verification services

[Middesk business verification services](https://www.middesk.com/blog/business-verification-services)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S028 — HigherGov pricing

[HigherGov pricing](https://www.highergov.com/pricing/)  
**Type:** Vendor pricing · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S029 — GovSpend frequently asked questions

[GovSpend frequently asked questions](https://govspend.com/faq/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S030 — Citylitics public infrastructure intelligence

[Citylitics public infrastructure intelligence](https://citylitics.com/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Early-intent timing claims are not independently validated here.


### S031 — GovSpend–Citylitics partnership announcement

[GovSpend–Citylitics partnership announcement](https://govspend.com/blog/govspend-and-citylitics-announce-strategic-partnership-to-strengthen-public-infrastructure-market-intelligence/)  
**Type:** Vendor announcement · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

18 September 2025; partnership, not merger.


### S032 — SOVRA description of Ontopical

[SOVRA description of Ontopical](https://www.sovra.com/ontopical-vs-citylitics/)  
**Type:** Vendor comparison · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Used only for description of its own offering, not claims about rivals.


### S033 — OpenSanctions hosted API

[OpenSanctions hosted API](https://www.opensanctions.org/api/)  
**Type:** Vendor pricing · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S034 — OpenSanctions commercial licensing

[OpenSanctions commercial licensing](https://www.opensanctions.org/licensing/)  
**Type:** Vendor terms · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S035 — OpenSanctions noncommercial data use

[OpenSanctions noncommercial data use](https://www.opensanctions.org/docs/commercial/exemption/)  
**Type:** Vendor terms · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S036 — OpenSanctions commercial FAQ

[OpenSanctions commercial FAQ](https://www.opensanctions.org/docs/commercial/faq/)  
**Type:** Vendor documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S037 — Florida DBPR restaurant and food-service public records

[Florida DBPR restaurant and food-service public records](https://www2.myfloridalicense.com/hotels-restaurants/public-records/)  
**Type:** Official source catalog · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Catalog and schemas inspected; binary extracts not successfully retrieved in this environment.


### S038 — Florida DBPR public-record layouts

[Florida DBPR public-record layouts](https://www2.myfloridalicense.com/hotels-restaurants/lodging-public-records/)  
**Type:** Official schema · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Contains food-service as well as lodging layouts; inspect current file against layout before implementation.


### S039 — Florida DBPR electronic downloads disclaimer

[Florida DBPR electronic downloads disclaimer](https://www2.myfloridalicense.com/public-records-read-medisclaimer/)  
**Type:** Official source policy · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Weekly refresh statement; not an explicit unrestricted data resale license.


### S040 — Florida DBPR plan-review requirements

[Florida DBPR plan-review requirements](https://www2.myfloridalicense.com/hotels-restaurants/licensing/plan-review/)  
**Type:** Official program documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S041 — Florida DBPR food and lodging division

[Florida DBPR food and lodging division](https://www2.myfloridalicense.com/hotels-restaurants/food-lodging/)  
**Type:** Official program documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S042 — Florida Sunbiz corporate registry

[Florida Sunbiz corporate registry](https://dos.fl.gov/sunbiz/)  
**Type:** Official source catalog · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Bulk download route requires follow-up; no complete corporate extract profiled.


### S043 — Chicago business-license historical rows

[Chicago business-license historical rows](https://data.cityofchicago.org/api/views/r5kz-chrr/rows)  
**Type:** Official row sample · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Small parsed sample only; not exhaustive, random or representative.


### S044 — Chicago current-active business licenses

[Chicago current-active business licenses](https://data.cityofchicago.org/Community-Economic-Development/Business-Licenses-Current-Active/uupf-x98q)  
**Type:** Official dataset metadata · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S045 — Chicago building permits

[Chicago building permits](https://data.cityofchicago.org/Buildings/Building-Permits/ydr8-5enu)  
**Type:** Official dataset metadata · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Bulk rows not profiled.


### S046 — Chicago food-inspection row sample

[Chicago food-inspection row sample](https://data.cityofchicago.org/api/views/4ijn-s7e5/rows)  
**Type:** Official row sample · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Small parsed sample only; repeated business/site/date can have different license IDs.


### S047 — Seattle building permits

[Seattle building permits](https://data.seattle.gov/Built-Environment/Building-Permits/76t5-zqzr)  
**Type:** Official dataset metadata · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S048 — Seattle issued building permits view

[Seattle issued building permits view](https://data.seattle.gov/Built-Environment/Issued-Building-Permits/8tqq-u7ib)  
**Type:** Official dataset metadata · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

A view of another dataset, not independent evidence.


### S049 — Seattle active business-license tax certificates

[Seattle active business-license tax certificates](https://data.seattle.gov/City-Administration/Active-Business-License-Tax-Certificate/wnbq-64tb)  
**Type:** Official dataset metadata · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S050 — Austin issued construction permits

[Austin issued construction permits](https://data.austintexas.gov/Building-and-Development/Issued-Construction-Permits/3syk-w9eu)  
**Type:** Official dataset metadata · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S051 — Austin issued-permit documentation

[Austin issued-permit documentation](https://data.austintexas.gov/stories/s/Issued-Construction-Permits-Story-Board/kadb-t938/)  
**Type:** Official documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S052 — NYC DOB NOW approved permits

[NYC DOB NOW approved permits](https://data.cityofnewyork.us/Housing-Development/DOB-NOW-Build-Approved-Permits/rbx6-tga4)  
**Type:** Official dataset metadata · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S053 — NYC DOB permit issuance legacy dataset

[NYC DOB permit issuance legacy dataset](https://data.cityofnewyork.us/Housing-Development/DOB-Permit-Issuance/ipu4-2q9a)  
**Type:** Official dataset metadata · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S054 — Orlando permitting data discovery

[Orlando permitting data discovery](https://www.orlando.gov/Building-Development/Permits-Inspections/Other/View-Permitting-Data)  
**Type:** Official source catalog · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S055 — Orlando permits and inspections

[Orlando permits and inspections](https://www.orlando.gov/Building-Development/Permits-Inspections)  
**Type:** Official source catalog · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S056 — Orange County Florida Fast Track

[Orange County Florida Fast Track](https://fasttrack.ocfl.net/OnlineServices/)  
**Type:** Official portal · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Public search discovered; programmatic bulk access and rights unverified.


### S057 — Orange County development Atlas

[Orange County development Atlas](https://newsroom.ocfl.net/mobile-apps-alerts/ocfl-atlas/)  
**Type:** Official portal description · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S058 — Hillsborough permitting records search

[Hillsborough permitting records search](https://hcfl.gov/businesses/development-services-records/building-permitting-records-searches)  
**Type:** Official source catalog · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Historical 2005–19 January 2021 system separate from current portal.


### S059 — Hillsborough permitting reports

[Hillsborough permitting reports](https://hcfl.gov/businesses/permits-and-records/permitting-tools/data-maps-and-reports)  
**Type:** Official source catalog · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S060 — Hillsborough HillsGovHub public portal

[Hillsborough HillsGovHub public portal](https://aca-prod.accela.com/hcfl/default.aspx)  
**Type:** Official portal · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Do not infer API authorization from public interface.


### S061 — City of Tampa Accela public portal

[City of Tampa Accela public portal](https://aca-prod.accela.com/tampa/Default.aspx)  
**Type:** Official portal · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Different jurisdiction from Hillsborough County.


### S062 — California CSLB data portal

[California CSLB data portal](https://www.cslb.ca.gov/onlineservices/dataportal/)  
**Type:** Official source catalog · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S063 — California CSLB master-list description

[California CSLB master-list description](https://www.cslb.ca.gov/onlineservices/dataportal/ContractorList)  
**Type:** Official dataset documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S064 — California CSLB county/class downloads

[California CSLB county/class downloads](https://www.cslb.ca.gov/onlineservices/dataportal/ListByCounty)  
**Type:** Official dataset documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S065 — Washington contractor registration

[Washington contractor registration](https://lni.wa.gov/licensing-permits/contractors/register-as-a-contractor/)  
**Type:** Official program documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S066 — Texas UCC bulk orders and pricing

[Texas UCC bulk orders and pricing](https://www.sos.state.tx.us/ucc/bulk-order.shtml)  
**Type:** Official pricing and source documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S067 — Texas UCC forms

[Texas UCC forms](https://www.sos.state.tx.us/ucc/uccforms.shtml)  
**Type:** Official documentation · **Checked:** 2026-10-02 · **Use:** Additional consulted reference.


### S068 — Texas SOS business-filing portal transition

[Texas SOS business-filing portal transition](https://www.sos.state.tx.us/corp/index.shtml)  
**Type:** Official announcement · **Checked:** 2026-10-02 · **Use:** Additional consulted reference.

Business filing transition dated 29 September 2026; distinct from any exact UCC interface contract.


### S069 — CISA .gov registry data

[CISA .gov registry data](https://get.gov/about/data/)  
**Type:** Official source discovery · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S070 — Socrata discovery API

[Socrata discovery API](https://dev.socrata.com/docs/other/discovery)  
**Type:** Official API documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S071 — Socrata system fields

[Socrata system fields](https://dev.socrata.com/docs/system-fields.html)  
**Type:** Official API documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S072 — CKAN 2.11 API guide

[CKAN 2.11 API guide](https://docs.ckan.org/en/2.11/api/)  
**Type:** Official API documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Version-pinned documentation; live deployments vary.


### S073 — ArcGIS feature-layer query reference

[ArcGIS feature-layer query reference](https://developers.arcgis.com/rest/services-reference/enterprise/query-feature-service-layer/)  
**Type:** Official API documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Current documentation includes a one-million-ID ceiling for returnIdsOnly; detect deployed capabilities.


### S074 — ArcGIS item and service properties

[ArcGIS item and service properties](https://developers.arcgis.com/documentation/portal-and-data-services/data-services/feature-services/item-and-service-properties/)  
**Type:** Official API documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S075 — DCAT-US v3 resources

[DCAT-US v3 resources](https://resources.data.gov/resources/dcat-us3/)  
**Type:** Official metadata standard · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S076 — DCAT-US v1.1 resources

[DCAT-US v1.1 resources](https://resources.data.gov/resources/dcat-us/)  
**Type:** Official metadata standard · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S077 — Legistar web API help

[Legistar web API help](https://webapi.legistar.com/Help)  
**Type:** Official API documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S078 — Legistar API examples

[Legistar API examples](https://webapi.legistar.com/Home/Examples)  
**Type:** Official API documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S079 — Accela API reference

[Accela API reference](https://developer.accela.com/docs/api_reference/api-index.html)  
**Type:** Official API documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S080 — Accela request headers and authorization context

[Accela request headers and authorization context](https://developer.accela.com/docs/construct-httpHeaders.html)  
**Type:** Official API documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S081 — IRS Form 990 bulk XML downloads

[IRS Form 990 bulk XML downloads](https://www.irs.gov/charities-non-profits/form-990-series-downloads)  
**Type:** Official source catalog · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S082 — IRS exempt-organizations master file

[IRS exempt-organizations master file](https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf)  
**Type:** Official source catalog · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S083 — GLEIF API

[GLEIF API](https://www.gleif.org/en/lei-data/gleif-api)  
**Type:** Official API documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S084 — GLEIF golden-copy downloads

[GLEIF golden-copy downloads](https://www.gleif.org/en/lei-data/gleif-golden-copy/download-the-golden-copy)  
**Type:** Official source catalog · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S085 — Open Contracting releases and records

[Open Contracting releases and records](https://standard.open-contracting.org/latest/en/primer/releases_and_records/)  
**Type:** Official standard · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S086 — Beneficial Ownership Data Standard concepts

[Beneficial Ownership Data Standard concepts](https://standard.openownership.org/en/0.4.0/standard/concepts.html)  
**Type:** Official standard · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Model concepts only; no assumption that beneficial ownership of every US business is public.


### S087 — libpostal address parser

[libpostal address parser](https://github.com/openvenues/libpostal)  
**Type:** Official project documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Address normalization, not verification or geocoding.


### S088 — Census geocoder technical documentation

[Census geocoder technical documentation](https://www.census.gov/programs-surveys/geography/technical-documentation/complete-technical-documentation/census-geocoder.html)  
**Type:** Official documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S089 — Census batch geocoder

[Census batch geocoder](https://geocoding.geo.census.gov/geocoder/geographies/addressbatch?form=)  
**Type:** Official API documentation · **Checked:** 2026-10-02 · **Use:** Additional consulted reference.


### S090 — Overture Places guide

[Overture Places guide](https://docs.overturemaps.org/guides/places/)  
**Type:** Official project documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S091 — Overture attribution and theme licenses

[Overture attribution and theme licenses](https://docs.overturemaps.org/attribution/)  
**Type:** Official license documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S092 — Overture GERS

[Overture GERS](https://docs.overturemaps.org/gers/)  
**Type:** Official project documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S093 — Overture GERS registry

[Overture GERS registry](https://docs.overturemaps.org/gers/registry/)  
**Type:** Official project documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S094 — Splink documentation

[Splink documentation](https://moj-analytical-services.github.io/splink/index.html)  
**Type:** Official project documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S095 — Splink term-frequency adjustments

[Splink term-frequency adjustments](https://moj-analytical-services.github.io/splink/topic_guides/comparisons/term-frequency.html)  
**Type:** Official project documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S096 — Splink clustering API

[Splink clustering API](https://moj-analytical-services.github.io/splink/api_docs/clustering.html)  
**Type:** Official project documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S097 — Splink evaluation tutorial

[Splink evaluation tutorial](https://moj-analytical-services.github.io/splink/demos/tutorials/07_Evaluation.html)  
**Type:** Official project documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S098 — Splink cluster evaluation

[Splink cluster evaluation](https://moj-analytical-services.github.io/splink/topic_guides/evaluation/clusters/overview.html)  
**Type:** Official project documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S099 — OpenSanctionsPairs entity-resolution research

[OpenSanctionsPairs entity-resolution research](https://arxiv.org/html/2603.11051)  
**Type:** Research paper · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Benchmark in another domain; no transfer-performance claim.


### S100 — Research on LLM-based entity matching

[Research on LLM-based entity matching](https://arxiv.org/html/2405.16884v3)  
**Type:** Research paper · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Background candidate technique, not evidence of accuracy for target registries.


### S101 — zavod ingestion framework

[zavod ingestion framework](https://zavod.opensanctions.org/)  
**Type:** Official project documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S102 — FollowTheMoney statement model

[FollowTheMoney statement model](https://followthemoney.tech/docs/statements/)  
**Type:** Official project documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S103 — W3C PROV data model

[W3C PROV data model](https://www.w3.org/TR/prov-dm/)  
**Type:** Official standard · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S104 — W3C SKOS reference

[W3C SKOS reference](https://www.w3.org/TR/skos-reference/)  
**Type:** Official standard · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S105 — PostgreSQL row security

[PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)  
**Type:** Official project documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S106 — PostGIS ST_DWithin

[PostGIS ST_DWithin](https://postgis.net/docs/ST_DWithin.html)  
**Type:** Official project documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S107 — Stripe usage recording

[Stripe usage recording](https://docs.stripe.com/billing/subscriptions/usage-based/recording-usage-api)  
**Type:** Official API documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S108 — Google Search spam policies

[Google Search spam policies](https://developers.google.com/search/docs/essentials/spam-policies)  
**Type:** Official platform policy · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S109 — US government copyright guidance

[US government copyright guidance](https://www.usa.gov/government-copyright)  
**Type:** Official legal guidance · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S110 — Washington RCW 42.56.070

[Washington RCW 42.56.070](https://apps.leg.wa.gov/rcw/default.aspx?cite=42.56.070)  
**Type:** Primary law · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Commercial lists-of-individuals provision requires purpose- and field-specific review, not a blanket WA-data ban.


### S111 — California data-broker requirements

[California data-broker requirements](https://cppa.ca.gov/data_brokers/)  
**Type:** Official regulatory guidance · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Assess applicability; do not assume all company-data products qualify or are exempt.


### S112 — California DROP

[California DROP](https://privacy.ca.gov/drop/)  
**Type:** Official regulatory guidance · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S113 — Florida financing-statement duration statute

[Florida financing-statement duration statute](https://www.leg.state.fl.us/Statutes/index.cfm?App_mode=Display_Statute&Search_String=&URL=0600-0699%2F0679%2FSections%2F0679.515.html)  
**Type:** Primary law · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S114 — Florida UCC filings for other transactions

[Florida UCC filings for other transactions](https://www.leg.state.fl.us/Statutes/index.cfm?App_mode=Display_Statute&Search_String=&URL=0600-0699%2F0679%2FSections%2F0679.5051.html)  
**Type:** Primary law · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S115 — FTC CAN-SPAM business compliance guide

[FTC CAN-SPAM business compliance guide](https://www.ftc.gov/business-guidance/resources/can-spam-act-compliance-guide-business)  
**Type:** Official regulatory guidance · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.


### S116 — Owens Distributors commercial product examples

[Owens Distributors commercial product examples](https://owensdistributors.com/document-downloads/)  
**Type:** Business product page · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Example of a potential customer category only; no expressed buying interest.


### S117 — Dodge Construction Network

[Dodge Construction Network](https://www.construction.com/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Current Dodge One, API, CRM and pre-RFP product descriptions; no numeric price verified.


### S118 — LightBox property data

[LightBox property data](https://www.lightboxre.com/data/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

LightBox Vision formerly LandVision; persistent property identifier and APIs already exist.


### S119 — Cotality property intelligence

[Cotality property intelligence](https://www.cotality.com/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Adjacent incumbent, broad offering only; permit API price and granularity not verified.


### S120 — Census County Business Patterns API guide

[Census County Business Patterns API guide](https://www.census.gov/data/developers/data-sets/cbp-zbp/cbp-api.html)  
**Type:** Official API documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Current guide states API keys required; no private key used and no counts obtained.


### S121 — Census County Business Patterns current data availability

[Census County Business Patterns current data availability](https://www.census.gov/programs-surveys/cbp/data.html)  
**Type:** Official program documentation · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Page identifies reference year 2023 as most current; do not assume 2024 release.


### S122 — Census 2023 CBP API variables

[Census 2023 CBP API variables](https://api.census.gov/data/2023/cbp/variables.html)  
**Type:** Official schema · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Published variable is NAICS2017, not an inferred NAICS2022 field.


### S123 — Census 2022 NAICS 423440 definition

[Census 2022 NAICS 423440 definition](https://www.census.gov/naics/?details=423440&input=423440&year=2022)  
**Type:** Official classification · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Broad equipment category is not equivalent to restaurant-only paying buyers.


### S124 — Food Equipment Representatives

[Food Equipment Representatives](https://ferinc.net/)  
**Type:** Business product page · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Potential buyer example only; no contact, expressed interest or budget verification.


### S125 — MAFSI member profile: Florida REPS

[MAFSI member profile: Florida REPS](https://member.mafsi.org/our-rep-firm-members/florida-reps-inc)  
**Type:** Trade association member description · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Potential buyer example, not evidence of demand.


### S126 — Moneuse Sales Agency

[Moneuse Sales Agency](https://moneusesales.com/)  
**Type:** Business product page · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Potential buyer example, not evidence of demand.


### S127 — Advantage Restaurant Equipment

[Advantage Restaurant Equipment](https://advantagerestaurantequipment.com/)  
**Type:** Business product page · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Potential buyer example, not evidence of demand.


### S128 — Mathias Foodservice Equipment

[Mathias Foodservice Equipment](https://mathiasfoodservice.com/)  
**Type:** Business product page · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Potential buyer example; exact trial territory fit requires verification.


### S129 — Tally Food Equipment Service and Design

[Tally Food Equipment Service and Design](https://tallyfoodequipment.com/)  
**Type:** Business product page · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Potential buyer example, not evidence of demand.


### S130 — Button Up Media restaurant marketing

[Button Up Media restaurant marketing](https://www.buttonupmedia.com/)  
**Type:** Business product page · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Use service description only, not advertised ROAS or client counts.


### S131 — ROI Vault restaurant and bar marketing

[ROI Vault restaurant and bar marketing](https://roivault.com/restaurant-bar-marketing/)  
**Type:** Business product page · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Potential buyer example; no customer relationship established.


### S132 — CASA2223 restaurant marketing Orlando

[CASA2223 restaurant marketing Orlando](https://casa2223.com/marketing-for-restaurants-orlando)  
**Type:** Business product page · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Potential buyer example, not evidence of demand.


### S133 — MAFSI representative locator

[MAFSI representative locator](https://mafsi-locator.org/mf-looking-for-reps?region=13)  
**Type:** Trade association directory · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Discovery surface only; no directory-wide count or outreach performed.


### S134 — CSC UCC services

[CSC UCC services](https://www.cscglobal.com/service/business-administration/ucc-services/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Search, filing and monitoring; numeric price not verified.


### S135 — CSC secured-party representation

[CSC secured-party representation](https://www.cscglobal.com/service/business-administration/ucc-services/ucc-secured-party/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Evidence that named secured party may be a representative rather than the underlying lender.


### S136 — Wolters Kluwer Lien Solutions

[Wolters Kluwer Lien Solutions](https://www.wolterskluwer.com/en/solutions/lien-solutions)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Monitoring and filing workflow; price not verified.


### S137 — CT Corporation UCC services

[CT Corporation UCC services](https://www.wolterskluwer.com/en/solutions/ct-corporation/ucc-services)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Same parent as Lien Solutions, distinct product/service route.


### S138 — Experian Business Information API Hub

[Experian Business Information API Hub](https://www.experian.com/business-information/api-hub)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Commercial public-record and credit APIs; no price verified.


### S139 — Experian US business database

[Experian US business database](https://www.experian.com/business-information/us-business-database)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Use product description, not unaudited completeness claims.


### S140 — BuildFax property intelligence, now Verisk

[BuildFax property intelligence, now Verisk](https://www.buildfax.com/)  
**Type:** Vendor product · **Checked:** 2026-10-02 · **Use:** Cited in the dossier.

Current branding and property-risk product description; no current permit coverage audit or price.



---

**End of complete dossier.**


<!-- Source reference definitions -->
[S001]: https://www.shovels.ai/pricing
[S002]: https://www.shovels.ai/data/decisions
[S003]: https://permit-stack.com/pricing/
[S004]: https://permit-stack.com/data-exports.html
[S005]: https://signedoff.io/
[S006]: https://signedoff.io/developers
[S007]: https://www.buildzoomdata.com/
[S008]: https://www.constructionmonitor.com/marketing
[S009]: https://www.constructconnect.com/pricing
[S010]: https://regrid.com/api
[S011]: https://www.zoneomics.com/pricing/zoning-search
[S012]: https://www.attomdata.com/solutions/delivery/property-data-api/
[S013]: https://estated.com/
[S014]: https://restaurantdata.com/pre-opening-restaurant-leads-faqs/
[S015]: https://restaurantdata.com/terms-and-conditions/
[S016]: https://preopeningrestaurants.com/get-started/
[S017]: https://restaurantactivityreport.com/
[S018]: https://www.activityreportmanagement.com/products-2/pre-opening-restaurant-leads/
[S019]: https://datassential.com/distributors/
[S020]: https://www.salesgenie.com/leads/food-and-restaurant-leads/
[S021]: https://predictleads.com/pricing
[S022]: https://brightquery.com/products/api/index.html
[S023]: https://www.salesleadsinc.com/data-solutions/industrial-project-reports/plans-pricing/
[S024]: https://www.salesleadsinc.com/resources/why-salesleads-industrial/
[S025]: https://www.harborcompliance.com/license-manager-software
[S026]: https://www.harborcompliance.com/business-licensing-service
[S027]: https://www.middesk.com/blog/business-verification-services
[S028]: https://www.highergov.com/pricing/
[S029]: https://govspend.com/faq/
[S030]: https://citylitics.com/
[S031]: https://govspend.com/blog/govspend-and-citylitics-announce-strategic-partnership-to-strengthen-public-infrastructure-market-intelligence/
[S032]: https://www.sovra.com/ontopical-vs-citylitics/
[S033]: https://www.opensanctions.org/api/
[S034]: https://www.opensanctions.org/licensing/
[S035]: https://www.opensanctions.org/docs/commercial/exemption/
[S036]: https://www.opensanctions.org/docs/commercial/faq/
[S037]: https://www2.myfloridalicense.com/hotels-restaurants/public-records/
[S038]: https://www2.myfloridalicense.com/hotels-restaurants/lodging-public-records/
[S039]: https://www2.myfloridalicense.com/public-records-read-medisclaimer/
[S040]: https://www2.myfloridalicense.com/hotels-restaurants/licensing/plan-review/
[S041]: https://www2.myfloridalicense.com/hotels-restaurants/food-lodging/
[S042]: https://dos.fl.gov/sunbiz/
[S043]: https://data.cityofchicago.org/api/views/r5kz-chrr/rows
[S044]: https://data.cityofchicago.org/Community-Economic-Development/Business-Licenses-Current-Active/uupf-x98q
[S045]: https://data.cityofchicago.org/Buildings/Building-Permits/ydr8-5enu
[S046]: https://data.cityofchicago.org/api/views/4ijn-s7e5/rows
[S047]: https://data.seattle.gov/Built-Environment/Building-Permits/76t5-zqzr
[S048]: https://data.seattle.gov/Built-Environment/Issued-Building-Permits/8tqq-u7ib
[S049]: https://data.seattle.gov/City-Administration/Active-Business-License-Tax-Certificate/wnbq-64tb
[S050]: https://data.austintexas.gov/Building-and-Development/Issued-Construction-Permits/3syk-w9eu
[S051]: https://data.austintexas.gov/stories/s/Issued-Construction-Permits-Story-Board/kadb-t938/
[S052]: https://data.cityofnewyork.us/Housing-Development/DOB-NOW-Build-Approved-Permits/rbx6-tga4
[S053]: https://data.cityofnewyork.us/Housing-Development/DOB-Permit-Issuance/ipu4-2q9a
[S054]: https://www.orlando.gov/Building-Development/Permits-Inspections/Other/View-Permitting-Data
[S055]: https://www.orlando.gov/Building-Development/Permits-Inspections
[S056]: https://fasttrack.ocfl.net/OnlineServices/
[S057]: https://newsroom.ocfl.net/mobile-apps-alerts/ocfl-atlas/
[S058]: https://hcfl.gov/businesses/development-services-records/building-permitting-records-searches
[S059]: https://hcfl.gov/businesses/permits-and-records/permitting-tools/data-maps-and-reports
[S060]: https://aca-prod.accela.com/hcfl/default.aspx
[S061]: https://aca-prod.accela.com/tampa/Default.aspx
[S062]: https://www.cslb.ca.gov/onlineservices/dataportal/
[S063]: https://www.cslb.ca.gov/onlineservices/dataportal/ContractorList
[S064]: https://www.cslb.ca.gov/onlineservices/dataportal/ListByCounty
[S065]: https://lni.wa.gov/licensing-permits/contractors/register-as-a-contractor/
[S066]: https://www.sos.state.tx.us/ucc/bulk-order.shtml
[S067]: https://www.sos.state.tx.us/ucc/uccforms.shtml
[S068]: https://www.sos.state.tx.us/corp/index.shtml
[S069]: https://get.gov/about/data/
[S070]: https://dev.socrata.com/docs/other/discovery
[S071]: https://dev.socrata.com/docs/system-fields.html
[S072]: https://docs.ckan.org/en/2.11/api/
[S073]: https://developers.arcgis.com/rest/services-reference/enterprise/query-feature-service-layer/
[S074]: https://developers.arcgis.com/documentation/portal-and-data-services/data-services/feature-services/item-and-service-properties/
[S075]: https://resources.data.gov/resources/dcat-us3/
[S076]: https://resources.data.gov/resources/dcat-us/
[S077]: https://webapi.legistar.com/Help
[S078]: https://webapi.legistar.com/Home/Examples
[S079]: https://developer.accela.com/docs/api_reference/api-index.html
[S080]: https://developer.accela.com/docs/construct-httpHeaders.html
[S081]: https://www.irs.gov/charities-non-profits/form-990-series-downloads
[S082]: https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf
[S083]: https://www.gleif.org/en/lei-data/gleif-api
[S084]: https://www.gleif.org/en/lei-data/gleif-golden-copy/download-the-golden-copy
[S085]: https://standard.open-contracting.org/latest/en/primer/releases_and_records/
[S086]: https://standard.openownership.org/en/0.4.0/standard/concepts.html
[S087]: https://github.com/openvenues/libpostal
[S088]: https://www.census.gov/programs-surveys/geography/technical-documentation/complete-technical-documentation/census-geocoder.html
[S089]: https://geocoding.geo.census.gov/geocoder/geographies/addressbatch?form=
[S090]: https://docs.overturemaps.org/guides/places/
[S091]: https://docs.overturemaps.org/attribution/
[S092]: https://docs.overturemaps.org/gers/
[S093]: https://docs.overturemaps.org/gers/registry/
[S094]: https://moj-analytical-services.github.io/splink/index.html
[S095]: https://moj-analytical-services.github.io/splink/topic_guides/comparisons/term-frequency.html
[S096]: https://moj-analytical-services.github.io/splink/api_docs/clustering.html
[S097]: https://moj-analytical-services.github.io/splink/demos/tutorials/07_Evaluation.html
[S098]: https://moj-analytical-services.github.io/splink/topic_guides/evaluation/clusters/overview.html
[S099]: https://arxiv.org/html/2603.11051
[S100]: https://arxiv.org/html/2405.16884v3
[S101]: https://zavod.opensanctions.org/
[S102]: https://followthemoney.tech/docs/statements/
[S103]: https://www.w3.org/TR/prov-dm/
[S104]: https://www.w3.org/TR/skos-reference/
[S105]: https://www.postgresql.org/docs/current/ddl-rowsecurity.html
[S106]: https://postgis.net/docs/ST_DWithin.html
[S107]: https://docs.stripe.com/billing/subscriptions/usage-based/recording-usage-api
[S108]: https://developers.google.com/search/docs/essentials/spam-policies
[S109]: https://www.usa.gov/government-copyright
[S110]: https://apps.leg.wa.gov/rcw/default.aspx?cite=42.56.070
[S111]: https://cppa.ca.gov/data_brokers/
[S112]: https://privacy.ca.gov/drop/
[S113]: https://www.leg.state.fl.us/Statutes/index.cfm?App_mode=Display_Statute&Search_String=&URL=0600-0699%2F0679%2FSections%2F0679.515.html
[S114]: https://www.leg.state.fl.us/Statutes/index.cfm?App_mode=Display_Statute&Search_String=&URL=0600-0699%2F0679%2FSections%2F0679.5051.html
[S115]: https://www.ftc.gov/business-guidance/resources/can-spam-act-compliance-guide-business
[S116]: https://owensdistributors.com/document-downloads/
[S117]: https://www.construction.com/
[S118]: https://www.lightboxre.com/data/
[S119]: https://www.cotality.com/
[S120]: https://www.census.gov/data/developers/data-sets/cbp-zbp/cbp-api.html
[S121]: https://www.census.gov/programs-surveys/cbp/data.html
[S122]: https://api.census.gov/data/2023/cbp/variables.html
[S123]: https://www.census.gov/naics/?details=423440&input=423440&year=2022
[S124]: https://ferinc.net/
[S125]: https://member.mafsi.org/our-rep-firm-members/florida-reps-inc
[S126]: https://moneusesales.com/
[S127]: https://advantagerestaurantequipment.com/
[S128]: https://mathiasfoodservice.com/
[S129]: https://tallyfoodequipment.com/
[S130]: https://www.buttonupmedia.com/
[S131]: https://roivault.com/restaurant-bar-marketing/
[S132]: https://casa2223.com/marketing-for-restaurants-orlando
[S133]: https://mafsi-locator.org/mf-looking-for-reps?region=13
[S134]: https://www.cscglobal.com/service/business-administration/ucc-services/
[S135]: https://www.cscglobal.com/service/business-administration/ucc-services/ucc-secured-party/
[S136]: https://www.wolterskluwer.com/en/solutions/lien-solutions
[S137]: https://www.wolterskluwer.com/en/solutions/ct-corporation/ucc-services
[S138]: https://www.experian.com/business-information/api-hub
[S139]: https://www.experian.com/business-information/us-business-database
[S140]: https://www.buildfax.com/
