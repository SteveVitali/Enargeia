# Phase 4 integrated review — part A

Verdict: **changes required**, followed by affected packaging/dependency/budget recheck. This is the bounded foundation/discovery contribution to one integrated review, not a new upstream design audit or independent final admission.

Reviewed all 12 foundation and 20 discovery/semantic candidate ticket contracts. Repeated identical contract lines were read once and reused. Reviewed the new sole-owner/caller cuts, the selected original C201 acquisition/native/intake/repair protocols, C202 artifact/compiler/current-eligibility/runtime/cache/promotion and fixture-composition protocols, G5 whole control/recovery protocol, G4 persistence/budget/lease bridge, and F6 propagation boundary. Accepted unchanged upstream design assurance remains qualified to its original scope.

## Grouped actionable findings

### A-01 · P1 — Make the two J1 installation contributions independently satisfiable

**Exact selectors:** `drafting/foundation/FUND01.1/ticket.md` and `FUND01.2/ticket.md`, `## In scope — deliverables` items 1–2, AC1–AC4, Tests; source `docs/research/J1_artifacts/P01_schema.sql` lines 1–1213 versus 1214–1853; metadata rows `analysis/foundation-contracts.json /tickets/0` and `/tickets/1`.

Both tickets claim sole ownership of the complete installation manifest, full ordered schema/guards, whole installation/rollback and final replacement functions. FUND01.1 loads only the first SQL part, while its AC3 requires final functions in the second part. AC4 correctly gives complete installation to the second contribution, but does not reconcile those contradictory deliverables/ACs. A worker cannot finish the first ticket as written without implementing the later ticket or weakening its own acceptance.

**Affected:** FUND01.1, FUND01.2 and their final normalized contracts/fit records.

**Concrete correction:** FUND01.1 owns only the exact denied base-schema contribution and its local syntax/constraint/revoke tests, with no complete-install result or runtime grant. FUND01.2 exclusively owns ordered composition, original full-artifact identity, final typed guards/replacement functions, full installation/rollback/reapply and integrated negatives. Give FUND01.2 an explicit immutable input port to the landed first part (exact identity/order/schema assumptions and required prior evidence), and account honestly for the relevant earlier SQL/code/test reading needed to verify its cross-part references. Do not merely delete the full-install duties: move them once to FUND01.2. Recompute the affected full-run budget after making that input contract concrete.

### A-02 · P1 — Resolve the implicit G4 budget/G5 control implementation cycle

**Exact selectors:** `drafting/foundation/OPS01/ticket.md` Goal/deliverables/AC1–3; `drafting/foundation/FUND06/ticket.md` Depends on, deliverable 1 and AC1–2; `docs/design/G5_artifacts/P01_contract.json /control_protocol/request_context/before_write`, `/live_continuation`, `/retry`, `/reservation_order`; `docs/design/G4_artifacts/P01_contract.json /g2_persistence_bridge/authority`, `/atomicity`, `/guard` and `/semantic_invariants`.

OPS01's operational whole protocol must resolve/lock actual jobs and original-root budgets, reserve and recheck remaining capacity, and retain the same root through uncertainty. FUND06 is the sole implementation of those G4 reservation/job/lease algorithms, but currently follows and depends on OPS01. The explicit graph therefore hides a semantic dependency. An OPS01 implementation must otherwise stub a load-bearing budget guard, invent a second budget owner, or pull future kernel work forward without a contract.

**Affected:** FUND06, OPS01, OPS02, global order and their affected fit/port records.

**Concrete correction:** Land the denied FUND06 kernel before OPS01 with prerequisites FUND01.2/FUND02/FUND03/FUND04/ADMIN01B; OPS01 then depends on FUND06. Preserve the original G4 current-control/lock/actor/authority predicates at a declared existing-owner call boundary; an unavailable current-control provider denies positive operational use. OPS01 integrates the sole kernel into the entire original G5 transaction/session protocol; OPS02 subsequently mounts the complete jobs/budget UI/API on that same authority. No separate persisted permit or substitute budget ledger.

Required integration negatives: same-root reservation at initial T1 and after pending/ready ambiguity; concurrent reservation/exhaustion; cancellation/lease/current-authority changes between each phase; lost pinned context; completed same-effect paths rechecking current budget/permission; no fresh root or second prepare counter on retry. Kernel-only synthetic tests do not claim operational G5 readiness; whole positive and adverse paths must run after both actual owners land.

### A-03 · P2 — Remove the stale five-vector limit from codec acceptance

**Exact selectors:** `drafting/foundation/FUND02/ticket.md` deliverable 1 and AC1; `docs/design/engine-phase2/D201-contracts.json /x-codec-vectors`; `D201-fixtures.json /digest_vectors`.

The ticket says “five acceptance digest vectors” and “All five complete D201 digest vectors,” but its exact companions contain six positive codec vectors, five codec negatives, and fourteen digest-profile vectors. Full data conservation passes; the executable acceptance wording is narrower and ambiguous, so an implementer can stop after an arbitrary five cases while claiming AC1.

**Affected:** FUND02 and final normalized contract.

**Concrete correction:** Cite the complete positive/negative codec arrays and all selected digest-profile vectors by exact source selector rather than a stale count. Explicitly cover every declared vector and negative expectation, including normalization, changed purpose/refencing, release/accepted-record subjects and preservation of decimal strings. Do not change accepted vector bodies.

## Checks and evidence

Independent `review/check-part-A.py` decodes both documentary codecs (including explicit UTF-8/hex derivations), compares exact typed values to the effective/input sources, checks provenance hashes and full prose/SQL extracts, and resolves every literal reference against the registered local schema bases. Result: **32 tickets; 2,914 exact JSON selections; 247 prose/SQL extracts; 6,647 literal edges; zero unresolved or uncontained edges except the explicitly owned closed-union branches**. See `part-A-mechanical.json`. The closed-union exception delegates the full unchanged union to ADMIN01, never installs a narrowed URI.

The exact requirement owner companions were checked against their original definition or complete registry row, including retained original compound/layer/gate fields. Earlier incomplete per-author stamps are not the final ownership authority. The updated unified graph includes SEM04E → EVAL02B; the initially observed omission was stale root integration data and is not an outstanding finding. Current global metadata reports no missing dependency nodes or duplicate/missing operations.

Fixture checks conserve all 129 immutable artifact/scenario identities, the complete static recipe and original correction/schema/semantic sections at SEM00F; all 66+7+10 exact schema assignments at SEM02A; and every non-body starting-state/trace/request/effect/forbidden/oracle root at SEM05. Every owned operation must have its exact OpenAPI body in the corresponding decoded packet. See `part-A-fixtures-operations.json` for the separate check output.

The C201 I23 retained clause is present exactly in the discovery successor overlays. The review found no new duplicate writer at OPS01/RES04A barrier versus impact, OPS03/DATA06B policy versus physical-copy, or SEM04E/DATA02D eligibility versus full ActivationBinding equality. C202 logical authority remains interpreted IR; compilation does not depend on later execution or activation; full eligibility retains current caller transaction context and original guards. The SEM00F/SEM02A/SEM04E/SEM05 cuts preserve static/schema/eligibility/composed evidence distinctions. No actual source/human proof is inferred.

## Admission limits and tradeoffs

All measurements remain candidate proxies until the final fixed instruction/current-memory pool, exact requirement owner companions, final filenames/aliases and affected corrections are included. SEM02A's 113,069 estimate is an explicitly disclosed target/preferred-packaging exception, not certified fit. The 89,600 target and well-below-128,000 whole-run rule are unchanged; review budgets are separate. No lowered reserves or outer-ceiling substitution is endorsed. The kernel/installation fixes require new affected measurements.

No recommendation to merge the large semantic producer cuts: each preserves a meaningful original state/authority boundary, and their complete companion loads already approach the declared full-run limits. Static fixture loading, schema adaptation, live eligibility and composed execution are distinct duties; their split must not be represented as four independent proofs of actual truth.

This bounded review does not claim a second fresh semantic reread of every duplicated schema/property, every unchanged individual operation branch, all accepted research, implementation code, or actual runtime behavior. It independently checked all ticket contracts and exact mechanical closure, then reviewed changed decomposition decisions against the load-bearing original protocols. It did not enumerate canonical files, inspect held data/metadata, access the network, or implement anything. Root retains final requirement/gate/tail coverage, normalized packet validation and the one grouped correction/recheck.
