# Engine vision — critical assessment and architectural research brief

Recorded 2026-11-12T21:22:59Z. Status: initial assessment; not a final architecture, normative successor specification, founder ratification or permission for source acquisition. Full founder statement: [ENGINE_VISION_2026-11-12.md](ENGINE_VISION_2026-11-12.md). Current work/decisions: [ENGINE_REDESIGN.md](ENGINE_REDESIGN.md).

## Product interpretation and current mismatch

Enargeia's core product is a continuously maintained, queryable body of canonical linked knowledge derived from commercially useful heterogeneous open-web data. Discovery, semantic interpretation, normalization, resolution, integration, refresh and correction are product capabilities. A complete general HTTP API and administrative engineering workbench expose those capabilities. Vertical customer workflows consume this foundation later. They must not dictate the core ontology or reduce the product to maintaining customer-supplied permit references.

This is a clarification of the founding ambition as well as a change to current specification priorities. The original strategy already develops institution/dataset/stream discovery (§9), temporal graph concepts (§11), family-specific canonicalization (§14), distinct resolution problems (§15) and reusable agent-assisted engineering (§19). The earlier spec translation underweighted that engine and overcommitted to a narrow case-oriented product. The user has not selected a jurisdiction-specific product, fixed vertical customer workflow, storage vendor or production model.

The reviewed v0.5 preserves valuable safeguards and typed foundations. Its assurance remains useful where unchanged. It does not yet specify the complete engine now required; its file size and detailed local contracts are not substitutes for the missing architecture. An explanatory overlay is insufficient: a coherent technical successor must change the actual schemas, APIs, jobs, component ownership, state transitions, query semantics, evaluation and administrative workflows.

## Requirements, hypotheses and unresolved preferences

**Requirements from the user:** reusable engine across bounded domain/jurisdiction modules; continuous discovery and maintenance; explicit semantic understanding and reliable canonicalization/resolution; canonical cross-source and cross-domain queryable knowledge product; complete API-backed admin application first; transparent operations and evaluation; incremental proof of generality; preservation of the detailed intent and informed interactive revision.

**Research hypotheses:** which stages benefit from LLMs, small typed models or agents; how to encode domain expertise; compilation into reusable mappings versus repeated inference; how much generalization is feasible; appropriate lakehouse/catalog/graph/query/storage composition; acceptable autonomy and unit economics. Iceberg, Delta, a physical graph database, and any particular model are not selected. “Palantir for” expresses integrated knowledge and operational power, not a vendor or product-copy requirement. Permit/land-use/POI is explicitly an illustrative example, not an adopted ontology.

**Preferences still needed:** bounded ontology horizon and exclusions, first contrasting proof, practical operating budget/scale/freshness, consequences of different error types and acceptable human review. Customer business workflows remain open. Prior monitoring/digest and relevance preferences survive as downstream intent with their release timing to reconcile later.

## Logical architecture to investigate

This is a candidate separation of responsibilities, not a selected deployment topology:

```mermaid
flowchart TB
  W[Open-web publishing systems] --> D[Discovery and metadata catalog]
  D --> S[Source understanding and semantic proposals]
  S --> M[Versioned ontology and mapping registry]
  D --> A[Admitted acquisition and refresh]
  A --> R[Source evidence and native record history]
  R --> N[Normalization and assertions]
  M --> N
  N --> E[Identity resolution and typed relationships]
  E --> K[Canonical linked knowledge and query projections]
  K --> C[Customer APIs and later vertical applications]
  R --> Q[Evaluation, lineage, cost and change impact]
  S --> Q
  E --> Q
  Q --> S
  Q --> D
  U[Shared management API and complete admin workbench] -. inspect and operate .-> D
  U -. inspect and operate .-> S
  U -. inspect and operate .-> M
  U -. inspect and operate .-> A
  U -. inspect and operate .-> R
  U -. inspect and operate .-> E
  U -. inspect and operate .-> K
  U -. inspect and operate .-> Q
```

The successor needs explicit contracts at every arrow: versions and identifiers, ownership, retries, idempotency, progress, failures, backpressure, cancellation, authorization and evidence. Arrows are not sufficient design. Discovery of new sources and refresh of known sources are different continuous loops; semantic change can invalidate either a mapping or previous canonical conclusions.

## Critical architectural judgments

1. **Canonical knowledge preserves disagreement.** Keep source-native records and assertions distinct from resolved entities and query projections. A legal organization, trading name, establishment episode, physical site, permit and project are not interchangeable. “Same entity,” “at this place,” “operated by” and “associated with project” require different predicates and evidence. Canonicalization must not manufacture certainty. Unknown values, uncertain continuity, competing assertions and absent coverage remain representable. Corrected identity can require splitting an old cluster, not simply overwriting an ID.

2. **A bounded modular ontology should precede arbitrary schema absorption.** Investigate a small shared identity/time/provenance/geography kernel, explicit domain modules, and typed relationships between modules. Preserve native status meanings and scopes; avoid a universal status enum or generic key/value blob as the only contract. A dataset may map partly to several modules, remain source-native for unmapped fields, or fail to support a claimed relationship. The ontology must evolve through versioned compatibility/migration rules; an agent must be able to propose that the ontology is insufficient rather than force a bad match.

3. **Source interpretation is a reusable knowledge product.** A candidate source-semantic package should contain publisher and record-grain evidence, field meanings/units/enumerations, key and temporal semantics, coverage/completeness limits, mappings, explicit non-mappings, join candidates and counterexamples, extraction rules, evaluation fixtures and authority constraints. Domain expertise needs cited rules, examples, exceptions, tests and version history—not only a large prompt. A source's schema can remain unchanged while its meaning or coverage changes.

4. **Use different automation for different jobs.** Research deterministic catalog/API/file collection, cheap candidate routing/classification, bounded browser navigation, deeper semantic reasoning, reusable adapter/mapping generation and selective row/document inference separately. Explicitly design structured tables/geospatial data, semi-structured pages/feeds and unstructured documents/scans as different acquisition/extraction paths where relevant. Record segmentation, OCR/layout errors and document context can affect downstream meaning; extracting a syntactically valid table is not semantic validation. Stable transformations can be executed repeatedly without re-deriving their meaning each run. Some text-heavy or changing sources may require recurring inference; the current spec's zero-recurring-model assumption must not preclude studying them. Compare both approaches against simpler baselines on correctness and total cost. Policy-constrained automatic promotion for proven families is a candidate, not a silently adopted human-review rule.

5. **Generalization must be tested along separate axes.** Another dataset on the same portal, a new portal in the same domain, a new jurisdiction with different legal semantics, a different format, and a genuinely new domain are distinct tests. Holding out entire sources/jurisdictions is necessary to distinguish generalization from tuning. The first implementation can be narrow while the design and acceptance program require these contrasting proofs. Source availability and rights remain actual prerequisites for live proof, not implied by a synthetic fixture.

6. **A graph is the logical product; storage is an empirical design choice.** Table format, catalog, ontology registry, graph representation, search index, query engine and operational transaction store solve different problems. A lakehouse does not infer business meaning or resolve identities. A graph DB does not make bad entity merges correct. Compare physical architectures using representative temporal, geospatial, relational and traversal queries; ingestion volume/latency; corrections; concurrent writes; operational burden; and total cost. Do not retain the old PostgreSQL-only topology as an unexamined constraint, or assume a distributed lakehouse is justified by ambition alone.

7. **Continuous correction is central architecture.** Schema drift, source deletion, late records, historical backfill, semantic reclassification, merge/split, changed evidence rights and ontology migration can each invalidate downstream facts, graph edges, indexes, exports and answers. Design affected-subgraph/dependency recomputation, explicit release/snapshot manifests, retry/recovery, stale states and retractions. A query must not silently combine incompatible ontology/mapping versions or read partly promoted results. Exact atomicity and freshness boundaries require design.

8. **Admin completeness is a feature acceptance condition.** Every supported backend capability needs a registered API operation and an appropriate admin interaction, plus visible state, scope, history/evidence, failures and permissions. This is more than a generic CRUD console or system-status page. Progressive disclosure can make the workbench navigable without omitting powers. Operations should express domain semantics: pause, replay, compare, approve, retract, split, remap, migrate and delete where supported. Correcting a fact need not erase its provenance; privileged inspection need not expose secrets or held data. Low-level emergency infrastructure may have external recovery tools, but no supported product capability may become permanently CLI-only by accident.

9. **The economic unit is maintained, correct knowledge.** Measure discovery and evaluation work, rejected candidates, browser hosting, model calls, transfer/storage, replay, corrections, human review, upkeep and query serving. Cheap inference alone does not establish viable discovery or ingestion. Useful units include cost per admitted and successfully maintained source, per verified semantic mapping, per accepted fact/link and per correct representative query. Measure missingness and unresolvable cases alongside precision; a system can appear precise by refusing nearly everything.

10. **Commercial relevance still bounds the engine.** Customer UI can wait; a finite set of economically meaningful questions cannot. Use research-supported example questions as architecture test workloads, without claiming a selected buyer or proven demand. Otherwise “every dataset” and “every query” become an untestable scope. Discovery prioritization should account for marginal information and linkage value, not just the number of portals or ingested rows.

## Complete administration — initial contract to expand

For each capability, the successor must record: stable capability ID; subsystem/object; inspection/query views; available commands and lifecycle states; API route/schema; actual admin route/component/interaction; roles and sensitive fields; concurrency/idempotency; history/lineage; progress/error/retry behavior; impact preview and reversal where meaningful; evidence/acceptance checks. CI can check registry coverage, but meaningful integration/browser tasks must establish that the controls actually work.

| Area | Required operational scope to design |
|---|---|
| Discovery | Seeds/authority maps, campaigns, source candidates, search/navigation traces, deduped catalog entries, schedules/budgets, start/pause/cancel, unknowns and failed discovery |
| Sources and catalog | Publishers, datasets/distributions/streams, versions, source groups, access/admission states, source native meaning, coverage, freshness, schema profiles, source history |
| Ontology and mappings | Entities/predicates/constraints, native-to-canonical mappings, unmapped fields, versions/diffs, semantic proposals, compatibility, test cases, promotion/migration/rollback |
| Acquisition and execution | Configured connectors/extractors, runs/checkpoints, scheduling/dependencies, quotas, retries/backpressure, raw manifests and permitted previews, parse/quarantine failures, replay/backfill |
| Identity and graph | Candidate generation and rejected matches, feature/evidence traces, match/abstain decisions, merge/split histories, typed cross-domain relationships, canonical entities and temporal neighborhoods |
| Data and queries | Browse source-native and canonical layers; source/model/cross-model search; joins, filters and geography; query result provenance, uncertainty, coverage, as-of/version state; permitted exports |
| AI/agent engineering | Versioned workflows/models/prompts/domain knowledge, allowed tools/input boundaries, traces and decisions, evaluation sets, failure taxonomies, baseline/challenger comparisons, cost/latency, promotion and rollback |
| Quality and correction | Drift/coverage alerts, known errors, correction propagation, dependency/impact views, inconsistent/stale projections, dataset/ontology migration progress and failed rebuild recovery |
| Platform operations | Job/resource health, configuration/version history, storage/index/catalog state, metering and budget controls, roles/audit, policy/retention/withdrawal status, recovery evidence |

The API is shared by the admin app and other authorized clients; it is not a promise to expose administrative mutation rights to every customer. API-first also does not mean the UI can be deferred until after the complex engine is built. Each engine increment needs its matching operational surface.

## Initial primary evidence: agent and evaluation thesis

All observations below are documentary only, accessed 2026-11-12T21:22:59Z. They do not establish Enargeia performance or source permissions.

- [TypeSafe's Jev introduction](https://typesafe.ai/blog/introducing-system-one-models-and-jev): verifies the identity behind the user's example and describes structured probabilistic outputs rather than free-text generation. Its headline comparisons are vendor evaluations with stated qualifications. Schema-valid output is not evidence that a semantic judgment is true. Architectural inference: bounded routing/navigation judgments deserve evaluation separately from open-ended source-semantic analysis. No prices, speedups or general reliability gains are adopted for Enargeia.
- [Browser Use's original Jev experiment README](https://github.com/browser-use/jev-ultrafast/blob/main/README.md): describes selecting from observed page actions/elements, with a separate text helper. It explicitly limits the repeated benchmark to one task/profile and requires independent outcome checking. The README now points to an integrated Browser Use mode; that successor was not evaluated here. Architectural inference: a promising bounded browsing primitive, not evidence of cheap robust crawling across heterogeneous institutions.
- [Schema Matching with Large Language Models: an Experimental Study](https://arxiv.org/abs/2407.11852): the abstract reports schema-name/description experiments, including sensitivity to both insufficient and excessive context. This supports testing evidence packaging and verification effort rather than assuming that more context or a larger model solves schema semantics. Full study methods/results were not reviewed in this initial pass; no quantitative performance claim is transferred.
- [MaDI-Bench v2](https://arxiv.org/abs/2606.30371v2): the abstract defines end-to-end integration across schema matching, normalization, blocking, entity matching and fusion and reports comparison of several pipeline approaches. Candidate methodological reference for joint evaluation, not a chosen benchmark or proof on our jurisdictions. No benchmark artifacts were downloaded or executed.
- `https://api.typesafe.ai/redoc` was opened but rendered only a JavaScript requirement. Do not rely on its unavailable body as API verification.

The “why now” thesis should therefore be stated as a testable opportunity: better and cheaper machine judgment may reduce previously dominant source-specific interpretation and maintenance costs. Its strongest application may be amortized semantic work plus selective recurring inference, rather than using a browser agent for all rows. The complete system still needs representative outcome-based evaluation and all-in economics. Historical impossibility and current profitability have not been established.

## Exact current-spec gap map

Bounded analysis by /root/engine_semantic_gap, GPT-6 Astra High. Scope: named strategy/main-spec sections, not a new audit of all linked artifacts. Existing source evidence and unchanged accepted assurance are reused.

| Topic | Existing contract | Concrete successor duty |
|---|---|---|
| Product/output authority | §22.1 factory output starts from a supported buyer job and maintained cases; §§5.2/17 center case/event projections | Independently useful canonical entities, relations, assertions and domain datasets; derived cases and relevance become downstream clients |
| Ontology lifecycle | §5.1 broad entity catalog, §8.1 only seven executable permit/licence predicates; §§6.3/17.1 explicit schema/catalog/interpreter successors | Versioned domain modules, predicates/constraints, partial mappings, cross-module relations, ownership, compatibility/deprecation/migrations and impact analysis |
| Discovery | §6.1 finite workflow/source cards; strategy§9 authority maps/playbooks | Recurring frontiers/campaigns, coverage goals, alias/mirror/migration handling, freshness, scheduling, stopping conditions and cost/quality measurement |
| Semantic intelligence | §8.1 literal/native mappings; §16.3 optional bounded assistance and zero recurring production model calls | First-class source understanding, versioned domain expertise, candidate mappings/joinability evidence, evaluation/promotion/abstention; compare runtime inference and compiled mappings |
| Resolution | §§8.2–8.4 substantive constraints/reversibility; initial automatic real-world merge disabled; §22.5 learned automation deferred | Select initial support per relation/domain, separate equality from association, test automation/abstention and affected-graph recomputation; no universal threshold or required automatic merge |
| General query/storage | §11.2 data namespace centers profiles/coverage/cases/events/evidence/exports; §§4/17 PostgreSQL plus objects | Canonical entity/assertion/relationship query, joins, temporal/geospatial/analytical and provenance contracts; workload-based physical architecture comparison |
| Administration | §14.1 five duty-oriented views; §4.2 attended administrative CLI operations | Exhaustive supported capability/API/UI inventory, including discovery/ontologies/AI engineering and data browsing, not just exception queues |
| Generality/evaluation | §§21–22 strong evaluation and synthetic permit/licence proof, mainly case/buyer framing | Engine and end-to-end query metrics, held-out source/jurisdiction/domain contrasts, actual generalization/cost evidence at applicable gates |

Preserve distinctions already designed in §§5/8: native observations versus assertions/entities, partial/approximate/unmapped semantics, multiple time roles, separate byte/record/transaction/entity/case/notification deduplication, pair versus cluster constraints, uncertainty and reversible decisions. Also preserve jobs/fencing/budgets, completeness/absence limits, replay and explicit transaction ownership. §21.1 already supports noncommercial quality evaluation; do not invent a requirement to wait for a paid customer to evaluate the engine.

## Candidate ontology horizon — for founder discussion

These are strategy-grounded families, not adopted launch scope, final class names or source permissions. The shared source/evidence/time/provenance/geography layer and derived commercial-event layer are separate from these domain modules.

| Family | Important distinction | Strategy anchors |
|---|---|---|
| Organizations and operating presence | Legal organization, brand, trade name and establishment episode; registry existence is not operation | §§11.1–11.2/14.7 |
| Places/property/spatial context | Site/address/unit/building/parcel/jurisdiction, roles and time; land-use modeling requires further design | §§9.2/11.5/14.8 |
| Development/planning/permits | Application, approval, permit/revision and inferred project are different | §§9.2/11.3/14.3 |
| Operating permissions/credentials | Licence terms, business-tax/registration, contractor credentials and covered activities are not interchangeable | §§9.2/14.4/14.6 |
| Reviews/inspections | Plan review, inspection visit/callback, finding and current condition differ | §14.5 |
| Public decisions/procurement | Agenda, recommendation, authorization, solicitation, award, contract and spending are distinct stages | §§9.2/14.10 |
| Institutions/capital projects | Institution/legal entity, campus/site and project phase; annual reporting is not real-time expansion | §§11.1/14.10 |
| Secured-financing filings | Initial filing/amendment/continuation/assignment/termination, parties/collateral; filing does not prove borrowing or distress | §14.9 |

Proposed proof structure: one coherent domain slice, a meaningfully contrasting source/jurisdiction in that domain, then a complementary domain with a useful supported relationship. The eventual proof selection must be grounded in actual source/industry research and available permissions. Do not choose convenient datasets merely to pass a demo or impose a fixed source count. Customer-facing packaging is not required to test joinability and query value.

## Primary data-plane evidence and candidate architectures

Bounded analysis by /root/engine_data_architecture, GPT-6 Astra High: ten official pages, documentary only; no dataset collection, authenticated resources, install or runtime experiment. Each architecture below is an inference, not a selected or measured result.

| Candidate | Arrangement | Discriminating workload and unresolved burden |
|---|---|---|
| A — transactional canonical store with object evidence | Native captures in objects; transactional registry/assertions/entities/relations/resolution and operational state; logical graph over typed tables | Point queries/bounded joins/corrections dominate; test history size, analytical contention, indexes/write amplification and rebuilds |
| B — lakehouse history, transactional control, serving projections | Object evidence; Iceberg or Delta for large normalized/assertion histories; control transactions; analytical SQL engine; appropriate interactive projections | Large histories, bulk recomputation and joins; design multi-store release/consistency, compaction, small files, delete propagation, projection lag and serving-copy cost |
| C — graph-oriented serving plus bulk analytical storage | RDF or property-graph canonical serving, object/lake analytics, transactional operational registry | Graph-pattern/path queries dominate; test temporal/provenance overhead, high-degree entities, corrections, graph rebuilds and analytical consistency |

All three must meet the same sophisticated logical semantics; candidate A is not permission to shrink the ontology, and candidates B/C are not proof of scale or better quality. RDF and property graphs remain distinct options. A technical table catalog is not the semantic discovery/source catalog; connect them explicitly.

| Primary reference | Bounded supported observation | What it does not establish |
|---|---|---|
| [Iceberg specification](https://iceberg.apache.org/spec/) | Table snapshots/evolution/row-change metadata; versions1–3 adopted and4 draft in inspected page; identifier fields do not enforce uniqueness | Entity correctness, semantic mapping or a full cross-store transaction |
| [Delta protocol](https://github.com/delta-io/delta/blob/master/PROTOCOL.md) | Transaction-log/reader-writer feature and change-data contracts | Compatibility of every proposed tool or semantic correction propagation |
| [Iceberg REST catalog](https://github.com/apache/iceberg/blob/main/open-api/rest-catalog-open-api.yaml) | Namespace/table lifecycle and commit interface | Institutional source catalog, source meaning or ontology registry |
| [Trino Iceberg connector](https://trino.io/docs/current/connector/iceberg.html) | Inspected documentation marks v3 experimental; table_changes cannot process snapshots with delete files | Generic end-to-end CDC/retraction support from a table-format label |
| [RDF concepts](https://www.w3.org/TR/rdf11-concepts/) | Triples/identifiers/named graphs; base model atemporal | Temporal/provenance semantics without explicit modeling |
| [Property-graph concepts](https://neo4j.com/docs/getting-started/appendix/graphdb-concepts/) | Labeled nodes, typed relationships and properties | Correct identities/relationships or a preferred engine |
| [PostgreSQL isolation](https://www.postgresql.org/docs/current/transaction-iso.html) | Operational transactions with isolation/retry responsibilities | Atomic commits with an independent lake/graph store |
| [SPARQL](https://www.w3.org/TR/sparql11-query/) | Graph-pattern queries, aggregates and paths; RDF may be exposed through middleware | A requirement for an RDF-native physical store |
| [PROV-O](https://www.w3.org/TR/prov-o/) | Standard provenance entities/activities/agents/derivation/revision/invalidation | Complete Enargeia assertion/release semantics; assertion invalidation is not business closure |
| [SHACL](https://www.w3.org/TR/shacl/) | Declared graph constraints and validation results | Semantic faithfulness of a mapping or truth of a match |

Version source schema/parser, semantic mapping, ontology, resolution rules/model and public representation separately. Publication needs a coherent identity plus relevant projection watermarks; storage snapshot time does not replace source time, valid time or system knowledge time. Join contracts require grain, authoritative/scoped keys, cardinality, temporal compatibility and uncertainty. Shared upstream lineage must not count as independent corroboration. Append-oriented history remains subject to retention and suppression, including files/snapshots/projections/caches/backups; preserve existing obligations instead of treating immutability as unlimited retention.

Before selecting a candidate, freeze representative queries and correction scenarios, workload envelopes, compatibility of exact readers/writers/catalog features, and complete operating costs. The present pass has not installed or benchmarked any candidate. It establishes which decisions need evidence and several concrete pitfalls, not a winner.

## Initial assessment completion and evidence limits

The founder intent is preserved verbatim and interpreted with a concrete gap map, complete-admin acceptance proposal, initial current primary evidence, candidate ontology horizon and three architecture candidates. This is deliberately not a claim to have completed deep architectural research or drafted the final successor. The next work is the bounded dependency-ordered program in ENGINE_REDESIGN.md, with informed founder decisions at the scope/operating constraints that materially affect design. All unchanged accepted research and contracts remain reusable.


## Independent interpretation review and verification — 2026-11-12T21:27:42Z

Fresh reviewer /root/engine_intent_review, GPT-6 Astra High, read the full founder statement original-first, then assessment/redesign/current interactive continuation and targeted strategy/spec joins. One grouped completeness finding: explicitly include heterogeneous extraction/segmentation/document/OCR duties with locators/uncertainty/evaluation in D2; explicitly include reuse-first identification and bounded documentary study of unresolved industry/domain questions in D1. Root applied both and checked the affected wording. No material intent misinterpretation, unauthorized architecture selection or missing admin/API principle was found. Ready to present as an initial intent/gap assessment only.

Review did not repeat accepted research, audit all companion artifacts, independently reverify external primary sources or run experiments. Future D1–D7 technical architecture, canonical successor and its substantive review remain unfinished. The two founder questions ER-01/ER-02 were sent in chat and remain unanswered at this record; recommendations are not decisions.

Exact-path verification confirmed reviewed v0.5 canonical SHA25668169e73abd47900c9c959d68fb55a87bed9a1807e831ba1b3a688f5352f8b0e and packet-index SHA25672ac6b395a77ec262cdbbc580ecd0b368f6470352f13fe5d83b289205a80383f unchanged. Checked new document readability/fence balance and recovery references. No implementation tests or full program/build validators were run for this ongoing interactive planning update; no runtime, source, standards-engine, human or commercial acceptance is asserted.
