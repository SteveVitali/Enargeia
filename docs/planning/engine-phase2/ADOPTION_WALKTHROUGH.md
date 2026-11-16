# Reviewed v0.8 — decision-oriented adoption walkthrough

Recorded 2026-11-16T04:09:43Z; updated 2026-11-16T05:35:59Z by /root. Current status: walkthrough and O208 refinement complete; reviewed v0.9 ready; exact ER05 adoption pending.

## Request and baseline

Founder requested: “Okay. I am close to approving, but I don't have time to read every single word of the final spec. perhaps you can walk through interactively with me the key high-level aspects and I can confirm or refine as needed”.

Use six bounded topics: (1) product, scope and first deliverable; (2) discovery, source understanding and AI; (3) ontology, architecture, identity and correction; (4) shared API and complete admin experience; (5) evidence of success and generalization; (6) economics and implementation sequence. Explain each commitment, example and material tradeoff. Earlier actual decisions stand unless amended. A topic confirmation does not adopt the full packet. Group consequential changes for one affected author/review pass before final exact adoption; do not restart accepted research.

Baseline verified this turn: `docs/2_canonical_design_spec_v0.8_draft.md` SHA256 `21f560cb92537451409ac440fbf151d00b05a25597a9e01c060923e5effc6ebc`; `docs/design/engine-phase2/packet-index-v0.8.json` SHA256 `87b6e378b34f0446103de51c53d08f05ddd69c7f424310ece386d4ab5dc8a09f`. Normative bytes remain unchanged. O207 assurance is about its exact historical verification inputs, not this subsequent planning update.

## Topic1 — actual founder response

Question explained the reviewed NYC property/permitting first demonstration and separately owed actual business/POI extension, recommending that staging and asking whether actual business/POI relationships should instead enter the first complete milestone.

Actual reply, verbatim:

> If possible, it would be nice to have useful real business/POI relationships in the first milestone, although I suspect that solving entity resolution for POI -- and perhaps other entities as well -- will be sufficiently complicated/difficult that we shouldn't expect perfect precision/recall on the first pass. I suspect that high performance entity resolution that is cheap at scale and very high precision will be one of the most difficult problems of the entire build, whether we include POI or not, and I hope that we are prepared for attacking this problem in a very rigorous, research-driven, data-driven way

Interpretation: preference for useful actual business/POI relations in the first milestone, explicitly conditional on feasibility; strong emphasis on rigorous continuing entity-resolution research/evaluation and scale economics. This is not an adopted unconditional milestone amendment, a numerical error tolerance, a relaxed existing quality gate, or a requirement for perfect first-pass precision/recall. Do not make source-described relationships stand in for same-entity resolution or relabel synthetic evidence as actual truth.

## Existing design that answers the rigor concern

Read scope this turn: canonical §§12 and18 and exact D202 method/evaluation and B205 relation/proof sections. These are design commitments, not achieved performance.

- D202 §2 compares deterministic/domain rules, multi-pass candidate blocking, Fellegi–Sunter, supervised pair models and bounded LLM assessment. Methods must earn promotion; no library/provider or cheap-at-scale claim is adopted.
- Canonical §§12.3–12.4 and D202 §§5/10 retain candidate misses, independently frozen opportunities, ambiguity, pair and whole-group errors, incompatible types/units/epochs, explicit cluster proof and reversible decisions. A high pair score cannot certify a group. Conservative pair-complete proof or an externally authoritative key may cost more or abstain; scale/coverage must be measured, not assumed solved.
- Canonical §§18.1–18.4 require separate development/calibration/test/challenge roles, independent human labels and adjudication, dependence-aware splits, uncertainty, scoped error/useful-yield policies, competent baselines, complete work/cost and earned shadow/canary promotion. Error-mining is development, not representative evaluation. Model agreement is not independent truth.
- D202 §10 measures candidate retrieval, pair/cluster errors, query/correction consequences, false-merge repair, human review, compute/index/model costs and drift. Numerical examples are proposed sensitivities, not adopted targets. Continued empirical comparison and measured refinement belong in the implementation/evaluation plan; build completion must not quietly reduce them to static matcher tests.
- B205/D203 distinguish a supported administrative/location relation from business identity, tenancy, operating continuity and physical equality. Actual source access, primary field meanings, independent positive/negative/ambiguous evidence and query/correction value remain unproven prerequisites.

## Proposed refinement — originally awaiting confirmation; confirmed below

Aim for one bounded, useful, independently supported actual business/POI relationship in the first complete milestone, choosing a feasible narrowly stated relation through early admission/meaning/truth checks. For example, connect source-described licensed activity or a place listing to supported property context at the relation's actual evidenced meaning; a same-address coincidence or decorative label is insufficient. Preserve adverse/unresolved cases, useful query increment, correction, API/admin and full cost evidence. Retain the separate mandatory bounded same-entity proof, whose type is selected through feasibility; do not require comprehensive POI identity or perfect precision/recall. Each task still needs prospectively adopted quality/useful-yield/work criteria. An unavailable/unsupported relationship is a visible milestone shortfall requiring explicit scope disposition, never a manufactured positive or silent removal.

Confirm this concrete milestone rule before changing normative bytes, because the founder's wording is conditional. If confirmed, affected scope includes canonical §2.4, D203, §§18.5–18.6/22 and O207 milestone/owner/readout bindings. Preserve the full existing business/POI proof duties when resequencing; do not merely edit the narrative or double-count association as identity. Batch with any other walkthrough corrections and one substantive independent affected review. A new unit is needed only when the settled correction becomes executable, not for this discussion alone.

## Historical next action before the confirmation below

Explain the relationship/identity distinction and the existing research/evaluation discipline, acknowledge that high precision, useful coverage and low scale cost remain empirical goals, then obtain the bounded milestone clarification. Continue to discovery/source-understanding unless the founder wants deeper ER architecture discussion. No implementation, decomposition, source access/permission renewal, spending or external action is authorized or executed here.

## 2026-11-16T04:18:34Z — confirmed bounded milestone and ER guidance

Actual founder reply, verbatim:

> sounds reasonable, so long as we are very clear up front that solving entity resolution is expected to be a very difficult process require research, iteration, and careful evaluation of tradeoffs as well as likely exploration of many approaches spanning simple heuristics, classical machine learning, and more frontier approaches in deep learning, artificial intelligence, AI engineering, or whatever else, and that although we'd like a single generalized entity resolution solution that generalizes across domains, we may not be able to accomplish this and may need to think and research carefully about how to optimally balance between performance (cost, precision, recall, etc.) and engineering complexity (e.g. bespoke solutions per domain or domain group, etc.). Again, note that I am just spitballing ideas here and these are not hard requirements in any sense. You should as always do your own careful research and your own creative, critical reasoning over these things

Disposition: the preceding concrete bounded first-milestone rule is confirmed, with the explicit caveat that ER is a difficult empirical research/engineering problem requiring iteration and tradeoff evaluation. The method examples and generality/specialization possibilities are exploratory guidance, not instructions to implement every model family, a universal resolver, or bespoke per-domain systems. Exact ER05 adoption is not given.

Confirmed scope for consolidation: one bounded useful independently supported actual business/POI relationship joins the first-complete-milestone obligations; preserve all its existing query increment, independent positive/negative/ambiguous evidence, actual correction, API/admin and cost duties. Separate bounded same-entity proof still applies to a feasible declared type. Actual feasibility failure remains a visible shortfall requiring explicit scope disposition. No perfect precision/recall, particular POI identity task, numeric tolerance, source grant or blanket quality waiver is adopted.

ER design/evaluation guidance to make explicit in the amendment and future implementation plan:

- Treat high precision, useful recall/coverage and affordable maintained operation at scale as empirical goals. A working first matcher is a baseline, not completion of that research problem; equally, the first milestone has a finite adopted task/exit and does not wait for universal resolution.
- Distinguish reusable data, candidate, assessment, evaluation, decision, provenance and reversible-maintenance machinery from the empirical question of one shared matching policy/model across domains. Domain identity semantics, feature policies, calibration and exception handling may differ. Whether a shared model, domain-conditioned model, family-specific methods or narrow bespoke components are worthwhile must be investigated, not prescribed by this discussion.
- Choose bounded experiments from observed failure modes and plausible value; do not create a mandatory catalogue of every heuristic/ML/deep-learning/agent method. Compare competent baselines and relevant alternatives on the same independently evaluated task, including source/domain transfer and adverse cases.
- Evaluate engineering complexity along with runtime performance: onboarding/configuration effort, shared versus specialized code, labels/training, monitoring, maintenance, dependency/upgrade burden, drift and correction/repair. A cheaper inference call alone cannot justify a method; neither is generality worth arbitrary quality/cost losses.
- Preserve candidate-recall, pair/cluster truth, ambiguity and supported-coverage evidence. Conservative current group-acceptance rules may abstain or cost too much; alternatives affecting those semantics require an explicit evaluated contract change rather than a silent implementation workaround. Model/human agreement cannot invent evidence.
- During consolidation, verify that these existing D202/F201 obligations and any genuinely missing clarification become concrete bounded implementation/evaluation deliverables and recovery state. Do not leave performance improvements as vague TODOs or claim static checks establish empirical success. Reuse prior accepted research and undertake targeted new investigation only for actual unresolved choices.

Affected correction queue: business/POI milestone resequencing and explicit ER uncertainty/research/generality-versus-specialization framing. Read canonical §§2.4,12,18,19,22; D203 and O207 owner/typed/readout dependencies; D202/F201 method, cost and evaluation commitments. Batch with remaining actual walkthrough changes for fresh bounded authoring and one substantive independent affected review. No normative bytes have been changed yet; do not offer unchanged v0.8 for adoption as though this amendment were integrated.

## Topic2 walkthrough presented before the confirmation below

Explain the reviewed §§3/6 design: operator supplies bounded family/territory/institutional seeds; the system discovers candidate datasets/distributions and preserves provenance/coverage; metadata and admitted samples support evidence-backed meaning/mapping/join drafts using reusable domain knowledge; approved versioned executable mappings support repeat refresh, with explicit reviewed/evaluated model nodes where needed. Changed source meaning requires impact/review; a model proposal never directly promotes itself. Broad whole-web discovery, correctness, source use and automation are not assumed from an initial supported-source-class result.

Focus the checkpoint on whether bounded operator-steered discovery and useful system-generated interpretation match the intended first experience. Already decided: generated drafts required, least-autonomous proven-first, U.S./NYC, complete admin parity and undecided budgets; do not present those as unanswered choices. Continue the walkthrough and consolidate the confirmed amendment before final exact adoption.

## 2026-11-16T04:30:51Z — discovery confirmed; continuing research and backend guidance

Actual founder reply, verbatim:

> Yes exactly, and though we've already probably done plenty of research, for things like entity resolution and other difficult problems, we should make sure to continue doing deep research to understand approaches to similar and related problems in the literature, both historical and frontier, official academic and unofficial online. As for the next part: this discovery approach sounds reasonable to me. Again the devil will be in the details, and we should make sure to be as rigorous and research driven as possible, at this step and all others making as much use of published official and unofficial research available via deep web research and so on as possible, while also critically and creatively inventing our own solutions. Likewise we should take great care to ensure the data model and backend is as robust and elegant and generic and extensible as possible so that we can systematically target datasets for discovery, interpret them, and systematically represent all stages from discovery through interpretation through ingestion and so on in a way that scales

Disposition: topic2 bounded operator-steered discovery and evidence-backed system-generated source interpretation is confirmed. The founder reiterates sustained deep research across difficult stages, using historical/frontier academic work and practical unofficial original accounts, together with independent critical reasoning and invention. This is continuing methodological direction, not a claim that existing research solved the empirical problems or a requirement to implement every published method. Exact whole-packet adoption remains unanswered.

Preserve in the consolidated design/build plan:

- Continue targeted substantive literature/web/code investigation when a method, scalability, transfer, quality, economics or reliability question is unresolved. Include relevant older foundations, new research, original engineering write-ups, implementations and failure reports; distinguish source claims, evidence quality, tested results and Enargeia-specific hypotheses. Secondary commentary can locate leads; consequential technical conclusions need original evidence and/or our own appropriate experiments. Publication venue alone is not performance proof.
- Reuse completed research at its actual scope. Tie new investigations to a concrete hypothesis, alternatives, decision or failure; include contrary evidence and competent simple baselines. Record results and negative findings in the existing work/decision records. This should produce better design/method choices, not an unbounded research loop, repeated whole-program audit or extra process-only framework.
- Inspect unresolved conceptual/contract gaps before final adoption; implemented performance and source-specific feasibility remain their proper empirical gates. Do not defer unfinished architecture as a vague implementation research task. Conversely, do not promise scale or generalization from documentary synthesis.
- Make the reusable data model represent the entire lifecycle: targeting/campaign/frontier; publisher/catalog/dataset/distribution/stream; admitted evidence/native observations; interpretation/profile/mapping/evaluation/activation; acquisition and processing runs; accepted assertions/entities/relations; queries/releases and dependency-driven correction. Distinct identities, versions, states, dependencies, work/cost and failure/next-action information must remain queryable and operable through the shared API/admin.
- Preserve the shared semantic kernel, versioned domain modules and source profiles as the existing extensibility mechanism. New sources of supported classes should reuse transport/operators and explicit configuration/profile artifacts where feasible. Genuinely new meaning, format or operations require deliberate typed extensions, compatibility/migration and tests; neither hardcoded NYC assumptions nor unvalidated arbitrary JSON constitutes the requested generic architecture.
- Evaluate extensibility and growth through actual contrasting source/domain onboarding, regression/correction behavior, resource costs and operational burden. Genericity/elegance are design goals, not excuses for a speculative universal ontology or premature distributed complexity.

Consolidation scope: verify how existing C201/C202/D201/D202/E201/F201 contracts already cover this direction and add only missing explicit obligations or explanations. Continue the confirmed business/POI milestone amendment and ER methodological framing. Preserve unchanged assurance; do not declare these discussion notes an implemented or reviewed normative successor.

## Topic3 walkthrough presented before the confirmation below

Explain three semantic layers (shared evidence/time/version/decision kernel; typed domain modules; versioned source-specific profiles) and the durable lifecycle records linking discovery through accepted queryable knowledge and correction. Preserve native observation versus interpretation versus accepted entity/relationship, source-effective versus observed/known time, and proposed versus reviewed/active states. A source-format or mapping correction can invalidate dependent results without becoming a fictitious real-world event. Domain assertions may conflict without forcing a false clean scalar.

Current physical choice in canonical §§10/15: PostgreSQL/PostGIS control and indexed serving, private object custody and isolated DuckDB analytical workers; selected growth projection Iceberg/Parquet/Trino when measured operating constraints justify it, with explicit challengers and conformance/cost comparisons. Logical graph semantics do not require a physical graph database; historical segment mode and independently derived projections preserve canonical identity/correction authority. These are reviewed design choices, not achieved throughput, affordability or final operational pins.

Present the consequential tradeoff: more explicit modeling, versioning and correction work initially in exchange for reusable onboarding, inspectability and controlled evolution. Invite concerns about this architecture, especially extensibility or the staged storage choice, without asking the founder to select vendors without evidence or treating database adoption as source/spend/build authority. Then continue to complete API/admin journeys.

## 2026-11-16T04:37:47Z — data model/backend direction confirmed

Actual founder reply, verbatim:

> yes, this matches my intent. let's proceed

Disposition: confirms the explained foundation: shared semantic kernel, domain modules and source profiles; separately represented native observations, interpretations and canonical assertions; durable complete lifecycle; coherent correction and historical interpretation; PostgreSQL/PostGIS plus object custody/isolated analytics initially and an evidence-triggered growth path. This is topic-level confirmation, not exact final packet adoption, a capacity/affordability claim, package deployment lock, purchase or source/build authority. No additional requested architecture change is inferred.

Continue preserving the confirmed business/POI milestone revision, ER research/iteration/complexity guidance and continuing research/extensibility direction. Reviewed normative v0.8 remains unchanged pending grouped consolidation and affected independent review.

## Topic4 walkthrough presented before the confirmation below

Walk through the existing canonical §17/E201 design concretely. An operator should be able to navigate from coverage/stale/blocked source state to discovery provenance and source evidence, inspect or revise generated meaning/mapping drafts, compare versions and evaluate/replay changes, start permitted ingestion/refresh and follow durable job/receipt status, browse actual canonical populations and supported/candidate/conflicting relationships, then correct a mapping or reject/split a bad identity and inspect downstream impact/history/repair. Evaluation/model controls expose baseline/challenger runs, labels, failure strata, uncertainty, work and cost. All supported capabilities use the same shared API/owner contracts as programmatic clients.

Preserve structured-first interaction: linked tables, resource inspectors, evidence/diff/history panes, typed editors and explicit commands; graph/map/timeline are alternate views with accessible table equivalents. Full operability does not mean arbitrary raw-database edits. Accepted observations/assertions/decisions retain owner-controlled correction/retraction/history, and configuration changes create versions with actual guards. Advanced diagnostics remain accessible without crowding every routine view. Scoped graph/spatial rendering must preserve partial coverage/uncertainty rather than implying a complete world graph.

Emphasize that usable admin inspection/control/history/failure behavior lands with each operational backend capability, starting with the shared shell and observability. An endpoint listing, disabled screen or generic JSON console is not parity. Distinguish independent health, source readiness, quality, coverage, current evidence and cost. A pending/unknown action is not shown as completed; retry, pause and reconciliation retain actual durable results and accounting.

Invite only concrete missing workflow or interaction concerns; complete backend/API/admin parity, structured-first ordering and engine-first scope are already actual founder direction. Then cover remaining proof/economics topics, followed by one grouped amendment, affected review/validation and final exact adoption. No implementation or broad UI research is started by this explanation.

## 2026-11-16T04:44:32Z — complete API/admin experience confirmed

Actual founder reply, verbatim:

> yes this is excellent. continue

Disposition: confirms the explained structured engineering workbench and source-onboarding/interpretation/ingestion/query/correction/evaluation workflows, usable backend/API/admin parity and co-delivery with operational capabilities. No additional UI revision, generic raw-write bypass, conversational-first change or implementation authority is inferred. Exact final packet adoption remains unanswered.

## Current next — final proof, economics and build-sequence walkthrough

Explain the following existing commitments and the already confirmed pending milestone amendment:

1. The first complete milestone must produce a useful actual bounded NYC pipeline: real candidate discovery and useful generated-before-edit semantic drafts; maintained population queries and supported cross-domain relations; bounded business/POI relationship proof under the confirmed amendment; distinct bounded real-source same-entity proof; controlled merge/split/reversal and actual J01 correction; complete shared API/admin operation and accounting. A relation task means useful evaluated population coverage including positive/negative/ambiguous cases, not one cherry-picked positive edge. Synthetic/runtime proof and actual-source/independent-truth/human evidence remain distinct.
2. Passing that scope does not establish universal domain transfer, national coverage, cheap high-scale operation, longitudinal freshness or paid demand. Untouched-source/domain/jurisdiction transfer, actual operating evidence, commercial duties and original CAP/GATE/REC/DOC/current-state tail remain separately owed at their stated triggers. First-milestone scope must stay finite while those debts remain visible.
3. Economic evaluation counts all attempts and useful outcomes, labeling/review, onboarding/maintenance, compute/storage/models and correction/incident work. The actual founder answer still leaves money and time budgets undecided; pilot/growth numbers are scenarios, not forecasts or spending authority. Task-specific quality/yield/loss/cash/work/latency/freshness/repair policies must be adopted before dependent experiments or promotion. Do not ask for budget numbers again merely to adopt the design.
4. Decomposition will build shared foundations and usable admin early, then coherent API/admin-equipped engine slices, with explicit research/evaluation deliverables for unresolved methods and complete requirement/acceptance dependencies. Fewest independently landable tickets compatible with complete fresh256k-run context: target89600, well below128000;153600 outer limit does not relax that stricter rule. Include skill phases, repeated reads, coding/tools/tests/review/repair/CI/closeout; reviewer contexts budget separately. Historical34 count is not a target. No implementation executes during decomposition.
5. After the walkthrough, integrate the confirmed milestone and methodological changes, do one substantive independent affected review and necessary corrections/validation, then present exact revised packet plus concise decision-level changes for adoption. The unchanged v0.8 baseline cannot be presented as if those changes were installed.

### Consequential human-evaluation checkpoint

Canonical §18.2 currently specifies a domain-qualified human labeler blind to the method/model answer, a second independent person for the preregistered validation subset and every consequential proposed positive, and a third accountable adjudicator for disagreements where possible. This is an evaluation/consequential-review requirement, not a two-human review of every deterministic production row. Staffing and actual source authority are future dependent gates. Two agents or model agreement do not satisfy the present human layer.

Make this real staffing/work burden explicit in the walkthrough. Ask whether the founder is comfortable retaining independently staffed evaluation gates with task-specific staffing/budgets decided before execution, or wants this protocol reconsidered before final adoption. This is a focused review of an existing consequential design commitment, not a new hiring request, spending decision or permission to access source data. No answer has been received. Preserve the current requirement until an actual change is directed and reviewed.

After that response, avoid inventing additional preference rounds. Continue the already authorized grouped consolidation/affected review, resolving actual identified questions, and present the final exact-adoption decision. Do not infer ER05 from this topic confirmation.

## 2026-11-16T04:52:04Z — walkthrough complete; consolidated amendment authorized

Actual founder reply, verbatim:

> We can leave it for now. We may need to lean heavily on frontier max-effort models like e.g. GPT-6 Astra Extra High or Claude Fable 5.2 or so on to fill in the lack of human labelers, but we will cross that bridge when we come to it. Otherwise, please continue

Disposition: retain the current independent human-evaluation protocol for now; frontier high-effort model assistance/substitution is a possible later study-design issue, not an adopted replacement, staffing solution or evidence-equivalence claim. Model names/effort examples do not select providers or authorize calls/spend. The walkthrough is complete and the founder directs continuing with the promised grouped amendment and independent affected review. Final exact ER05 adoption remains unanswered.

O208 now integrates the confirmed useful actual business/POI relationship task into the first complete milestone with all existing evidence/quality/correction/UI/accounting duties; explicitly frames ER and other hard methods as iterative empirical research, with historical/frontier academic and original practical evidence, generality/specialization/engineering-cost comparisons and complete bounded implementation/evaluation duties. Reuse unchanged architecture and assurance. No arbitrary technology checklist, perfect first-pass recall/precision, human-gate waiver or universal resolver is mandated. Root owns shared state; fresh Astra High author/reviewer; no Extra High escalation without a specific remaining consequential issue. Complete actual validation and exact review-copy/handoff reconciliation before final adoption.

## 2026-11-16T05:35:59Z — confirmed refinements integrated and independently reviewed

O208/v0.9 integrates the actual topic confirmations and business/POI first-milestone amendment, explicit continuing research/iteration and generality/specialization/lifecycle economics. Human evaluation remains as retained. One independent review and affected R1/R2 closure are recorded in the exact handoff. The normative packet is ready for actual ER05 adoption; no topic-level answer is recast as that adoption. No further walkthrough question remains.
