> Current review, 2026-11-15: v0.6 design/review is complete; ER-04 remains an interactive sequencing discussion, with tentative A>B>C interest. Recover `engine-phase2/research-ledger.md` and `../design/engine-phase2/14_founder_adoption.md`; `REVIEW_INDEX.md` provides current and historical navigation. Earlier cursors below are history. Exact adoption remains open.

# Enargeia — interactive specification decisions and continuation

Started 2026-11-12T16:29:32Z. Status: **INTERACTIVE_REVIEW_IN_PROGRESS**. Coordinator: /root.
Current next action: follow ENGINE_REDESIGN.md for the engine-first intent/gap review and ontology/operating-constraint interview. The complete user statement is ENGINE_VISION_2026-11-12.md. The previous customer-queue interview is superseded. IR-001–006 remain historical preferences with the resequencing recorded below; no final packet adoption is inferred.

## User instruction and sequence

User: “Okay, let's do all of the above. For 1., we should go through the spec interactively, and you should ask clarifying questions and judgement calls, preferences, etc., from me, so that we can make informed final revisions before continuing”.

This authorizes the proposed sequence: interactive final specification review/revisions and exact adoption; corrected decomposition handoff; reviewed ticket chain; implementation; then actual product activation subject to the retained specific prerequisites. The user's sequencing condition is controlling: finish interactive decisions and final revisions before advancing to decomposition/build. The later implementation step is authorized prospectively by this instruction; do not ask again for generic implementation permission solely because older recovery entries said it was unauthorized. Actual technical setup, final reviewed plan and decision/source/external-action prerequisites remain concrete dependent gates. No unspecified payment, deployment, publication, outreach, held-data access or source-permission renewal is inferred.

Keep historical research82 accepted/C16 excluded and exact Q3/Q4/Q5/O6 evidence. General reusable commercial-event platform is already decided; do not re-ask Toronto versus general platform. First real source/job and consequential commercial values remain unselected. Old34-ticket/59-row chain is withheld until reconciled to the adopted successor.

## Reviewed baseline

- Canonical: docs/2_canonical_design_spec_v0.5_draft.md, SHA25668169e73abd47900c9c959d68fb55a87bed9a1807e831ba1b3a688f5352f8b0e.
- Packet: docs/design/platform_v0_5/packet-index.json, SHA25672ac6b395a77ec262cdbbc580ecd0b368f6470352f13fe5d83b289205a80383f.
- Existing review/handoff: docs/design/platform_v0_5/review.md and handoff.md.
- Completed prior synthesis plan: docs/planning/resynthesis/PLAN.md; do not turn completed synthesis/research into another full audit.

## Review method

Review decisions in small batches, normally one or two questions. For each give current proposed behavior, original strategy where relevant, concrete alternatives, tradeoffs and a reasoned recommendation. Distinguish product preference, engineering choice and empirical unknown. Do not invent validation or outsource routine technical details to the user. Ask follow-up only when the answer materially changes scope, risk, cost, user behavior or acceptance. A recommendation is not a founder ruling.

Preserve actual answers verbatim with date/channel in DECISIONS.md; keep concise interpretation and affected sections here. If wording is tentative, discuss the concrete consequences instead of treating it as final. Allow the user to delegate ordinary implementation judgments. Preserve the reviewed v0.5 baseline; make accepted substantive revisions in a successor with exact changed-section/companion map. After a coherent group of revisions, use bounded author work and one independent review of the affected design; reuse unchanged accepted assurance. Root alone writes shared state. No repeated source research or process-only reviews.

## Decision walkthrough

| Batch | Subject and spec sections | Concrete decisions to surface | Status |
|---|---|---|---|
| 1 | Product value and customer experience, §§1–3/11–13 | Primary user/workflow; actively monitored saved searches and delivery; useful first outcome | IR-001=C and IR-002=A decided; revision queued |
| 2 | Product packages and initial application, §§1–3/6/22 | Common workspace versus focused offers; initial buyer task and bootstrap evidence/source criteria; no unconsulted jurisdiction selection | IR-003=A and IR-004=B with quality condition decided; actual launch job/source selection remains open |
| 3 | Meaning, uncertainty and consequential automation, §§5–10/21 | What the product promises; factual events versus forecasts; review/abstention and practical quality thresholds | IR-005 reframed: explain jobs/surfaces and critically assess queue centrality before choosing relevance tradeoffs |
| 4 | Web/API/export and collaboration, §§11–15 | Daily workflow, evidence depth, integrations/alerts, account/team needs, support and correction experience | IR-006 working preference: structured first, conversation later; first define the customer interaction model |
| 5 | Reusable factory and agent role, §§6–8/14/16/22 | Source onboarding/repair automation, human approvals, operational intervention and intended founder workload | Pending |
| 6 | Commercial and operating choices, §§18–21/24 | Business model, price/meter hypotheses, support/refund promises, development/ongoing budgets and deployment needs | Pending |
| 7 | Build priorities and final adoption, §§23–25 | First end-to-end milestone, prerequisites versus later gates, full-run context sizing, changed-design review and exact final ratification | Pending |

Sequence may adapt to answers; this is not seven new research programs. Use relevant existing evidence before asking about facts already available.

## Current questions

### IR-001 — Primary customer experience

Current proposal: first-class web workspace, API and exports; no primary customer segment is selected. Founding strategy§4.2 proposes a customer work queue with a first-class API and explicitly distinguishes self-service from developer-first. General platform scope is unchanged by this choice.

Question: Which experience should guide the first release?

- A — Business-user workspace first, with a first-class API/export underneath. A person discovers relevant activity, understands evidence and works through cases without coding. Recommendation based on the stated product goal and strategy§4.2, not a claim of validated demand.
- B — Data/API product first, with a supporting inspection/account console. Integration and feed semantics take priority; the customer's own software supplies most daily workflow.
- C — Equal product priority for the workspace and developer platform. Both first-use journeys receive comparable release attention; wider initial implementation/testing scope.

Answer: **C — DECIDED 2026-11-12T17:15:02Z (chat)**. Actual reply is preserved verbatim in DECISIONS.md. Workspace and API have equal product priority; backend is intended as the principal differentiator. Preserve excellent business-user design. Consequences: independent web and developer first-use/recurring-use acceptance over shared backend authority; no equal-hours assumption. No jurisdiction, actual buyer, SDK scope or price is selected.

### IR-002 — Saved searches and timely delivery

Current v0.5§§2.2/3.2/12.5: saving a filter schedules nothing; the user manually checks changes; scheduled digests/webhooks are deferred. Original strategy§4.2 includes save filter → receive digest. Surface this as an actual scope choice, not an unquestioned technical limitation.

Question: What should happen after a customer saves a search?

- A — Automatic monitoring with in-app updates and an opt-in email digest. Recommendation for a recurring activity-discovery workflow; requires a bounded scheduler, delivery state/deduplication, consent/preferences, correction behavior, freshness and cost limits.
- B — Automatic monitoring and an in-app updates queue; email delivery comes later. Captures ongoing monitoring with fewer initial outbound-delivery duties; the user must return to the app.
- C — Keep explicit manual checks initially. Smallest delivery surface; the customer/integrator owns polling and timely return.

Answer: **A — DECIDED 2026-11-12T17:15:02Z (chat)**. Automatic monitoring, in-app updates and opt-in email digest are initial scope. This supersedes the old manual-only/deferred-digest boundary prospectively. Frequency, defaults and developer webhook scope remain open. Product email design is not authorization to send messages now.

## Accepted revision queue

| Decision | Required substantive revision and affected design | State |
|---|---|---|
| IR-001 | §§1–3/11–13/21/23: equally complete business-user and developer journeys; first-use and recurring-use acceptance for each, coherent shared facts/events/corrections/coverage. Backend differentiation includes evidence/semantics/reliability/reuse; equal priority is not equal engineering hours. | DECIDED; successor drafting pending coherent decision batch |
| IR-002 | §§2–4/11–16/19–21/23–25 plus discovery/preferences/account/delivery contracts: monitored saved queries, independent monitor lifecycle and permissions, bounded scheduler/cursors/reset handling, in-app update membership/read state, opt-in digest recipient/preferences/unsubscribe, immutable delivery/effect identities, outbox/provider reconciliation, current authority at release, required correction priority, unknown/failure/retry handling, workload/cash/freshness metrics and adverse end-to-end acceptance. Respect all inherited source/retention and mandatory correction duties. | DECIDED; complete design and affected independent review required |
| IR-003 | §§1–3/11–13/19–20/22: unified product/account with tailored industry/job navigation and views; explicit coverage and entitlement; shared APIs/core with native domain distinctions. Actual launch markets remain unselected. | DECIDED; successor drafting pending coherent decision batch |
| IR-004 | §§1–3/8–13/20–22: explicit job/context input and immutable/versioned relevance policy/output/evidence/rationale/uncertainty; tenant isolation, API/UI consistency, ranking/fallback rules, drift/correction/currentness and baseline-relative evaluation. Synthetic fixture meaning and empirical gates remain intact; unassessed facts remain usable. Quality condition is binding. | DECIDED with quality condition; complete contracts and affected review required |

No normative spec bytes changed yet. Preserve the reviewed baseline; integrate all decided changes into a coherent successor with the full technical depth, then review only affected joins. Never call an entry in this queue a completed implementation contract.

### IR-003 — Product organization across domains

Current draft: one Enargeia shell with profile/coverage selection and one reusable backend; production offers/domains remain unselected. General platform direction is already decided. This question concerns customer-facing packaging, not selecting a jurisdiction or losing domain-specific meaning.

Question: How should customers encounter the platform as more domains are admitted?

- A — One Enargeia product/account with tailored industry/job views, e.g. construction or food-service activity, using shared case/evidence/API capabilities. Recommendation: keep the general platform visible while presenting relevant terminology and workflows for the actual job. Coverage/entitlements remain explicit; native meanings are not flattened.
- B — Separate focused products/apps, each with its own customer workflow and positioning, sharing the same backend/factory. More product-specific freedom; more surfaces, onboarding, documentation and maintenance.
- C — One general explorer with minimal industry packaging. Flexible for analysts/developers; customers do more work translating source/domain capabilities into their job.

Answer: **A — DECIDED 2026-11-12T17:19:33Z (chat)**. One shared Enargeia product/account with tailored industry/job views. Affects §§1–3/11–13/19–20/22 and customer schema/entitlement boundaries. Illustrative domains remain unselected launch markets; exact native meaning and coverage survive.

### IR-004 — Depth of commercial interpretation in the first release

Current draft: evidence-backed cases and updates with explicit filters and uncertainty. Synthetic commercial_relevance=not_established is correct fixture labeling; actual production relevance requires the declared buyer job and evidence. The user's backend-differentiation priority warrants an explicit decision on how much qualified interpretation the first customer product supplies.

Question: How much should the product help interpret and prioritize activity for a customer's job?

- A — Source-qualified events/cases matching explicit filters; customer prioritizes and chooses an action.
- B — A plus explained relevance/priority for the declared customer job, with supporting evidence, limitations and unknown timing. Recommendation: make the backend's interpretation useful while keeping an auditable distinction between source facts, inferred relevance and uncertainty. Priority is not automatically a calibrated purchase probability.
- C — B plus recommended next actions, e.g. investigate, qualify or wait for a specified milestone. More help translating information into work; requires additional task-specific evidence, evaluation and explicit recommendation limits. Recommending an action does not execute outreach or change external systems.

Answer: **B — DECIDED 2026-11-12T17:19:33Z (chat), with condition “to the degree this is possible to do well”.** Preserve factual access and exact source/domain meaning. Relevance/priority requires the actual declared job, supporting evidence, honest unknowns and scoped evaluation; use an explicit unassessed/insufficient-evidence state where unavailable. Compare proposed ranking with a simpler filtered baseline under existing evaluation standards. No unsupported purchase probability or earned usefulness claim. Recommended actions/forecasts, source permission, contact data, actual buyer task or external action are not selected by this answer. Affects §§1–3/8–13/20–22 and exact relevance/evaluation/tenant-context contracts.

### IR-005 — Default relevance tradeoff

The user selected explained relevance/priority only to the degree it can be done well. This question concerns fit/usefulness ranking, not whether factual claims may be inaccurate. Factual evidence and current permission are invariants under every choice. No arbitrary numeric confidence or error threshold is chosen here.

Question: What should the default work queue and digest optimize for when relevance is uncertain?

- A — Stronger matches first, with weaker/uncertain candidates available in a separate clearly qualified view. Recommendation: reduce routine noise while preserving a way to explore possible opportunities; actual supported classifications and completeness must remain visible.
- B — Broader coverage in the main queue/digest, including weaker possible matches with explicit qualifications. More discovery breadth; customer spends more time screening.
- C — Ask the customer to choose focused versus broad monitoring during setup, with no single global default. More choice; adds an initial configuration decision and requires exact mode-specific count/coverage/notification semantics.

Answer: **OPEN / REFRAME REQUIRED 2026-11-12T17:26:15Z (chat)**. User suggests a possible balance between A/B but first requires an explanation of exactly what the queues are, how differing users use them, and a critical assessment of whether they should be central. No focused/broad default adopted. Do not proceed from an assumed queue-first product. Preserve factual access, unassessed-versus-irrelevant distinctions, failed/no-output/unresolved denominators and independent required corrections. Actual reply is in DECISIONS.md.

### IR-006 — How the customer supplies business context

Current draft uses explicit source/profile/activity/geography criteria. Tailored views and job-specific relevance need a declared customer business/task context. This question selects the initial onboarding experience; a model must not turn guessed business needs into unconfirmed facts or permissions.

Question: How should business users set up that context for their first personalized view?

- A — Short guided form: business/service category, territory and kinds of opportunity sought, with optional free text. Recommendation: interpretable inputs, low ambiguity, easy editing and direct API representation.
- B — Conversational setup: describe the business and goal naturally; an assistant proposes a structured profile for explicit review/editing before it drives matching or monitors. More flexible interaction; adds interpretation, correction and latency/cost contracts.
- C — Explore first using ordinary filters; offer a saved business/job profile later. Least initial friction; first-session relevance remains limited to supplied filter criteria until the user adds context.

Answer: **WORKING PREFERENCE 2026-11-12T17:26:15Z (chat)**: build structured A first; later conversational UI may sit on top of or replace that interaction. Tentative wording retained; final detailed onboarding acceptance remains open. Shared explicit/versioned context and ordinary factual/API access remain proposed. No website crawl, document import, inferred private data, source access or external act follows. Conversation is not a launch dependency.

## Downstream completion contract

After interactive revisions and exact adoption: reconcile successor handoff and frozen old decomposition prompt explicitly; produce the fewest independently landable tickets fitting an entire fresh non-compacted implement-spec run under the256k assumption (89.6k conservative target, aim well below128k,153.6k hard ceiling). Include all harness/skills/input/tool/code/test/review/repair/closeout costs and preserve full CAP/GATE/REC/DOC and current-state evidence duties. Independently review the changed plan, perform the actual allowed validators and reconcile build memory. Then proceed to authorized implementation through its exact setup and gates. First actual source/commercial activation requires its selected policy, current rights, actors, bounds and evidence; no ticket creation supplies them.

## IR-005 critical assessment — scope and evidence

Current task is a bounded product-design interpretation, not another research audit. Inputs: founding strategy§§4.1–4.2; current canonical§§1.2/3.2/12.1/12.3/12.5/13.1/14.1; user’s four actual product decisions and latest challenge. A fresh Astra High read-only critic (/root/customer_workflow_critique) has this finite task; root owns conclusions/shared state. The original strategy recommends a case work queue for a specific supplier hypothesis; it is not empirical proof that all customers or the general platform should center on queues. Current v0.5 Discover is principally a query/results/detail surface, private attention is not a full CRM/task system, and a global watched-case inbox is explicitly absent. Operator work has its own separately specified queue. Monitoring/notifications are new accepted successor scope and still need concrete design.

Required explanation: distinguish a searchable set of current cases, changes from a saved monitor, optional personal shortlist/workflow, developer change stream and internal operator obligations. Trace them to the same evidence-backed backend without forcing a human to process each delivered record. Evaluate both a recurring prospecting user and an exploratory/investigative user, plus the API integrator; examples are illustrative, not selected markets or validated demand. Scope alternatives must preserve equal workspace/API importance, domain-tailored unified product, automatic monitoring/digests, and qualified relevance where demonstrably useful.

Disposition pending the assessment and user response. No canonical bytes or default queue behavior changed.

### Bounded critic report — 2026-11-12T17:27:53Z

Author: /root/customer_workflow_critique, GPT-6 Astra High, read-only exact-section scope above. This is a product-design recommendation, not a new canonical acceptance or user decision.

The strongest recommendation is to stop treating “queue” as a single proposed product feature. The selected documents contain several distinct jobs, and they do not establish that a customer work queue should organize the whole product.

The strategy explicitly recommends a work queue (§4.2, lines250–261), but the detailed specification mainly describes a search workspace: users choose criteria, run discovery, inspect cases and manually check changes. It explicitly says there is no complete watched-case inbox (§12.3, line1055). The actual durable work queue belongs to internal operators (§14.1). The naming currently implies more customer workflow than the contracts support.

| Function | Concrete user job | Appropriate behavior |
|---|---|---|
| Search results | A supplier identifies establishments matching its territory and category; a researcher investigates a particular type of activity. | A query returns cases with evidence, coverage and usable filters. Cases do not become obligations merely by matching. |
| Monitored changes | An account manager learns that a watched establishment changed; an agency discovers a newly matching launch/rebrand case. | An accepted monitoring scope produces automatic in-app updates and optional email digests. Updates distinguish newly discovered cases, changes to known cases and corrections. |
| Private shortlist | A salesperson retains promising cases for later examination; a researcher collects evidence for a report. | Explicit saving creates a durable collection. This need not include assignments, due dates, pipeline stages or a requirement to clear an inbox. |
| Task workflow | A team decides who investigates a case and records whether follow-up occurred. | Ownership, next actions and completion states become justified only if users intend to manage that work here. This is additional scope beyond bookmarking or marking evidence reviewed. |
| API changes | An integrator keeps another system’s data coherent. | Complete, recoverable changes and corrections preserve machine state. A change can be essential for synchronization without deserving a human notification. |
| Operator work | Internal staff resolve source, publication, billing or reliability problems. | An accountable queue with deadlines, ownership and required duties is appropriate. It should remain separate from customer navigation and relevance ranking. |

These are illustrative jobs, not validated segment findings.

Is a queue central? Only for a customer whose recurring outcome is “identify which cases require my attention, process them and record the result.” The selected documents do not establish that as the common job across researchers, commercial users and integrators. A researcher may need exploration and a defensible export. An account manager may primarily need exceptions on known accounts. A developer may never use the customer case interface.

Automatic monitoring is already accepted, but that establishes background observation and delivery—not a feed as the default home, a CRM, or compulsory daily triage. Similarly, the backend’s sophistication does not imply a graph browser as the customer interface.

The relevance question therefore should not be one global choice between narrow matches and broad coverage. A coherent recommendation is:

- Preserve access to the supported matching set in search.
- Let users choose what a monitor covers and which changes deserve interruption.
- Make shortlisting an explicit private decision.
- Explain priority only where the evidence supports that explanation.
- Deliver required corrections independently of ordinary relevance preferences.
- Keep API completeness separate from human notification selectivity.

This allows broad discoverability alongside selective notification without promising an unsupported universal relevance score.

A minimal customer information architecture could be Explore, Monitoring, Saved, Developer, Account, with a shared case-detail view accessible from each relevant surface. Explore supports search and exports. Monitoring holds configured monitors, their current status and resulting updates. Saved holds explicitly retained cases or collections. Developer remains a first-class destination with the same substantive data capabilities and clear machine delivery semantics. Industry/job tailoring can change vocabulary, defaults and relevant fields within these surfaces.

That is a recommendation to test, not an adopted navigation decision. In particular, Saved requires a real durable retrieval contract: the current loaded-page attention filter cannot supply it. Full task management should remain an explicit subsequent decision.

Structured onboarding first fits this approach: select the job, supported scope and monitoring preferences; inspect a real result; then activate the chosen monitor. A later conversational interface can configure or operate those same capabilities.

The unresolved evidence concerns the intended first-session outcome, whether users begin with known establishments or discover unknown ones, how much work happens inside this product versus existing tools, and whether repeated review is actually valuable. The current specification’s manual-change behavior also needs revision to implement the already accepted monitoring decision.

Best next question from critic: “For one concrete business user, what should their first useful session accomplish: find a few previously unknown businesses worth investigating, establish monitoring for businesses or a territory they already care about, or create a shortlist whose follow-up they will manage here?”

### Coordinator synthesis and pending user discussion

A customer queue-first organizing principle is not currently justified across the accepted equal business-user/API scope. Proposed core customer workflows are discovery, evidence-backed investigation, monitoring and handoff/integration. A result list, notification feed and saved collection should each have explicit meanings; full task/CRM workflow is an additional customer job requiring an actual decision. The backend's value comes from admitted acquisition, normalization, supported identity/event interpretation, provenance, currentness/correction, useful coverage and reliable reusable delivery; relevance ranking is a qualified layer over that, not a universal data visibility filter.

Proposed hybrid for later IR-005: broad inspectable search/data access, optional explained ranking, separately selective monitor/digest policies, and mandatory corrections independent of ordinary relevance. This is a recommendation only; it is not an adopted global threshold. Preserve per-surface populations/counts/unknowns and technical cursor semantics separately from human reading/triage state.

Pending user question: Should the business workspace primarily help users discover, investigate and monitor activity, handing results to their existing tools, or should it also be where they manage follow-up work? Ask for missing concrete workflows before finalizing navigation or relevance defaults. IR-006 remains the working structured-first/conversation-later sequence. No source study, canonical review reopening, implementation, external action or new spec acceptance occurred in this bounded critique.


## 2026-11-12T21:20:12Z — engine-first continuation supersedes the queue-first cursor

The founder identifies the canonical, continuously maintained cross-source/cross-domain knowledge graph and reusable discovery/semantic/data engine as the product; full shared-API administrative workbench is the first app. The entire statement is preserved in ENGINE_VISION_2026-11-12.md. Current research/design and interactive cursor: ENGINE_REDESIGN.md. Preserve earlier answers; distinguish this explicit sequencing revision from retroactive consent to previous scope. IR-005 customer relevance/queue defaults and IR-006 customer onboarding are downstream; do not force them before ontology and engine design. IR-002 monitoring/digests and IR-004 explained relevance remain application directions whose timing needs later reconciliation, not engine release constraints. IR-003 unified product remains compatible.

Next interactive batch concerns a bounded ontology horizon, a contrasting generalization proof and operating constraints. First review the actual founding strategy and initial primary engineering evidence. Technical stack choices are research/design duties; do not make the founder select database vendors without evidence. Exact reviewed v0.5 stays unchanged until a coherent technical successor and affected independent review are ready.


### 2026-11-12T21:27:42Z — initial engine interpretation reviewed; interactive decisions pending

The bounded initial assessment is complete: `docs/planning/ENGINE_ASSESSMENT.md`; full preserved founder statement: `docs/planning/ENGINE_VISION_2026-11-12.md`; remaining concrete D1–D7 program and pending ER-01/ER-02: `docs/planning/ENGINE_REDESIGN.md`. Both bounded analysts and the fresh independent interpretation reviewer are finished. One grouped roadmap clarification was applied. Current cursor is the two actual founder questions about ontology horizon and production-autonomy policy; no answers are inferred. Future deep design/successor work remains active, not completed. Resume from actual replies and this plan, not the obsolete customer-queue interview or old ticket chain. Reviewed v0.5 canonical/packet hashes are unchanged.


## 2026-11-12T21:48:34Z — authorized phase2 research/design operationalization

Founder answered ER-01/ER-02 and directed proceeding with the second-phase meta-plan, adding careful Aletheia, Episteme/Episteme-r2 and Eleutheria probes and inter-project redundancy/reuse assessment. Current authority is `docs/planning/engine-phase2/META_PLAN.md`, with scoped `research-ledger.md`, `units.json`, `execution.json` and `OUTLINE_TRACE.md` in that directory. Recover this phase2 ledger, not the historical root DONE/O6 cursor. Initial read-only probes A201–A203 run in fresh Astra High contexts; root alone owns canonical/shared state. Explicit synthesize-spec plan/run modes and scoped state preserve the original frozen program without repurposing its IDs or runner. See META_PLAN for dispatch/verification adaptation. No new source/external/build act follows. Continue through research/design and independent review; final exact adoption remains the concrete reviewed-packet step.
