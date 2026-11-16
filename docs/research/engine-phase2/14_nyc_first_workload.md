# NYC first workload: connected property context and permitting activity

B204 · 15 November 2026 · recommendation for ER-04, not source activation or exact specification adoption

## Recommendation

**Begin the complete engine proof with NYC building/parcel context and permitting activity. Keep building performance and operating-place/business data as subsequent extension candidates.** The U.S.-only start and strong NYC-first preference are actual founder direction; this particular workload remains a recommendation for discussion.

The useful first question is: **“Within a declared NYC population and time window, where is recorded permitting activity appearing across different recorded land-use classes, and which building/parcel associations are supported, ambiguous or unavailable?”** A property or location analyst could investigate the resulting patterns and inspect the underlying evidence. Actual customer value remains unmeasured.

This differs from the earlier construction proposal in a consequential way: it connects development records to physical/property context, rather than requiring a permit-to-tenant or operating-business bridge. B203 found that latter bridge unsupported in the examined evidence. It did not establish that every useful NYC construction relation was unavailable. B204 investigates the narrower missing relation under the founder's new geographic preference.

The first proof remains the general discovery, semantic interpretation, canonicalization/resolution and continuous-maintenance engine with complete API/admin access. Its initial workload should exercise those capabilities thoroughly. A successful property-context query alone does not complete the engine or establish all-purpose physical identity.

## 1. Comparison within NYC

| Workload | Useful connected answer and engineering learning | Main additional burden | Proposed disposition |
|---|---|---|---|
| **Building/parcel context + permitting** | Source-native permitting activity grouped by supported property context; explicit building, physical lot and billing-lot distinctions; nontrivial native grain, source epochs, uncertain links and corrections. | Complete a bounded H2 context profile and its H3 bindings, independent relation labels and the full engine journey. No actual matched population or current admission has been tested here. | Recommended initial proof. |
| **Performance reports + buildings + permits** | What performance belongs to a declared reporting boundary, which buildings belong to it, and what permit activity relates to those members? | Reporting-object/parent-child/meter-boundary identity, periods, units, comparability and nonoverlap, plus all storage/API/admin/oracle bindings. B203 documents real boundary ambiguities. | Strong extension candidate, or first workload if early measurement-domain stress is the founder's priority. |
| **Operating businesses/licensing/inspections** | Operating-location context, licence terms and inspection events are attractive for Places/POI. | Earlier NYC licence/application associations do not establish premises, operating continuity or a construction relation. The minimal new food-document check establishes an official direct-results tool, not a validated complementary bridge. | Retain for a bounded future question; do not transfer Chicago's relation evidence to NYC or infer no NYC bridge exists. |

The first row has a smaller proposed domain increment than performance; that is an architectural judgment, not a measured development-time, cost or commercial advantage. The [official NYC inspection page](https://www.nyc.gov/site/doh/services/restaurant-grades.page) points to ABCEats as a direct-results baseline; root did not open actual results or establish a second-domain relation. The third row has not received an exhaustive NYC feasibility study, and this note does not rank it as commercially inferior. No new city survey is needed to make the present staged recommendation.

## 2. What the documentary bridge actually establishes

The [bridge contribution](B204-bridge.md) and its input manifest provide exact sources and read scopes. The [official footprint metadata](https://github.com/CityOfNewYork/nyc-geo-metadata/blob/main/Metadata/Metadata_BuildingFootprints.md) documents a building-footprint-to-MapPLUTO key, giving us a concrete reference route to investigate. It is stronger than guessing from similar street addresses, but remains a documentary route rather than observed or independently validated row linkage.

The decisive distinctions are:

- A footprint feature, a building identifier, a physical tax lot and a condominium billing lot can have different grains. A MapPLUTO join must not silently become physical containment or tenancy.
- The same building identifier can occur on several geometry features. Unknown or placeholder identifiers/geometries cannot acquire physical certainty merely by parsing correctly.
- PLUTO land-use classification is lot context. It cannot be copied onto every building or tenant as a verified activity. Other seemingly convenient fields can aggregate across buildings or select a particular building; they are not safe default per-building facts.
- Some cross-source attributes share derivation. Agreement between a footprint-based count and footprints is not independent corroboration. Each proposed oracle must disclose upstream lineage.
- A current reference view cannot silently resolve a historical permit into a historical physical lot. Capture/version, source-effective time and actual reference applicability need separate treatment.

The [PLUTO readme](https://s-media.nyc.gov/agencies/dcp/assets/files/pdf/data-tools/bytes/pluto_readme.pdf) and [data dictionary](https://s-media.nyc.gov/agencies/dcp/assets/files/pdf/data-tools/bytes/pluto_datadictionary.pdf), both opened as26v2, support these tax-lot/billing-group, field-grain and upstream-version limits. For the initial question, use a deliberately small context vocabulary: the native land-use classification with its scheme/version and explicit mapping status, qualified reference roles, and source-native permit occurrence/type/time. Do not require area-normalized performance, current occupancy, owner/contact identity, tenant inference, zoning eligibility, market value or completed construction. These can be considered only when a useful question and adequate semantic/evidence contract justify them.

## 3. Proposed population, graph and honest outputs

The eventual finite intake/evaluation frame must declare its NYC coverage, permit regime/work-type coverage, reference release and observation windows before sampling. Select the population independently of join success. Keep absent, ambiguous, multiple, temporary/sentinel, physical-versus-billing and conflicting references as explicit challenge/unknown strata; report any eligibility exclusions and their denominators.

The conceptual graph is **native permit occurrence → qualified building/reference assertion → explicit physical-lot or billing-context relation → sourced context assertion**. A condo billing group must not masquerade as one physical Parcel; its exact context type/relation needs an explicit design disposition. Direct permit-to-parcel references may also be candidates when supported. Return context records with no matched in-scope permit as “none found in this frame,” separately from unknown coverage; never interpret that as no construction. Every edge retains its source, namespace, epoch, evidence basis and time scope. A reference association can be supported without asserting independently verified physical containment; the query must expose that distinction. Neither Building nor Parcel is a proxy for a business or its operating episode.

Count the declared native permit unit with its duplication/revision policy; do not call the result a count of projects, businesses or completed works. Geometry fanout or a multi-building lot must not multiply permit counts. If only current lot context is available, label the result as historical permitting viewed against that current context; do not call it the lot's land use at permit issue. Where that distinction defeats the intended question, return a narrower answer or unresolved state.

**Independent truth remains unperformed.** Before actual J01 acceptance, a prospective frame needs claim-specific adjudication of reference semantics, physical-versus-billing role, applicability and the joined property assertion. Re-reading the joined values, using a derived count, or matching an address is not independent truth. Assess separately admissible issuer/reference/correction evidence and blinded independent adjudication; record shared lineage and unresolved labels. Actual source permissions, actual positive relations, adverse cases and supported correction records have not been acquired here.

## 4. Why this must be more than a map or SQL join

The competent baseline is a direct adapter or GIS/SQL workflow with the same documentation, cutoff, exclusions and expert review. It should use documented keys when justified. There is no reason to force an LLM to do deterministic joins.

Ablation supplies a useful check on the complementary-domain claim: remove property context and the land-use-conditioned population question becomes unavailable; remove permit records and the dated activity question disappears. If context changes neither a useful answer nor warranted confidence, this proposed pairing has not earned the complementary-domain role. A routine identifier lookup or prettier rendering is insufficient.

The engine must additionally produce source candidates from a bounded institutional/catalog goal, produce and review/activate the exact semantic profiles from admitted evidence, populate a canonical queryable population with independently supported actual cross-domain relations and actual negative/unresolved cases, propagate a supported actual correction, and expose all stages and failures through shared API/admin operations with independent evaluation and full accounting. Preloaded source cards/final mappings, known-record-only lookup, synthetic positives or an all-unresolved actual relation set cannot pass full J01.

Illustrative correction: a supported revision changes a lot's recorded classification or a reference assignment. The current grouping and affected relations/query outputs must change coherently, while the previous as-known answer remains reconstructible where permitted. A classification correction is not necessarily a physical change or newly opened business. The [documented PLUTO change file](https://s-media.nyc.gov/agencies/dcp/assets/files/pdf/data-tools/bytes/plutochangefile_readme.pdf) is a promising route to future correction evidence, not an actual correction run or proof that every release-to-release change is covered.

Within-ontology identity resolution keeps separate positive/negative labels, missed candidates, cluster constraints and merge/split reversal. Exact reference joins do not pass it. Initial source/jurisdiction/domain/format expansion stays within the U.S.; genuinely untouched holdouts must be declared before inspection. The NYC codebooks already examined are exposed development material. Different file formats or agencies are potential contrasts, not measured generalization.

## 5. Affected design before decomposition

If selected, complete these concrete bindings in one affected design/review pass:

1. **H2/H3 profiles and signatures:** native feature/building/parcel/permit grains; namespace/reuse/epoch rules; physical-versus-billing reference predicates; land-use concept/version mappings; supported/ambiguous/absent relation behavior; clocks, coverage and provenance. Existing H2 types do not mean these source-specific contracts are already complete. B201 explicitly deferred comprehensive parcel/zoning/land-use modeling; only the bounded required portion is proposed now.
2. **Query, correction and evaluation:** exact intake population/strata, native counting and multiplicity rules, independent truth route, present-context versus historical-applicability semantics, baseline/ablation, adverse and correction oracles, and separate ER/holdout obligations. Preserve complete J01 and original evidence layers.
3. **API/admin and persistence:** register every added predicate/profile/concept and its ownership, storage/migration/review transitions. Show the source discovery and profile proposal, inspect each reference role and support, query unknowns and aggregates, and explain/reverse corrections through the shared API. No opaque source-specific extension blob substitutes for typed contracts.
4. **Canonical reconciliation:** apply NYC-first/U.S.-only scope in B201/F201 and the canonical decision/applicability sections; retain other domains as horizon work and non-U.S. research as historical/conditional. Preserve original requirements and exact source duties, OBS/RC1–4/C16 and the complete CAP/GATE/REC/DOC current-state tail. Review actual affected contracts once; reuse unchanged subsystem assurance.

Recurring mapping review, reference drift, rights work, failed acquisition, independent labeling, corrections and administrative operation all count alongside infrastructure/model costs. Pilot/growth budgets remain undecided. No favorable economics or unattended autonomy is claimed. If current admission or independent relation/correction evidence is unavailable, report the blocked claim and narrow/revise; do not fabricate certainty or silently swap cities.

## Decision for the walkthrough

**Recommended sequence:** NYC property/building/parcel context plus permitting first; performance and operating-place/business enrichment remain later candidates, each required to demonstrate its own supported relation and useful increment. This supplies a place-centered foundation while keeping the full engine as the first engineering objective.

**Alternative:** include NYC performance/reporting-boundary semantics in the first proof, accepting its additional explicit domain-design and evidence work now.

This is a workload-sequence choice. It does not authorize source acquisition, adopt the frozen v0.6 packet, select a first customer or begin implementation. The following task after a choice is the affected detailed design, followed by the remaining walkthrough and exact reviewed-packet adoption.

## Evidence and review boundary

B203 and its accepted review supply the performance alternative and earlier NYC permit/licence limitations; no repeated audit or current row reuse is implied. B204 adds five author official document targets (four substantive) and two root targets (one substantive, one heading-only), with no dataset/API requests. Some search results exposed unverified community views or row/export snippets; these were excluded, not opened or used as labels. One fresh original-first integrated review is recorded in B204-review.md. Research acceptance is distinct from the actual ER-04 choice.
