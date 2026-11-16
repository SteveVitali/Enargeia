# O202 — independent integrated review

Reviewed 2026-11-13T02:51:30Z; original22criteria frozen 2026-11-13T01:37:49Z. Reviewer `/root/phase2_integrated_review`, GPT-6 Astra High.

**Disposition: one grouped correction required before exact adoption/handoff.** The assembled product, state/type/authority/temporal, admin/API and proof design is otherwise consistent within this integrated review scope. This is design review, not implementation or empirical acceptance.

## Frozen review identities

- `docs/2_canonical_design_spec_v0.6_draft.md` — SHA256 `02ff999626f9bb31789b8796a6e3cab777a561e989fede4bdd377d1380bee04c`

- `docs/design/engine-phase2/packet-index.json` — SHA256 `6c8ebf56cace8438be7199c4eabb6b6c8539de6a57aeb7adf052905369a4c6f6`

- `docs/design/engine-phase2/O201-synthesis-map.json` — SHA256 `04854606e4db7231355720ab81688308b4d8b4a76984243e6079f1e6311fae9d`

- `docs/design/engine-phase2/O201-final-handoff.json` — SHA256 `fb67d4874d438f82fe56179b41ef637016ebbe4b7a5482ebcb20e4b080d588b3`

## O202-R1 — portable normative locator closure (P2)

Six active F201 owner/fixture locators still name absolute temporary E201 author paths. Their hashes match canonical files, but the packet has no explicit relocation rule for these nested active imports. Top-level pins and historical acceptance metadata do not supply a normative resolver.

- `docs/design/engine-phase2/F201-oracles.json:5237` — `/evaluation_owner_binding/schema_owner`

- `docs/design/engine-phase2/F201-oracles.json:6105` — `/evaluation_owner_binding/study_protocol_cases/owner_contract/file`

- `docs/design/engine-phase2/F201-oracles.json:6117` — `/evaluation_owner_binding/study_protocol_cases/studies/0/closed_owner_fixture/file`

- `docs/design/engine-phase2/F201-oracles.json:6201` — `/evaluation_owner_binding/study_protocol_cases/studies/1/closed_owner_fixture/file`

- `docs/design/engine-phase2/F201-oracles.json:6285` — `/evaluation_owner_binding/study_protocol_cases/negative_cases/owner_fixture/file`

- `docs/design/engine-phase2/F201-economics.json:1159` — `/E201_binding/owner_contract_pin/path`

**Minimal counterexample:** A fresh authorized checkout contains every canonical packet artifact but none of the temporary author directory. Following STUDY-A’s `closed_owner_fixture.file` cannot locate its full declared starting state. Selecting some other file by basename would invent identity resolution. This counterexample is documentary; no checkout was created or deleted.

**Correction:** Add an exact source-artifact-hash + JSON-selector + old-value → canonical-target-path/hash/selector alias overlay, consumed explicitly by packet precedence and complete-companion extraction. Limit it to documentary imports; preserve runtime/source IDs, schema URNs, fixture IDs and digest subjects. Rebase the six active fields only if exact affected identity/acceptance reconciliation is preferred.

**Affected recheck:** Resolve all six from canonical-only allowlisted files; reject wrong source hash/value, target hash or selector; verify unchanged runtime/fixture meaning and the updated exact packet/narrative identities. No repeat subsystem audit is necessary.

## Integrated criteria disposition

- **O202-C01 — Product and scope: design-consistent.** Main §§0–2,9,17,19.3,22 and Appendix F preserve the reusable linked-knowledge product, population queries and admin-first sequencing without selecting Toronto, a buyer or a customer queue.

- **O202-C02 — Bounded ontology horizon: design-consistent.** Main §2.1 maps all eight families and keeps D8 a cross-domain product; §§2.2–2.3 retain native grain, typed association, uncertainty and separate clocks.

- **O202-C03 — Earned autonomy and comparative reuse: design-consistent.** Main §§7,9,15,18.4,19.2 retain competent deterministic baseline, comparative reuse alternatives and scoped earned autonomy; accepted comparative review reused.

- **O202-C04 — Exact accepted inputs and normative authority: correction-required.** Exact four final input hashes verified; seven accepted contribution records and narrow PREC01–05 preserve authority. O202-R1 remains for six active temporary import locators.

- **O202-C05 — Producer and consumer closure: correction-required.** Main §§4,6,10–14,16–18 and selected C201/D201/E201 schemas agree on native V2, unchanged proposal ABI, full group receipt and typed study/wire ownership. Portable documentary reference resolution still needs O202-R1.

- **O202-C06 — State, concurrency and repair: design-consistent.** Main §§10.4–11.5,13,16.2–16.4 and selected D201 CanonicalChangeProposal/CommitGroupReceipt, E201 command/precondition/lookup bodies preserve stable owner effect versus refreshed attempt, complete group authority and durable owed work.

- **O202-C07 — Temporal semantics and availability: design-consistent.** Main §§2.3,14,18.3 and F201 global_rules/temporal and wire projection semantics distinguish seven temporal modes, retention and actual handoff; accepted B/D/F temporal assurance reused.

- **O202-C08 — Authority, privacy and evidence lineage: design-consistent.** Main §§0.5,3.2,4.2,11.5,14.4,16 and exact C201 store binding/D201 console channel preserve per-act current authority. PREC01 retains the unchanged F1 admission clause verbatim.

- **O202-C09 — Discovery and source understanding remain real capabilities: design-consistent.** Main §§1.1,3,6,17.2–17.3,18.5 and F201 journey require produced candidates and produced/reviewed profiles; prepopulated final cards and known-key-only maintenance do not pass.

- **O202-C10 — Identity and canonicalization meaning: design-consistent.** Main §§2,11.3,12–13,18.3 and F201 within_ontology_identity_gate keep zero-anchor native association distinct from same-entity proof and preserve reversible correction.

- **O202-C11 — Complete admin and shared API coverage: design-consistent.** Main §§16–17; accepted E201 full coverage assurance; selected canonical commit/delivery/study/precondition/lookup operations and E-owned wire types preserve common handlers, permissions and controls. Study kind is in existing authoring coverage; explicit pruned operations are unsupported duplicate/immutable edits, not omitted supported backend capabilities.

- **O202-C12 — Non-vacuous cumulative linked-knowledge proof: design-consistent.** Main §§1.1,17.7,18.5 and F201 /journey fix all nine categories and actual complementary-domain relation; negative/unresolved cases and actual correction remain required. Narrow maintenance or synthetic/source-link results are not generalized ER/J01 proof.

- **O202-C13 — Evaluation answers are specified before implementation: design-consistent.** Main §18 and F201 oracle/owner bindings preserve exact expected semantics and distinct evidence layers. E201 typed study fields, SP-AUTHOR/RUN/LOCK/CLAIM/READ and wire unions preserve weights/roles/exposure/inconclusive results with no omission-based promotion bypass.

- **O202-C14 — Original and new requirement conservation: design-consistent-with-reused-assurance.** Complete main Appendix A read; F201 accepted conservation reused, targeted compound original definitions inspected through safe v0.5 requirement-contracts. Root actual parser report read: exact 208 literal IDs, no missing/extra/expansion. Full 552-row audit deliberately not repeated; final O203 reconciliation remains separate.

- **O202-C15 — Source holds, exclusions and current-state duties: design-consistent-with-reused-assurance.** Main §§19.3,21 and F201 changed_applicability, observations, rc_original_rows, packet duties/tail and selected native/shared rows retain C16, source holds, nine OBS, RC1–4 and full CAP/GATE/REC/DOC/current-state duties at explicit triggers.

- **O202-C16 — No mandatory design concealed as future research: design-consistent.** Main §§18–22 separates complete algorithm/type/oracle duties from actual source/human/runtime/quality/capacity observations. Remaining decisions disable dependent claims/acts rather than forcing implementers to invent semantics.

- **O202-C17 — Economics and operating constraints are honest: design-consistent.** Main §19 and F201 economics null actual values/accounting cases preserve pilot/growth assumptions, once-only attempts/effects/cash/work and null whole costs; ER03 undecided budgets validly remain.

- **O202-C18 — Whole-run 256k implementation packaging: correction-required.** Main §20 and packet/map require bounded complete standalone companions, transitive schema/protocol/starting-state/acceptance closure and full rereads. O202-R1 must make the six active imports portable before relying on that closure.

- **O202-C19 — Full context budget and normal rigor: design-consistent.** Main §20.2 preserves 256k baseline, 89.6k target, well below128k stricter fit, 153.6k outer ceiling, all normal phases and reviewer contexts, no compaction or arbitrary old ticket count.

- **O202-C20 — Actual parser and requirement packaging: design-consistent-with-reused-assurance.** Literal convention/pattern in §0.2/§20.2/Appendix A matches root unmodified actual spec_req_ids report. Original requirement reservations remain provenance, not active expansions; O205 final adopted-byte check remains owed.

- **O202-C21 — Founder and empirical gates stay exact: design-consistent.** Main §§0,18.5,19.4,22/Appendix B leave ER04 unanswered, ER03 null, exact O204 adoption/O205 handoff pending and source/human/public/commercial gates independent. No new source/geography/offer choice inferred.

- **O202-C22 — Bounded independent assurance and correction: complete-scoped-review.** One original-first integrated pass completed; unchanged accepted unit reviews reused. One grouped actionable packaging finding, separate root clerical correction, precise read/evidence limits and affected-only recheck requested.

## Constructive seam scrutiny

These were source-grounded documentary counterexamples, not executed tests.

- **CX01: Native V2 batch with no real legacy F2 mapping.** §0.5/§4.2 and C201 NativeAcceptedBatchRef require native owner; PREC01 replaces only first I23 clause, preserving F1 admission. No fake mapping or F2 row.

- **CX02: Valid A command plus stale/denied B participant, or torn A4/B3 vector.** §11.4 rejects entire group/torn vector; E canonical-commit wire embeds exact D201 proposal and full receipt, not singleton cut.

- **CX03: Same owner effect after lost acknowledgment but newly issued HTTP If-Match.** §16.3 and exact HTTP identity treat changed token/body as explicit new transport command; stable owner effect/root remains separately reconciled, never automatic new key.

- **CX04: Timeout lookup sees replica miss, expired history or unknown provider result.** E LookupResult permits retry only authoritative_absent with complete linearizable coverage and owner reconciliation; all other states preserve no-retry.

- **CX05: New P2 current state while D1 was actually served, D2 only prepared.** §14.4/E delivery routes preserve exact D1 selected bytes and new controlled replay; D2 remains unknown/not delivered. Current console grant cannot be replaced by shared-admin audience or internal_design purpose.

- **CX06: Two native records have a source-declared link but no entity anchors.** §11.3/§18.3/F201 identity gate permit exact association scope; no generalized ER claim. Three-anchor weak bridge cannot produce ABC membership.

- **CX07: Study A and B have identical outcomes but exchanged inclusion probabilities.** E typed StudyProtocol and F study expectations produce 1/11 versus10/11; only untouched u1/u2 enter estimate; two groups remain inconclusive and cannot promote.

- **CX08: Legacy lock body or omitted protocol used for a new inferential promotion.** SP-LOCK requires exact protocol-aware body for stored protocol run; SP-CLAIM applicability is server-derived from stored scope/policy, so omission cannot waive it.

- **CX09: Query denial, inaccessible existence, generated result and unknown handoff.** §18.3/F wire projections preserve exact HTTP Problem versus QueryOutcome bodies and actual current binding; safe404 is not proof of absence, isolated permit shape is not transplanted authority.

- **CX10: Six economic sensitivity alternatives or retry multiplier counted together.** §19.2/F economics require separate version2 branches and all-attempt volume once; twelve .20 attempts are2.40, alternatives are not2.22 per attempt, unknown categories keep whole cost null.

- **CX11: Institution/government activation relies on Appendix A heading only.** Full definition selectors preserve institution/site/code/phase and nonmonotone government state duties; §20.1 requires complete bounded companion extraction, not headline substitution.

- **CX12: Fresh canonical checkout without the temporary E author directory.** O202-R1: current nested normative file imports lack an explicit relocation rule despite matching installed target hashes.

## Reused assurance and remaining gates

The seven exact acceptance records cover A201–A204, B201, C201/C202, D201/D202, E201, the narrow E201/F201 statistical amendment, and F201. Historical E bytes remain historical through the explicit amendment/snapshot map. The source association versus same-entity distinction, native positive registration cuts, complete atomic groups, exact retained delivery, SP handler enforcement and original full conservation were scrutinized at their integrated joins; unchanged subsystem reviews were not repeated.

The root’s actual parser report establishes only208 exact literal IDs with no missing/extra/range expansions. Accepted F201 conservation preserves112 original requirements,96 new proposals,552 original outlines plus20 new,9 OBS,RC1–4,6 packet duties,source holds and full tail. Targeted original native bodies were read via the safe registered v0.5 requirement-contracts file; no fresh whole552-row semantic audit or held-source access is claimed. O203 still owns final exact reconciliation.

ER03 budgets remain validly null; ER04 first proof remains unanswered. Actual source/rights/staffing/native/independent-human/runtime/browser/statistical/generalization/cost/public/commercial evidence remains unperformed at its exact gates. O204 exact adoption and O205 accepted handoff remain pending; prior-version approval or general proceed is insufficient. Full noncompacted256k implementation packaging retains89.6k target, well below128k fit and all normal phases.

Root separately reported **O203-C1**, four table-delimiter rendering corrections (lines1075,1194,1323,1385); content rows are intact. This is not a second substantive finding.

Exact read scopes/hashes/time and truncation qualifications are in `O202-review-inputs.json`; original criteria and input record are preserved as `O202-criteria.*`. Root is the sole canonical/shared-state writer. No implementation, source/held/external/install/research act, product runtime/test run or extra agent was used.
