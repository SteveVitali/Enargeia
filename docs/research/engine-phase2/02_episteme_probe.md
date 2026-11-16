# 02_episteme_probe — Episteme architectural and implementation probe

> Coordinator acceptance 2026-11-12T22:14:23Z: **accepted comparative research**, following the single grouped independent review [04_cross_project_review.md](04_cross_project_review.md). Author body below is preserved; its historical pending-review wording describes the frozen candidate. Reviewed SHA256 `98f67b7279a74c3fc575d1b8636204367cc1b0f249e04a5ac5aeaa945b8ad7fa`. Acceptance is scoped to documented/static comparative findings and explicit limits; no implementation, portability, live quality or source permission is certified. Current program: [phase2 ledger](../../planning/engine-phase2/research-ledger.md).

Stream: phase2 comparative research
Researched: 2026-11-12 UTC; exact close/hash time in A202-inputs.json
Author: /root/phase2_episteme_probe
Ledger rows covered: A202
Confidence overall: high on inspected bindings and version differences; medium on bounded reuse assessment; no current live-quality inference
Inputs: assigned A202 brief, full founder engine vision and phase2 amendment, META_PLAN, CONVENTIONS, exact local files recorded in A202-inputs.json
Allocated requirements: REQ-P2-EPI-0001..0020; proposals only

## Outcome and scope

Episteme is materially relevant engineering precedent, especially its acquisition control boundaries, versioned evidence, explicit identity distinctions, transactional change feed, evaluation governance, and administrative action framework. It is not an already demonstrated implementation of Enargeia's cross-domain semantic knowledge engine. The evidence favors selective contract/test reuse and evaluation of narrow portable components before considering service integration or product consolidation.

The active build matters: both ledgers identify **/Users/stevenvitali/Episteme-r2** as the build worktree. The older Episteme checkout's ledger stops at RS3.41 (next RS3.42); r2 reports RS3.93 completed and RS3.93a next. Initial HEADs were respectively **8d9f350682cbc214222e398b5d12c7f00dd7703d** and **8a2c4073a4e9b373301b5ead5088cd223c18d744**. At hash close (2026-11-12T21:58:00Z), r2 HEAD had advanced to **89646024db6b2faa63f3de38b0dbdefa97e9c940**. The separately compared ProcessorStages.scala, Server.scala and build-ledger hashes remained unchanged from earlier reads; no broader unchanged-tree claim is made. See input manifest for close observations. Neither HEAD certifies working-tree cleanliness, deployed commit, or runtime readiness. No git status was run.

Read-only exact-path probe of the two checkouts; no repository inventory, held crawl data/output or metadata, environment/secrets, model caches, live stores, fixture corpora, source payloads, startup, tests, install, network, deployment, or target-repository mutation. Inline synthetic examples in test source were inspected; their referenced fixture files were not opened. One missing guessed nested test BUILD path was reported to root; the explicitly named central test BUILD was used. The initially attempted whole r2 build-ledger read was truncated; only visible current/recent entries and subsequently selected exact rows are relied upon. This is not a whole-build audit.

**Evidence labels:** “implemented” means inspected source; “bound/mounted” means an inspected composition root supplies that implementation; “test present” means test source was inspected, not executed. Historical test or runtime results below remain documentary reports. No measured experiment or observed live operation occurred in this probe.

## Method and trace coverage

Paths below are relative to **/Users/stevenvitali/Episteme-r2/** unless explicitly prefixed with the older checkout. Every substantive inspected file and its actual SHA256 is in the companion manifest, including partial-read scope. Hashes are full-file hashes, not claims that every line was substantively reviewed. The trees are active and this was not an atomic snapshot.

| Trace | Producer → mechanism → durable/consumer seam | Concrete test or contract inspected | Evidence limit |
|---|---|---|---|
| T1 Acquisition/refresh | PipelineMain crawler → HubScheduler due hubs/frontier → CrawlSession permission/politeness/fenced fetch → capture → processor registration | CrawlSessionSpec synthetic replay tests for lease/egress refusal, robots ordering and token refusal | No requests sent; capture handoff partly follows inspected call sites/documented port behavior, not a crash-recovery run |
| T2 Versions/change | ProcessorStages.version → VersionStage/VersionLedger.mongo → expected-version write plus embedding pending/backfill/change append in one Mongo transaction | DocumentChangeSpec emission/exactly-one/version/materiality tests; VersionedFactStoreContracts history/as-of/dedup/refusal | Contract/unit tests present; replica-set atomicity not executed |
| T3 Identity/graph | ProcessorStages.scope → EntityStage → EntityResolver → repository/mentions edge adapter; separate retry slot | ProcessorLinkerSpec default deferral/configured-endpoint refusal; versioned storage contract | Actual default linker absent and KB input empty; successful identity quality not established |
| T4 Document lineage/event | ProcessorStages.dedup + cluster → DedupStage ladder/review → EventClusterer mutual kNN, leases and derivative-rights adapter | ProcessorClusterSpec registration/date-rule/source-wiring assertions | Source scan/date tests are not clustering-quality or distributed-race evidence |
| T5 Government records | PipelineMain optional gov lane → GovConnectorCrawl → GovConnectorWrite → GovDocumentMapping → VersionLedger | GovConnectorWriteSpec native-key/dry-run/refusal tests on declared stand-ins | Lane off by default; no fixture payloads read; government Documents do not enter downstream extraction/index/cluster |
| T6 Administration | Server composes source/queue/jobs/quality/etc. → AdminRouter + TwoPhase ports → route catalog + shared ActionFlow UI | TwoPhase producer/consumer contract; dated D-RS3.93-1 describes fixture verification and unperformed staging duty | Not every backend feature/screen complete; no browser or backend test run |

The older checkout is anchored independently by its PipelineMain, ProcessorStages, Server and VersionLedger source. Its EntityResolver, ObjectType and DocumentChangeSpec are byte-identical to the inspected r2 copies. This establishes continuity and meaningful differences without pretending the two worktrees are separate products.

## Findings

### F1 — Current runtime source corrects stale onboarding guidance
Claim: r2 has registered dedup and clustering workers that both checkouts' identical architecture/status guides still describe as missing.
Status: VERIFIED
Observation type: directly inspected implementation; documented statement
Evidence: docs/architecture.md “Crawler and processor” and docs/status.md “Corpus pipeline” say dedup and cluster are unregistered. Older Episteme ProcessorStages.scala:55-62 contains extract/version/scope/retry/embed/index only. r2 ProcessorStages.scala:92-100 includes DedupStage.Stage and ClusterStage.Stage; landed composes dedup and cluster workers, whose concrete bodies were read. Both build ledgers' CURRENT STATE/buildWorktree and initial HEADs establish the version distinction.
Retrieved: 2026-11-12 UTC; manifest records exact hash timestamp.
Limitations / counterevidence: registration is not production traversal. PipelineMain still performs startup/launch checks; dependency configuration matters. The identical documentation remains useful for constraints but is stale on this point.
Implication for the spec: every reuse judgment must pin actual checkout and decisive composition, not treat “current status” prose as authoritative runtime evidence.
Outline delta: CONFIRMS OL-P2-015; CORRECTS the initial “dedup/cluster absent” hypothesis.

### F2 — Acquisition is a substantial controlled pipeline, not just an HTTP scraper
Claim: the bound crawler separates scheduled source refresh, request permission/control, transport, capture and processor work with explicit refusal behavior.
Status: VERIFIED
Observation type: directly inspected implementation
Evidence: PipelineMain.boot binds HubScheduler through CrawlSession; HubScheduler.tick/poll reconciles Source hubs, dispatches due work, feeds sightings through Frontier and updates cadence under a lease fence. CrawlSession.scala:311-374 checks control/permissions, licensed-feed admission and rights cycle, then polite transport, fenced fetch log and CaptureWriter. PoliteTransport checks robots and host/platform/global token admission; GatedTransport refuses lost lease/closed egress. CrawlSessionSpec:80-140 asserts refused requests never reach its synthetic replay transport and checks robots/token ordering.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: observed inputs are admitted publisher Source/hub records; this does not prove broad discovery of arbitrary commercial datasets or semantic classification. CrawlSession transport tests do not prove capture finalization resilience, operational throughput, budget sufficiency or permission for any Enargeia source.
Implication for the spec: candidate reusable control contracts include request lineage, per-source scheduling, fenced work, typed refusal and capture-before-processing. Adapt source/dataset granularity and non-HTTP acquisition separately.
Outline delta: CONFIRMS OL-P2-004/009; EXTENDS OL-P2-005/012.

### F3 — Government connectors are a real countercase, with a sharply limited downstream seam
Claim: r2 includes a bound optional structured government-record lane, but its current canonical write produces metadata Documents outside the normal extraction/index/clustering path.
Status: VERIFIED
Observation type: directly inspected implementation
Evidence: PipelineMain.boot invokes GovConnectorCrawl.bound with the federal-court catalog. GovConnectorCrawl exposes GOVCONNECTOR_LANE, off by default, configured connector/feed sets, quota/backoff, durable watermark/resume bindings and explicit CourtListener exclusion. GovConnectorWrite.scala:20-35 explicitly writes no crawl-document state or stage item. GovDocumentMapping.map/body uses connector-specific self-link/title fields, provider publication date and pinned Source rights; extraction is skipped, bodyRef absent, readerVisible false. GovConnectorWriteSpec tests natural-key identity independent of retitled self links, court placement and typed mapping refusal; it explicitly identifies replay fixtures as stand-ins.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: code beyond news HTML is real, so “news only” would understate overlap. The seven-connector catalog described in BUILD is not seven proven live connectors; lane activation/GATE-G17, exclusions and separate authority feeds matter. No provider calls or integration tests were run.
Implication for the spec: reuse connector-native identity, admission-before-mutation and at-least-once watermark contracts. Do not mistake deterministic metadata mapping to Document for schema discovery, cross-source domain ontology alignment, or end-to-end canonical graph integration.
Outline delta: EXTENDS OL-P2-005/006; CONFIRMS OL-P2-015.

### F4 — Canonical version/edge storage is directly relevant; its ontology and query assumptions are specific
Claim: r2 implements versioned canonical objects and typed edges with temporal reads and transactional writes, but the inspected canonical schema is a closed news-intelligence catalog rather than an extensible commercial dataset ontology.
Status: VERIFIED
Observation type: directly inspected implementation
Evidence: ObjectType.scala defines 24 closed object types, including Source, Document, Entity, Event, Claim, Evidence, StoryState and Author; unknown object types fail decoding. EdgeType.scala distinguishes extracted/resolved/inferred/generated links and includes revision, dedup, mentions, support, contradiction, merge/split and holds_office relations. MongoVersionedFactStore has object collections and canonical_edges, unique logical-id/version and open-version indexes, valid/recorded as-of predicates, adjacency reads, writeIn expected-version checks, admission-before-mutation and transactional close/insert. VersionedFactStoreContracts checks v1/v2 history, as-of boundaries, idempotent same-hash rewrite and refused writes persisting nothing.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: schema richness is not empirical correctness. No generic federated query or analytical performance was verified. Current storage is Mongo adjacency/version storage plus vector retrieval, not evidence that Enargeia should choose Mongo, a graph database, or a lakehouse. Contract tests use controlled records and do not prove arbitrary ontology migration.
Implication for the spec: strongly reuse logical identity/version/edge/provenance invariants and transactional acceptance cases; evaluate physical storage against Enargeia's own joins, temporal corrections and bulk-query workloads. Domain object catalog requires redesign, not renaming.
Outline delta: CONFIRMS OL-P2-001/008/009; EXTENDS OL-P2-010.

### F5 — Document revisions, duplicate lineage, event clustering and entity identity are distinct mechanisms
Claim: Episteme's code makes useful distinctions that Enargeia must preserve rather than collapsing all of them into “dedup.”
Status: VERIFIED
Observation type: directly inspected implementation
Evidence: VersionStage distinguishes Unchanged, AlreadyMinted, Redriven, Superseded and rights Killed outcomes. DedupStage explicitly treats same-URL changes as revisions of one document; cross-document candidate ladder uses payload digest, body hash, SimHash and MinHash, with recorded decisions/review and tombstone exclusion. EventClusterer.scala:67-155 uses mutual nearest neighbors bounded by language/time and configured thresholds; ProcessorStages supplies corpus stores, NeighbourhoodLeases and derivative-rights checks. EntityResolver instead interprets mentions, metonyms, Wikidata KB references, temporal office-holder bindings and speaker spans.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: text overlap is not identity of a permit, parcel, company or commercial event. The event-cluster defaults (k40, 0.80, 72h) and news publication-time heuristic are domain parameters, not transferable truths. ProcessorClusterSpec itself records an undated-classification false positive for a carried genuine day-precision date.
Implication for the spec: separate record identity, content revisions, copied observations, domain entity linkage, and event association; each needs its own evidence, reversibility and evaluation.
Outline delta: CONFIRMS OL-P2-008; EXTENDS OL-P2-006/009.

### F6 — Entity resolution remains a library plus explicit runtime deferral
Claim: the inspected default r2 processor does not have a working bound entity-linker service or populated EntityKnowledge input.
Status: VERIFIED
Observation type: directly inspected implementation; documented outstanding obligation
Evidence: ProcessorStages.Wiring defaults linker=None and knowledge=EntityKnowledge.empty; default reads ENTITY_LINKER_URL but supplies no HTTP linker. linkerRefusal refuses a set endpoint when linker is absent. scope passes these exact inputs into EntityStage. EntityStage.recording defaults to alwaysDeferring, and its separate retry slot parks unconfigured linking without consuming attempts; the main document can proceed. ProcessorLinkerSpec asserts those behaviors. DEFERRALS.md row DEF-I4-2 remains OPEN and names transport/container/runtime/real ReFinED validation obligations. EntityResolver.interpret returns newOrUpdatedEntities=Nil and sameAsEdges=Nil in its current implementation.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: canonical entity repositories, sidecar contracts and authority-feed mechanisms exist; missing bound knowledge is not absence of all KB engineering. Successful injected library behavior and reported sidecar offline tests do not establish operational linkage quality.
Implication for the spec: adopt explicit unresolved/deferred state and independent retry without inventing links; do not import claims of solved cross-jurisdiction entity resolution. An actual bounded labeled proof remains necessary.
Outline delta: CONFIRMS OL-P2-007/008; CORRECTS any “entity library implies operating resolver” assumption.

### F7 — Versioned change and refresh contracts are strong, but re-embedding and full maintenance are unfinished
Claim: a normal Document mint can atomically publish its change feed with the version, while several current maintenance actions remain named or exposed without a finished execution path.
Status: VERIFIED
Observation type: directly inspected implementation; documented outstanding obligation
Evidence: VersionLedger.mongo.mint invokes writeIn, span backfill, embedding-pending, published_by edge and DocumentChange append in one Mongo transaction. SourceWriter similarly specifies version/audit atomicity and expected-version conflict. DocumentChangeSpec emits only publisher/rights origins, suppresses reprocess/operator changes and tests one entry per minted version. JobRegistry names reembed but omits it from Bodies; reconcile/compaction are explicitly reserved. D-RS3.92a-1 retains pre-build check/evaluation writer and refused alias switch; D-RS3.94-orch-1 retains stage wiring duty.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: global change-sequence counter contention is explicitly acknowledged in VersionLedger; no scale benchmark was run. Mongo transaction does not make external capture/vector updates atomic. Excluding operator/reprocess from one news change feed may be inappropriate for Enargeia's correction/recomputation audit and customer materiality semantics.
Implication for the spec: reuse atomic fact/change publication and expected-version guards, while designing explicit idempotent external materialization/recovery and independently defined audit, materiality and customer feeds.
Outline delta: EXTENDS OL-P2-009/010; CONFIRMS OL-P2-015.

### F8 — Administrative mechanisms are unusually relevant but complete capability coverage is not yet achieved
Claim: r2 mounts substantial source/pipeline/quality/embedding/transfer administration and a reusable action framework, while some screens and dependency-backed actions remain incomplete.
Status: VERIFIED
Observation type: directly inspected implementation; documented outstanding obligation
Evidence: Server.scala:925-1231 composes queue/source routes, jobs, migration, quality, embedding, import/export, status, inspection, ingestion and site access into AdminRouter.stage. AdminRouter models read/write/create effects, declared action keys and direct/preview/apply phases. TwoPhase requires server-side scope and transactional run; shared UI ActionFlow sends preview id/diff hash, handles expiry/reasons/typed target/grace and shows disabled reasons. frontend/src/admin/routes.ts still lacks loaders for discovery/channels, refetch, coverage and review/scope. D-RS3.92-5 records an absent Atlas role grant causing A45 failure despite Testcontainers coverage; D-RS3.93-1 retains staging import verification at RS3.105/GATE-G11.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: no exhaustive route-to-capability coverage proof or live browser/API pass. UI controls do not authorize backend writes. Server Lens and Ask still use empty lookups; Ask uses deterministic template/checker/no-op log. Corrections reads use an in-memory empty ledger. News/Studio wider service readiness was not audited.
Implication for the spec: action metadata, explicit disabled/refused states, shared preview/apply contracts and audit history are high-value candidates for Enargeia's admin-first product. Require capability coverage and real dependency evidence, not only route/screen counts.
Outline delta: CONFIRMS OL-P2-011; EXTENDS OL-P2-019.

### F9 — Evaluation governance transfers more safely than claimed model quality or economics
Claim: the inspected project distinguishes fixtures, diagnostic/provisional results and ratifiable evidence, and records substantial unresolved empirical duties.
Status: VERIFIED
Observation type: directly inspected implementation; documented statement/operator build report
Evidence: RegressionGateRunner pins golden-set versions, consumes reserve authorization, records failures and treats llm_diagnostic corpus evidence as non-gate-passing. eval/README calls original extraction/retrieval/clustering labels llm_only/provisional. SUBSTRATE-VALIDATION-BS0.md:107-160 reports failed extraction metrics, degenerate recall@50, no live retrieval p95, underpowered clustering and only provisional ranking success; these are historical report claims, not remeasurements. DEF-040c-HUMAN-ADJUDICATION remains OPEN. ModelGateway source supports typed request contracts, per-provider retries/fallback and provenance/usage seams; ModelGatewaySpec uses a scripted fake provider. Its accounting reservation is explicitly non-blocking and default no-op, so it is not itself a hard spending limiter.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: historical baseline failure is not evidence that today's changed extractor has the same numerical performance; no current benchmark suite or current deployment was measured. Conversely, many later fixture passes do not retire the explicit human-label/live obligations. Historical projected dollar estimates are not Enargeia costs.
Implication for the spec: reuse evidence classes, pinned evaluations, failed-access audit and diagnostic separation. Define actual representative held-out semantic/identity/refresh tests and all-in human/compute cost observations before promoting autonomy or making economic claims.
Outline delta: CONFIRMS OL-P2-007/012; EXTENDS OL-P2-003.

## Component/reuse matrix and integration seams

| Mechanism | Evidence maturity here | Reuse class | Enargeia adoption cost / incompatible assumption |
|---|---|---|---|
| Leased crawler, scheduler, typed transport refusal | Implemented and bound; replay tests present | Contracts/tests; possible portable code after dependency review | Scala/Cats/Mongo/GCS coupling; publisher-hub granularity; source-specific permission policy cannot be inherited |
| Government connector native identity, quota/watermarks | Implemented optional bound lane; stand-in tests | Concepts/contracts; narrow connector code candidate | Specific US provider fields and catalog/rights defaults; no generic mapping; no downstream stage items |
| Canonical temporal envelope, edge admission, expected-version write | Implemented Mongo store; contracts present | Strong contract/test reuse; code candidate if storage chosen independently | Closed 24-object news model; Mongo transaction/index semantics; bulk analytics and ontology migrations unproved |
| Atomic fact/change feed | Bound VersionLedger implementation; emission tests | Contract/test, optional service boundary later | Global counter contention; news-specific emission/materiality; external index recovery remains |
| Text duplicate lineage and event grouping | Bound r2 stages; date/wiring tests present | Algorithm/evaluation patterns | Text-copy/event grouping differs from commercial identity; thresholds/windows/language assumptions must change |
| Entity resolver and KB temporal identity | Library + retry binding; default real linker absent | Useful unresolved-state contract; limited algorithm concepts | Wikidata/office/speaker focus; no proved domain entity accuracy or active semantic mapping engine |
| Model gateway | Library and fake-provider test source | Typed schema/provenance/retry contracts, code candidate | Gateway is not semantic expert knowledge or an autonomous discovery agent; accounting is not spend gating |
| Eval registry/runner | Implementation, reported fixtures and historical results | Strong evaluation-contract reuse | News labels/metrics are not Enargeia datasets; current human evidence still owed |
| Admin action catalog/preview/apply/undo/freshness | Many mounted services and UI routes; incomplete dependencies | Strong interaction/API contract reuse; UI kit code candidate | Full backend/UI coverage absent; role/storage/infrastructure assumptions require adaptation |
| Existing Episteme deployment as shared service | No current deployed proof in this probe | **Not ready to recommend** | Need versioned API, capacity, tenancy, permissions, reliability and actual deployed bindings |
| Full product/repository consolidation | No matching end-to-end workload demonstrated | **Not justified now** | Shared primitives do not eliminate distinct news/discourse versus heterogeneous commercial semantics |

No material was copied into either project. README/CONTRIBUTING explicitly say no repository-wide license; this probe grants no reuse/distribution license. Maintainer authority, private-project terms and dependency/content terms must be resolved at an actual code-import decision, not inferred from local access or public visibility.

## Alternatives, strongest countercase, and recommendation

**Selective shared contracts first** is the present recommendation. Distinct end products can share acquisition control, provenance, temporal identity and administrative/evaluation machinery without sharing a domain ontology or deployment. Avoid both “start everything again” and “Episteme already solves it.”

The strongest case for greater consolidation is substantive: this is not a thin news UI. r2 contains canonical graph storage, reversible/history-aware writes, declared source/rights knowledge, structured government connectors, durable pipeline controls and a large operator interface. Building parallel versions of all these could duplicate substantial engineering and operational maintenance. The strongest case against immediate consolidation is equally concrete: defaults still defer entity linking; arbitrary source-schema interpretation is not demonstrated; the closed news model and document processing path are domain-specific; government metadata bypasses downstream graph processing; maintenance/admin live duties remain open. A shared service could inherit a large unfinished migration and integration burden.

Evidence that would change the recommendation: a small frozen, authorized cross-domain trial showing the same versioned component can ingest both a news-like document and a contrasting structured commercial record, preserve native semantic/identity uncertainty, correct/retract derived links, and expose complete administrative history at measured cost. Compare reuse against an independently specified adapter with the same workload. Measure integration effort and failure recovery, not only output accuracy. No such trial was authorized or run here.

## Smallest meaningful validation duties

| Duty | Proposed owner / earliest point | Evidence required | Claim blocked |
|---|---|---|---|
| Pin a safe component/version boundary | A204/D201 architect before code choice | Exact allowlisted file/dependency/API compatibility review, reuse rights and actual stable build identity | Portable code or shared-service recommendation |
| Canonical transaction/external-recovery trial | D201/D202 after architecture shortlist and separately authorized isolated runtime | Same contract suite on disposable store; concurrent changes, retry, crash between fact/index update, correction and tombstone | End-to-end durable maintenance / throughput |
| Contrasting semantic proof | B201/C202/F201, source access only at real gate | Versioned allowed samples, explicit native meaning and target mapping, abstention, human reference labels, cross-source identity errors | Generalization and autonomy promotion |
| Complete admin capability proof | E201/F201 | Capability→API→UI→history/error/control trace, missing binding/grant case, stale preview and recovery in composed isolated runtime | Founder “every backend capability laid bare” claim |
| Real quality/cost accounting | F201 after evaluation/input authorization | Held-out human adjudication, extraction/linkage/refresh metrics, human minutes, repair cost, model/provider/hosting costs | Quality/economics and shared deployment worth |

These duties are proposals to the coordinator, not new authorization, source grants or unilateral observation-register edits.

## Open questions

1. Which Enargeia runtime/language/storage choice, if any, makes code reuse cheaper than reimplementing a small shared contract? D201 must decide from workload evidence.
2. Should Episteme become a downstream news client of a shared acquisition/knowledge substrate, remain independent, or only share libraries? A204 needs the other probes and a concrete compatibility comparison.
3. Which exact missing semantic ability is most economically valuable to prove first across the eight-family horizon? Existing government metadata mapping is a useful comparator, not a selected first jurisdiction or family.
4. How much source-specific semantic knowledge and data-model migration can the initial human-work/money envelope afford? ER-03 remains a genuine dependency for final tradeoffs.
5. No project-wide current live-quality or production-readiness conclusion is supported by this read-only probe.

## Spec requirements emitted

All are **proposed**, not ratified; original requirement applicability/deduplication is coordinator-owned. Unused REQ-P2-EPI-0007..0020 remain reserved.

| ID | Proposal | Support | Acceptance layer / dependency |
|---|---|---|---|
| REQ-P2-EPI-0001 | Track capability state separately as designed, implemented, bound, fixture-tested, runtime-verified and quality-demonstrated, pinned to exact source/version. | F1/F6/F8/F9 | Static capability map plus composed-runtime evidence; E201/F201 |
| REQ-P2-EPI-0002 | Distinguish source/native-record identity, content revision, duplicate evidence, domain entity identity and event association with separate reversible decisions and metrics. | F3/F5 | Contract scenarios + labeled domain evaluations; B201/D202 |
| REQ-P2-EPI-0003 | Commit canonical version and its required change/audit publication atomically, with explicit idempotent recovery for external materializations. | F4/F7 | Transaction/concurrency/crash tests; D201 physical choice |
| REQ-P2-EPI-0004 | Unconfigured/failed semantic or entity stages produce inspectable deferred/abstained state and bounded independent retry, never fabricated joins or success. | F6 | Failure/retry contracts and admin paths; C202/E201 |
| REQ-P2-EPI-0005 | Every supported capability must have an admin inspection/control/history/error path; declared routes, disabled controls and incomplete bindings must be explicit. | F8 | Capability coverage plus real composed workflow tests; E201/F201 |
| REQ-P2-EPI-0006 | Promotion evidence must pin data/model/mapping versions and label provenance; synthetic/LLM-only diagnostics and projected costs cannot establish live quality or economics. | F9 | Evaluation protocol and actual observation gates; F201 |

## Acceptance-check results

- Actual checkout/build difference established: **met**, with stale-document contradiction explicitly corrected.
- At least three concrete code/test/contract traces: **met** (six bounded traces, including direct old/current anchors).
- Designed/implemented/bound/test/runtime/quality separated: **met**; no new runtime/test pass claimed.
- Exact evidence/hash inputs: **met** in A202-inputs.json, partial scope and active-tree limits explicit.
- Transfer/non-transfer, strongest countercase, integration seams and smallest meaningful validations: **met**.
- Source/held/action boundaries and scratch-only authorship: **met**.
- Independent substantive acceptance: **pending A204 grouped review**; author does not mark unit accepted or edit canonical/shared state.

## Freeze check

At 2026-11-12T21:58:42Z, the existing 74 exact input paths were rehashed; 0 differed from the recorded hash capture. HEADs: Episteme 8d9f350682cbc214222e398b5d12c7f00dd7703d; Episteme-r2 89646024db6b2faa63f3de38b0dbdefa97e9c940. See manifest freeze_check for any drift. This checks only those files over that interval, not working-tree cleanliness or a whole-repository snapshot.
