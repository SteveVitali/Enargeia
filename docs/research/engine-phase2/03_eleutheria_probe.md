# 03_eleutheria_probe — A restricted integration engine with transferable evidence contracts

> Coordinator acceptance 2026-11-12T22:14:23Z: **accepted comparative research**, following the single grouped independent review [04_cross_project_review.md](04_cross_project_review.md). Author body below is preserved; its historical pending-review wording describes the frozen candidate. Reviewed SHA256 `17eabdf8ae88a54b9720dcc786bee71b24eb0085e954b38b7c396bdef27adf89`. Acceptance is scoped to documented/static comparative findings and explicit limits; no implementation, portability, live quality or source permission is certified. Current program: [phase2 ledger](../../planning/engine-phase2/research-ledger.md).


Stream: Engine redesign phase 2 / bounded adjacent-project implementation probe
Researched: 2026-11-12 UTC
Author: /root/phase2_eleutheria_probe
Ledger rows covered: A203
Confidence overall: medium — high confidence in the inspected contracts and code seams; no fresh execution, hosted observation, performance benchmark, human-label audit, or exhaustive implementation inventory.
Inputs: A203-brief.json; Enargeia AGENTS.md, RESUME.md, engine-phase2/META_PLAN.md, full ENGINE_VISION_2026-11-12.md, research/CONVENTIONS.md; exact Eleutheria sources and hashes in A203-inputs.json. Target HEAD observed: f97600ee95b29e9937a3db30f6c435cfe6a66e76.
Allocated requirements: REQ-P2-ELE-0001..0020, proposed only; 0009..0020 remain reserved.

## Decision summary

Eleutheria is a substantive adjacent implementation of the difficult integration problem in the founder vision: heterogeneous documents and feeds become evidence-backed claims, identities, reconciled facts, separately labelled inferences, and query/publication projections. Treating it as merely a map would miss its most useful engineering. Conversely, the inspected mechanisms do not demonstrate a general discovery-and-semantic-understanding engine, transferable entity-resolution accuracy across commercial domains, or the exhaustive shared-API admin surface requested for Enargeia.

The best immediate reuse candidates are **contracts and adversarial tests**: immutable evidence versus append-only claims versus reversible projections; replay versus new observation; raw literals alongside normalized values; source dependence and unresolved contradictions; copy lineage versus real-world identity; explicit unavailable evaluation; release-basis integrity and withdrawal. Several implementations are credible extraction candidates after dependency and license review. This probe does not choose PostgreSQL over a lakehouse, an RDF store over another graph model, a shared service, or repository consolidation.

Two corrections matter especially. First, LinkML produces deterministic schema artifacts and SQL scaffolding; the inspected deployed physical schema is maintained through separate Sqitch migrations, so “ontology automatically generates the database” overstates the demonstrated relationship. Second, current camera-site rules deliberately separate declared copy derivations from inferential identity: old descriptions of automatic matching and gold thresholds are insufficient guides to current behavior. The project itself keeps missing independent human evaluation, several hosted rollout obligations, and an unstaffed intake workflow visible.

## Scope, method, and evidence levels

The read-only sample followed the root instructions, required deferral register, README, referenced specification/build records, relevant nested instructions, and exact package/test paths. No repository traversal, git status, source payloads, fixture corpora, person/plate records, secrets, protected datasets, live stores, startup, tests, installs, network calls, source actions, or target edits occurred. Only the target's `git rev-parse HEAD` was executed. Enargeia comparison uses the complete founder statement and current phase-2 brief; this is not a line-by-line audit of the frozen specification.

All Eleutheria anchors below resolve under the exact root `/Users/stevenvitali/Eleutheria/`; `path:line` denotes that root plus the named path. This shorthand does not imply directory enumeration. The companion JSON records full absolute paths, whole-file SHA-256 hashes, file line counts, actual sampled ranges, missing optional instruction paths, and final rehash results. Whole-file hashing does not mean whole-file substantive review. DEFERRALS.md was sampled by relevant rows after its initial full output truncated; the canonical specification was sampled by sections. The snapshot is not atomic, and no clean-worktree claim is made. At freeze (2026-11-12T22:02Z), target HEAD was unchanged and every recorded Eleutheria file matched its earlier recorded hash. The sole recorded drift was Enargeia engine-phase2/META_PLAN.md, from 40610625d28c0b549db2cb5a5881c1dbc3e279cda6d89a00e094b31ccede8165 to a1e61162f442976b543afca5f1fa9431af6b90fc2b2cc88c9b509f8a763ce4e8; this note uses the initially read plan and fixed A203 brief, and leaves coordinator-owned planning updates to A204. No new breadth was opened to investigate that expected active-planning drift.

Evidence levels used here are distinct:

| Level | What this probe can establish |
|---|---|
| Designed | A read specification states the intended contract. |
| Implemented | Inspected function/migration implements the sampled mechanism. |
| Wired | An inspected caller passes outputs into the next inspected seam. |
| Test represented | Test source contains meaningful assertions; this probe did not run it. |
| Reported runtime | A project run/report describes execution; its claims are documentary evidence. |
| Fresh empirical proof | None obtained in this probe. |

## Findings

### F1 — The object of knowledge is a joined, provenance-bearing surveillance infrastructure graph

Claim: Eleutheria tackles a restricted instance of the founder's heterogeneous integration problem, with evidence and claim semantics broader than its public map.
Status: VERIFIED for design and inspected seams; PARTIALLY VERIFIED for overall implementation completeness.
Observation type: documented statement and directly inspected implementation.
Evidence: README.md:1–30 identifies the surveillance ecosystem and public-release posture; docs/2_canonical_design_spec.md:245–258 and :744–813 define evidence, claims, identity, resolved facts, inference, and projections as distinct layers. db/src/db/claim_sink.py:2258–2336 constructs claims with raw/typed values, time, revision/retraction fields, and evidence links. api/src/api/routes.py:210–250 resolves read-store claims before producing facts and coverage.
Retrieved: 2026-11-12 UTC; exact observation timestamps in A203-inputs.json.
Limitations / counterevidence: This is a surveillance-infrastructure/public-interest ontology, not unrestricted surveillance records or a generic ontology for the entire web. No protected records were inspected. Layer names and document length do not prove every path is complete.
Implication for the spec: Use the distinction between evidence, assertions, identity, resolution, inference, and delivery as a serious candidate contract for Enargeia's canonical graph. Commercial events need their own source semantics, temporal identities, and decision usefulness.
Outline delta: CONFIRMS A203/engine foundation comparison — this is a relevant engineering neighbor, not evidence for any particular business market or technology selection.

### F2 — Ontology generation is real, but the physical-store mapping remains an explicit engineering seam

Claim: LinkML generation is implemented with reproducibility measures, while physical persistence is separately migration-managed rather than shown to be a direct deployment of generated SQL.
Status: VERIFIED for the sampled conceptual and physical schemas; UNVERIFIED for full cross-schema conformance.
Observation type: directly inspected implementation and documented statement.
Evidence: ontology/src/ontology/schema/sig.yaml:1–32 imports domain schemas and declares version 1.0.0. ontology/src/ontology/generate.py:45–68 lists artifacts and input location; :99–105 canonicalizes RDF; :129–175 normalizes Pydantic path/index-order output; :193–214 combines imports for SHACL; :575–618 writes/checks artifacts. Makefile:48–65 and :165–180 define generation checks. Generated ontology/generated/sql/sig.sql:790–804 models Organization with conceptual fields, while db/deploy/entity.sql:1–19 and db/deploy/domain_entities.sql:1–70 implement UUID identity and lower-case physical projection tables through db/sqitch.plan:1–18. The specification itself calls the output “SQL DDL scaffolding” and requires additive migrations (docs/2_canonical_design_spec.md:3408–3461).
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: No generator/check/migration was executed. The composed test checks table existence, extensions, and append-only behavior, not complete generated-concept-to-physical-schema equivalence (tests/e2e/test_composed_stack.py:477–515). A conceptual/physical split can be correct and useful; it is not inherently a defect.
Implication for the spec: Define which ontology changes regenerate which artifacts, which require migrations, how both versions are recorded, and the conformance contract between them. Avoid promising automatic ontology-to-production-storage evolution without this evidence.
Outline delta: CORRECTS A203/ontology reuse — generated contracts are demonstrated; automatic physical-schema derivation is not.

### F3 — Acquisition, parsing, and claim insertion form a concrete bounded pipeline

Claim: The inspected connector path enforces eligibility before acquisition, preserves capture-to-assertion provenance, and distinguishes live observation from replay.
Status: VERIFIED for sampled code wiring; PARTIALLY VERIFIED for runtime behavior.
Observation type: directly inspected implementation and test source.
Evidence: connectors/src/connectors/loader.py:94–129 checks loadability, reservation, compact, and custody; :161–169 guards before fetch. connectors/src/connectors/pipeline.py:231–251 wraps the run and records completion; :323–362 links assertions to capture, flushes the ledger, and differentiates lanes; :430–610 bounds target iteration, requests, quota handling, resumability, and one isolated discover_more continuation. connectors/src/connectors/okc_documents.py:640–739 requires configured section/literal evidence or ContentDrift; :770–820 connects discover/fetch/parse/extract/normalize/load. connectors/src/connectors/sinks.py:199–245 injects the PostgreSQL sink's identity/provenance collaborators and lane behavior. db/src/db/claim_sink.py:1772–1850 quarantines invalid assertion bindings; :2060–2148 distinguishes capture identity and replay; :2203–2230 gates insertion; :2258–2336 constructs typed/raw/time/evidence relationships. tests/connectors/test_okc_documents.py:481–544 asserts typed/raw output and drift refusal. tests/e2e/test_composed_stack.py:540–585 exercises a real PostgreSQL sink with fixture acquisition and replay assertions.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: Source discovery here begins with configured targets and bounded source-specific continuation. The document adapter consumes reviewed fact mappings and verifies supporting literal presence; it is not evidence that an autonomous engine discovered or correctly understood an unfamiliar jurisdiction. The test uses simulated network acquisition. No network or database was exercised here.
Implication for the spec: Reuse eligibility-before-fetch, capture identity, replay/resighting, quarantine, and drift contracts. Keep discovery intelligence and semantic mapping as separate components with independent evaluation.
Outline delta: CONFIRMS A203/acquisition-contract transfer; CORRECTS any inference that connector breadth proves general autonomous discovery.

### F4 — Literal evidence validation is useful but weaker than semantic correctness

Claim: The sampled extraction boundary can enforce schema and verbatim-span support while leaving source interpretation and entailment unproven.
Status: VERIFIED for validation mechanism; UNVERIFIED for general semantic accuracy.
Observation type: documented statement and directly inspected implementation.
Evidence: docs/2_canonical_design_spec.md:4470–4560 specifies cheapest-sufficient parsing, raw literals, locators, drift detection, and constrained model proposals. parsing/src/parsing/cli.py:1–125 accepts extraction jobs and model output. parsing/src/parsing/extraction.py:140–159 checks an exact span; :284–377 runs schema/span checks and produces proposed outputs; its ModelClient is injected. connectors/src/connectors/okc_documents.py:486–515 preserves reviewed typed values plus verbatim literal text.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: A true quotation may not entail the chosen normalized claim. A wrong section interpretation, negation, temporal scope, or domain definition can pass literal matching. The sampled module is not proof of absence of other model workflows; nor does a returned queued flag establish a durable worker queue. In the HTML adapter, offsets derive from whitespace-folded section text (okc_documents.py:692–696); their round-trip coordinate relationship to original bytes warrants a focused test before reuse, not an untested defect declaration.
Implication for the spec: Separate parser fidelity, source-semantic mapping, ontology fit, and downstream decision correctness. Record transformation coordinate systems, model/version/proposal lineage, uncertainty, and abstention. Build domain-specific negative examples for plausible but false entailments.
Outline delta: EXTENDS A203/semantic understanding — evidence presence is one acceptance layer, not semantic grounding as a whole.

### F5 — Current identity logic distinguishes copied observations from inferential identity

Claim: Current camera-site logic makes a defensible distinction between declared copy-lineage collapses and uncertain real-world identity, instead of counting every nearby record as either independent support or a confident match.
Status: VERIFIED for inspected current rules and test assertions; PARTIALLY VERIFIED for deployed behavior.
Observation type: directly inspected implementation, test source, and build report.
Evidence: resolution/src/resolution/camera_sites.py:1–140 describes current v3 rules, human constraints, same-source distinctness, and C0–C2 derivations; :2662–2741 separates waiver-based copy tiers from certified inferential tiers; :3176–3298 combines decisions, lineage, demotions, assessment, measured tiers, clustering, and a derivation census. docs/tickets/325_P35.46__derivation-collapse-and-possible-duplicates.md:32–74 specifies same-source duplicates, namespace/lineage uniqueness, and documented high-overlap lineage, with possible_duplicate and count ranges for uncertainty. tests/resolution/test_camera_sites.py:1268–1330 distinguishes copied records from independent coincident observations. tests/resolution/test_honest_evaluation_posture.py:1–155 forbids agent-labelled evidence from certifying inferential tiers. tests/db/test_camera_site_materialize.py:280–337 exercises proposed outcomes, idempotence, count intervals, and refusal after census validation failure. docs/build/runs/P35.46.md explicitly records live_verification=false.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: Same-source distinctness, coordinate tolerances, overlap cutoffs, and the meaning of CameraSite are domain assumptions. Copy lineage is itself an evidentiary claim, not truth by label. Agent-authored gold is development evidence, not independent human validation. No production materialization or current gold dataset was inspected. Earlier spec descriptions do not override later rules and recorded deferrals.
Implication for the spec: Make derivation/copy dependence a first-class relation, separate from entity equivalence. Preserve uncertain links, count bounds, and reversibility. Validate each commercial ontology's identity and time semantics independently; do not carry surveillance thresholds into permits, places, organizations, or event episodes.
Outline delta: CORRECTS A203/resolution maturity and EXTENDS identity-versus-lineage requirements.

### F6 — Reconciliation preserves disagreement and qualifies corroboration by dependence

Claim: The inspected reconciler is a reusable candidate for resolving time-scoped claims without treating copied sources or dissenting evidence as interchangeable truth votes.
Status: VERIFIED for algorithm structure and the inspected API caller; PARTIALLY VERIFIED for broad correctness.
Observation type: directly inspected implementation and test source.
Evidence: reconcile/src/reconcile/resolve.py:475–632 performs admissibility, scope canonicalization, strategy selection, weighting, ambiguity, and resolved/unresolved decisions; :633–696 filters retracted/out-of-period/inadmissible claims; :856–928 groups corroboration by independence class/method and retains tolerance disagreement; :1045–1122 preserves explicit ambiguity cases. api/src/api/routes.py:210–250 obtains belief-cut claims and calls RESOLVE for world-time output. tests/e2e/test_composed_stack.py:615–748 represents review decisions and conflicting synthetic counts retained through query resolution.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: The caller owns the belief-time cut; the pure function alone does not establish correct historical queries. Weighting and strategy choice embed policy assumptions. The sample does not prove every predicate uses a suitable policy, nor that provenance independence is accurately inferred at collection time. No broad accuracy or latency measurements were made.
Implication for the spec: Treat resolution policies, source-dependence assignments, time cuts, supporting/dissenting claims, and unresolved results as versioned queryable data. A canonical graph should be able to say unresolved rather than silently select the latest value.
Outline delta: CONFIRMS A203/claim-spine reuse; EXTENDS the proposed graph's explanation and historical-query obligations.

### F7 — Inference is a separately labelled domain algebra, not unrestricted graph transitivity

Claim: The inspected inference path composes specified relations under scope/time constraints and preserves input lineage.
Status: VERIFIED for sampled code; UNVERIFIED for domain-general inference capability.
Observation type: directly inspected implementation.
Evidence: inference/src/inference/access_paths.py:1–47 restricts composing relations and distinguishes configured access from observed use; :415–477 handles scope, time, cycles/hop limits, and supporting inputs; :572–592 covers materialized-edge read behavior. inference/src/inference/cli.py:1–150 exposes pure-input and PostgreSQL paths.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: The predicate algebra is surveillance-specific. Composing organizational control, access, intent, permission, and observed action indiscriminately would change meaning. No generic OWL reasoning, SPARQL service, or arbitrary ontology composition was established by this trace.
Implication for the spec: Keep inferred edges distinguishable from asserted and resolved ones, with rule versions, scope/time validity, complete dependencies, and invalidation rules. Require explicit admissible compositions per ontology rather than “the graph can infer relationships” as an unbounded claim.
Outline delta: EXTENDS A203/knowledge-graph inference and non-transfer boundaries.

### F8 — Publication has a strong reproducibility seam, but hosted parity remains separately owed

Claim: Immutable release-basis serving is implemented and tested in source, while the latest production API rollout is explicitly deferred.
Status: VERIFIED for sampled implementation/test contract; PARTIALLY VERIFIED for release operation.
Observation type: directly inspected implementation, test source, and documented deferral.
Evidence: exports/src/exports/release.py:1–105 separates descriptor-derived release identity from rendered integrity and mutable pointers, and states withdrawal dominance over rollback. api/src/api/release_serving.py:309–384 verifies artifact hashes/sizes; :436–480 applies current withdrawal and validates document basis. api/src/api/routes.py:898–961 wires release-namespaced source/run endpoints. tests/api/test_api_release_parity_sources.py:82–141 and :173–213 check field parity, unavailable/unpromoted behavior, and pinned catalog basis. docs/tickets/DEFERRALS.md:1584 (D-P37.42-1) explicitly keeps the production roll outstanding.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: Fixture parity and local release directories do not establish hosted availability or correct access controls across every route. Verification caching assumes immutable artifacts. The composed test contains a fixture overlay when passing exports into web rendering (tests/e2e/test_composed_stack.py:421–469), so its label does not mean one completely unmodified live path.
Implication for the spec: Borrow data/rules/renderer basis, immutable-versus-current-policy separation, and cross-client parity tests. Assess whether Enargeia needs immutable customer snapshots, live views, or both; this public-release architecture is not automatically the internal control plane.
Outline delta: CONFIRMS A203/publication contract reuse; CORRECTS any conflation of fixture parity with current hosted operation.

### F9 — Existing curation controls are a useful seam, not evidence of exhaustive admin coverage

Claim: The inspected service provides specialized review/curation capabilities, but does not establish the founder's requirement that every backend capability be exposed through a shared API and engineering admin UI.
Status: VERIFIED for inspected curation boundaries; UNVERIFIED for full-system coverage.
Observation type: directly inspected implementation and documented product boundary.
Evidence: api/src/api/curation.py route declarations at :414, :480, :507, :581, :605, :638, :731, and :746 cover review, decisions, contradiction disposition, submissions, and reversion; :936–1030 builds a separately gated app with production review-queue configuration. web/AGENTS.md describes static public release consumers. DEFERRALS.md:652 (D-P32.16-1) leaves operational staffing/roles/retention for intake open; :1551 (D-P37.10-1) distinguishes a tested candidate promotion writer from missing producer/curation wiring. Enargeia docs/planning/ENGINE_VISION_2026-11-12.md:7 explicitly requires ontology/source CRUD, acquisition controls, semantic-system steering, cross-data querying, and model evaluation tools through the admin UI/shared HTTP API.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: A sampled service cannot prove global absence of every other control. Specific unproven capabilities are ontology evolution, source lifecycle/group operations, discovery steering, ingest pause/resume/configuration, and non-deterministic evaluation administration. Existing CLI functions may offer backend seams without a corresponding UI.
Implication for the spec: Define a capability-to-command/query/API/UI/authorization/audit/test coverage map. Do not equate a curation queue with the engineering control plane. Its public site and Enargeia's admin-first product can be complementary clients rather than reasons to converge products.
Outline delta: EXTENDS A203/admin comparison against the full founder statement.

### F10 — Honest evaluation reporting is transferable; accuracy claims and current hosted maturity remain limited

Claim: Current evaluation/reporting carefully distinguishes mechanical checks from unavailable independent human estimates, while build documents provide historical runtime reports rather than fresh proof of the current tree.
Status: VERIFIED for inspected reporting policy and code; PARTIALLY VERIFIED for reported execution; UNVERIFIED for current operating accuracy/performance.
Observation type: directly inspected implementation, documented statement, and operator/build report.
Evidence: resolution/src/resolution/evaluator.py:1–135 separates estimands, missing labels, and human provenance; :885–970 constructs estimates/gates; :1600–1626 guards activation against absent measurement, shadow basis, and operational-release mismatches. exports/src/exports/mech_eval.py:138–192 and :630–700 reports metric numerator/denominator/method/population/basis/state and keeps human metrics unavailable. tests/exports/test_mech_eval.py:97–166 and :269–288 test missing-run shape and prevent mechanical substitution for human estimates. docs/build/runs/P37.44.md:1–95 reports a completed November 12 PR/CI check but live_verification=false; corpus perturbation/hard-negative metrics are reported, not re-inspected here. docs/tickets/00_MANIFEST.md:9 and :891–892 keep T-EVAL-IND open after human rows were superseded, not executed. DEFERRALS.md:331 and :388 distinguish shipped workflow wiring from zero actual human decisions/remaining independent labels. docs/build/reports/REPUBLISH_LIVE_2026-09-27.md:1–120 reports about 2.4 million claims, 178 successful source statuses, and a real-scale page-size problem corrected by bounding cards.
Retrieved: 2026-11-12 UTC.
Limitations / counterevidence: We did not inspect protected gold/corpora, reproduce metrics, contact evaluators, query deployment, or benchmark. Reported passing CI is head-specific; it is not proof all current tests pass. The evaluator can activate when its explicit non-shadow preconditions are satisfied; its comments should not be generalized into an absolute inability to activate. README.md:181–223 and historical operational-readiness sections have older status snapshots. docs/build/LEDGER.md:1–30 says IN_PROGRESS/next P37.45 while carrying an older chain-tip pointer. DEFERRALS.md:593–594 and :1584 retain hosted recovery/publication/parity duties. Historical public operation and current incomplete rollout are compatible.
Implication for the spec: Preserve unavailable, deferred, mechanical, agent-development, and independent-human evidence states with explicit population/release basis. Require representative held-out human evidence for semantic/ER accuracy and fresh load/operational observations for performance claims. Copying a reporting framework does not transfer its measurements or remove these obligations.
Outline delta: CORRECTS A203/maturity inference; EXTENDS evaluation provenance and active-build limits.

## Four concrete traces and their proof boundaries

| Trace | Inspected chain | What is actually wired | Test/evidence boundary |
|---|---|---|---|
| T1 Ontology → contracts/store | sig.yaml → generate.py → generated SQL; separately sqitch.plan → entity/domain tables | Deterministic artifact generation and migration-managed physical store both exist; their equivalence is not automatically demonstrated. | Make targets and composed DB assertions inspected, not run. Smallest gap: ontology change → generated contract → migration → round-trip semantic conformance. |
| T2 Acquisition → claim spine | loader eligibility → pipeline capture/continuation → okc_documents parser/normalizer → sinks factory → ClaimSink | An actual source adapter, capture identity, typed/raw assertion conversion, quarantine, evidence linkage, and replay/resighting seam. | Source-specific fixture tests and real-PG composed test source; no live acquisition or semantic truth audit. |
| T3 Identity/reconciliation/inference → query | resolution CLI → camera-site assess/materialize; read store → RESOLVE → API response; inference access-path builder/materialized read | Identity proposals/derived grouping, unresolved fact resolution, and separately labelled relation inference are concrete code seams. | Test source covers copy-vs-independent observations, census refusal, contested synthetic values. No generalization accuracy or complete deployed temporal round-trip measured. |
| T4 Release/evaluation → publication API | release descriptor/integrity → release service → source/run routes; mechanical report builder → public report artifact | Release basis is bound to serving; metrics carry provenance and unavailable human fields. | Fixture parity and missing-basis cases inspected; current hosted roll and human estimation remain documented open work. |

These traces cross implementation boundaries; they are not all one live end-to-end execution. The inquiry deliberately does not borrow the apparent strength of unrelated historical runs to fill a seam's missing proof.

## Component and reuse matrix

Each row is a candidate, not an adoption decision. Criteria are semantic fit, reproducibility/explanation, integration burden, evidence maturity, and incremental validation cost. Comparable migration/operating-cost measurements are absent.

| Component | Concept/contract reuse | Test/code extraction candidate | Integration seam and non-transfer | Evidence maturity |
|---|---|---|---|---|
| Ontology compiler | Versioned ontology plus derived contract artifacts; deterministic generation | generate.py normalization/check patterns; conformance tests to add | Source models/generated contracts/physical migrations must be mapped explicitly; surveillance classes do not define commercial ontology | Implemented generation; physical equivalence unproven |
| Capture and claim spine | Evidence identity, replay vs reobservation, append-only assertions, retraction and locators | ClaimSink adapter/validation patterns and composed DB assertions | UUID/predicate registries, rights/identity/capture tables, migration coupling make wholesale import costly to assume | Implemented and caller-wired; fixture-PG tests represented |
| Source adapters | Guard before fetch, bounded pagination/continuation, drift refusal | Adapter fixtures and drift negatives | Reviewed source-specific mappings; no transferable source permissions, source lists, protected inputs, or asserted semantic accuracy | Concrete code plus fixture test source |
| Semantic/model extraction | Schema + span + proposal boundaries; uncertainty provenance | Pure validator and negative test designs | Need ontology/domain expert interpretation and entailment benchmarks; injected client is not a full discovery agent | Implemented narrow boundary; broad capability unverified |
| Identity/lineage | Copy dependence vs world identity, uncertain alternatives, reversible materialization | C0–C2/possible-duplicate tests, census fail-closed pattern | Camera coordinates, thresholds, same-source identity assumptions and sampling populations cannot transfer unchanged | Current rules and tests; independent human validation open |
| Reconciliation | Support/dissent, time scope, dependence classes, policy versioning | Pure RESOLVE kernel may be a good extraction experiment | Predicate policy and provenance-quality dependencies; code is not automatic semantic calibration | Wired through inspected API; no fresh accuracy/latency proof |
| Inference | Asserted/resolved/inferred distinctions and dependency lineage | Small pure algebra tests and scope/time negatives | Predicate composition must be redesigned per commercial relation; no arbitrary reasoning service established | Implemented narrow relation algebra |
| Release/query | Reproducible basis, artifact integrity, live withdrawal over old snapshot | Parity/missing-basis/withdrawal tests; release manifest machinery | Public immutable views complement rather than fulfill full admin/query workload; immutability assumption matters | Implemented fixture parity, hosted duty open |
| Admin/operations | Auditable command/decision/reversion contracts | Curation API tests/patterns after authorization mapping | UI coverage, lifecycle control, roles and staffing must be enumerated independently | Specialized service present; complete admin coverage not shown |
| Evaluation | Estimand/population/basis separation, no mechanical-to-human substitution | Report builder invariants, abstention/uncertified-tier tests | Labels, human judgments, calibration, commercial utility and field evidence do not transfer | Strong reporting discipline; human estimates unavailable |

Code licensing is an input to any later extraction: LICENSE:1–65 distinguishes code, documentation, and ontology licensing, while generated SQL also carries a file header. Resolve the exact candidate artifact's applicable license and provenance before importing; no code was copied or licensing conclusion made here.

## Alternatives, strongest countercase, and recommendation

**Strongest countercase to conservative reuse:** Eleutheria already has a meaningful claim spine, adapters across heterogeneous formats, PostgreSQL materialization, reconciliation, public query/release boundaries, and a documented multi-million-claim publication. Reimplementing these can duplicate substantial accumulated failure learning. Much apparent surveillance specificity may be configuration around reusable interfaces. An isolated Enargeia deployment of its core could be cheaper and more reliable than building a new platform or extracting many small libraries. This is a serious alternative; the probe does not dismiss it because the public products differ.

**What prevents that conclusion now:** the physical schema and sink have ontology/domain coupling; one inspected document pipeline relies on reviewed source facts; general source understanding and broad admin operation are still independent obligations; identity rules and inference algebra encode domain meaning; recent runtime and human evaluation remain incompletely evidenced. No controlled second-domain port, dependency isolation measurement, migration-cost comparison, or common-workload benchmark has been performed. Public-release scale is not equivalent to arbitrary cross-ontology queries or concurrent ingestion/control workloads.

Compare these options in A204 rather than silently selecting one:

| Alternative | Potential advantage | Main liability / missing evidence |
|---|---|---|
| Reuse contracts and adversarial tests in an independently designed Enargeia engine | Preserves failure lessons while retaining domain/storage choices | Some implementation duplication; need demonstrable conformance instead of superficial naming alignment |
| Extract a small library around reconciliation/validation/release basis | Can retain tested behavior at a narrow boundary | Actual dependency closure, licenses, policy parameterization and version ownership not measured |
| Reuse a separately deployed Eleutheria core or service | Potentially fastest vertical integration and lowest duplicate work | Cross-domain schema coupling, operational contract, failure isolation, tenancy and admin needs unproven |
| Consolidate repositories/stack | One implementation and coordinated ontology infrastructure | Highest coordination/migration cost; no demonstrated common product lifecycle or quantified benefit |

Recommendation for this phase: carry the contract/test candidates into the comparative review; retain small-library extraction and separate-core reuse as explicit experiments. Defer repository/stack/service choices. The smallest meaningful experiment is a **synthetic, two-source-family second-domain slice** with incompatible field names, time semantics, duplicate copies, conflicting observations, and a later correction. It must produce ontology-mapped claims, evidence-preserving entity hypotheses, reproducible query results, and inspectable admin actions, and report engineer effort/dependency changes. Use synthetic examples now only if separately authorized; real-source robustness and human accuracy still require later authorized representative observations. This probe performed neither experiment.

## Open questions and observation obligations

These are proposed duties for coordinator ownership; no shared register has been changed. “Owner” below names the appropriate future role rather than inventing an assigned individual.

| ID | Question / required evidence | Proposed owner and earliest readout | Claim or choice blocked |
|---|---|---|---|
| O-ELE-01 | Can a second commercial ontology and two heterogeneous source families fit the core without editing surveillance-specific invariants? Record touched modules, migrations, policy deltas, engineering time, and retained tests. | Engine architecture owner; after A204 selects an isolated experiment | Shared-core/code reuse savings; generality claims |
| O-ELE-02 | Do schema artifacts and physical persistence agree under an additive ontology change, enum evolution, identity update and historical replay? Run an isolated synthetic conformance slice. | Ontology/storage owner; before adopting generation/storage contract | Automatic ontology-to-storage evolution |
| O-ELE-03 | Can evidence locators round-trip through HTML whitespace, Unicode, PDF extraction, and replay to the exact supporting text? Include false-entailment negatives separately. | Acquisition/semantic owner; before importing parser contracts | Citation fidelity and semantic accuracy are distinct blocked claims |
| O-ELE-04 | What are held-out human precision/recall and unresolved coverage for each actual commercial identity/semantic task, with source/jurisdiction holdouts and independent labels? | Evaluation owner with authorized domain reviewers; when the target slice and labeling protocol exist | Production semantic/ER reliability and expansion gates |
| O-ELE-05 | Do ingestion, correction propagation, dependent inference invalidation, time-travel queries, and publication remain correct under representative load and failures? Measure throughput, latency, memory, recovery, cost, and data loss/duplication. | Platform owner; isolated prototype before hosted promises | Architecture capacity/operating-cost claims |
| O-ELE-06 | Which commands, reads, jobs and failure states lack shared API/admin tools? Produce an executable capability coverage map and exercise operator recovery. | Admin/control-plane owner; at initial interface design | Founder requirement of complete backend visibility/control |
| O-ELE-07 | Which exact extraction candidates have clean dependency boundaries and permitted license provenance? Compare code extraction against greenfield implementation with shared contract tests. | Integration owner; before code import | Library/service reuse decision |
| O-ELE-08 | Which documentary hosted/open-human obligations are actually complete at the future decision date? Re-read exact updated reports or conduct separately authorized observations. | Coordinator/operational owner; before relying on project maturity | Current deployed parity and human-validated operation |

Unanswered broader questions remain deliberate: how intelligent discovery learns domain/jurisdiction knowledge; how source metadata establishes trustworthy joinability before full acquisition; whether an analytical lakehouse, graph projection, relational core, or combination best serves the chosen workloads; and how semantic/identity quality changes as sources and ontologies expand. Eleutheria provides useful contracts and counterexamples, not answers by analogy.

## Spec requirements emitted

All eight entries are **proposed, unratified**, subject to coordinator reconciliation with existing requirements. Their IDs do not choose technology or authorize implementation. Unused REQ-P2-ELE-0009..0020 stay reserved.

| Proposed ID | Requirement candidate | Evidence / acceptance layer | Decision dependency |
|---|---|---|---|
| REQ-P2-ELE-0001 | Distinguish source artifact, individual acquisition/capture, assertion, replay, and fresh reobservation; keep identities/time/provenance sufficient to avoid manufactured corroboration. | F3/F6; contract + isolated replay/resighting tests | Capture/storage model |
| REQ-P2-ELE-0002 | Preserve typed value, original literal, transformation/locator coordinate system, ontology/parser/model version, and semantic proposal status; validate citation fidelity separately from entailment. | F3/F4; parser round-trip tests + independent semantic evaluation | Source-semantic workflow |
| REQ-P2-ELE-0003 | Represent copy lineage separately from entity identity and uncertain candidate links; version identity policy, keep decisions reversible, and never transfer certification across populations without evidence. | F5/F10; synthetic lineage negatives + held-out human evaluation | Entity semantics per ontology |
| REQ-P2-ELE-0004 | Canonical results must expose policy/version, world and belief time, supporting/dissenting evidence, dependence assumptions, unresolved alternatives, and separately labelled inference dependencies. | F6/F7; temporal/conflict contract tests + representative accuracy | Canonical graph/query contract |
| REQ-P2-ELE-0005 | Specify generated artifacts versus separately authored physical mappings/migrations and test their semantic conformance under ontology evolution. | F2; generation determinism and migration/round-trip tests | Ontology/storage choice |
| REQ-P2-ELE-0006 | Every reported quality measure must identify estimand, population, basis/version, method, numerator/denominator or sample, provenance, and availability; mechanical or agent-labelled checks must not substitute for independent human estimates. | F10; report invariants + independent evidence duties | Evaluation protocol |
| REQ-P2-ELE-0007 | Maintain complete capability coverage from backend command/query/job/state to shared API, admin UI, authorization/audit and acceptance test, including absence/failure/recovery states. | F9 and founder vision; coverage audit + operator exercise | Initial admin boundary |
| REQ-P2-ELE-0008 | Where reproducible releases are offered, bind content and rules to an immutable basis while keeping current withdrawal/access decisions effective over historical snapshots and rollbacks. | F8; integrity/parity/withdrawal tests + hosted validation | Release/live-view product contract |

## Acceptance checks and handoff

- Met: problem/object of knowledge and actual observed HEAD identified; active build and historical-versus-current status limits retained.
- Met: more than three concrete multi-boundary traces with code, contract, and test anchors where available; tests described as inspected, never executed.
- Met: source semantics, ontology, acquisition/refresh, ER/reconciliation/inference, query/publication, model boundary, evaluation, and admin addressed, with negative findings scoped to inspected evidence.
- Met: explicit concept/contract/test/code candidates, non-transfer boundaries, strongest countercase, integration alternatives, and smallest validation duties.
- Met: exact source/hash/range manifest and missing optional instruction paths; no broad repository inventory or restricted source contents.
- Met: no code import, source action, architecture selection, target mutation, or canonical/shared-state edit; only A203 scratch artifacts written.
- Open for A204/coordinator: independent substantive comparative review, adjudication of proposed requirements/obligations, and formal acceptance. This note does not close the ledger or erase open empirical obligations.
