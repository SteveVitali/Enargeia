# Enargeia research and design meta-plan

Version 0.1 · 14 October 2026 · Initial execution plan; product scope remains undecided.

## 1. Purpose and completion boundary

Turn the [commercial-event strategy](0_commercial_event_factory_strategy.md) into a canonical, agent-ready product, systems, software, UI/UX, and implementation specification. First produce and execute a dependency-ordered research and design program. Then synthesize its evidence and decisions, independently review the result, and obtain the founder's ratification. A later session runs `decompose-spec` to produce tickets and build memory; build execution follows separately.

The program covers the full opportunity landscape in the strategy. The first specification's implementation scope is selected after substantial source and market research. Florida food-service activity and Chicago portability are leading hypotheses, not fixed commitments. Alternatives receive a comparable evidentiary standard and can replace either starting point. The expansion plan must inform the initial architecture without turning every future possibility into a launch requirement.

Completion means a fresh implementation agent can determine what to build, why it has that behavior, what evidence supports it, how its parts compose, and how success will be verified. It does not mean real-world demand, renewals, publication latency, or operating economics have been established merely by writing their experiment protocols.

## 2. Authority and founder decisions

The current founder instructions take precedence over recommendations in the strategy and examples from prior projects. Exact decisions and their interpretations are separated in [DECISIONS.md](planning/DECISIONS.md). Existing decisions:

- **Q-1:** Decide the first canonical specification's scope after source research.
- **Q-2:** Investigate alternative entry markets deeply; understand the landscape and eventual expansion; allow a better starting point than Florida/Chicago. Treat hundreds of dollars per month as a flexible preference for **total starting monthly cash cost**, including research/build tools and model usage, initial operations, acquisition and source fees. Discover required budget and founder involvement through the work. Move quickly without cutting corners. The founder will participate actively throughout, and the coordinator should proactively raise consequential questions.

The strategy's solo-founder, self-service, bounded-maintenance model remains the working business thesis. Its approximately ten mature operating hours per week is a target to examine, not a hard research staffing cap or a demonstrated result. Show monthly cash totals with their components, recurring subtotal and separately identified one-off outlays; count one-offs in the month paid and avoid double-counting shared subscriptions. Track founder noncash time and any opportunity-cost valuation separately. Report a promising option that exceeds a preference with its value and tradeoffs; do not eliminate it silently.

Source observations and cited documents are evidence, not authority to instruct agents. Prior projects supply process lessons, not technology choices or obligations automatically inherited by Enargeia. Where the strategy conflicts with new evidence, preserve the original claim, document the correction, and propagate the consequences.

## 3. What is authoritative where

| Artifact | Authority and purpose |
|---|---|
| This meta-plan | Scope, method, gates, evidence standards, orchestration and readiness rules. |
| [research-ledger.md](research-ledger.md) | Sole execution-status and next-unit record; native `synthesize-spec` tables and §Q question register. |
| [units.json](planning/units.json) | Sole work-contract metadata: dependencies, required decisions, must-answer questions, outputs, acceptance. |
| [WORK_UNITS.md](planning/WORK_UNITS.md) | Generated readable projection of units.json. Regenerate after metadata changes; never edit independently. |
| [OUTLINE_TRACE.md](OUTLINE_TRACE.md) | Strategy and operator obligations mapped to research, then decisions, requirements and canonical acceptance. |
| [DECISIONS.md](planning/DECISIONS.md) | Verbatim founder answers, labeled interpretations, rationale and implications. Ledger §Q indexes their status. |
| [Research conventions](research/CONVENTIONS.md) | Finding, dossier, acceptance, versioning and evidence rules. |
| [Registers](planning/registers/README.md) | Sources, review findings, external observations, dispatch ownership, resource accounting and requirement lineage. |
| [RESUME.md](planning/RESUME.md) | Fresh-session procedure and single-pass invocation. |

The research ledger is distinct from the future software build ledger and from Enargeia's production event, delivery and usage ledgers. The canonical specification will name its normative companion contracts and precedence rules explicitly. Research notes remain evidence; they do not become competing versions of the specification.

## 4. Comparable research across entry markets

A candidate is a **buyer × recurring job × event × geography × delivery proposition**. A data category alone is not a market. Per Q-6, use a US-centered deep comparison with international screening; deepen international candidates when evidence could materially alter entry selection or expansion design. Begin with eight branches; add substantive dossiers when evidence identifies a distinct opportunity that these branches do not cover:

1. Food-service lifecycle and ownership/activity signals.
2. Commercial construction, development and tenant changes.
3. Contractor credentials and observed activity.
4. Public-sector purchasing intent and procurement transitions.
5. Institutional and nonprofit facility/capital activity.
6. UCC and equipment-related administrative activity, with truthful claim boundaries.
7. Other licensed-business or facility lifecycle markets.
8. Normalized records and reliable change infrastructure for specific developer applications.

Each branch must identify concrete buyers, current substitutes and competitors, event semantics, source access and intended-use constraints, contact requirements, territory/buyer density, acquisition routes, cost/workload sensitivities, a self-service workflow, growth options and its strongest bear case. Evaluate nonexclusive-feed saturation: more competing customers pursuing the same sparse events can reduce per-customer value, while complementary buyer types may use those events for different purchases. Model this by territory and event density rather than assuming unlimited resale creates unlimited demand. Primary-source competitor documentation establishes advertised behavior; it does not establish audited performance or demand. Direct public files plus ordinary software and AI-assisted research are relevant baselines.

The source portfolio spans statewide structured licensing, municipal open data, city/county permitting fragmentation, system migrations, document-heavy institutional records, and paid official bulk sources. Initial research cells include Florida, Chicago, Seattle, Austin, New York City, California/Washington contractor systems, Texas UCC with a comparator, and selected government/nonprofit/non-food regimes. A3 selects and justifies additional or replacement cells using official provenance and buyer relevance.

Every market gets depth; depth does not require exhaustive profiling of every jurisdiction. At least one real feasibility probe per viable branch is required, followed by a deliberately contrasting source regime where transfer assumptions matter. Access failure is an observation, not a finding of commercial infeasibility. A conclusive disqualifier can justify stopping a probe only with evidence and an explicit disposition; unavailable data cannot be converted into a shallow comparative ranking. The founder resolves material exceptions to the common research standard.

### Three levels of source evidence

**Qualification:** Trace official authority, current resource links, population, record families, history, interface, restrictions and candidate buyer use. Capture unknowns and terms without presuming commercial rights.

**Feasibility:** Retrieve permitted bounded current/historical data; retain lawful manifests and hashes; inspect schemas, keys, categories, missingness, dates, geographic roles, duplicates and joins; build conservative candidate cases; measure effort and permissible contact routes. Document sampling and denominators. Preserve sensitive fields outside shared fixtures or exclude them.

**Prospective observation:** Repeated timestamped collection, frozen as-delivered evidence, source changes and buyer timing. Begin admitted observations early where they can change selection. Log the earliest defensible readout and the actual observations obtained. Do not backdate publication or observation from application dates. This meta-plan schedules no background automation by itself; ongoing collection must have an explicit execution arrangement.

Unresolved waiting-time evidence becomes an observation obligation with an owner, readout condition, next action and the decision it blocks. A research note can be complete while the real-world claim remains unknown. The scope gate may authorize an experimental build with explicit surviving commercial gates; it cannot declare those gates passed.

## 5. Waves and decision dependencies

| Wave | Work | Exit and what it enables |
|---|---|---|
| 0 | A: recover inputs, extract obligations, map source/market cells, establish profiling conventions | Reproducible inputs, complete first-pass coverage and actionable source briefs. |
| 1 | B: rights/access framework, comparable buyer/competitor/economic protocol, temporal evaluation | Shared methods before empirical comparisons. |
| 2 | C: deep source probes across publishing regimes | Actual source evidence and limitations; independent note acceptance before dependent dossiers. |
| 3 | D: eight market dossiers | Comparable business propositions, evidence ranges, countercases and unresolved discriminating experiments. |
| 4 | E: comparative selection, expansion/generalization, independent challenge, founder decision | **Q-3:** initial wedge, fallback, scope/depth, expansion direction, experimental assumptions and any depth exceptions. |
| 5 | F–I: domain/data, software/operations, product/UX, and evaluation design | Executable contracts for selected scope plus evidence-based expansion constraints. |
| 6 | J: cross-system convergence, expansion stress test, founder design judgments | **Q-4:** resolve consequential architecture, quality/yield, operating-cost and UX tradeoffs before synthesis. |
| 7 | O: canonical assembly, independent review, corrections, readiness audit, ratification, handoff | Canonical specification packet and exact later decomposition instructions. |

Dependencies in units.json take precedence over the table's broad wave order. Independent research can fan out; a dependent design cannot assume a pending result. Within F–I, partial-order execution permits useful work without waiting for an entire stream. Intermediate convergence passes produce notes; only O1 invokes final specification synthesis.

The initial plan is deliberately extensible. Add probe, design or repair rows when uncertainty warrants them; each gets a contract, prerequisites, ownership and evidence criteria before dispatch. Record changed dependencies and affected conclusions. No calendar completion promise or arbitrary maximum number of passes applies.

## 6. Scope and expansion decision

E1 compares concrete propositions with evidence ranges across actionability, case density, contactability, alternatives, repeat demand, acquisition, implementation effort, operating burden and expansion value. Resolve hard feasibility conditions before balancing softer preferences. Avoid a single precise weighted score that conceals uncertainty or lets reuse compensate for an unusable first product.

E2 models adjacent customers, events, sources, jurisdictions, publishing regimes and delivery products. Each expansion edge names what reuses, what changes, incremental customer value, new policy obligations, added support/review burden, and the observation that would justify it. Compare geographic and domain expansion on the same terms, including saturation among competing customers and potential reuse across complementary buyer types. Distinguish shared parser/platform mechanics from shared business semantics.

E3 independently challenges the favored entry market and the strongest alternative, including the possibility that normalized data is itself a viable initial product. At E4 the founder selects or requests more evidence. The decision specifies an initial wedge, fallback, full-design scope, future interfaces/constraints, deferred branches, revisit triggers and the empirical gates that remain. It need not preserve Florida or Chicago.

## 7. Required design depth

Every selected subsystem needs responsibility, alternatives considered, typed interfaces, data/storage model, state transitions, producer/consumer ownership, dependencies, failure and recovery behavior, security/policy obligations, resource expectations, acceptance criteria and build-stage placement.

Critical cross-system scenarios include source replacement, fiscal rollover, partial snapshots, late/backfilled records, source corrections, ambiguous identity, merge reversal/splits, case reassignment, policy suppression, delivery retries and provider/billing reconciliation. Walk each from source evidence through the actual customer and operator surfaces. Already downloaded CSVs cannot be recalled; correction duties must describe feasible notification, replacement, suppression and synchronization behavior.

The initial ontology must be justified by selected sources and expansion stress cases. Preserve institution/jurisdiction, legal party, brand, site/unit, establishment episode, administrative record and customer case distinctions where required; do not instantiate every possible future entity without a supported use. Separate observation, assertion, resolution decision and commercial-event version. Distinguish effective, publication, observation and inference time and preserve unknown precision.

Design the operator experience as carefully as customer screens: admission, quarantine, semantic drift, bounded adjudication, merge/split review, suppression, replay, budget/workload visibility, delivery failure and incident recovery. The operating model must account for the manual work those screens invite.

UX passes cover jobs and information architecture, public evidence/coverage, signup and purchase, activation, case work queues and timelines, uncertainty, absent contacts, empty or sparse territories, stale/incomplete data, corrections/retractions, saved filters, export/digest failure, billing/cancellation, developer journeys where selected, accessibility and responsive behavior. Preserve wireframe/prototype sources so reviews are repeatable.

Select languages, runtimes, database/storage, orchestration and vendors on measured needs, founder familiarity, maintenance burden and cost. Produce current pinned choices and alternatives at design time, with refresh conditions. The strategy's proposed stack is a candidate. Small disposable probes and executable schema/interface fixtures are design evidence; they do not start the production build or bypass later decomposition.

**G7 covers public/private boundaries and open-source release design.** Specify code, schema and documentation licenses separately from source-data rights; classify public runnable examples, synthetic or permitted fixtures, private product assets and restricted data. Define release timing after a coherent slice proves its contracts, leak/license checks, maintenance ownership and community support limits. Designing a release does not authorize publication.

## 8. Accounting and execution

**Current procedure:** [EXECUTION_PROTOCOL.md](planning/EXECUTION_PROTOCOL.md) prospectively supersedes conflicting internal packet-certification, routine receipt/readback and historical-intake procedures. It preserves this plan’s substantive scope, acceptance, external-source safeguards and founder gates. Read [ACTIVE_WORK.md](planning/ACTIVE_WORK.md) for the bounded current task; historical WIP is not a mandatory startup packet.

Use `synthesize-spec mode=run` for exactly one ready work unit in a fresh context. Read-only fan-out inside that unit can investigate independent sources. The baseline runs one writing unit at a time. The coordinator owns shared ledger, dispatch and requirement allocation; workers own only their assigned note and intermediate files. Any future parallel row execution requires explicit disjoint writes and a single coordinator closing shared state.

Before dispatch: validate the ledger and graph; confirm prerequisites and required operator decisions; allocate requirement IDs; run `plan.py brief ID` and persist its current output at `docs/planning/briefs/ID.md`. Supply selected accepted-note anchors and the allocated REQ range rather than the full unit catalog or all predecessor notes. Split an oversized contract into explicit ledger units; never make a brief fit by silently omitting required inputs. Record agent identity, lease/heartbeat and output location. During work: save evidence and WIP incrementally. At close: inspect substantive answers, citations, limitations and acceptance; route every finding and unknown; merge shared-register entries; close the row with its note; advance state using the actual clock; validate again.

The same agent writing a note cannot supply its only final acceptance evidence on a consequential claim. Use independent citation/substance spot-checks before dependent work; failed checks reopen the conclusion and create an explicit repair unit. Review coverage, coherence and provenance, not just file existence or word count.

Keep the native work-status vocabulary: `open → in-progress → done | blocked-on-operator | dropped(reason)`. `done` means the investigation/design contract was accepted, not that a market was proved or a proposed choice adopted. Waiting observations live in their own register. Prefer a completed negative investigation with an explicit disposition to dropping a difficult candidate. A genuine scope exclusion needs a verbatim founder ruling in a Q decision section, an adjacent coordinator annotation on its own line exactly `scope-exclusion: ID` using the affected unit ID, and a matching `scope-exclusions.csv` entry. The annotation indexes the ruling; it is not authorization. Record affected obligations, replacement or removal, and dependency treatment. Retain the dropped row and history; explicitly remove or reroute its dependencies because a dropped row never satisfies a prerequisite. No exclusion is authorized in this initial packet.

This is an explicit Enargeia adapter to the native all-rows-done rule: O1 requires an accepted note or validated authorized exclusion for every non-O unit. Final program DONE requires the same reconciliation and accepted completion of **all mandatory O1–O6 units, which cannot be excluded**. Exclusions never count as completed research or evidence. Reconcile scope, obligations and every dependent edge before synthesis and final closure; even an open dependent cannot retain a dropped prerequisite.

`pauseRequested` records an actual operator pause. A pending consequential decision is a `blocked-on-operator` row and a §Q entry; do not set operator-pause flags on the founder's behalf. Continue independent ready work where possible. Ask focused questions with options, a recommendation, consequences and the evidence that makes the choice timely. Previously answered questions remain answered unless a material new fact changes them.

Track actual and estimated total starting monthly cash cost separately, including research/build tools and model usage, initial operations, acquisition and source fees. Show recurring and one-off components and record founder noncash time separately. Unknown usage is `not measured`, never zero. Preferences are not procurement authorization. Any specific purchase, outreach, account, deployment or publication action uses the applicable authorization process at the point it becomes concrete.

## 9. Traceability and review

Maintain `operator/strategy obligation → work unit → finding/evidence → decision → requirement → canonical contract/acceptance → later ticket → verification`. The initial OUTLINE_TRACE is a coverage seed, not an assertion that the strategy has been exhaustively atomized. A2 independently extracts missing and compound obligations, including unnumbered constraints. All existing IDs are stable; additions append.

Research findings preserve both their evidence class (documented, advertised, observed sample, proposed, unverified) and verification status. Proposed requirements are not automatically mandatory. A coordinator-allocated stable requirement ID survives synthesis; adoption, revision, rejection and deferral get explicit dispositions and rationale. Notes are versioned, source locators survive synthesis, and contracts adopted by reference remain available in the packet.

Fresh reviews use the brief, evidence, candidate spec and ledger, without the author's conversational rationalizations. Review lenses cover business/model viability, source semantics and rights, architecture/data/security, UX/operations, and executable completeness. A review can emit several clearly separated lenses in one bounded output; split into independent units if the scope exceeds a fresh context. Preserve original findings and every disposition.

## 10. Specification readiness and handoff

O4 audits all of the following:

1. Every strategy/operator obligation is implemented in the specification or explicitly dispositioned; every non-O unit has an accepted output or validated authorized exclusion with its ruling, register entry and dependency treatment. O1–O6 remain mandatory and cannot be excluded.
2. Every adopted requirement has a stable ID, exact contract location, acceptance hook, owner/seam and required verification layer. Compound requirements retain all their legs.
3. Every source-dependent contract uses verified particulars or an explicit gated unknown; no guessed endpoint, key, chronology, permission, event volume or customer demand appears as fact.
4. Every subsystem and customer/operator journey has real composition responsibilities; schemas, APIs, wire names, failure states and corrections agree.
5. Evidence locators, promised appendices and normative companion contracts exist. No load-bearing contradiction or unresolved accepted review finding remains.
6. The build-stage graph is acyclic; prerequisites and human/environment/elapsed-time duties have owners, evidence requirements and landing points. Skeleton work beyond gates is identified without prematurely authoring tickets.
7. Engineering, fixture, staging, live, public and human/empirical evidence are distinguished. Commercial validation is neither inferred from tests nor required to be fabricated before an experimental product can be specified.
8. Initial-product scope, expansion constraints, cost/workload tradeoffs and retained commercial hypotheses are clear enough for founder ratification.

O5 presents the concrete reviewed packet and remaining decision dispositions for ratification. Answers opening new work create a new round before canonical status. O6 writes the exact `decompose-spec` handoff with pinned specification identity, skill version/identity, requirement pattern, normative companions, invariants, phase gates, acceptance layers and suggested dispatch sizing. Reconcile current skill defaults rather than copying old invocations blindly. The build's full verification/reconciliation tail is recommended for this cross-system product, with its live-state responsibilities specified.

Do not create build tickets, run `decompose-spec`, initialize the build ledger, or start `orchestrate-build` during this upstream program. The later session owns those artifacts. A1 verified that this folder already has a Git checkout. Use reviewed local commits for authored planning/research outputs and permitted small captures, retaining original input hashes. Independent backup and restore assurance remain explicit observation obligations; a configured remote alone does not establish them.

## 11. Compatibility and known limits

The packet follows the current local `synthesize-spec` and `build-memory` research contracts, with the explicit scope-exclusion adapter above. The stock planning validator checks ledger freshness; it does not prove graph correctness, substantive research, or gate authorization. The additional `planning/tools/plan.py check` checks structural relationships, status prerequisites and recorded exclusion mechanics. Neither checker proves evidence quality, source truth, adequate research depth, or the meaning and authority of a founder ruling; substantive review remains required.

Start with coordinator-led fresh-unit dispatch, using RESUME.md. The generic `drive-build.sh` currently recognizes `nextUnit` but its prompt includes build-only PHASE LOG, RETURN PASS and run-ledger assumptions. Unattended research orchestration is not declared validated. Do not modify shared skills as part of this program; any automation adaptation is separately scoped and tested before reliance.

The ratification mode freezes research state. O6 is a documentary handoff step; if using the skill's combined ratify operation, perform its handoff write within that operation and record O5/O6 closure together before the final freeze. Do not freeze at O5 and then leave O6 falsely outstanding.

## 12. Process evidence

The initial orientation inspected the following local precedents. They inform the method, not claims about those products' current readiness:

- [Rhēma research ledger](/Users/stevenvitali/Rhēma/docs/2_research-and-design-ledger.md) and [decomposition handoff](/Users/stevenvitali/Rhēma/docs/6_ticket-decomposition-prompt.md): product/UX research, operator rulings and gated build scope.
- [HarnessHarness program](/Users/stevenvitali/MetaHarness-harnessharness/docs/3_MetaHarness_Meta_Plan_and_Research_Ledger.md) and [ledger](/Users/stevenvitali/MetaHarness-harnessharness/research/LEDGER.md): dossiers, cross-track synthesis and decomposition readiness.
- [Eleutheria historical gap audit](/Users/stevenvitali/Eleutheria/docs/research/_meta/GAP_ANALYSIS.md): research detail and source locators can disappear in synthesis; audit executability.
- [Episteme planning protocol](/Users/stevenvitali/Episteme/docs/build/planning/2026-09-30_planning-ledger.md): must-answer questions, durable intermediates, independent coverage and citation/substance audits.
- [synthesize-spec](/Users/stevenvitali/agent-skills/skills/synthesize-spec/SKILL.md), [decompose-spec](/Users/stevenvitali/agent-skills/skills/decompose-spec/SKILL.md), [orchestrate-build](/Users/stevenvitali/agent-skills/skills/orchestrate-build/SKILL.md) and [build-memory layout](/Users/stevenvitali/agent-skills/skills/build-memory/layout.md): current handoff contracts.
