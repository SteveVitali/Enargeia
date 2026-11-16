# Enargeia phase2 research/design ledger

Status vocabulary: open → in-progress → done | blocked-on-operator | dropped(reason).
Owner vocabulary: R research · D design · A architecture · P product · S synthesis.
⚑ marks an operator-fixed constraint. **Nothing cited that was not read.**
Root is sole shared-state writer. Contracts: units.json. Plan: META_PLAN.md. Historical root research-ledger.md remains frozen phase1 evidence.

## CURRENT STATE

```
projectStatus: DONE
nextUnit: (none)
lastCompleted: O205
blockedOn: (none)
pauseRequested: false
returnPass: (none)
specOut: docs/2_canonical_design_spec_v0.9.md
brief: docs/planning/ENGINE_VISION_2026-11-12.md
round: 2
updatedAt: 2026-11-16T05:51:40Z
```

## 0. Working theses

- T1: bounded modular semantic knowledge can generalize across heterogeneous commercial domains without flattening native meaning (B201/C202/D202).
- T2: cheaper bounded machine judgments plus reusable mappings can improve maintained knowledge economics; outcomes must be measured (C201/C202/F201).
- T3: related projects contain useful contracts/lessons, but shared ambition does not prove reusable implementation or justify consolidation (A201–A204).
- T4: logical graph semantics and complete administration can be served by a workload-appropriate physical architecture (D201/E201).
- T5: least-autonomous proven stages plus eval-gated promotion can increase automation without hiding quality or human-work costs (C202/F201).

## A. Comparative project probes

| id | item | owner | status | evidence |
|---|---|---|---|---|
| A201 | Aletheia architectural/implementation probe | R | done | docs/research/engine-phase2/01_aletheia_probe.md |
| A202 | Episteme architectural/implementation probe | R | done | docs/research/engine-phase2/02_episteme_probe.md |
| A203 | Eleutheria architectural/implementation probe | R | done | docs/research/engine-phase2/03_eleutheria_probe.md |
| A204 | Cross-project overlap, redundancy and reuse assessment | A | done | docs/research/engine-phase2/04_cross_project_synthesis.md |

## B–F. Engine research/design

| id | item | owner | status | evidence |
|---|---|---|---|---|
| B201 | Bounded ontology, workload and proof charter | P | done | docs/design/engine-phase2/05_ontology_workload_charter.md; ER-04 answered; selected D203 amendment |
| B202 | Proactive data opportunity and ontology portfolio discovery | P | done | docs/research/engine-phase2/12_data_ontology_opportunities.md; one independent review PASS, exploratory recommendations only |
| B203 | First connected-knowledge proof comparison | P | done | docs/research/engine-phase2/13_first_proof_comparison.md; one independent review PASS, conditional sequence recommendation only |
| B204 | NYC first-workload recommendation | P | done | docs/research/engine-phase2/14_nyc_first_workload.md; one independent review PASS; workload subsequently selected under ER04 |
| B205 | NYC business and POI relationship scope | P | done | docs/research/engine-phase2/15_nyc_business_poi_scope.md; accepted in integrated group at documentary scope |
| D203 | NYC property/permit/places detailed amendment | D | done | docs/design/engine-phase2/15_nyc_workload_places.md; complete typed amendment; same-reviewer R1/R2 closure |
| C201 | Continuous discovery, catalog and heterogeneous acquisition | D | done | docs/design/engine-phase2/06_discovery_acquisition.md; combined review and affected corrections closed |
| C202 | Semantic knowledge, agent workflows and earned autonomy | D | done | docs/design/engine-phase2/07_semantic_agent_engine.md; combined review and affected corrections closed |
| D201 | Physical data, control, query and publication architecture | A | done | docs/design/engine-phase2/08_data_platform.md; coherent independent review and all affected findings closed |
| D202 | Canonicalization, identity, graph maintenance and correction | D | done | docs/design/engine-phase2/09_resolution_maintenance.md; coherent independent review and all affected findings closed |
| E201 | Complete shared HTTP API and administrative workbench | D | done | docs/design/engine-phase2/10_admin_api.md; one independent review/affected R1–R4 closure, N1/N2 scalar corrections verified |
| F201 | Evaluation, economics, generalization and staged proof | D | done | docs/design/engine-phase2/11_evaluation_proof.md; one substantive review/affected R1–R3 closure including exact E study extension |

## O. Spec synthesis, review, adoption and handoff

| id | item | owner | status | evidence |
|---|---|---|---|---|
| O201 | Canonical technical successor synthesis | S | done | docs/2_canonical_design_spec_v0.6_draft.md; all A–F accepted, exact packet assembled; O202 review/affected correction closed |
| O202 | Independent integrated substantive review | S | done | docs/design/engine-phase2/12_integrated_review.md; same reviewer O202-recheck.md closes sole R1 |
| O203 | Affected corrections and verification | S | done | docs/design/engine-phase2/13_verification_handoff_candidate.md; exact checks, R1/C1 closed |
| O204 | Exact founder adoption | P | done | docs/planning/engine-phase2/O204-acceptance.json; actual exact v0.9 acceptance |
| O205 | Accepted successor/decomposition handoff | S | done | docs/design/engine-phase2/15_handoff.md; one independent handoff review PASS; exact O205 acceptance |
| O206 | Selected-workload canonical amendment | S | done | docs/2_canonical_design_spec_v0.7_draft.md; exact packet/qualified checks and one integrated review/affected recheck accepted |
| O207 | Consolidated ER06/ER07 first-complete-milestone amendment | S | done | docs/2_canonical_design_spec_v0.8_draft.md; exact O207 handoff; one review and affected R1/R2 closure |
| O208 | Post-walkthrough milestone/method refinement | S | done | docs/2_canonical_design_spec_v0.9_draft.md; one independent review and affected R1/R2 closure; exact O208 handoff |

## Q. Operator decisions register

| id | question (abridged) | decision | unblocks / new rows |
|---|---|---|---|
| ER-01 | Eight-family long-term horizon | accepted planning horizon; prioritize later; tentative probably preserved | B201 |
| ER-02 | Autonomy | least autonomous robust/proven method first; eval-driven incremental autonomy | C201/C202/F201 |
| ER-03 | Initial money/human-work operating constraints | answered: compare pilot/growth scenarios; budgets remain undecided | B201/D201/F201 scenario comparisons |
| ER-04 | First contrasting semantic proof | answered: U.S.-only/NYC-first property-context+permitting start; business/POI inclusion important where supportable, research/sequence judgment delegated | B205/D203/O206 |
| ER-05 | Exact successor adoption | answered: “Yes, I accept this design.”; exact reviewed v0.9 accepted | O204 done; O205 |
| ER-06 | First-milestone semantic assistance | answered: useful system-generated source-meaning/ontology-mapping drafts required for supported classes; review/activation remain separate | O207 integrated; actual proof remains gated |
| ER-07 | First-milestone entity-resolution proof | answered: independently evaluated bounded real-source same-entity resolution for one defined type, positive/negative/ambiguous cases and tested merge/split reversal | O207 integrated; actual proof remains gated |

| ER-08 | Business/POI milestone and research refinements | answered: useful bounded actual relation task joins milestone1; explicit iterative research/complexity tradeoffs; exact replies in ADOPTION_WALKTHROUGH.md | O208 |
| ER-09 | Independent human evaluation protocol | leave current protocol for now; possible frontier-model assistance/replacement deferred, no equivalence or waiver | O208 retains current duty |

## Change log

- 2026-11-12T21:46:45Z — Phase2 plan/run initialized; A201/A202/A203 bounded probes in progress. No new research row done; original phase1 acceptance unchanged.
- 2026-11-12T21:55:01Z — ER-03 answered: compare pilot/growth scenarios; actual budgets remain undecided.
- 2026-11-12T22:02:59Z — A201–A203 candidates frozen; A204 integration starts under the declared comparative review group. No acceptance inferred.
- 2026-11-12T22:05:00Z — B201 independent ontology/workload drafting starts; accepted A204 remains prerequisite for its final integrated charter.
- 2026-11-12T22:11:08Z — C201 independent primary-documentary research and generic contract drafting starts; B201 remains required before acceptance. Registered inherited primary identities and v0.5 pins match.
- 2026-11-12T22:14:23Z — A201/A202/A203/A204 done: one independent comparative review PASS;17 proposed requirements retained unratified. B201 charter and C201 independent discovery work continue.
- 2026-11-12T22:15:15Z — C202 primary semantic/agent research and contract drafting starts from accepted A204; B201 handoff remains required before freeze.
- 2026-11-12T22:30:40Z — B201 done after one independent review and affected R1/R2 corrections; ER-04 remains explicit. C201/C202 may integrate accepted charter and continue.

- 2026-11-12T22:34:40Z — B201 dependency handed to C201/C202; actual semantic handoff alignment underway. ER-04 informed alternatives asked; independent D201 evidence starts, no selection inferred.

- 2026-11-12T22:40:23Z — C201/C202 final candidates in one substantive independent review; isolated C201 standards schema check passes with no runtime claim. D202 independent logical design starts while physical dependency matures.

- 2026-11-12T22:58:56Z — C201 corrected native bootstrap/unknown-state contracts pass13 structural instances, affected independent recheck active; C202 logical executable/activation correction active. D201 complete provisional physical candidate passes qualified schema/SQL grammar checks, dependency reconciliation and review remain. D202 method/contracts drafting continues.

- 2026-11-12T23:15:50Z — C201 R2/R3 and C202 R2/ABI corrections reviewed; one bounded C202 positive-journey reference/evidence/clock residual remains, being repaired.178 structural examples passed but do not close semantic residual. D201/D202 complete provisional candidates; E201/F201 drafting. ER-04 unanswered.

- 2026-11-12T23:26:38Z — C201/C202 accepted and installed after one substantive review and affected R1/R2/R3 closure;52 unratified phase2 requirement proposals retained. Current-state/source/model/human/runtime/J01 proof remains at gates. D201/D202 physical/semantic convergence next; E201/F201 first complete provisional candidates exist.

- 2026-11-12T23:30:10Z — Prospective D201/D202 coherent data-core review group recorded after C-package closure. Both authors converge accepted native/semantic ports and actual physical/operator joins before one fresh review; ordered acceptance remains mandatory.

- 2026-11-12T23:57:10Z — O201 begins accepted-foundation normative synthesis in fresh Astra High context; dependent D/E/F chapters remain provisional until accepted handoff. This parallel draft is not final specification readiness or adoption.

- 2026-11-13T00:03:36Z — One D201/D202 substantive review frozen with four concrete integration findings: nativeV2 handle persistence, multi-scope atomic/causal state, actual delivery/result identity, exact digest/retry subjects. D201 owns core corrections; D202 affected convergence follows, then same reviewer affected recheck. No architecture reversal or repeated upstream research.

- 2026-11-13T00:40:19Z — Corrected data-core review closes R1/R2/R4 and R3 owner design; narrow delivery channel fixture remains. Actual validator rejects invented shared_admin F1 channel; correction must use existing console channel or an explicit valid mapping, never widen source authority. E201 affected ports and F201 methodology/ABI conservation converge; their independent original-first criteria are ready. O201 foundation frozen pending accepted producers.

- 2026-11-13T00:45:35Z — D201/D202 accepted and installed after one coherent independent review and affected R1–R4 closure.59schema/109SQLgrammar/23declaredpreimage checks qualified; actual empirical gates unpassed.71phase2 proposals remain unratified. E201 final API/admin review then F201 evaluation/conservation review; O201 synthesis awaits accepted handoffs.

- 2026-11-13T01:01:25Z — One E201 substantive review frozen with four grouped corrections: complete domain edit/read bodies, first-use preconditions and unknown-outcome lookup, capability enum, actual fixture permission closure. Accepted D-core remains closed. O201 accepted B/C/D narrative is complete; E/F final accepted integration remains.

- 2026-11-13T01:47:31Z — E201 accepted and installed: complete84capability/79producer-row shared API/admin contract,478operations and43synthetic steps. One substantive review/affected R1–R4 closed; two narrow metadata/time corrections verified.92new proposals remain unratified. F201 final accepted-producer integration/review next; no runtime or human proof inferred.

- 2026-11-13T02:05:29Z — One F201 substantive review requests three grouped corrections: lossless statistical-method API binding, strict refusal/native-grain oracle alignment, and separate economic sensitivity branches/attempt units. F201 owns methodology/oracles/economics; E201 owns the narrow typed consumer extension under the same affected F review. Accepted E/upstream assurance remains intact; no full re-audit or empirical claim.

- 2026-11-13T02:30:53Z — F201 and narrow E201 statistical consumer extension accepted/installed after grouped R1–R3 and exact permission/native-grain residual closure. All A–F design contributions are accepted;96phase2 proposals remain unratified. Original112/552/9OBS/RC/source/native/fulltail preserved. Final O201 synthesis, O202 integrated review/O203 verification remain; no empirical/source/human/adoption gate passed.

- 2026-11-13T02:41:34Z — O201 complete draft installed with23chapters/AppendicesA–F,208literal requirements and20newOL landings;20mandatory typed companions/27total phase2 design companions and retained152entries. Exact identity/selector assembly checks pass. O202 fresh integrated review and O203 final verification remain; no founder adoption or runtime proof.

- 2026-11-13T03:03:22Z — O202/O203 complete: sole integrated R1 resolved by17exact documentary aliases, same reviewer affected recheck accepted; four delimiter repairs. Actual parser208/208,217current file identities,109mandatory JSON selectors,678conservation checks with8affected reuse checks, and17positive/fournegative relocations pass at their static scopes. All20new outline landings recorded. Current human step is ER-04 and exact O204 adoption; O205 remains open. No decomposition, implementation or empirical/source gate passed.

- 2026-11-15T19:45:21Z — Founder requests all planning files in Zed and careful joint ER-04 discussion. Tentative A>B>C interest recorded with uncertainty and other-family consideration; no exclusive choice, simultaneous activation, source selection or adoption inferred. Reviewed spec/packet unchanged. Current discussion: docs/design/engine-phase2/14_founder_adoption.md; navigation: docs/planning/REVIEW_INDEX.md.

- 2026-11-15T20:00:11Z — Founder clarifies Places/POI and economic cross-domain joins as important; A is a plausible engine test, not a strong sector preference. All three motivations are attractive. Supporting/other data remain candidates; first portfolio follows feasibility and market evidence. Focused E1/E2/E3 opening-section reuse retains historical limits and does not restore old Toronto scope. Current clarification: judgments/tax meaning; reviewed v0.6/packet unchanged.

- 2026-11-15T20:06:17Z — Tax/judgment meaning clarified as examples only. Founder delegates proactive critical candidate discovery; B202 finite supplemental atlas/portfolio work begins with two fresh bounded Astra High contributions and one independent review. No canonical or source/implementation authority change.

- 2026-11-15T20:23:05Z — B202 accepted: ten-family documentary atlas, three conditional place-centered portfolios and retained alternatives; one fresh original-first review PASS with no material findings. Founder examples are inspiration; coordinator owns creative discovery. v0.6/packet unchanged; no ontology/source/portfolio adoption. Finite bridge/ablation/semantic/maintenance discriminators remain proposals in the primary, not completed empirical work. Return to informed ER-04/O204 discussion.

- 2026-11-15T20:45:43Z — Founder supports B202 direction and requests prior-research continuity/status assessment. One bounded original-first review accepts PROGRAM_STATUS_2026-11-15.md with no material findings. Original strategy and B201 dossier/F201 applicability mappings retain substantive continuity; new documentary options still need equal-scope comparison with prior evidence before a first-proof recommendation. Proposed next work is finite evidence/first-proof selection inside ER-04, followed by walkthrough/affected design/adoption. No portfolio or exact packet adopted; O204/O205 remain open.

- 2026-11-15T20:50:36Z — Founder authorizes continuing the reviewed next step. B203 begins: exact earlier findings plus bounded challenger comparison, NYC/Chicago investigation contexts only, one conditional recommendation/fallback and independent review. Frozen v0.6 remains unchanged.

- 2026-11-15T21:11:20Z — B203 accepted after one original-first independent review, no material findings. Chicago licensing/inspection first; NYC performance/building/permit semantics as next extension candidate and conditional fallback. Experimental sequence only; actual founder choice, source admission and exact packet adoption remain open. Full J01, separate ER and held-out generalization retained; frozen v0.6 unchanged. Informed ER-04 sequence question presented; no answer inferred.

- 2026-11-15T21:23:50Z — Founder sets U.S.-only initial scope and strongly prefers New York before Chicago. NYC is working first-city interpretation; other U.S. cities remain later candidates. Toronto/non-U.S. activation deferred. Previous Chicago-versus-NYC-performance question superseded: geography preference does not select performance workload. Accepted B203 evidence unchanged; affected canonical proof/geography reconciliation queued before adoption.

- 2026-11-15T21:25:50Z — Founder says continue under U.S.-only/NYC-first scope. B204 compares supportable NYC workloads; targeted missing building/parcel bridge documentation only, one substantive review. No geographic reselection or B203 rerun.

- 2026-11-15T21:36:22Z — B204 accepted after one original-first review, no material findings. Recommend NYC building/parcel context plus permitting activity first; performance and operating-business/POI relations remain subsequent candidates. U.S.-only and NYC-first are actual founder direction; this particular workload is not yet selected. Exact query/profile/correction/truth/API/admin bindings remain affected design work after choice; full J01, separate ER/holdouts and original/current-state tail retained. Informed ER-04 question presented.

- 2026-11-15T21:43:31Z — Founder agrees with B204 starting workload and delegates careful business/POI inclusion research/decisions. B205 and independent D203 base design begin; O206 will integrate exact reviewed amendment. No repeated workload-choice question; remaining walkthrough/exact ER05 adoption follow concrete output.

- 2026-11-15T22:36:24Z — B205→D203→O206 accepted in dependency order. v0.7 includes substantive business/POI capabilities and separately owed actual extension. One integrated review plus affected R1/R2 closure; typed synthetic execution/link/query/correction and qualified preservation checks pass. ER04 answered; remaining walkthrough/exact ER05 adoption and O205 remain. No implementation/source/empirical gate passed.

- 2026-11-15T22:53:23Z — Interactive walkthrough resumed. Founder answers ER06: useful system-generated source interpretation/mapping drafts are mandatory in the first complete milestone. Concrete acceptance/integration queue recorded in14_founder_adoption.md; manual baseline/fallback and deterministic runtime retained. Consolidate related walkthrough changes before one reviewed amendment. v0.7/packet unchanged; ER05 not answered; no research/build/source act.

- 2026-11-15T23:01:14Z — Identity walkthrough complete; ER07 answered: bounded actual entity-resolution proof joins ER06 drafts and full J01 as first-complete-milestone obligations. Existing whole-group proof/reversal and candidate/accepted separation retained. Concrete consolidated revision queue saved; v0.7 unchanged, exact adoption pending. No actual source/runtime or new substantive research executed.

- 2026-11-15T23:06:07Z — Final admin/quality/cost walkthrough complete at existing E201/F201 scope; no new preference/cap/source decision inferred. O207 begins the one consolidated ER06/ER07 amendment using fresh bounded Astra High author/reviewer; current219 registered baseline identities match. No new upstream research, implementation or source act. Exact v0.8 adoption follows concrete review/verification.

- 2026-11-15T23:09:53Z — O207 preflight bookkeeping reconciliation: O206 remains the last completed unit; reused E201/F201 references in the preceding bullet do not denote new completions. O207 is in progress; no additional acceptance.

- 2026-11-16T00:21:33Z — O207 accepted as design after one fresh original-first independent review and affected R1/R2 closure. v0.8 integrates ER06/ER07 with full J01, exact owner guards/evidence and complete admin/currentness. Prior221 definitions/full tail and frozen219 baseline identities preserved; two compound duties added. Walkthrough complete; O204 exact ER05 adoption is the next actual decision, with O205 afterward. No source/runtime/human milestone or implementation claim.

- 2026-11-16T04:09:43Z — Founder requested an additional high-level adoption walkthrough and conditionally prefers useful actual business/POI relationships in milestone1, emphasizing rigorous research-driven/data-driven entity resolution and scale economics without perfect first-pass precision/recall. Exact answer, existing design coverage and pending concrete scope clarification: [ADOPTION_WALKTHROUGH.md](ADOPTION_WALKTHROUGH.md). No unconditional amendment or numerical tolerance inferred. O204/ER05 remains pending; O207 and reviewed normative bytes remain unchanged. Its exact historical verification snapshot does not certify these later planning changes. Next: clarify the bounded milestone rule and continue the requested walkthrough, grouping any settled changes for affected review before exact adoption.

- 2026-11-16T04:18:34Z — Founder confirms the bounded useful actual business/POI milestone rule, with explicit ER research/iteration and performance-versus-engineering-complexity guidance. Algorithm families and universal-versus-domain-specific methods are exploratory possibilities, not mandated implementations. Exact reply/disposition and affected amendment queue are in ADOPTION_WALKTHROUGH.md. Next: topic2 discovery/source understanding; batch confirmed changes for affected author/review before presenting a successor for adoption. v0.8 remains the unchanged reviewed baseline, not an integrated new candidate; ER05 unanswered. No new source/build/empirical authority.

- 2026-11-16T04:30:51Z — Founder confirms the discovery/source-understanding approach and emphasizes continued deep historical/frontier academic/practical research, critical invention and a robust generic/extensible backend representing every lifecycle stage at scale. Exact reply and concrete preservation/verification guidance: ADOPTION_WALKTHROUGH.md. Next: topic3 data model/backend, then admin/proof/economics; retain the grouped confirmed milestone amendment and only affected research/design gaps. Existing research/assurance remains scoped, empirical scalability unproven, normative v0.8 unchanged and final adoption pending. No source/build/external authority follows.

- 2026-11-16T04:37:47Z — Founder confirms the explained data-model/backend foundation and directs proceeding. Exact reply/disposition recorded in ADOPTION_WALKTHROUGH.md; no new architecture correction, deployment claim or final adoption inferred. Next: topic4 complete shared API/admin workflow, then proof/economics and grouped confirmed amendment/affected review. v0.8 remains the unchanged reviewed baseline; O204/ER05 pending, O207 completed.

- 2026-11-16T04:44:32Z — Founder confirms complete shared API/admin experience. Final walkthrough now covers first-milestone versus generalization/operating/commercial evidence, all-in economics, full-run ticket sizing and complete tail. Explicitly surface existing §18.2 independent human-label/second-review/adjudication burden for informed confirmation or revision; no new staffing/spend requested and no answer inferred. Then proceed to the authorized grouped amendment and affected review before exact successor adoption. Record/cursor: ADOPTION_WALKTHROUGH.md. Normative baseline unchanged.

- 2026-11-16T04:52:04Z — Walkthrough complete. Founder retains current human-evaluation protocol for now and directs continuation; possible frontier-model substitution is deferred, not adopted. O208 starts one consolidated confirmed milestone/method amendment with fresh Astra High author and independent reviewer. Exact325-file O207 baseline reconciliation found only the two recorded planning-file changes; all normative/review pins match. New unit/requirement reservation and current scratch recorded in execution. No source/implementation act.

- 2026-11-16T05:35:59Z — O208 accepted as design after one original-first independent review and affected R1/R2 closure. v0.9 integrates the confirmed actual business/POI milestone and bounded research/method/lifecycle tradeoffs; existing human protocol retained. All223 prior literal definitions, full tail/context and unchanged owners preserved. Actual proof remains unperformed. Next: exact ER05/O204 adoption, then O205 handoff; no further generic preference interview or repeated research.

- 2026-11-16T05:40:52Z — ER05/O204 actual founder acceptance recorded verbatim; all384 prior verification identities reconciled unchanged. Status-only canonical successor preserves accepted design bytes. O205 handoff in progress; phase2 is not DONE until its mandatory independent acceptance. Previously authorized decomposition follows; no implementation or source/external act.

- 2026-11-16T05:51:40Z — O205 accepted after one original-first independent review PASS/no findings. Exact status-only canonical/handoff/parser proof installed. Ledger frozen at ratification and accepted handoff, round2; all24 phase2 units done. Original82 accepted/C16 excluded remains historical. Next separately authorized decomposition at docs/build/planning/v09/state.json; no implementation/source/external act.
