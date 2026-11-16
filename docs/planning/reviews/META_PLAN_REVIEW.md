# Independent meta-plan review

**Latest verdict — 2026-10-14T15:30:48Z: all five findings are closed.** The repaired packet passes this targeted independent recheck. See [Independent repair recheck](#independent-repair-recheck) for evidence and reviewed identities. The original verdict below is retained as the historical review, not the current status. This is review closure, not founder ratification or evidence that research has been executed.

Reviewed: 2026-10-14T15:20:58Z. Reviewer: `/root/meta_plan_review`, with a separate read-only strategy-coverage pass by `/root/meta_plan_review/coverage_audit`.

## Verdict

**Revise before treating this packet as fully executable.** The plan substantially addresses deep alternative markets, replaceable Florida/Chicago hypotheses, expansion-informed architecture, empirical limits, founder decisions, and the later specification/decomposition boundary. There is no evident dependency cycle in the seeded graph. Five targeted findings remain: one executable-state contradiction, three substantive coverage/interpretation gaps, and one fresh-context inefficiency. None requires executing research or changing the original strategy. This review is not founder approval of the plan or any downstream choice.

Reviewed identities:

- `docs/1_meta_plan.md`: SHA-256 `8eec400d81f5d8c9bf590e5465774ff453fe9b824fade5835e029d5841f49f2f`
- `docs/planning/units.json`: SHA-256 `0c12ed59839b60ecb8c2d6a8e7945978d65661d805a3c5d8965f7f7f7cf8a115`
- `docs/planning/tools/plan.py`: SHA-256 `45e3afaa80b1031f898ffd1212fe21a7fc93b28c1f931ac3e7707c13b062d624`

Also inspected the ledger, conventions, resume procedure, decisions, register schemas, trace seed, and current local `synthesize-spec` modes. Strategy coverage used the unchanged original strategy, including §§20 and 24.5. The findings below refer to this reviewed revision; later repairs need their own verified dispositions.

## Findings

### MP-01 — Major: the authorized-exclusion path cannot finish under the checker

**References:** `1_meta_plan.md` §8 and §10 criterion 1; `planning/tools/plan.py` lines 111–139; `planning/units.json` O1 acceptance.

The prose explicitly preserves `dropped(reason)` rows with founder-approved scope dispositions and permits authorized exclusions at synthesis. The checker nevertheless requires every predecessor to be exactly `done`, includes only such predecessors in readiness, and rejects final `DONE` whenever any row is not `done`. Consequently, a genuinely dropped row either permanently blocks descendants/final closure or tempts an executor to mislabel it done or remove its history. “Reconcile authorized exclusions explicitly first” has no represented transition that resolves this contradiction.

**Repair:** Define a durable exclusion/disposition representation and how it affects dependencies and final closure. Require the actual founder ruling, affected obligation dispositions, and replacement/dependency treatment. Keep exclusions distinct from accepted evidence. Verify the normal route, an approved excluded leaf, and an excluded prerequisite with reconciled descendants; an unapproved drop must remain blocking.

### MP-02 — Major: the cost interpretation narrows the user's total monthly preference

**References:** `planning/DECISIONS.md` Q-2 exact quotation versus interpretation; `1_meta_plan.md` §2; `research-ledger.md` T5; `planning/units.json` A2, B2, G1 and G6.

The exact instruction says “total cost in the hundreds of dollars per month to start,” while the interpretation repeatedly substitutes “initial recurring cost.” Separating research, build, recurring, and acquisition spending is good accounting, but without a total monthly envelope it can conceal that their combined starting cash requirement exceeds the expressed preference. The preference remains flexible, not a cap.

**Repair:** Preserve “total initial monthly cost” in the interpretation and comparison criteria. Show component costs separately and a combined monthly cash-flow view for research/build/initial operation, with noncash founder effort separate and unknown usage explicit. Present attractive above-preference options with tradeoffs rather than excluding them.

### MP-03 — Major: the open-source product strategy has no explicit work contract

**References:** Strategy §§20.1–20.2 and 20.5, Phase 6 and W20; `OUTLINE_TRACE.md` OL-SEC-20; `planning/units.json` E2, G1 and J2.

The trace maps open-source strategy to these units, but their questions cover generalization and selecting external foundations. None requires deciding Enargeia's public/private boundary, code/schema/documentation licenses, runnable release contents, publication gate, or bounded community support. All mapped units can satisfy their current contracts while this strategic branch disappears. A2's later atomization is a useful backstop, not a reason to omit a known obligation now.

**Repair:** Add explicit questions, deliverables and acceptance to an existing appropriate unit or a dedicated unit. Allow an evidence-backed deferral: the present task should decide the boundary and conditions, not publish software or commit to an early framework release. Carry any support burden and distribution hypothesis into economics and expansion analysis.

### MP-04 — Major: market sizing lacks competition among customers receiving the same feed

**References:** Strategy §24.5; `OUTLINE_TRACE.md` OL-SEC-24; `planning/units.json` B2, D1–D8, E1/E2 and H2.

The strategy explicitly warns that many competing buyers pursuing the same small event population can reduce each buyer's value. Purchasing-unit counts, customer overlap, and general economic sensitivities do not explicitly require this analysis. The current contracts can count reachable buyers as independently additive and overstate attainable recurring revenue even when the source and workflow are sound. They also do not explicitly preserve the nonexclusive-feed promise in customer-facing offer design.

**Repair:** Require buyer-type × territory/event-density sensitivity, distinguishing complementary customers from direct competitors and avoiding invented numerical saturation limits. Carry the selected exclusivity/nonexclusivity promise into the offer and H2. Preserve uncertainty and propose empirical evidence where the effect cannot yet be measured.

### MP-05 — Minor: the resume procedure loads the entire contract catalog into each fresh context

**References:** `planning/RESUME.md` Orient step 2 and Select/dispatch; `planning/tools/plan.py` `brief()`.

The resume instructions first require reading all of `units.json`, although the intended worker is bounded to one row and a generator already provides its contract and prerequisite paths. Repeatedly loading 65 contracts consumes working context that should hold the selected evidence and increases unrelated-instruction noise. This is unnecessary ceremony rather than a scope defect.

**Repair:** Have the coordinator validate the full graph, then supply the current generated brief and only its relevant accepted prerequisites/decisions. Workers should load the bounded contract directly; retain access to the catalog for deliberate dependency investigation.

## Checks that did not produce findings

- The common depth standard includes actual probes, contrasts, buyer jobs, countercases, economics, contactability, and explicit exceptions; alternatives are not merely named in an appendix.
- E2 and J2 provide meaningful growth analysis and worked tests before the architecture freezes, without requiring every future domain at launch.
- Q-3/Q-4/Q-5 are real founder gates; source/market research is not represented as already executed, and specification readiness does not claim commercial validation.
- Typed identity, temporal precision, corrections, policy propagation, operator UX, composed acceptance, and surviving empirical obligations have named downstream homes.
- The baseline avoids claiming that the generic unattended driver is validated. The O5/O6 distinction is explicitly handled. The plan should retain that documented override when dispatching the stock skill.
- Note versioning, independent review, stable requirements, and normative companions substantially address synthesis loss. Acceptance must remain substantive; structural checker success alone cannot establish these properties.

## Coordinator repair dispositions

All original findings are retained above. Repairs completed on 14 October 2026; independent recheck follows below.

| Finding | Disposition | Concrete repair |
|---|---|---|
| MP-01 | Accept; repaired, awaiting recheck | `tools/plan.py` validates a scope-exclusions register, answered Q and unit-specific decision marker. Dropped rows remain historical, cannot satisfy dependencies, and require explicit graph reconciliation. O1 admits only accepted or authorized-excluded non-O units. Final O1–O6 gates cannot be excluded. Seven synthetic scenarios verified ordinary closure, authorized leaf exclusion, rejected unapproved/unrelated rulings, rejected dropped prerequisites, reconciled dependency closure and rejected premature synthesis. |
| MP-02 | Accept; repaired, awaiting recheck | Meta-plan §2/§8, Q-2 interpretation, ledger T5 and A2/B2/G1/G6 preserve the flexible total starting monthly cash preference, component costs, one-off outlays and separate noncash founder effort. |
| MP-03 | Accept; repaired, awaiting recheck | Added G7 with public/private boundaries, code-versus-data rights, release contents/gates, versioning and stewardship. G6 and J1 depend on it; J2 checks its growth consequences; trace §§19/20 and growth obligation map to G7. |
| MP-04 | Accept; repaired, awaiting recheck | B2, every D dossier, E1/E2 and G6 require buyer-type × territory/event-density saturation analysis. H2 carries the selected exclusivity/nonexclusivity promise into purchase UX. Unknown effects require sensitivities and empirical tests. |
| MP-05 | Accept; repaired, awaiting recheck | RESUME and the generator use a persisted current-unit brief, selected strategy sections and accepted-note anchors, assigned outputs and REQ ranges. Oversized work must split explicitly. F5 now consumes the selected scope and domain prerequisites rather than every entire market dossier. |

The repaired packet contains 66 units, 241 dependency edges and 72 initial outline seeds. Structural validation and the native planning freshness check pass. All 66 units remain open; these repairs do not establish source feasibility or market demand.

## Independent repair recheck

Rechecked: 2026-10-14T15:30:48Z by `/root/meta_plan_review`; the separate coverage reviewer also rechecked MP-03 and MP-04. Scope: the five original findings, their concrete repairs, and directly affected dependency, authority, and dispatch behavior. Original findings and coordinator dispositions remain unchanged above.

**Verdict: all five original findings closed; no unresolved finding or material repair regression identified in this targeted recheck.** The packet is structurally consistent for coordinator-led execution beginning with A1. The evidence standards, founder decisions, empirical obligations, and later independent specification review remain substantive future work.

| Finding | Recheck result | Closure evidence |
|---|---|---|
| MP-01 | Closed | `scope-exclusions.csv`, the decision-section marker, and documented founder-ruling requirements represent exclusions without calling them completed research. The checker permits authorized excluded non-O leaves at final closure, rejects missing/unanswered/unrelated decision records, rejects every retained dropped prerequisite, blocks premature O1, and prevents exclusion of mandatory O1–O6. RESUME and meta-plan explicitly document this adaptation to the stock skill. A machine marker is correctly described as an index, not proof of authorization. |
| MP-02 | Closed | Q-2 interpretation, meta-plan §§2/8, ledger T5, and A2/B2/G1/G6 retain total starting monthly cash cost. Components, one-offs in the month paid, shared-subscription double counting, unknown usage, and separate noncash founder time are addressed. The preference remains flexible. |
| MP-03 | Closed | G7 explicitly owns public/private boundaries, distinct code/schema/documentation/data rights, runnable release contents, publication or deferral gates, versioning, and bounded stewardship. G6 and J1 depend on G7; growth analysis and trace mappings preserve the result. The pass designs the release without authorizing publication. |
| MP-04 | Closed | B2 and every D dossier require buyer-type × territory/event-density saturation analysis and distinguish competing from complementary buyers. E1/E2 carry this into selection and growth; G6 carries it into economics; H2 carries the selected promise into purchase copy and entitlements. Unknown effects retain sensitivities and empirical evidence needs. |
| MP-05 | Closed | RESUME and generated briefs now load the bounded current-unit contract, selected source sections and prerequisite anchors. Required evidence may not be silently omitted; oversized units must split explicitly. F5 consumes the selected scope and domain prerequisites instead of requiring every complete market dossier directly. |

Independent verification performed:

- `plan.py check`: PASS; 66 units, 241 dependency edges, 72 outline seeds, 5 decision entries; only A1 is ready.
- Native `check-build-memory.sh . --planning docs/research-ledger.md`: no violations and zero reported validation warnings.
- Seven isolated, in-memory checker scenarios: ordinary completion and authorized excluded non-O leaf passed; unanswered exclusion, answered unrelated ruling without marker, retained dropped prerequisite, mandatory O6 exclusion, and premature O1 with open non-O work were rejected as expected. No planning state or approval was created by these synthetic checks.
- Read-only comparison of affected contracts, authority text, register documentation, trace mappings, and the generated brief procedure. No research, source probing, publication, decomposition, or build was performed.

Rechecked identities:

- `docs/1_meta_plan.md`: SHA-256 `68bb590c1bc3bb24ab174d3d82d7924fa22f0bf749a754010af5fbafc890457c`
- `docs/planning/units.json`: SHA-256 `d32a56743c24d46725f58808a44803e95d045c01048d7cc4f1fa0862dbeffd56`
- `docs/planning/tools/plan.py`: SHA-256 `abf728f7b26bb62be97c4f4d5952cc4538324f4f8f4dcd4147702f6749095276`
- `docs/planning/RESUME.md`: SHA-256 `6863518668bb4dffb44fe277a15859b47691d10134b63f781b69de44f56ff215`
- `docs/planning/DECISIONS.md`: SHA-256 `5dfe6e92bc9a6c216f2bfbf61252abc6803fabdbfb9fd804d1fca56a1a01da24`
