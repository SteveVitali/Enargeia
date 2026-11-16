# G1 — Technology and deployment options

> **Coordinator acceptance — 2026-11-11T09:35:04.762852+00:00: G1 complete at research scope.** One full independent review and grouped R1/R2 affected recheck passed; source-retention repair disclosed. Original3Q/2D/3criteria,25A2/41trace/6AC/9OBS/RC and29prior proposed layers retained. Current primary options/pins, bounded synthetic benchmark and full conditional cash/work scenarios; no stack adoption, source-use, deployment or commercial proof. Zero new requirement IDs. Reviewed author hash `f1dd1ec25993739ef7f742d0ecf8c492f15423030ecd4a22ebc20ee55dc17a63`; installed identity/accounting in execution-state.

Stream: Software and operations  
Researched: 2026-11-11 UTC  
Author: `/root/g1_stack_author`  
Ledger rows covered: G1  
Confidence overall: **medium** — current primary documentation, exact selected top-level licences and bounded local experiments support the comparison; deployed capacity, founder familiarity, source/output admission and actual operating economics remain unknown.  
Inputs: [original brief](../planning/briefs/G1.md), [finite scope and original obligations](G1_artifacts/P01_scope.json), meta-plan §§4/7/8/10, strategy §§18/20/22, accepted Q3/E4 and F1–F6, original B1/B3/E2 requirements, A2/OBS/RC originals.  
Allocated requirements: REQ-TECH-0001–0099; **zero emitted**.  
Decision status: recommendation for J3/Q4 and O5, **not adopted implementation or procurement authority**. Root alone accepts this research unit.

The recommended starting point is **Python 3.14.10, Django 5.2.19 LTS, PostgreSQL 18.6, Psycopg 3.3.8 and Gunicorn 27.0.0**, with server-rendered screens, a direct deterministic source adapter, bounded scheduled jobs, private object storage and one repository. Separate permissions and job states are needed; separate microservices, a graph engine, RDF, a generic rules engine and a recurring inference loop are not justified by the selected task. Render managed hosting plus R2 storage is the leading **conditional deployment option**, subject to supported database/runtime versions, region, processor terms and restore controls being verified by G3/G5 before adoption. This is not a claim that a Render 18.6 deployment was obtained or tested.

The initial planning case is **USD 525.72/month**, including research/build tools, acquisition and operating allowances; a three-source expansion case is **USD 1,325.12/month**. First paid month is **USD 1,044.05–3,044.05** when estimated one-off review/setup work is paid. These are explicit scenarios, not invoices or a promise to remain within a cap. Render/R2 source pages display dollar prices without a complete denomination/region declaration in the retained evidence; treating those figures as USD is a disclosed model assumption pending provider verification. Source fees and rights are also unresolved, not observed free commercial use.

## Scope, evidence and method

### F1 — The workload is native permit-reference synchronization, with surviving source and commercial gates

Claim: The accepted task supports a small transactional application and exact source-native retrieval; it does not require general real-world entity resolution or spatial enrichment.  
Status: VERIFIED for the accepted scope; PARTIALLY VERIFIED for the eventual operating workload.  
Observation type: documented statement and directly inspected accepted contracts.  
Evidence: [E4 Q3 clauses](E4_initial_wedge_scope_decision.md), [F2 §§2–6](../design/F2_source-contracts-and-reproducible-acquisition.md), [F3](../design/F3_typed-identities-and-temporal-model.md), [F4 §4](../design/F4_normalization-and-resolution-contracts.md), [F5](../design/F5_cases-events-materiality-and-delivery-meaning.md), [F6 §§3–7](../design/F6_provenance-policy-propagation-and-suppression.md).  
Retrieved: local accepted-input inspection during 2026-11-11 G1 preparation and authoring; no new native source retrieval.  
Limitations / counterevidence: Existing counts and bounded profiles do not prove a complete repeatable sweep, current source permission, production volume or demand.  
Implication for the spec: Select for exact identifiers, history, coherent corrections, current policy, private references and bounded self-service access.  
Outline delta: CORRECTS §§18/20/22 inherited stack breadth; CONFIRMS OL-A2-0150/0151/0265 and Q3 primacy.

Q3 selects Toronto construction-workflow software vendors maintaining their own permit references: baseline/change pull API with opaque resumable cursors, JSON/CSV, private watchlists, an exception console and flat monthly subscription with bounded usage. Signup, authentication, payment/cancellation and necessary account/security/billing/correction notices remain initial responsibilities. Deferred content digests and webhooks do not remove service notices. Polls, empty responses, retries and corrections do not become extra charges. Cardiff R01 remains a fallback; Toronto D2a J3 remains a buyer countercase. This unit changes neither market selection nor the deep alternative-market duties.

The accepted source evidence reports 199,151 active rows and 450,088 cleared 2017+ rows in the inspected resource frames. Those are native rows, not unique real-world projects, daily changes or customers. PERMIT_NUM and REVISION_NUM remain opaque strings; resource/revision members can coexist. Mutable pagination has no established atomic source snapshot. The 155,623,064-byte historical CSV observation included only a bounded 1,500-record projection, not a verified complete historical ingestion. The selected 25 fields and 32-field dictionary do not admit builder/contact/address narrative for new purposes. No new data was collected for G1.

Current F1 U01–U06 source/output, recurring collection, private import, notice, processor and field gates survive. F2 completeness dimensions, F3 temporal/identity distinctions, F4 native-only fallback, F5 accepted-versus-published state and F6 current-use barriers are constraints, not optional features to cut from a low-cost stack.

External research used the prospective `G1-B1-TECH-01` source-family assessment in [source evidence](G1_artifacts/P01_source_evidence.json). Captures are current official documentation, releases, licences and pricing, with actual URLs, recorded action clocks and their timestamp-kind limits, faithful minimal selections and explicit failed attempts. D42/D43 were logged after context recovery; their exact request instants are unknown and their unread truncated outputs support no factual conclusion. Search snippets were navigation, not sole evidence. Author intake closed at **2026-11-11T09:10:04.165873Z**, after **67 acts: 9 queries and 58 document attempts**. Reviewer contributed 11 acts: 1 query and 10 documents, recorded in [independent review](G1_P01_review.md). Combined 78 acts/10 queries/68 documents remain within the shared envelope. No later acquisition is implied by local inspection. No native business requests, inference calls, installs, accounts, agreements, payments, outreach or publication occurred. Tool wire bytes are unknown; measured direct-GET bytes and retained-text size are separately recorded. Actual readers, processing locations and independent backups remain unknown.

## Options and pinned recommendation

### F2 — A supported Python web stack is a maintainability choice, not a speed winner

Claim: A single supported Django application offers a credible minimal integration path for the selected data, account and operator tasks; Node and SQLite remain meaningful alternatives.  
Status: PARTIALLY VERIFIED — versions, advertised interfaces and licences checked; relative development/operating effort is a design judgment.  
Observation type: documented statement, directly inspected manifests/licences and measured experiment.  
Evidence: D06/D11/D17/D30/D35/D44–D50/D52/D57 in [source evidence](G1_artifacts/P01_source_evidence.json); F4 experiment below.  
Retrieved: 2026-11-11, exact per-document timestamps in the evidence artifact.  
Limitations / counterevidence: Founder language familiarity is not established. Node won the local parse/group task. No Django, PostgreSQL, Gunicorn or Psycopg deployment was run here.  
Implication for the spec: Prefer the small integrated stack provisionally; reverse for material founder expertise or measured task-specific operating benefit.  
Outline delta: EXTENDS OL-A2-0265/0150/0151; rejects an inherited Python/API/frontend split as sufficient rationale.

| Component | Recommended documentary pin / licence | Why this scope; remaining condition |
|---|---|---|
| Python | **3.14.10**, PSF v2 plus retained historical/third-party notices; exact tag licence D47 | Latest inspected 3.14 micro; Django 5.2 explicitly supports 3.14. Python 3.15.2 is newer and locally present, but not supported by Django 5.2's inspected compatibility table. |
| Web/application/UI | **Django 5.2.19 LTS**, BSD-3-Clause; exact tag D46 | Authentication, administration, forms/templates/ORM as the integrated candidate. Default customer UI uses templates and ordinary browser JS/CSS; operator admin can support bounded internal review, not substitute for H journey design. LTS extended support through April 2028; newer 6.1.3 ends extended support December 2027. |
| Database | **PostgreSQL 18.6**, PostgreSQL License | Current inspected stable 18 micro, five-year major support through November 2030. Transactional history, relational constraints and concurrent web/job roles justify selection. 19 RC1 is not a production pin. Provider minor/major availability is unverified. |
| Driver | **Psycopg 3.3.8**, LGPLv3 licence file at exact tag | Current release supports the chosen Python line. Retain notices and review modification/distribution/relinking obligations. Binary bundles and their libpq/OpenSSL licences were not audited; select the final packaging and transitive lock in G3/G5/G7. |
| HTTP process | **Gunicorn 27.0.0**, MIT at exact tag | Official release November 10, 2026 includes stricter HTTP parsing fixes. Requires Python ≥3.12. Default WSGI process is enough; optional fast/gevent/ASGI extras are not selected. New breaking parser behavior needs staged proxy/request tests. |
| Jobs | Same Python/application package, bounded scheduled entry points, database job/lease/outbox records | No extra runtime or broker initially. Scheduling is not fencing, idempotence, cancellation or transaction design; G2/G4 must provide these. |
| Evidence/export storage | Private object interface; **R2 Standard** as price/hosting candidate, provider service unversioned | Keep permitted objects, manifests, exports and separately protected current control-state artifacts. Raw access is not public. Gateway checks current policy/tenant authority on downloads. |
| Deployment | **Render paid web + paid PG + two bounded cron tasks**, service unversioned | Conditional hosting candidate, not a tested version pin. G5 must resolve region, available patched PG18/runtime, exact service privileges, backup/restore, deployment rollback and provider changes. |
| Payment/service mail/monitoring | Buy commodity capabilities; Stripe payment + Billing is priced, mail/monitoring providers remain unselected | Flat subscription, no overage billing. Provider event verification, local entitlements, reconciliation, account recovery and notices remain application contracts. No SaaS integration or account was activated. |

Current pin evidence: [Python downloads](https://www.python.org/downloads/), [Django releases](https://www.djangoproject.com/download/), [stable Django compatibility](https://docs.djangoproject.com/en/5.2/faq/install/), [PostgreSQL version policy](https://www.postgresql.org/support/versioning/), [Psycopg releases](https://www.psycopg.org/psycopg3/docs/news.html), [Gunicorn release](https://gunicorn.org/2026-news/) and [installation requirements](https://gunicorn.org/install/). The exact-tag licence URLs and blob hashes are D46/D47/D49/D50. These are top-level pins, not a completed distributable lockfile/SBOM. Transitive packages, OS image, architecture and provider patch control need fresh exact inventory before build/release; an unversioned hosted service cannot truthfully receive a frozen software pin here.

| Meaningful alternative | Same selected job | Strongest case | Cost/maintenance weakness; reversal condition |
|---|---|---|---|
| **Python/Django + SQLite 3.54.1 on one host** | Exact keys/history, API/UI, serialized jobs | Fewer database services; SQLite explicitly supports many low/medium traffic websites. Local relational benchmark is small and fast. | Web/jobs must share safe local storage and coordinate writers; single-host recovery/patching belongs to founder. Adopt if measured concurrency is small and a simple single-host failure model plus tested backup meets Q4 priorities. |
| **Node 26.13.0 LTS + relational store** | JSON parsing, bounded API/UI, worker code | Current LTS; local parse/group materially faster, one JS language if founder has real expertise. | Auth/admin/migration/template choices still need an integrated framework selection, licence pins and tests; no such complete stack was implemented. Reverse Python if founder maintenance advantage or end-to-end performance justifies those integration costs. |
| **Indexed JSON documents in SQL** | Preserve source payload with indexed native keys | Flexible payload evolution and exact family retrieval; competent indexed comparator, not full scans. | Benchmark used more bytes and more query work than typed rows; still needs typed invariants. Keep native permitted payload separately; use JSON for bounded extension fields, not as a reason to lose constraints. |
| **JSONL + hash index / immutable exports** | Small snapshot/reference lookup | Fastest warm exact lookup in this experiment; very simple offline customer baseline and evidence interchange. | In-memory index/build cost; durable concurrent mutation, per-tenant state, current suppression and coherent outbox remain additional systems. Suitable artifact/cache; can be whole product only if Q3 is deliberately reduced to static delivery. |
| **Managed PG on DigitalOcean** | Same transactional application | Published single-node database starts at source-$15/month. A real alternative to Render's source-$19 DB line. | Single node is not HA. Current new Standard plans cannot add standby/read replicas; Advanced starts source-$130/node, so two-node HA starts at least source-$260 before storage/app. Do not recycle an obsolete source-$60 HA estimate. |
| **Self-managed small VPS** | App, SQLite or PG and scheduler together | Planning compute envelope USD12–24/month, **estimate, not a checked current SKU**; potential cash saving. | OS/DB patching, credential separation, monitoring and restore add work/incident exposure. A 2–4 hour/month extra estimate at USD75/hour can exceed managed cash savings. No HA promised. |
| **Separate queue/orchestrator, graph/RDF store, SPA frontend** | Can support the task | Useful when measured independent workloads, traversals, long-running workflows or rich interactions demand them. | Extra deployments, upgrade paths and contracts without established selected-task value. No Kafka/Kubernetes/Celery/Temporal/Redis/Neo4j/React procurement or framework pin is proposed. Revisit on a concrete failing representative task, not anticipated breadth alone. |

[SQLite's stated fit](https://www.sqlite.org/whentouse.html) supports the strongest small alternative; its [current release](https://www.sqlite.org/changes.html) is 3.54.1, distinct from local 3.53.1. [DigitalOcean's actual database pricing](https://docs.digitalocean.com/products/databases/postgresql/details/pricing/) includes the October 15/November 30, 2026 Standard-plan transition; account-specific availability was not inspected. Node's [26.13.0 release](https://nodejs.org/uk/blog/release/v26.13.0) is documentary LTS evidence, not proof of founder familiarity.

## Storage, jobs, UI and deployment fit

### F3 — Relational transactions and permissioned roles fit the contracts, but do not implement them automatically

Claim: Typed relational records plus private objects can represent the selected identity/history/lineage model without a separate graph, while explicit application and deployment controls remain necessary.  
Status: PARTIALLY VERIFIED.  
Observation type: documented statement, measured small semantic experiment and proposed design.  
Evidence: accepted F1–F6; D26/D27/D29/D36/D37/D51/D53/D58; experiment below.  
Retrieved: 2026-11-11, per-source timestamps and frozen experiment records.  
Limitations / counterevidence: No multi-process PG race, deployed RLS, full schema, source fetch, current-control recovery or cloud restore was executed.  
Implication for the spec: G2 owns precise constraints and transactions; G3–G5 own isolation, jobs and operational proof.  
Outline delta: EXTENDS OL-A2-0001/0047/0152/0161/0206/0240 without adopting the old PostGIS/graph proposal.

A proposed minimal storage split is: admitted object bytes addressed by content identity, distinct immutable observation/manifests even when bytes repeat, typed source-native occurrences and assertion versions, explicit identity/known/publication histories, current publication heads/change order, lineage edges, policy decisions/barriers, tenant-private references, jobs/outbox and local subscription/usage state. Relationships can be ordinary foreign keys and edge tables. Policy code evaluates accepted F1/F6 decisions; it need not be a generic policy language. Versioned deterministic functions/configuration implement selected mapping and materiality; they need not be a general inference/rules engine. JSON/CSV are exchange and replay projections, not authoritative substitutes for source qualifiers, missingness or clocks. Partition analytical exports only when scan/replay volume justifies them; no Parquet analytics service is required at launch.

| Responsibility and interface | Proposed storage/runtime/state | Failure/security/resource consequence | Design owner and later acceptance placement |
|---|---|---|---|
| Fetch and native parsing: F2 NativeObservation/NativeCell/AcceptedBatch/CoverageRecord | Same package under fetch role; private objects + relational manifests; planned → staging → accepted/quarantined | Exact approved source route; byte/time caps; no shared web credentials; preserve failed partitions and observation identity. Mutable sweep cannot imply deletion. | F2/G4 source/worker contract; G3 egress/parser threat model; G5 staged and authorized live source runs after admission. |
| Typed assertions, native members and temporal queries: F3/F4 contracts | Typed relational keys/versions; preserve resource/epoch, revision and unknown valid extent | No last-row-wins family collapse, inferred project/site merge or reconstruction of erased history. | G2 constraints/index/query/wire contracts; I2 full actual-code fixtures then staging/live proof. |
| Coherent identity/case/event correction: F5 operation bridge | Transaction validates complete expected heads/current policy/lease and commits affected versions + outbox coherently | Rollback or stale-head conflict leaves no partial public effect; prepared IDs have null publication time and stay out of cursor. Accepted knowledge and actual publication remain different. | G2 transaction/concurrency owner; G4 retry/fence; G5/I4 crash/replay tests on selected PG version. |
| Policy suppression and downloads: F6 release/cleanup contracts | Current barrier checked at each page/download; private revocable download gateway, bounded cleanup work | Stop release immediately, then enumerate/recompute/delete as permitted. Direct expiring object URL is insufficient. Current policy state must survive/reconcile before restoring old data. | G3 authorization and G5 recovery/control-state design; F6 exact dependency/tombstone basis; I4 revoke-during-download and old-backup tests. |
| Tenant-private watchlist and exception console | Django application, tenant-qualified records; customer screens distinct from staff admin | No private reference becomes shared identity evidence. Bounded review queues, explicit no-match/ambiguous/stale/restricted states; no hidden bespoke research. | G3 tenancy/accounts; H3–H5 accessible journeys; G6 measured review/support burden. |
| Pull API/cursor and JSON/CSV | Bounded projections, publication high-water plus current gate; asynchronous export only when necessary | Stable cursor does not bypass later suppression; retries/corrections remain idempotent and separately accounted. No unrestricted SQL/traversal. | G2 API/errors/quotas/versioning; H4 developer journey; I2/I4 mounted behavior. |
| Signup/payment/cancellation and required notices | Django account/entitlement data; commodity payment and mail providers; local outbox/reconciliation | Signed/verified provider events; duplicate reconciliation must not duplicate charge; ordinary quota cannot suppress necessary admitted corrections. Email delivery is not human receipt. | G3 accounts/G2 entitlements; H2/H4 journeys; G4 notices; I4 sandbox then separately authorized actual provider proof. |
| Backup, migration and incident operation | Managed PG PITR plus permitted portable logical/object backups and independently current control state | Restore quarantined before serve; no resurrection of suppressed data. Separate backup existence from tested recovery. No copied raw body beyond its retention basis. | G5 runbooks/objectives/migrations; G7 release boundary; I4 actual composed recovery; O6 assigns build owner. |

The [PG RLS documentation](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) states default deny when enabled without a policy, but superusers/BYPASSRLS bypass it and table owners normally bypass unless forced; some whole-table operations are outside row policies. Therefore non-owner API roles, deliberately scoped migration/fetch roles, tenant-context reset across pooled connections and adversarial cross-tenant tests are acceptance needs. These are not established by the small SQLite tenant-qualified query.

[Render cron](https://render.com/docs/cronjobs) has no persistent disk, permits only one active run of a cron service, can cancel/delay runs and has a 12-hour limit. Those properties make a shared-file SQLite web/cron arrangement awkward on this provider, but do not prove PG is faster. Database leases and expected-head fences are still needed across jobs/manual triggers/deploys. Avoid an always-on worker until actual schedules/exports exceed bounded job fit.

[Render paid PG backups](https://render.com/docs/postgresql-backups) advertise a seven-day PITR window on Pro, three days on Hobby, a new isolated database for recovery and seven-day logical-export retention. PITR cannot select the latest ten minutes. This is provider behavior, not an adopted recovery objective or evidence that F6 current control state survives. Proposed control records must have a separately protected, permitted current copy outside the restored backup's history; G5 must resolve trust, ordering, credentials, retention and failure behavior. A missing/untrusted current state means fail closed. No second always-on control database is silently assumed in the cost case.

## Bounded executable comparison

### F4 — The local experiment supports simple representations and exposes real countercases

Claim: For the declared synthetic native-history task, all three competent representations preserve identical outputs; the flat in-memory index is fastest for warm lookup and Node is faster for parse/group, while typed SQL is smaller than indexed JSON SQL.  
Status: VERIFIED for the bounded experiment only.  
Observation type: measured experiment.  
Evidence: [frozen method, all runs/failures/raw counters](G1_artifacts/P01_analysis.json), [reproducible research script](G1_artifacts/P01_benchmark.py).  
Retrieved: method frozen 2026-11-11T09:00:45.362562Z before outcomes; exact run times and instrumentation amendment in analysis.  
Limitations / counterevidence: Synthetic data, single local machine, controlled tasks, no production identity labels, OS caches uncontrolled, different recommended Python/SQLite/PG versions, no live provider/network measurement.  
Implication for the spec: Prefer relational invariants and integrated maintenance for reasons other than fastest parsing/lookup; retain flat-file and Node countercases.  
Outline delta: EXTENDS OL-A2-0001/0047/0265; CONFIRMS OL-A2-0474/0475 prohibition on borrowed accuracy.

Frozen frame: 10,000 and 100,000 **history-version rows**, respectively 1,000 and 10,000 families; each family has two resource/revision members with five known versions each. Seed 20261111; 1,000 exact-family queries include 10% misses and select knowledge snapshot 3. Each successful pass returns 1,800 member records, exactly equal as complete tuples/JSON to independent generator-arithmetic reference results. The flat comparator parses JSONL once and builds a family hash index; both SQL candidates index the same keys. There is no deliberately incompetent full-scan baseline. Setup/storage, first pass and five warm repetitions are separate. SQL setup starts with already generated Python rows, whereas flat setup includes parsing JSONL; setup figures therefore are not a common end-to-end import comparison. The separate parser task does use identical JSONL inputs. Timed lookups assume an already-authorized synthetic frame and exclude actual policy/auth service costs. “First pass” is not cold-disk latency.

Local environment was existing **Python 3.15.2 / SQLite 3.53.1 / Node 26.13.0 on Darwin**. SQLite uses WAL and synchronous FULL. A 1,000-row update followed by rollback is a bounded write-work diagnostic, not durable commit/transaction throughput. SQL query plans show indexed family lookup. Parser tasks run fresh processes over identical input and check row/family/count-sum invariants; parser timing includes grouping, not full source validation.

Final instrumented run results (seconds; five-pass medians):

| Versions | Representation | Setup | First 1,000 lookups | Warm 1,000 lookups | Persisted bytes after checkpoint |
|---:|---|---:|---:|---:|---:|
| 10,000 | Typed relational SQLite | 0.01678 | 0.01356 | 0.01289 | 1,310,720 |
| 10,000 | Indexed JSON SQLite | 0.03914 | 0.01650 | 0.01661 | 2,924,544 |
| 10,000 | JSONL + resident hash index | 0.01489 | 0.00268 | 0.00195 | 2,185,036, excluding resident index |
| 100,000 | Typed relational SQLite | 0.17865 | 0.01615 | 0.01551 | 13,094,912 |
| 100,000 | Indexed JSON SQLite | 0.42175 | 0.02026 | 0.01960 | 30,744,576 |
| 100,000 | JSONL + resident hash index | 0.22502 | 0.00401 | 0.00205 | 21,950,323, excluding resident index |

| Versions | Python parse/group median / process wall | Node parse/group median / process wall |
|---:|---:|---:|
| 10,000 | 0.01553 / 0.03098 s | 0.00638 / 0.03167 s |
| 100,000 | 0.15544 / 0.17159 s | 0.05818 / 0.08396 s |

The stronger flat and Node results are reasons to revisit if this product becomes dominated by repeated static lookup or CPU parsing. They do not measure concurrent mutable web/tenant/history/publication behavior. SQL typed rows used about 43% of indexed JSON SQL bytes at 100,000 versions; that ratio does not predict a PostgreSQL production database with different indexes, tuple overhead or retained lineage.

Ten small synthetic assertions passed: rollback head/outbox coherence, unpublished preparation invisibility, duplicate-operation rejection, tenant-qualified read, all native members, known-snapshot preservation, unknown valid time, current deny over historical query, resource-reuse occurrence separation and geometry-role separation. They demonstrate expressibility and counterexample handling at this tiny research level; several are deliberately elementary. They are not full F1–F6 contract tests, database RLS tests, actual geometry operations or evidence that any of the 29 requirements passed a native acceptance layer.

All failures and successful runs are retained. First attempt failed at the Node ES-module/CommonJS import boundary (0.40543 s); the import was corrected. First successful run took 3.81850 s. Its 65,790,258-byte counter was sampled after close/checkpoint, so **its transient peak remains unknown**. A justified instrumentation repair preserved that whole run, then repeated the same frozen tasks once. Final run took 3.27852 s and sampled **83,693,874 bytes** across named fixture, both database files, WAL/SHM and parser at commit-before-checkpoint, rollback and final boundaries, below 100 MiB. Within-phase/unnamed SQLite temporary-file peaks were not continuously monitored and are unknown. Final aggregate parent-process RSS high-water was 292,241,408 bytes; it is not a per-variant allocation comparison. Total benchmark execution was about **7.503 seconds**, below 600 seconds. Exact generated paths were removed, with final-run cleanup entries retained; no source data or software installations were used.

Replay command, when separately authorized within a fresh bounded research run: `/Users/stevenvitali/.local/bin/python3 docs/research/G1_artifacts/P01_benchmark.py`, from the repository. It refuses an existing task temp directory and writes the analysis result; preserve current results before a new run. Do not treat this as a product implementation or deployed load test. No additional run is needed for this dossier.

## Existing foundations and extension burden

### F5 — Reuse commodity capabilities now; retain specialist foundations as examined conditional options

Claim: Actual zavod/FollowTheMoney interfaces are relevant design references, but adopting their generalized pipeline would add unproved temporal/policy adaptation for this narrow native task; linkage and spatial tools require a different admitted task and evidence.  
Status: PARTIALLY VERIFIED — current interfaces/manifests/licences documented, worked compatibility judgments explicit; integrations/accuracy untested.  
Observation type: directly inspected implementation manifests, documented statements and synthetic contract reasoning.  
Evidence: D09/D12–D16/D19–D22/D24/D48; reviewer R-D01–D10; accepted F3/F4/F6.  
Retrieved: 2026-11-11; exact source timestamps in both evidence artifacts.  
Limitations / counterevidence: Mature framework helpers may save substantial work once multiple difficult source adapters exist. No installed zavod/FtM/Splink/libpostal/PostGIS benchmark or licensed geometry quote was obtained.  
Implication for the spec: Use the accepted direct native adapter behind portable contracts; do not rebuild a generalized ingestion/resolution platform. Reopen actual integration comparison before selecting such a framework or extension.  
Outline delta: EXTENDS OL-A2-0016/0415/0417/0418; preserves empirical remainder of 0070/0092/0474/0475.

| Foundation actually examined | Version / rights evidence | Fit and disposition |
|---|---|---|
| **zavod** | Public manifest 0.8.0, Python ≥3.12, blob `2bea572d22514dc890d0f9de48dd5009754c6f29`; MIT declared in manifest/repository. Main-branch documentary pin, not a release execution. | Provides crawling/processing conventions, helpers, FtM export, SQLite or PostgreSQL statement storage, review/state machinery. Native dependencies include pyicu/plyvel and substantial surrounding ecosystem. **Reference, do not integrate initially.** Actual installed comparison with the direct adapter is required if later multi-source benefit would select it. |
| **FollowTheMoney** | Manifest 4.11.3, Python ≥3.11, blob `f6272cd82930cf3132be0dfdc755a6e1ddd775c1`; MIT stated by publisher/manifest; exact release dependency audit not completed. | Typed schema/entity/property statements, provenance and canonical identity are relevant. Default model comes from financial-crime/document-forensics work, not a ready permit temporal model. Custom YAML can extend it. **Use concepts and compare again for interoperable exports; do not make it canonical storage now.** |
| **Splink** | Actual v5.0.0 tag manifest, blob `fe63530388d65e6732d4ae8e72210cd40b8e27dd`, Python ≥3.10,<4; MIT declared; DuckDB/PyArrow/sqlglot mandatory dependencies. | Concrete probabilistic linkage candidate. Exact native keys require no probabilistic score. **Deferred**, with F4/I1 target labels, blocking/pair/cluster/calibration and cost tests before adoption. Published billion-row claims are not Toronto quality/performance evidence. |
| **libpostal** | Latest published release returned v1.1 (2018-05-09); exact tag MIT licence. Current master README documents C parsing/normalization, bindings and multi-GB models. Moving documentation is not pinned-v1.1 execution. | Address parser/normalizer, not a complete geocoder. Native build/model footprint and separate model/data rights matter. **Deferred** until admitted address fields and geographic target tests justify it; no address-derived merge selected. |
| **PostGIS** | Official 3.7.0 release 2026-10-30; PG14–19, GEOS ≥3.10, PROJ ≥6.1, libgmp; GPLv2 software, separately licensed docs. Provider support unverified. | Geography distances are metres/default spheroid; geometry uses CRS units and matching SRID. Useful for an admitted spatial task, not required for permit string keys. **Deferred extension**, not mandatory installed dependency. Ordinary querying does not by itself require application GPL per publisher; actual distributed image/dependencies still need review. |
| **Django, SQL/object storage, payment, mail, logs** | Selected direct pins above; hosted service terms separate | **Reuse/buy** commodity behavior. Build source-specific semantics, policy composition, exact transactions and bounded customer journeys. A bought auth/payment/database service does not supply those semantics automatically. |
| **Licensed parcel/geocoder/identity data** | No new supplier dataset/quote/rights agreement examined | **Not selected**. Property ID or proximity cannot establish tenant/operator identity. Retain an explicit quote + allowed-output + held-out benefit comparison if Q3 changes; zero initial licence use is not a finding that all enrichment is free or unnecessary forever. |
| **General RDF/graph/policy/rules framework, LLM matching** | No selected dependency | No selected-task benefit established; **not selected**. Preserve stable typed interchange and rule/model-version seams without introducing an engine solely because logical contracts use nodes/edges or policies. |

Actual foundation sources: [zavod installation](https://zavod.opensanctions.org/install/), [database architecture](https://zavod.opensanctions.org/database/), [FollowTheMoney statements](https://followthemoney.tech/docs/statements/), [FtM model documentation](https://followthemoney.tech/), [Splink 5 release](https://moj-analytical-services.github.io/splink/blog/2026/09/28/splink-500-released.html) and [exact manifest](https://github.com/moj-analytical-services/splink/blob/v5.0.0/pyproject.toml). Spatial/address evidence and links are faithfully retained in the [reviewer's source supplement](G1_P01_review.md).

The decisive worked fit comparison uses synthetic records, not new source evidence:

| Scenario | Direct typed relational representation | Actual FtM/zavod concepts and adaptation burden |
|---|---|---|
| One permit family has active revision 00 and cleared revision 01 | Two source/resource/epoch-qualified occurrences; family retrieval returns both; no implicit real-world merge | FtM entity/property statements can carry source provenance, but entity/canonical mapping must be explicitly chosen not to collapse these native members. Custom administrative-record schema/profile required. |
| K1 observes “Issued”; K2 corrects a source date; actual valid extent remains unknown | Preserve immutable observation/assertion versions and separate known/source-valid/publication clocks; as-known K1 remains explainable subject to current policy | FtM `first_seen`/`last_seen` describe pipeline discovery of a value. They are not automatically source-valid, first-publication, accepted-knowledge or as-delivered clocks. Extra versions/clock records and query rules are necessary. |
| K3 changes identity interpretation; correction is staged but not published | Version decisions and expected heads; coherent affected changes; publication clock null until actual publication, which is distinct from semantic acceptance commit; same claim ID versus distinct successors explicit | FtM `canonical_id` aggregation preserves property origin but is not evidence of F3/F5 coherent merge reversal, history, public binding or outbox semantics. An adapter must demonstrate these rather than equating canonical aggregation with accepted correction. |
| A point or parcel polygon becomes available later | Separate geometry assertion, role, CRS, precision and valid extent; proximity is a relation candidate only | FtM address/entity properties do not establish this spatial meaning. PostGIS can compute distance in documented units; neither it nor libpostal proves tenant/site/operator identity. Admitted features, geometry tests and labelled relation constraints remain prerequisites. |
| U01 permission is withdrawn at K4, including historical download | Immediate current-use barrier across old/new pages and gateway; bounded lineage cleanup; independently current restore controls | A FtM dataset/origin field identifies provenance but is not a use-specific policy evaluator or F6 revocation/backup mechanism. Need explicit dependencies, current gates and permitted retention; no historical timestamp bypass. |
| Customer A uploads a private reference; B uses same public permit | Private tenant mapping, no shared evidence contamination | Shared entity resolution must not absorb private references as globally authoritative statements. Tenant boundary and private-use policy require separate integration. |

The executable benchmark checks representative member/time/rollback/private/current-deny/geometry-role constraints for the direct representation only. The table is a documentary compatibility assessment of actual framework fields, **not a claim that an installed FtM adapter failed or passed**. The direct option is narrow source code, not a competing generalized framework; this is why not installing the rejected frameworks does not evade an implementation comparison needed for their adoption. If J2 finds repeated schema/ETL reuse valuable, compare pinned real zavod/FtM installation against the competent direct adapter on identical admitted/synthetic cases, including correction and policy failure paths, elapsed integration effort, dependencies and maintenance.

Software and data rights stay separate. No OpenSanctions dataset was imported or newly licensed; an MIT software label grants no commercial dataset/output permission. No borrowed address models, parcel data or sample records were treated as redistributable. Annual buy/build comparison must include supplier licence + usage + integration + compliance + dependence versus implementation + maintenance + rights + error correction + operations + founder opportunity cost. For this selected native task, avoidable specialist integration/ongoing work is the key reason to defer, not an invented supplier price or assumed target accuracy.

## Full cash and founder-work scenarios

### F6 — The hundreds-per-month preference is plausible for the conditional initial case, but not a universal budget

Claim: A transparent initial cost case lands in the hundreds; expansion, higher research usage, source fees, recovery/HA and paid-month setup can exceed that preference substantially.  
Status: PARTIALLY VERIFIED — source units/prices documented; quantities, currency/provider applicability and work are assumptions.  
Observation type: documented statement and explicit arithmetic model, not observed spending.  
Evidence: D03/D04/D28/D29/D41/D51/D53/D54/D56; [machine-readable costs](G1_artifacts/P01_analysis.json).  
Retrieved: 2026-11-11; exact-topic official OpenAI search S01 preceded actual pricing-page reads D03/D04.  
Limitations / counterevidence: No account/billing/usage inventory; no actual source licence quote, production volume, cloud invoice, conversion or paid-customer evidence.  
Implication for the spec: G6 must instrument actual source/product/company work and cash; Q4 decides consequential tradeoffs, not a fabricated hard cap.  
Outline delta: EXTENDS OL-A2-0186/0194/0195/0418 and AC-A2-04.

**Scenario frame.** Initial: one admitted Toronto source family, one million retained history versions, 10 tenants each hypothetically paying USD50/month, 100,000 API requests/month, 20 GB database, 100 GB permitted objects/backups, 100 GB application egress, two bounded cron tasks and an illustrative daily collection schedule. Expansion: three independently admitted sources, five million versions, 50 hypothetical tenants at the same price, one million API requests/month, 100 GB database, 500 GB objects/backups, 500 GB egress, dedicated worker plus scheduled tasks. These sizes/schedules are planning assumptions; neither represents a source/customer forecast, retention authorization or deployed-capacity result. Initial volume exceeds the local experiment; extrapolated throughput is not claimed.

All figures below are **USD/month modeling assumptions**. Source-$ provider figures are treated as USD provisionally; no exchange conversion or Canadian residency is assumed because Toronto data is selected. Region/data transfer/processor terms and invoice currency need G3/G5 verification. “Estimate” means no current selected vendor quote. Free-tier deductions are not needed for viability.

| Cost, allocated once | Initial | Expansion | Basis |
|---|---:|---:|---|
| Workspace, company | 25.00 | 25.00 | Render Pro source-$25/month |
| Web, product | 25.00 | 85.00 | 1 CPU/2 GB versus 2 CPU/4 GB service prices |
| Dedicated worker, source | 0.00 | 25.00 | Initial scheduled tasks only; expansion 1 CPU/2 GB |
| Database compute, product | 19.00 | 55.00 | Paid PG 1 GB versus 4 GB; no HA included |
| Database storage, product | 6.00 | 30.00 | 20/100 GB × source-$0.30/GB/month |
| Scheduled jobs, source | 4.00 | 15.00 | Allowance; ≥source-$1/job/month and per-second compute; initial ≤35 aggregate compute hours assumed |
| Private objects and backups, source | 7.80 | 37.20 | R2 Standard gross before free tier: GB×.015 + million A×4.50 + million B×.36; initial100GB/1mA/5mB, expansion500GB/5mA/20mB |
| Gateway/application egress, product | 11.25 | 71.25 | (100/500 GB − Pro25 GB included) × source-$0.15/GB; R2 free direct egress does not eliminate application gateway charges |
| Restore/control-store allowance, product | 5.00 | 15.00 | Estimate for temporary restore compute and separately protected current-control storage; no permanent second DB |
| Monitoring/logs, product | 15.00 | 30.00 | Estimate; bounded/minimized logs, alerting and retention |
| Service mail, product | 15.00 | 30.00 | Estimate; necessary account/security/billing/correction notices |
| Domain, company | 1.67 | 1.67 | Estimated USD20/year normalized; actual payment month below |
| Source licence, source | 0.00* | 100.00* | Explicit initial zero-invoice assumption; expansion placeholder. Actual rights/fees unknown, not free-use evidence |
| Customer acquisition, company | 100.00 | 300.00 | Assumed experiment cash; no outreach, CAC or buyer conversion observed |
| Research/build subscription, company | 200.00 | 200.00 | Official Pro200 price scenario; actual account/tier/use unknown |
| Extra research API, company | 0.00 | 50.00 | Optional planning allowance, separate from subscription; no production inference |
| Payments + recurring billing, product | 21.00 | 105.00 | Assumed US domestic cards: 2.9% + USD.30/charge plus .7% Billing; 10/50 × USD50 |
| Tax/FX reserve, company | 20.00 | 50.00 | Estimate; tax jurisdiction, currency and invoices unresolved |
| Contingency, company | 50.00 | 100.00 | Additional planning reserve, not observed provider usage |
| **Recurring normalized total** | **525.72** | **1,325.12** | Arithmetic retained in analysis; display rounding only |

*The source line is conditional. If exact intended use needs fees or cannot be admitted, replace the assumption or stop the affected capability; never count an unknown as an observed zero. A missing licence may block use rather than merely add cost.

Current official price sources: [Render](https://render.com/pricing), [R2](https://developers.cloudflare.com/r2/pricing/), [Stripe](https://stripe.com/pricing), [ChatGPT pricing](https://learn.chatgpt.com/docs/pricing.md), [OpenAI API pricing](https://developers.openai.com/api/docs/pricing.md). Render paid workspace and compute are separate charges. R2 Standard free allowances exist, but the model conservatively prices gross use; Standard avoids the infrequent-access minimum-retention/retrieval assumptions. Stripe prices here assume a US merchant/domestic cards; documented international and FX increments can add 1.5% and 1%, respectively. Toronto customers therefore make domestic-only processing an optimistic base, not a universal fee claim. Disputes/refunds/tax collection and actual cross-border mix need separate G6 treatment; reserves are not evidence those costs are covered.

Allocation checks: initial source **11.80**, product **117.25**, company **396.67**; expansion source **177.20**, product **421.25**, company **726.67**. These sum to the total and do not multiply a shared subscription/workspace/domain once per source or product. “Cost per event” is not calculable: event yield/usefulness and retained contribution are unobserved. The assumed initial USD500 and expansion USD2,500 gross monthly billings are scenario inputs, not a demand forecast or profit claim; founder work is still excluded from cash.

**Paid-month and work.** Replace the normalized domain USD1.67 with a USD20 annual payment, and add an estimated USD500–2,500 one-off source/output/processor-rights, accounting/payment setup and security/release review allowance. Initial paid month becomes **USD1,044.05–3,044.05**. Unused reserves are not expenses already incurred; professional-service scope/prices remain unknown. Hardware, incorporation, insurance, extra legal work or hired development are not assumed purchased; if required, G6 adds their real quotes/paid months before total-budget reliance.

Founder noncash planning envelope: **120–240 hours** initial build/integration after authorization; **20–40 hours/month** initial operation and **40–80 hours/month** at expansion, plus a possible **8–20-hour incident week**. These include source drift and quality review, corrections, customer/account support, dependency/security/rights checks, recovery exercises and administration. At an illustrative USD75/hour, that is USD9,000–18,000 initial work, USD1,500–3,000/month initial and USD3,000–6,000/month expansion; do not add it to cash unless paid labor is hired. No mature ten-hour operating claim is proved. Unknown founder skill could materially raise both build and recurring work.

**Sensitivity and reversals.**

- Pro100 rather than Pro200 reduces the scenario by USD100; Pro500 adds USD300. Plus20 is documented but its adequacy for the actual workload is unknown. An already-paid subscription affects marginal cash differently from total company allocation; record the actual invoice once. Included subscription capacity is not API credit.
- Optional 20 million uncached input + 2 million output short-context API tokens would cost USD60 with gpt-6.1-sol, USD300 with gpt-6-astra, USD30 with gpt-6.1-terra or USD3 with gpt-6-luna at inspected standard rates. These are alternative arithmetic examples, not equal-quality task estimates, a model-routing decision or a prediction of this research session's spend. Cached/batch/long-context/tool charges differ. Product recurring inference remains **zero selected calls**, not “AI is free.”
- Add USD250/month source fees and USD300 heavier build tools: initial becomes **USD1,075.72**. At 500 GB rather than100 GB application egress, add USD60. Tenfold API requests may force compute/DB upgrades; cost cannot be inferred from the tiny local lookup test.
- Removing the USD100 acquisition experiment or choosing a smaller tool plan reduces cash but changes validation capacity. It does not make demand or workload proved. A single-host SQLite option might save roughly USD40–70 of modeled managed infrastructure, an estimate sensitive to backup/monitoring/OS work.
- HA and recovery are consequential: DigitalOcean's documented Advanced two-node floor alone is source-$260/month before app/storage; it can be rational above preference if an adopted recovery objective requires it. Render HA price/eligibility was not verified and is not silently included.
- For three-source expansion, assess new source work/rights and useful incremental coverage separately from reused code. No presumed “factory” economy or multiplied revenue offsets the USD1,325.12 case. G6/I3 require real work, support, overlap and retained-contribution records.

## Acceptance, ownership and original duties

### F7 — This completes a research comparison, not the downstream contract or evidence gates

Claim: G1 supplies its original two deliverables and answers its three questions with bounded evidence and explicit remaining conditions; acceptance of this document passes no source, implementation, field or commercial gate.  
Status: PARTIALLY VERIFIED pending independent review and coordinator acceptance.  
Observation type: documentary scope/trace audit.  
Evidence: [original brief](../planning/briefs/G1.md), [analysis routes](G1_artifacts/P01_analysis.json), original25 A2/41 trace/6 AC/9 OBS/29 requirements, [RC1–4](../planning/PRE_FIX_CONSOLIDATION.md#explicit-remaining-consolidation-duties).  
Retrieved: 2026-11-11 local original-input inspection.  
Limitations / counterevidence: Recommendation and all empirical/implementation legs remain conditional.  
Implication for the spec: Carry exact remaining duties into G2–G7/J2/J3/O1–O6 without substituting this dossier for them.  
Outline delta: CONFIRMS original compound duties and corrects any inference that documentary completion means runtime or market readiness.

| Original G1 criterion | Evidence and present result |
|---|---|
| Which runtime/store/jobs/UI fits sources, familiarity and maintenance? | F1–F4 compares meaningful minimal alternatives, actual native shape and bounded results; proposed pins and seams supplied. Familiarity unknown is a Q4 sensitivity, not invented preference. |
| Which foundations reuse/buy/reject, under which licences? | F2/F5 compares actual manifests/interfaces/licences, worked temporal/spatial/policy cases, commodity purchase boundaries and specialist deferral gates. |
| Initial and expansion architecture cost? | F6 plus executable arithmetic covers cash categories, unknowns, paid months, work valuation and above-preference cases. Provider currency/region/version conditions remain explicit. |
| Options and bounded benchmark dossier | F2–F6, frozen script/results, failed attempts, same-task correctness and narrow inference. No mandatory installed PostgreSQL performance claim was created. |
| Pinned recommendation, alternatives and revisit triggers | F2/F5/F6/F7; top-level pins checked, provider and transitive final packaging conditional. |
| Current primary docs/versions checked | Actual document reads and exact selected licence tags; selected hosted services unversioned and not assumed deployed. |
| Flexible hundreds total, including tools and initial operations | USD525.72 base; USD1,325.12 expansion and paid-month range shown, not forced into a cap. |
| No inherited stack/graph default | SQLite/flat/Node countercases retained; graph/PostGIS/general frameworks not default; founder expertise unestablished. |

The [analysis artifact](G1_artifacts/P01_analysis.json) routes **all25 original A2 IDs and all41 formal trace rows**, with explicit contribution and remainder; it preserves all6 packet duties and all9 observation objects with actual owner/readout/evidence/blocked claim. These are routes, not count-based proof of whole-outline completion. Most consequential remainders are:

- OL-A2-0016/0415: representative direct semantic fixtures and actual foundation interface comparison are supplied; a chosen generalized framework would still need a pinned actual integration/maintenance experiment before selection.
- OL-A2-0070/0092/0417/0474/0475: native-only Q3 explains conditional deferral. F4/I1 still owe admitted target labels/features, parsing/geographic-units or relation-specific blocking/pair/cluster/calibration evidence and exact data/output rights before those extensions. Cost or synthetic correctness cannot discharge accuracy.
- OL-A2-0152/0161/0206/0279: portable seams, privilege limits, subsystem responsibilities and refresh triggers are specified here; G2–G7 own exact executable contracts and G5/I4 actual composed evidence. This unit creates no build tickets.
- OL-A2-0194/0195/0418 and AC-A2-04/05: full estimates are supplied; G6 owns real per-source/product/company accounting, review/support and incident tails. A price table does not establish buyer value, self-service behavior or manageable workload.
- OL-A2-0412/0416/0419: direct software licences are separated from source/fixture/schema/docs rights. G7 must choose proposed project code/schema/docs licences and audit exact distributable dependencies/notices; F1/F6 must admit exact output/processor use. No publication occurs.
- OL-A2-0283: S001–S140 remains a dated source index. Only actually refreshed facts are relied on as current; bibliography entries are not new captures or independent corroboration.

All original requirements remain proposed with **every native layer unpassed**: POL0001–0010, TIME0001–0004, GROWTH0001–0003, ACQ0001–0003, IDENT0001–0003, NORM0001–0003 and EVENT0001–0003. Full definitions/layers are referenced from their original notes/artifacts, not replaced by this summary. The small research tests do not count as their engineered/fixture/staging/live/public/human proof.

All nine observations remain open: OBS-A1-01 authenticated original-chat lineage; A1-02 original sample reproduction; A1-03 current source feasibility/rights; A1-04 repeated timing/quality/workload; A1-05 buyer demand/actionability/economics; A1-06 independent research backup/restore; A2-01 actual composed runtime/recovery; A2-02 demonstrated multi-source reuse/economics; A3-05 corporate resource/linkage uncertainty. Original owners and earliest defensible readouts in the analysis are unchanged. In particular, planned product PITR does not close research-backup OBS-A1-06, and provider documentation does not close runtime OBS-A2-01.

RC-1: no novel unaccepted legacy claim was used as authority; any later dependent legacy finding still needs review. RC-2: only exact admitted local/official locators used; tracked existence is not replay/completeness/permission evidence. RC-3: all recommendations require O1/O2 disposition and O5 ratification. RC-4: the relevant full original compound requirements and accepted F contracts govern; no summary waives their detailed conditions. Q3 remains accepted; J3/Q4 tradeoffs and exact-version O5/O6 handoff remain mandatory.

**Refresh and revisit ownership.** G3 owns dependency/advisory/licence inventory and least-privilege review; G5 owns patched runtime/provider compatibility, deploy/rollback and actual restore tests; F1/F6 own source/purpose/processor/retention change review; G6 owns spend/work signals; G7 owns public artefact rights and stewardship. Proposed cadence is monthly dependency/provider-price/rights review plus immediate review on material advisory, source/policy change, provider deprecation or scope change. This is a design proposal, not an authorized monitor. Recheck direct pins before implementation and publication; refresh at unsupported runtime, end-of-support approach, meaningful founder expertise, sustained job overruns/lock contention, measured failing query, new source semantic demands, unexpected support tail or cost exceeding an adopted Q4 tolerance. No unresolved threshold is treated as passed.

## Open questions

1. **J3/Q4 founder tradeoff:** What actual maintenance expertise and operating preferences should weight Python/Django against Node or single-host SQLite? Current recommendation is task/integration judgment, not a founder report.
2. **G3/G5 deployment admission:** Verify exact patched PG18/Python packaging availability, region/currency, processor terms, roles, export gateway, separately trustworthy current control state and recovery behavior. If provider fit fails, choose another compatible managed PG or explicitly accept the single-host alternative; do not silently weaken F6.
3. **F1/F6 source/output admission:** Resolve exact U01–U06 permissions/fees and allowed retention before recurring source use, processor disclosure or customer delivery. No technology choice grants these.
4. **G2/G4/G5 measured runtime:** Specify then test concurrent acceptance/publication/policy races, API high-water/current gates, tenant isolation, source drift, cancellation, backup/control-state reconciliation and real load at proposed initial/expansion volumes.
5. **G6/I3 costs and workload:** Replace assumptions with actual invoices, source jobs, stored bytes, egress, review/support/incident time and authorized buyer evidence. Record total versus marginal tool cost once, plus source/product/company allocation.
6. **F4/I1/J2 extension trigger:** Only if admitted scope needs address/spatial/probabilistic linkage or generalized ingestion, run the corresponding real pinned-tool/target-label comparison and supplier output-rights/cost assessment. Do not convert deferred work into claimed accuracy or demonstrated reuse.
7. **G7/O4/O5 release:** Exact transitive/software-image licences, project code/schema/docs licence choices, source-fixture leak review and public support boundaries remain before any authorized release.

## Spec requirements emitted

**None.** REQ-TECH-0001–0099 remains unused/reserved. The findings recommend technologies and acceptance landings under existing POL/TIME/GROWTH/ACQ/IDENT/NORM/EVENT duties; duplicating them as ratified stack requirements would be premature. No new general observation duplicates the existing nine. Coordinator proposals are to link this dossier and its exact remaining conditions to G2–G7/J2/J3 and preserve the original acceptance layers and source/action holds.

Independent review and any grouped corrections land in [G1_P01_review.md](G1_P01_review.md). Research completion, recommendation adoption, source admission, engineering readiness, commercial launch and demonstrated reuse remain separate verdicts.
