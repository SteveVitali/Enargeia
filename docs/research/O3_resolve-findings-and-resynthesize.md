# O3 — Resolve findings and resynthesize

Status: accepted by coordinator 2026-11-12T00:02:17.157762+00:00 after independent affected PASS for both O2 findings. Canonical Draft v0.3 / packet `O3-P01.draft.1`; not ratified or authorized for implementation.

Stream: Final synthesis and review · Researched: 11 November 2026 UTC · Author: `/root/o3_spec_repairs_author`, High · Ledger row: O3. Confidence: high in the bounded documentary repair and tested finite design paths; actual runtime/provider/human behavior remains unverified. No requirements allocated or emitted.

**Both accepted O2 findings are incorporated as one coherent repair.** The closed specification now adopts the full developer and operator instructions it already promised. The control protocol now explicitly uses its existing limited-recovery design: durable denial and immutable request identity are persisted; intended snapshot data stays in the pinned live request context, and losing unfinished context forces reset/readmission or offline service. This does not select the rejected reset-after-every-restore alternative.

Inputs are the exact [O3 scope](O3_artifacts/P01_scope.json), accepted [O2 findings](O2_independent-specification-review.md), original frozen [O1 index](O1_artifacts/P01_packet_index.json), actual Q3/Q4, full affected H4/H5/G5/I2/J1 contracts and their exact used registered dependencies. The [O3 companion](O3_artifacts/P01_contract.json) records the original identities, every M01–M28 and D1–D9 recheck, eight documentation pages, dependency assessment and executable checks. The current [O3 packet index](O3_artifacts/P01_packet_index.json) supplies exact current normative identities/selectors and landings; the original O1 index is unchanged.

## 1. Findings and actual repair

### F1 — Full operative developer/operator contracts are explicitly adopted

**Claim / status:** VERIFIED as a documentary correction: the current closed union includes H4 §§2–6 and H5 §§2–6, their complete constituent duties and actual used dependencies. This is not evidence of implemented delivery or usable support. **Observation type:** directly inspected local specification and typed examples. **Retrieved:** 11 November 2026 UTC, within this O3 work window.

O2-P01-F1 is **accepted**. H4-DEVELOPER now selects D1–D9, complete baseline input traversal, whole-publication-group application, durable checkpoint placement, crash-before/after-commit replay, current permission, fixed export, interrupted-download rejection, the actual error/quota/provider states and all eight documentation pages. H4's 23 complete JSON examples and literal CSV are explicitly selected instructional fixtures. Fictional clocks, IDs, coverage and `SYNTH_UNADOPTED` billing values remain fictional; they do not override actual Q4 or supply source/entitlement evidence. Historical example validation remains nonnormative proof history.

H5-WORK now includes all five views, coordination lifecycle, every M01–M28 trigger/owner/evidence/action/failure/measurement row, adverse paths and common W/§6 work accounting. This includes M20's actual supported channel, unknown submission and repeated rescue; M21's no-finding reviews, failed refresh and missed calendar coverage; M27's refusal to close required controlled cleanup as `completed_with_limits`. Current authorization and authoritative effects remain separate from a work-item status. Original age, unresolved cohorts, failed/assisted work, waiting, root budgets and once-only cash/human allocation remain mandatory.

The actual changed dependency class was checked semantically. H5 M23/M24 require **G5 §4**, including exact manifest, current approval, preflight, expand/backfill/switch, irreversible contract and compatible rollback. M21/M27 and triage require **G5 §6**, including real denominators, missing telemetry, incident owners, no-responder containment and safe-log/retention limits. Those sections are now selected. H6 §§2/4/5 were already selected and supply full display, complete-process accessibility and performance/private-content obligations. Existing F1/F6, G4/G6, H1/H2/H3, I1/I3/H7 and G7 selected contracts supply the other used authorities and measurement duties; no implicit new API, source right, support promise or study appears. Eleven explicit affected dependency edges record the reasons, rather than treating a matching section count as proof.

Actual Q4 replaces only historical pending/unadopted policy values. The CAD99 gross offer/full eligible-period gross remedy, quality work allocation and qualified witness choice survive. Accepted H7/FU1 supersedes the earlier founder-walkthrough request; real unfamiliar-user/AT obligations remain unpassed. I2 primary C37's stale `all27H5` label is corrected to `all28H5`; its scenario meaning, owners and evidence layers are unchanged. The I2 companion and prior review identity are retained unchanged.

**Outline delta:** CORRECTS OL-A2-0214 / RC3's closed adoption set and confirms the original developer/operator design duties. No new REQ or acceptance layer.

### F2 — Required durable intent data now matches its typed/storage representation

**Claim / status:** VERIFIED as a bounded design correction: the revised persistence requirement is representable by the existing closed `G5.ControlMutation` and J1 intent/document tables. Safety and actual runtime enforcement remain UNVERIFIED. **Observation type:** directly inspected specification/schema/DDL and executed finite design-model probes. **Retrieved:** 11 November 2026 UTC, within this work window.

O2-P01-F2 is **accepted with its expressly offered alternative**: revise the unnecessary intended-snapshot persistence requirement. The old mandatory `intendedsnapshotref/digest` bridge and T1 payload promise are removed. Existing external complete-current snapshots/witnesses remain required and retention-limited; the change removes only an extra recoverable copy/binding in durable intent evidence.

The exact operative contract is G5 `/control_protocol/request_context`, its corrected ControlIntent bridge and primary §3; J1 `/storage_semantics/control_intent` and SQL `control_intent_identity` supply the physical join. It specifies:

- T1 persists immutable prepared `ControlMutation` evidence, exact scope/mutation/fingerprint/generation and denial before **any** external write, including snapshot materialization. The intended witness and permitted snapshot bytes are live context in the continuously pinned session.
- The fingerprint commits all immutable mutation inputs, the complete intended witness fields and intended availability. Actual bytes must match their digest; current scope/coverage, permission/retention/expiry, actor/approval, original budget and head/session are independently checked. Hash equality cannot replace those checks.
- T2 applies only the exact intended current snapshot while denied. T3 checks the fresh direct ready head and pending mirror against the same context, finalizes once, and preserves intended denial rather than setting availability blindly true.
- Unknown CAS/commit outcomes reconcile the same identity, budget and actual evidenced phase. Repeated prepare/apply/finalize cannot increment counters or effects twice. Missing/expired evidence, lost context/session, different fingerprint or unknown head never unlocks the database.
- A same-session repeated finalization rechecks current guards before returning the prior result. A later request may read currently permitted completed status, but cannot reconstruct/re-finalize an old intent. Ordinary serving uses its separate complete current release predicate; it does not require keeping old volatile request context forever.
- Loss of unfinished context preserves denial and invokes existing blocked-head fencing then RB7 reset/readmission or offline. A healthy old ready head, backup, hash or new key/budget is no substitute. No selective-continuity improvement or perpetual retention is promised.

The SQL trigger now binds the immutable evidence's actual type, prepared phase, scope, mutation and fingerprint to the intent. Identity, prepare generation and evidence reference cannot change. **The evolving SQL protocol phase is intentionally excluded from that immutable tuple**: pending/unknown/applied/finalize/completed/blocked transitions remain representable with the same prepared evidence. Current permissions, source/retention and transaction/session ordering remain controller duties; the DDL does not pretend to prove them.

**Why this alternative:** a durable intended-payload store could repair representability but would add storage/lifecycle/retention machinery without supplying the already disclaimed continuity after lost request context. The existing policy already chooses denial/reset for that case. Revising the unnecessary persistence promise is smaller and coherent with actual Q4. Leaving the mismatch unchanged would force a builder to invent a store. Removing the witness or guaranteeing context recovery would change the policy and was not chosen.

**Outline delta:** CORRECTS OL-A2-0214's contradiction while preserving OPS/SEC/JOB/POL meanings and actual Q4. No new subsystem or requirement.

## 2. Focused checks and independent review boundary

The retained offline jsonschema4.17.3/pglast8.7 environment was reused read-only with `python3 -B -I`, SSL preloaded and socket creation denied; no install or network reference resolution. The companion retains the executable design-model program and actual results. **245/245 focused checks passed** at `2026-11-11T23:51:10.982201+00:00` (0.219 seconds measured execution). The earlier 231-check run remains history; the additional run followed explicit unknown-ack and prepared-evidence-phase refinements.

Checks exercised actual model transition entry points through finalization and release, with allowed controls and individually changed actor/operation/generation, approval, session/lock order, permission/retention, current policy generation, original budget/expiry/cap, real snapshot bytes/reference/digest/coverage/expiry, stored identity/generation and current direct head/nonce/revision/freshness. They include repeated and completed paths, T1-before-CAS, unknown pending/T2/ready acknowledgments and preserved denial. The existing accepted J1 `recover` consumer was invoked with a positive control and actual original/session/frontier/registry mutations, producing reset-only with the candidate closed. This was not a second full J1 proof run.

All 23 complete H4 instructional bodies validated against their actual referenced retained G2/imported schemas. The complete CSV's exact bytes/header/rows and JSON cells were checked. The current full integrated SQL passed PostgreSQL18 grammar and its existing actual ordered FK/unique-reference graph inspection. Static grammar/model results do **not** establish installed trigger behavior, actual locks/CAS/concurrency, transport, provider authentication, operational recovery, source rights or human success. Those existing I2/I4/OBS layers remain unpassed.

Final conservation inspection passed22 checks across98 current normative entries and284 selected JSON pointers. It confirmed exact unchanged112/552/448/9 maps, original Q3/Q4, current schema/alias/catalog bindings, unchanged original schemas/requirements/proof histories and the single I2 count edit. The final hash-pinned SQL also passed a separate grammar/reference inspection; its actual immutable tuple excludes protocol phase, so all declared unknown/reconciliation/finalization phases remain representable. These identity checks supplement the semantic checks above.

Independent O3 review must assess the full affected meanings, chosen persistence revision, phase/currentness guards and exact current packet identities. The author cannot supply final acceptance of its own correction (OL-A2-0211). No O2 finding is rebutted or deferred; both remain candidate repairs until that independent review and root acceptance. O4, actual exact-version Q5/O5 and explicitly accepted O6 remain mandatory.

## 3. Conservation, history and limitations

Appendix E retains all448 original finding dispositions and adds explicit O1-P01-R1/O2-P01-F1/F2 dispositions. O1's accepted assembly correction and O2's accepted audit remain history; neither is rewritten into a false pass on the changed bytes. Current registry/schema consumers receive current hashes, while historical `files`, reviewed outputs, original locator hashes and prior proof runs remain identified as history. H5's two changed imported value hashes have explicit current successor bindings. The new index is the operative versioned successor, not a replacement for the unchanged O1 evidence packet.

All112 original requirement definitions/IDs/owners/layers, all552 original outline landings, all nine observation owners/readouts/blocked claims and every original source/held/reliance gate are retained. The exact unchanged maps are compared with the accepted baseline; that mechanical conservation does not substitute for substantive review of the affected contracts. AC-A2-01–06 remain complete: exact selected/conditional scope; evidence/unknowns; alternative-market depth; whole cash/work; standard self-service plus bounded active-founder work; and separate readiness/product/reuse verdicts. RC1–4 remain claim-specific duties, not an archive-completeness certificate.

No source requests, search, accounts, mail, credentials, external action, production implementation, decomposition, tickets or publication. No held-file contents/metadata access or cleanup. Only the nine scope-owned author outputs are changed; root owns registers/status/acceptance. The only I2 edit is the stale inventory count. Exact scope/registry locators were used; no missing-path search or repository enumeration. Some long displays truncated, and decisive sections/fields were reread narrowly. No full repeat of O2 or original archive review is claimed. Root owns elapsed/allocated windows; actual cash/tokens/active compute are unknown.

## Open questions

No new founder choice is required by this candidate: the original Q3/Q4 choices are preserved. Independent O3 acceptance, O4 readiness, Q5 exact-version ratification and accepted O6 are still owed. Actual provider/runtime/current-source/human/commercial evidence remains with the original owners and readouts; it is not falsely discharged by these checks.

## Spec requirements emitted

None. No IDs, meanings, owners, source/native scopes or evidence layers are added, removed or reassigned.

## Coordinator acceptance

Accepted 2026-11-12T00:02:17.157762+00:00. Reviewed primary SHA `96308d5f97060da3955779467f9302eab0a57e178f3c6e9abee182e78a376b9d`; installed primary differs only by coordinator status/acceptance annotation. Current canonical Draft v0.3 SHA `7dba06e33790edccafd30ceaf5d88c46a3879ea0650e4c495c8f9a706b525616`; current O3 index SHA `a312611294a9cf0cd7bfd3dc9b002635ecd63c7f72fc8329ed4d2a99bdee75b2`; independent review SHA `06c15547a7773cd6de88ad011dcc8fe2147e92d1d385dc86b5ae55a13df41272`. All nine reviewed candidate identities remain in execution-state; index candidate_outputs records the reviewed freeze, not a new hash for this nonnormative coordinator annotation. Both O2 findings resolved with34 independent consumer probes and complete affected semantic checks; no product evidence layer passed. O4 readiness, actual Q5/O5 and accepted O6 remain.
