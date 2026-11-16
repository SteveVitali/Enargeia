# A4_evidence_protocol — Source, claim and research-evidence protocol

Stream: A — evidence foundations / design  
Researched: 2026-10-14 UTC  
Author: `/root/a4_protocol`; bounded read-only A3 handoff audit by `/root/a4_protocol/a3_handoff_audit`  
Ledger rows covered: A4 only  
Confidence overall: high for the local protocol mechanics and documentary distinctions; medium for applicability until real admitted probes exercise source-specific constraints; no empirical confidence added to source feasibility, rights, buyer demand or production readiness  
Inputs: A4 bounded brief/supplement; meta-plan; conventions; current decisions; selected A4 outline mappings; strategy §§8/12/13/17/19/26 and evidence contract; accepted A1 inventory, A2 F2/F5/F6/F7/F8/routing/observation duties, A3 method/F3/F5/F6/F7/handoff and cards 002/031/037/042/045/047; 22 exact supplied A2 child rows; nine canonical observation rows; local synthesize-spec SKILL and mode=run. Exact local capture identities/scopes are in [input_manifest.json](A4_artifacts/input_manifest.json).  
Allocated requirements: REQ-EVID-0001 through REQ-EVID-0199; none emitted, all reserved.

A4 supplies a usable evidence-recording and acceptance procedure, exercised on four captured records from a six-record **author-created synthetic fixture**. The procedure separates evidence category, verification status, record origin, rights/use state and acceptance state. It produces no agency data, source admission, target-domain accuracy estimate, commercial validation or production capability. All nine existing empirical obligations remain open.

The complete reusable contract is [source_probe_template.md](A4_artifacts/source_probe_template.md). The concrete example begins at [exercise/RESUME.md](A4_artifacts/exercise/RESUME.md), followed by the dated [chronology correction](A4_artifacts/chronology_addendum.md), which a fresh independent reviewer can use without this conversation. Its original exercise ledger remains truthfully `in-progress` with independent acceptance pending. The independent reviewer reproduced 20/20 checks and identified two clock-label corrections; its actual review is retained separately. Root subsequently accepted the bounded exercise at `2026-10-14T17:32:02Z` in the coordinator-owned [exercise acceptance addendum](A4_artifacts/exercise_acceptance.md), which supersedes the pending snapshot only for that exercise. Full A4 unit acceptance remains separate. Root-owned artifact reread/hash receipts are in [coordinator_artifact_receipts.json](A4_artifacts/coordinator_artifact_receipts.json).

## Scope and method

This is one design unit using the local synthesize-spec run mode and Enargeia's single-coordinator adapter. It defines research artifacts, recording/verification boundaries, sampling/fixture distinctions, restricted-evidence handling, contradiction/revision and durable continuation. It does not select an implementation stack, build a production collector, choose a market, resolve B1 rights judgments, start B3 observations, create accounts, purchase access, contact anyone, publish, decompose a specification or mutate shared state.

The author read the bounded required inputs and used one read-only child to audit the selected A3 handoff/cards. The child did no fresh external retrieval. Local capture files preserve only required documents or exact selected line spans; source-file hashes and capture hashes have separately named scopes. No external URLs were fetched in A4. Initial paragraph-by-paragraph first-read clocks were not retained. The manifest therefore leaves `first_read_at` null and records actual later reread/capture/hash times beginning at 17:17:59 UTC. It never relabels those as original page retrieval times.

The author wrote a disposable local fixture utility and a read-only checker, saved a durable interruption checkpoint and let that process exit, then ran reconstruction in a separate process. The exact exit instant was not retained: the original event named “process stopped” records checkpoint-write time and is corrected without changing its bytes. This is process interruption/reconstruction; it is not a claim that the author acquired a fresh model context or independently accepted its own work. A separate reviewer subsequently inspected and reproduced the retained example in a fresh context (review at 17:23:23Z). Real accepted A3 status is also retained from the canonical ledger as evidence of existing note/ledger acceptance mechanics, with its source identity in the input manifest.

## Findings

### F1 — Evidence category and verification verdict answer different questions

Claim: The accepted inputs require documentary, advertised, observed-sample and proposed claims to remain distinguishable even when a statement's presence is verified.

Evidence category: documented  
Status: VERIFIED  
Observation type: documented statement  
Evidence: IN-A4-03 conventions; IN-A4-05 A1 F3/F4; IN-A4-06 A2 F5/F7; IN-A4-10 strategy evidence contract and §17; supplied rows OL-A2-0283/0284/0285/0310/0470. These inspected documents explicitly distinguish research summaries, vendor advertisements and actual source/customer evidence.  
Retrieved: actual local reread/capture timestamps in [input_manifest.json](A4_artifacts/input_manifest.json), 2026-10-14T17:17:59Z; initial first-read time unknown.  
Limitations / counterevidence: A1/A2/A3 are useful accepted research. Their acceptance does not independently verify their referenced external operating claims; A4 did not recapture those sites. A real observation may still be unrepresentative or mislabeled.  
Implication for the spec: Preserve independent axes and scoped claims. Cost/design comparison cannot establish labeled target-domain quality, a fixture cannot replace an actual source profile, and document review cannot establish native production acceptance.  
Outline delta: CONFIRMS OL-HANDOFF-01, OL-APP-A/D, OL-A2-0283/0284/0285/0310/0470; EXTENDS them with an operational claim record and demonstrated examples.

### F2 — A3's documentary source cards require source-specific follow-through

Claim: A3's selected source cards provide provenance, scope and semantic counterexamples while explicitly withholding actual dataset, rights and buyer validation.

Evidence category: documented  
Status: VERIFIED as a statement about inspected A3 records  
Observation type: documented statement  
Evidence: IN-A4-07 A3 method/F3/F5/F6/F7; IN-A4-08 handoff; IN-A4-09 six selected cards. Card 002 warns against deriving food-data scope from a lodging page title; 031 describes selective identifier conversion; 037 contains active/all-data and excluded-event questions; 042 describes possible ID reuse across registrations; 045 documents an empty national catalog without rejecting local authorities; 047 distinguishes downloadable federal procurement files from broader website coverage.  
Retrieved: local reread/capture 2026-10-14T17:17:59Z, per input manifest. Original A3 request clocks remain inside the captured cards and are not A4 external observations.  
Limitations / counterevidence: These are documentary records inspected by A4, not reproduced agency findings. A3's card hash is the card's hash, not a raw-page or dataset hash. Current links/terms or deployed platform behavior need a new permitted probe before reliance.  
Implication for the spec: Source reports must retain institution/platform/dataset/stream/view/alias, original/harvest lineage, geographic roles, population/history exclusions and separate qualification/profile/rights/demand states. Preserve contracted C12a/b, C13 and owned conditional international/reserve/ninth-market checkpoints.  
Outline delta: CONFIRMS OL-SEC-09, OL-APP-D and OL-A2-0380/0381/0383; EXTENDS them into the source-probe report and downstream handoff.

### F3 — The concrete exercise reproduces local capture and interpretation mechanics

Claim: A separate author process reconstructed the retained synthetic capture, profile, redaction and pending-review state and passed 20 deterministic checks, including six rejected invalid variants.

Evidence category: observed  
Status: VERIFIED for this bounded local execution  
Observation type: measured experiment  
Evidence: [manifest.json](A4_artifacts/exercise/manifest.json), authored fixture, partition-A raw/derivative and hash lineage, sampling/claims/labels/profile, checkpoint/exercise ledger, [verify_protocol.py](A4_artifacts/verify_protocol.py), [author_resume_checks.json](A4_artifacts/author_resume_checks.json). Actual capture finished at `2026-10-14T17:20:26.057235Z`; the separate reconstruction process reported at `2026-10-14T17:21:00.699237Z`. Four of six invented records were acquired; three distinct native keys and one duplicate excess were recomputed; one month date, one invalid date, four null publisher times, uncertain continuity and partial-snapshot absence prohibition were retained.  
Retrieved: the execution clocks above and per-artifact `hashed_at` values in the frozen manifest.  
Limitations / counterevidence: The helper and checker share an author and deliberately bounded invariants. The original synthetic oracle contains invented restricted markers; this is explicitly a simulation of transform lineage/local file modes, not confidentiality, legal compliance or a deployed data plane. Independent review reproduced the checks but found two clock-label issues (REV-A4-002/003); [chronology_addendum.md](A4_artifacts/chronology_addendum.md) preserves and corrects them. Original claim `retrieved_at` values are inherited raw-input capture clocks, not derivative first-read times. A preliminary claim referring to the later profile was not proof of contemporaneous inspection; current revised claim versions record actual rereads before review. The example has no real source, probability sample, target-domain labels or live elapsed-time evidence. Checker success cannot settle substantive evidence adequacy.  
Implication for the spec: This is sufficient author evidence that the proposed recording mechanics can be concretely exercised, subject to fresh independent review. B1/C/I must still prove the corresponding real rights/source/quality behavior, and build/runtime owners must prove implementation.  
Outline delta: EXTENDS OL-USER-01, OL-SEC-12/13/17/26 and OL-A2-0210/0211/0273 with a bounded replayable research exercise; no empirical OL leg is closed.

### F4 — Actual upstream acceptance and pending A4 acceptance are distinct

Claim: The captured canonical ledger records accepted A1/A2/A3 notes and A4 in progress, while the synthetic exercise explicitly withholds independent acceptance.

Evidence category: observed  
Status: VERIFIED  
Observation type: directly inspected implementation  
Evidence: IN-A4-15 canonical ledger excerpt captured at 17:17:59Z, source/capture hashes in input manifest; [exercise_ledger.json](A4_artifacts/exercise/exercise_ledger.json) and checkpoint. The real ledger's `updatedAt` is 2026-10-14T17:14:42Z, `lastCompleted: A3`, `nextUnit: A4`.  
Retrieved: canonical excerpt actual reread/capture per manifest; exercise created at the clocks retained in its event list.  
Limitations / counterevidence: A ledger row proves the recorded acceptance state, not the empirical truth of all research conclusions. A4's original exercise event list is authored, not another worker's completion. Structural validation has limited evidentiary force.  
Implication for the spec: Coordinator records actual independent review and acceptance after evidence inspection. Fresh continuation must carry pending questions and findings, not infer completion from artifacts or chat. Retain the exercise snapshot and link an actual later review/addendum rather than editing prior times.  
Outline delta: CONFIRMS OL-USER-01 and OL-A2-0200/0210/0211; EXTENDS acceptance/resumption mechanics without altering native ledger vocabulary.

### F5 — All nine empirical obligations remain open

Claim: The current observation register contains six A1, two A2 and one specific A3 corporate-source obligation, all open, and A4 supplies no evidence that satisfies any of them.

Evidence category: documented  
Status: VERIFIED for register contents and A4 scope  
Observation type: documented statement and observed operation  
Evidence: IN-A4-14 exact observation-register capture; [register_proposals.json](A4_artifacts/register_proposals.json) reconciliation; exercise's synthetic source and no-network scope. No new observation row is proposed.  
Retrieved: actual local register reread/capture in input manifest; reconciliation generated with its actual `created_at`.  
Limitations / counterevidence: Later admitted empirical evidence may satisfy a narrow duty. Protocol design and a local restore/replay within the same working copy cannot establish independent backup/restore, actual source behavior or commercial value.  
Implication for the spec: Carry original owners, earliest readout, evidence, blocked claims and canonical landing unchanged; append A4 method links if useful. Materiality remains research acceptance work and Q7 remains an optional founder question, not a tenth empirical observation.  
Outline delta: CONFIRMS OL-APP-A, OL-A2-0286 and A2 AC-A2-06; protects the source/runtime/commercial/reuse closure boundaries.

### F6 — An A3 aggregate timestamp required a dated reconciliation

Claim: A3 F3's aggregate retrieval interval ends at 16:47:56 UTC but its included SRC-A3-031 card records a preceding-request clock of 16:57:42 UTC.

Evidence category: documented  
Status: CONTRADICTED for the aggregate interval as a complete window for all listed cards; VERIFIED for the two inspected values  
Observation type: documented statement  
Evidence: IN-A4-07 A3 F3 `Retrieved`; IN-A4-09 SRC-A3-031 `Retrieved`; REV-A4-001 (worker alias FIND-A4-001), subsequently adopted in the root-owned dated addendum.  
Retrieved: local reread/capture 2026-10-14T17:17:59Z.  
Limitations / counterevidence: The exact response time cannot be recovered from either value. The source-specific clock is a lower bound and should not be promoted to an exact fetch time. This does not itself contradict the notice content or require a fresh external fetch.  
Implication for the spec: Root adopted a dated [A3 timing addendum](A3_artifacts/A3_F3_timing_addendum.md) at 2026-10-14T17:32:02Z; local reread/hash receipts are in coordinator_artifact_receipts.json. Preserve the frozen card and its limited clock precision and carry the addendum into downstream reliance. A4 did not edit the accepted note or silently normalize its clock.  
Outline delta: CORRECTS the incomplete aggregate time description under OL-APP-D and OL-SEC-12; EXTENDS the revision example.

## Claims and evidence categories

The protocol adds independent fields; it does not replace the conventions' finding format or legacy source labels.

| Axis | Values / interpretation |
|---|---|
| Evidence category | `documented`, `advertised`, `observed`, `inferred`, `proposed`, `unresolved`. Preserve legacy Documented/Advertised/Observed sample/Proposed/Unverified text and explicit mapping. Inference states premises/rule; proposals state decision dependency. |
| Verification status | Native `VERIFIED`, `PARTIALLY VERIFIED`, `UNVERIFIED`, `CONTRADICTED`, `INACCESSIBLE`, scoped to the exact claim. A verified advertisement remains advertised. |
| Observation type | Native documented statement, directly inspected implementation, measured experiment, observed operation, operator report. Origin is not truth or representativeness. |
| Record origin | Actual source record; supplied research inventory/note; synthetic fixture; no record. A model output or analyst summary never silently becomes an agency record. |
| Source/use state | Documentary qualification, capture/profile progress, rights by defined use, prospective observation, labeled quality and buyer demand are separately evidenced. No single “verified source” flag. |
| Acceptance state | Research note/ledger acceptance; claim validity; requirement disposition; observation status; native product layers; founder decisions. Each has its own owner and evidence. |

Every material fact carries dated source/capture/observation locators, evidence category, scope and limits. Derived indexes, copied metadata, repeated JSON/CSV representations and related brands retain their common lineage. Sources establish only what was read; a bibliography citation cannot create a new retrieval. Numbers retain numerator/denominator, population/window, method, uncertainty, units and exclusions.

## Source-probe report contract

Use the complete [template](A4_artifacts/source_probe_template.md) rather than copying only this summary. A report contains the bounded research question and intended use; authoritative source/provenance card; allowed acquisition/retention/derivative/redistribution/contact dimensions; exact resource/request/partition/error manifest; actual schema/key/missingness/category/date/geography/history/overlap profile; sample and label manifests; conservative cases and negative controls; fixtures/checks; measured/unknown costs and work; alternatives/strongest countercase; trace/observation/register proposals; and independent acceptance/resumption entry.

The manifest names the object actually hashed. Raw response bytes, parsed excerpts, researcher cards, supplied inventories and synthetic inputs use distinct capture types. Each object has exact path/locator, size, media/encoding, byte hash and hash time; request and response timing are distinct from capture-write and hashing. A full-source hash and an excerpt hash use separate fields. Hash equality proves byte equality only, not author identity, provenance completeness, rights, freshness, accuracy or independent corroboration. If no raw bytes were retained, raw hash remains null and the limitation is explicit.

A source contract is filled from actual admitted evidence: exact URL/resource, access/auth, universe, native keys, deletion/history, cadence, mapping, budget and limits. A common platform name does not establish a deployed API capability. Empty shells, login HTML, rate limits, partial pages and failed partitions stay recorded; apparently successful transport does not prove valid, complete data. Each retry gets a new attempt observation even if retained bytes deduplicate.

## Clocks and historical imports

Preserve effective/occurrence, publication/update, actual observation, input capture, derivative creation/inference, evidence inspection, hash, claim review and claim recording times independently. Each carries precision, timezone, source and uncertainty; null remains null. Source dates are assertions. Date-only/month values are not manufactured UTC instants. A preceding request clock is a lower bound; a captured response interval is an interval. A missing original first-read clock is not repaired by substituting a later hash time. A derivative cannot inherit raw-input capture time as its own read or creation time. Evidence must exist and be inspected before a claim's verification assertion: known creation ≤ read start ≤ read finish ≤ claim review ≤ claim recording. Preliminary expectations remain such until a dated verified version. A process-written checkpoint clock is not its own observed exit time.

A newly retrieved historical record was observed now. A backdated effective date cannot establish earlier public availability, first delivery, buyer lead time or what a model knew then. B3 must specify prospective frozen-as-delivered evidence, eligibility/censoring/outcome clocks and explicit execution/readout arrangements before those claims. This unit creates no future collection schedule.

## Sampling, labels and fixtures

Representative evaluation and challenge testing answer different questions. Record the target population/estimand, sampling frame/window, unit (row/pair/cluster/case/buyer), inclusion/exclusion/strata, selection procedure and seed where applicable, denominators at every step, duplicates/overlap and independence assumptions. Unknown source-wide counts are not estimated from convenient pages. A purposive sample can reveal a counterexample but cannot supply a population precision estimate. Failed access, uncaptured partitions, label uncertainty and censored outcomes remain in the accounting.

Labels record provenance/rubric/version/reviewer/time, support and contrary evidence, disagreements/adjudication and uncertain/undecidable/unavailable/censored outcomes. Human or model labels are not infallible. I1 requires labeled target-domain data and separate blocking, pair, cluster and case measures where applicable; a cheaper model or successful parser is not proof of quality. B3/I1 must prevent future-outcome leakage and define time/jurisdiction holdouts. No illustrative 99% or fixed sample count is adopted by A4.

Keep permitted actual golden records, representative sample, source-specific observed counterexamples and synthetic challenge fixtures separate, with individual origin and policy references. All strategy §26.3 scenarios and I2's existing T01–T24 survive. A4 adds A3 documentary-inspired cases without claiming they are observed production failures. The four-record exercise is an adversarial synthetic example only; even its uncertain label is author-assigned, not independent ground truth.

## Restricted evidence and reproducibility

For actual restricted data, separate permitted raw storage from shareable derivatives. Record authorized role/access/retention, exact raw identity where permitted, transform code/version/parameters, redaction actions, derivative identity and review limits. Protect raw bytes, reidentification maps, logs and potentially identifying hashes together. Shared fixtures must not leak restricted values in filenames, screenshots, excerpts or logs. Do not put secret-bearing URLs or credentials in research registers.

Reproducibility has a scope: a reviewer with authorized raw access may replay the transformation; a derivative-only reviewer can verify the derivative and documented procedure, not reconstruct removed values or certify the original. If raw retention is forbidden or evidence must be erased, preserve only allowed locators/tombstones, invalidate affected derivatives/claims and disclose loss of replay. “Immutable” cannot override a valid deletion/retention rule. B1 owns use-specific policy assessment; A4 defines records, not a legal determination.

The exercise's 0700 directory/0600 raw file and exact redaction prove local mechanics on invented markers. The synthetic oracle deliberately contains those markers to support deterministic comparison. That oracle would also have to be restricted for genuine protected material. The exercise therefore makes no confidentiality, secure-storage or permission claim about real data.

## Failures and disqualification

| Condition | Required research behavior / withheld claim |
|---|---|
| Access fails, login shell, unknown terms, account/fee condition | Preserve attempt/locator/status/error; keep unknown/withheld rights and acquisition status distinct. No global outage/infeasibility inference; route B1/C and authorization if needed. |
| Partial or unstable snapshot | Preserve all partitions/count evidence; no absence inference. Row-count agreement alone does not prove snapshot consistency. Even complete active-view absence needs source semantics before closure/revocation claims. |
| Unexpected schema/key/date/meaning | Preserve bytes and failed interpretation; quarantine the dependent claim. Do not silently coerce invalid date, strip significant zeros, map unknown enum or interpret ID conversion as opening. |
| Uncertain linkage, disputed label or missing geography role | Abstain/retain alternatives, provenance and denominator impact. Do not equate legal company, agent, office, mailing address, establishment and operating site. |
| Conclusive adverse evidence for named intended use | Explicit source/proposition disposition with evidence, owner and blocked downstream reliance; retain the investigation. Material depth exceptions remain founder decisions. |
| New contrary evidence or expired material claim | Dated addendum/superseding finding, impact trace, explicit restricted reliance and bounded repair/review. Preserve original evidence and acceptance history. |

Public access, a current URL or a catalog count is not by itself rights admission, useful supply, commercial opportunity or source feasibility. The selected corporate standard/schema reference does not prove beneficial-owner or universal parent-company availability. C13 must establish the actual two-regime evidence before dependent claims.

## Acceptance, revision and fresh continuation

Native unit status remains `open → in-progress → done | blocked-on-operator | dropped(reason)`. `done` accepts the research/design deliverable. Empirical observation status remains `open | collecting | satisfied | waived`; a waiver reduces a claim/scope and does not establish the fact. Requirements keep `proposed | adopted | amended | rejected | deferred` with stable IDs. Claim validity and source-use admission are separate records; “invalidated” is not invented as a replacement ledger status.

The worker supplies exact inputs/captures, scoped findings, exercised checks, unknowns, trace and register proposals. Independent review verifies substance and citations, not just file count/schema/check exit. Coordinator alone resolves review landings, accepts the note, records the actual timestamp and shared-state update, and dispatches the next unit. All actionable findings need severity, disposition, rationale and a verified landing or explicit owned deferral.

New evidence never silently rewrites accepted history. Append a dated correction/superseding note with old/new identities, affected conclusions, source/OL/REQ/decision/contract consumers, blocked reliance, repair owner and revisit trigger. Coordinator may create a bounded repair/reopen appropriate current work, retaining the prior acceptance event. Reacceptance requires evidence appropriate to the claim and an actual review clock. A3's timing discrepancy is a small concrete example of this route.

| Participant journey | Durable actions and state |
|---|---|
| Source worker | Read bounded brief/current authority; establish allowed scope; save attempts/captures and WIP incrementally; record clocks/errors; submit candidate with explicit unknowns. |
| Interrupted successor | Read entry point and current ledger; verify source/checkpoint/version hashes; see completed and pending steps; resume only bounded uncompleted work with new clocks. Never infer another worker completion. |
| Independent reviewer | Read brief/evidence/note without author history; replay permitted checks; inspect claim fit, sampling/rights/limits and countercase; write actual review findings/time. Restricted access limitations remain explicit. |
| Coordinator | Reconcile observations/trace and native register rows; verify every review landing; record actual note/ledger acceptance and next dependency-ready unit. |
| Downstream consumer | Follow precise claim/evidence/decision/acceptance links and use only supported scope; return a contradiction or missing-work contract instead of inventing a fact or expanding a unit silently. |

The stable fresh-session entry is [exercise/RESUME.md](A4_artifacts/exercise/RESUME.md), then [chronology_addendum.md](A4_artifacts/chronology_addendum.md). Running `verify_protocol.py --exercise-only` reconstructs the original 20-check example without network or mutations. Running `verify_protocol.py` also checks input captures, all nine open observations, all 22 obligation routes, empty REQ/new-observation proposals and the real upstream accepted-ledger reference. The additive `verify_chronology.py` checks corrected claim/evidence clocks and rejected inverted ordering while preserving the original checker/evidence. These are author-supplied mechanical checks; independent review remains essential. The actual separate review supplies fresh-context evidence; the author does not claim its own run supplies it.

## Native production acceptance layers

A4 note acceptance is documentary/protocol review, separate from every native production layer below. Later source, design and build owners must choose exact hooks for selected capabilities; none passes here.

| Native layer | Required future proof relevant to this protocol |
|---|---|
| `engineered` | Selected actual implementation/contracts preserve source/claim/time/policy/version identities and failure states; exact ownership/interfaces assessed in F/G/J. A proposed A4 template is not that implementation. |
| `fixture-verified` | Implemented logic executes permitted real/synthetic fixtures with expected results and regressions; record origin and target scope. I1 labeled quality and I2 challenge behavior remain distinct. A4's utility checks do not certify product code. |
| `staging-verified` | Actual composed staging source-to-storage-to-serving/UX/delivery/correction/security behavior with traces and environment identity; fake providers remain labeled. |
| `live-executed` | Authorized actual deployed/source/provider path and prospective runtime results, including elapsed-time and operational limits. A downloaded file or fixture cannot certify all live behavior. |
| `public` | The exact authorized public-facing release/claim/coverage surface exists and matches permitted evidence; publication is a separate decision and is not authorized by A4. |
| `human-completed` | Actual named human decision/review/customer action with date/evidence where required; a scripted user or agent judgment is no substitute. Q3/Q4/Q5 and buyer duties retain their own evidence. |

Research acceptance, specification readiness, founder canonical ratification, engineering/runtime readiness, commercial validation, launch readiness and demonstrated factory reuse remain distinct verdicts, as in A2. O4 audits exact acceptance hooks and retained gates; O5 records Q5 for the exact reviewed packet. A source card, schema/profile, cost comparison or design stress case never supplies a different layer by implication.

## Protocol acceptance and traceability

These are research/process acceptance duties, **not product REQs**. The full 22-row exact reconciliation is [obligation_routing.json](A4_artifacts/obligation_routing.json); original closure text is retained in each row. Unit mappings are contributor sets, not closure or first-listed ownership. The selected parent/child obligations remain open for their other legs.

| Duty | A4 acceptance evidence / downstream boundary |
|---|---|
| AC-EVID-01 | Scoped category/status/origin and dated locators; six example categories; F1/F2. Later source/market facts need actual evidence. |
| AC-EVID-02 | Source/provenance/card/rights dimensions and exact capture/hash scope; input manifest and template §§2–3. B1/C use-specific decisions remain open. |
| AC-EVID-03 | Separate clocks/precision and no historical backdating; exercise null/invalid/month dates and rejected mutations. B3/F3 still define source/outcome semantics. |
| AC-EVID-04 | Actual profile/report/request/partition/failure manifest fields; example local counts recomputed. Real C profiles and F2 contracts remain required. |
| AC-EVID-05 | Frame/selection/denominator/uncertainty labels separated from representative quality; 4/6 synthetic accounting. I1/B3 actual target-domain evidence remains required. |
| AC-EVID-06 | Synthetic, permitted golden and source-specific counterexample identities; §26.3/T01–T24 retained. I2 actual product verification remains required. |
| AC-EVID-07 | Policy-aware capture/retention/redaction/erasure and reproducibility limits; exact simulated transform. Real B1/F1/F6/G3 admission/security remain required. |
| AC-EVID-08 | Claim-specific failure/disqualification and explicit unknowns; no unsupported source/ownership/event inference. C13 and all named comparators remain. |
| AC-EVID-09 | Independent note/ledger acceptance, dated revision, durable interruption/resumption; pending exercise state and actual A3 ledger capture. Root independently accepts A4. |
| AC-EVID-10 | All nine empirical IDs, owners/evidence/blocks retained; no duplicate/satisfied/waived proposal. |
| AC-EVID-11 | Exact trace, native register shapes, acceptance layers and decision gates; empty product REQ map; Q1/Q2/Q6 answered and Q3/Q4/Q5 pending/Q7 optional. |
| AC-EVID-12 | Bounded one-unit writes, measured/unknown resources, stable install manifest and explicit downstream handoff; no production/external activity. |

The cross-artifact chain is `OL/operator obligation → unit → finding/source/capture/sample/fixture → decision → warranted REQ → exact canonical contract/native acceptance → later ticket → verification`. Preserve all compound legs, prior IDs and referenced normative companions. Research acceptance can annotate an A4 protocol leg; it cannot mark the whole source/runtime/commercial obligation discharged. A missing implementation-critical fact becomes a gated capability or owned explicit question, not a default supplied by decomposition.

## Alternatives and strongest counterevidence

| Alternative | Same-criteria assessment |
|---|---|
| One “verified” flag and a URL list | Low recording cost but cannot distinguish advertisement from operation, card hash from raw bytes, or access from use permission; rejected. |
| Retain every raw response forever | Stronger replay where lawful, but unnecessary copying, privacy and retention constraints make it an invalid universal policy. Prefer minimal permitted evidence and explicit replay limits. |
| Validate everything on synthetic fixtures | Cheap and reproducible for mechanics/counterexamples; fails actual source semantics, rights, representative quality, timing and buyer evidence. Rejected as empirical substitute. |
| Begin a real broad collector during A4 | Could reveal implementation issues, but bypasses B1/source-specific admission and B3 arrangements. A bounded synthetic/local example is appropriate to this design contract. |
| Exhaustive schema for every future source now | Could improve mechanical consistency but risks premature ontology/stack choices. Use a complete report contract with explicit unknowns, then refine source-specific schemas in F after C evidence. |

The strongest countercase is paperwork cost: elaborate provenance may slow small probes while still producing false confidence. The response is a minimal bounded packet generated alongside actual work, reusable fields/checks, concise captures and independent claim-fit review. The example cannot show that this overhead remains bounded at real source scale. C/G6 must measure acquisition, review/repair effort and storage rather than assuming cheapness.

Not examined: live source endpoints/terms/laws/prices; actual agency records or representative data labels; account/paid access; buyer outreach/contactability/conversion; repeated source timing; full T01–T24 execution; production code, security/runtime/provider behavior; independent backup/restore; final packet synthesis. No observational or commercial claim is inferred from these omissions.

## Observation reconciliation

All existing owners, earliest readout, required evidence, blocked claims and landings are copied exactly into the proposed reconciliation. Status remains **open**:

| IDs | Outstanding proof |
|---|---|
| OBS-A1-01 | Exact authenticated original-chat package lineage. |
| OBS-A1-02 | Historical raw sample/query/denominator reproducibility or explicitly new, non-equivalent dated evidence. |
| OBS-A1-03 | Current permitted actual source resources, profiles, keys/populations and rights for defined uses. |
| OBS-A1-04 | Repeated real source timing/yield/quality/workload with proper labels/denominators. |
| OBS-A1-05 | Actual buyer actionability, demand, acquisition/payment/renewal and economics under separately authorized field work. |
| OBS-A1-06 | Independent accepted-research backup and restore; same-copy process replay is insufficient. |
| OBS-A2-01 | Implemented composed runtime/security/tenant/delivery/usage/billing/suppression/recovery evidence. |
| OBS-A2-02 | Actual second/third-source or product reuse, work/cost/quality and incremental value. |
| OBS-A3-05 | C13 Sunbiz/Companies House actual profiles, temporal/rights/cost and conservative corporate linkage uncertainty. |

No new empirical duty is necessary for protocol definition. Source-family materiality is owned acceptance work; Q7 is optional pending and supplies no assumed founder advantage.

## Acceptance check and handoff

| A4 must-answer / acceptance item | Result and locator |
|---|---|
| Documentary/advertised/observed/inferred/proposed/unresolved claims distinguishable | Defined independent fields; all six instantiated in exercise claims; F1 and template §5. |
| Every factual finding dated and categorized | F1–F6 cite retained local sources or actual experiment clocks, with explicit observation type, scope and limitations. |
| Probe manifests/locators/hashes/times/sampling/rights | Complete template §§1–4; input manifest and concrete exercise manifest/rights/sampling/lineage. |
| Actual, supplied, synthetic, unavailable and disqualified evidence not conflated | Record-origin/capture/status axes; failure table; unavailable synthetic partition labeled; no agency-data claim. |
| Representative/adversarial/uncertain/counterexample sets separated | Template §§4–6; no representative quality claim from the example. |
| Restricted storage/redaction without false replay claim | Deterministic raw→derivative hash lineage, simulated local modes and explicit restricted-review/replay limits. |
| No historical import backdating | Current actual observation with preserved invented historical date; negative clock mutation rejected. |
| Small concrete exercise, interruption and fresh acceptance route | Frozen actual artifacts/checks; process exited/resumed; independent entry RESUME; original exercise acceptance pending; real accepted A3 ledger captured. Independent reviewer reproduced 20 checks; additive chronology review passed 8; root accepted the bounded exercise at 17:32:02Z. Full A4 acceptance remains separate. |
| A3 handoff, source-family and conditional coverage preserved | F2 and downstream_handoff.md; no C/D minimum reduced, no card→dataset promotion. |
| All upstream empirical and trace obligations retained | Nine open IDs reconciled; 22 exact children routed with original closure text. |
| Alternatives/counterevidence/resources/registers/requirements | Here and resource_accounting.json/register_proposals.json; zero product REQs. |
| Shared mutation and final acceptance | Not performed by worker; coordinator independently reviews, installs with modes, verifies manifest and closes A4 if warranted. |

The stable install manifest enumerates only worker-owned eligible output files and exact hashes/sizes; reviewer-owned files remain outside that manifest. Root must preserve the synthetic restricted directory/file modes for installed mechanical replay. No raw web transcripts or real restricted data are proposed for installation. [downstream_handoff.md](A4_artifacts/downstream_handoff.md) supplies exact B1/B2/B3/C/F/I/O brief additions. No next unit is executed by this worker.

Resource accounting is in [resource_accounting.json](A4_artifacts/resource_accounting.json). Actual timestamps and storage bytes are measurable; wall elapsed time is not CPU time or founder labor. Inference charges/tokens and founder time are unknown, not zero. No purchase, external fetch, outreach or publication was made. No total monthly cost conclusion is drawn from this unit.

## Open questions

No new founder answer is needed to define this protocol. Q3/Q4/Q5 remain pending at their established scope/design/ratification gates. Q7 remains optional pending; no advantage is assumed. Q1/Q2/Q6 remain answered.

REV-A4-001/FIND-A4-001 is resolved by root’s dated A3 clock addendum; preserve original card values and install the linked addendum. REV-A4-002/003 are resolved for the bounded exercise by root’s separate acceptance. Full A4 review/install/closure remains pending. B1 must establish source/use-specific admission before actual C capture; B3/C must define prospective arrangement/readout and source-specific sampling scope; I1 must specify actual label/rubric quality evidence. These are existing owned downstream duties, not invented blockers or completed observations. Independent reviewer/coordinator acceptance of this candidate remains pending until actually recorded.

## Spec requirements emitted

**None. REQ-EVID-0001–0199 remain reserved and unused.** The deliverables define research/protocol/packet acceptance, not a selected product behavior. AC-EVID-01–12 preserve their substance without fictional REQ rows. Later F/G/I owners can emit warranted product requirements from their own allocated ranges and exact source/decision evidence. Proposed native layer hooks above are guidance, not passed production gates.
