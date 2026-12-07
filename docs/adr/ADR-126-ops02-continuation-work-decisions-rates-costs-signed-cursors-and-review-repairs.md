# ADR-126: OPS02 continuation: work items and assignment, recorded budget decisions, origin, rate and cost seams, signed list cursors, and the review repairs

- **Status:** Accepted
- **Date:** 2026-12-02
- **Ticket:** OPS02 (120) continuation (branch `ops02-work2` from b8eed384)
- **Requirement ids:** REQ-JOB-0001 (engineered and fixture-verified layers only; the
  staging-verified and live-executed layers stay at their gates, D-OPS02-6, D-OPS02-7)
- **Amends:** ADR-125 (§§1, 3, 4, 5, Consequences, Alternatives and its Status line: see
  "Corrections to ADR-125" below; ADR-125 stays as written); ADR-104's `CommandRefusal` (an
  optional fixed `detail`) and `submission._owner_result` (now the public `require_owner_result`,
  same checks); ADR-123's `resources.digest_of` (a binary float digests as its exact decimal);
  ADR-102/123's shared panels (`useRead`, `CommandReview`, `PagedTable`, the receipt copy)
- **Spec:** docs/tickets/120_OPS02__durable-jobs-original-root-budgets-capacity-and-effect-fences.md
  (incl. the 2026-12-02T08:45:20Z dispatch note); packet `docs/build/planning/v09/packets/OPS02/`
  (`contracts.json`: E201 `WorkInspection`, `WorkAssignment`, `RateInspection`,
  `RatePolicyDraft`, `ControlInput`, `CostReadout`, `BudgetLedger`, `Operation`, `Ref`; J1
  `operator_origin_protocol`, `x-work-renderer`, `x-authoring-storage`; G4 semantic invariants,
  section 3 transitions and `/cases`; `prose.md` sections 3, 7 and 17;
  `requirements-owner.json`); outside the packet, read for the invariant only: G6
  `P01_contract.json` `/operational_contract/records/BudgetDecision/invariant`

## Context

The first OPS02 run (ADR-125) mounted the kernel, the one scheduler and the job owner, but left
nine of the 26 operations unimplemented or always refused (D-OPS02-3), the view unpaged and three
test claims open (D-OPS02-9), and a set of first-run defects. This continuation implemented the
rest in five bounded slices (A: work read and assignment, first-run defects; B: recorded budget
decisions, origins, rate proposals, costs, `provides`; C: the read transport and the owed tests;
D: the mounted view; E: repairs of the first independent review), then repaired a second review.
Every decision below is at the engineered and fixture-verified layer: installation owner in
throwaway databases, fixture witness, fixture appointment, fixture evidence and fixture producers.
The shipped runtime connects no owner and no seam: every one of the 26 routes is still a typed 503.

## Decision

### 1. Work-items read (`c201_ui16_5`, `engine/workbench/jobs/work_items.py`)

The packet is silent on these readings; each is the most restrictive one available.

1. **Frame.** The `J1.WorkItem` document is the caller's tenant's and its `scope_ref` is visible,
   stated explicitly in SQL (`work_item`, `work_effect`, `work_activity` and `origin_reference`
   have no row security, F-018). An item any of whose origins (trigger, effects, activity effects)
   is another tenant's or a hidden scope's is withheld whole with the page omission
   `work_items_restricted` (`partial`); the page is not refilled. Tenantless origins and documents
   are never shown.
2. **Handler.** `handler_operation_id` is mapped only for a job trigger (`arch_c11_10`, E201
   journey E11). Any other trigger kind is withheld (`work_handler_unmapped`): the handler map for
   the five other origin kinds is not in the packet (ADMIN02's inherited-duties read).
3. **Consistency.** A row that disagrees with its documents (duty, action, owner, missing reason,
   work id, revision, first age, trigger, scope against origin scope, body `effect_refs` not
   registered in `work_effect`, stored digest against the canonical body digest, a `WorkEntry`
   against its activity row, a `WaitOutcome` at another first detection, any closed-shape
   departure) is withheld with the omission `work_items_inconsistent`; a foreign entry document
   gives `work_items_restricted` (§12 m9; the first slice answered 503 for the whole read).
4. **Settled** means the owner row succeeded: job `succeeded`, outbox `done`, provider command
   `confirmed`, service notice `transport_completed`. Cancelled or failed does not settle (prose
   section 3: a cancel cancels no required downstream obligation). Records never settle.
5. **Origin state.** `available` only under an available, unbarriered stored control scope, else
   `unknown`; a missing owner row is `unavailable`; `restricted` never appears (those items are
   withheld). A record origin resolves by the existence of the exact type, scope, tenant, id and
   version.
6. **`close_allowed`** = the trigger is available, at least one effect exists, every effect is
   settled whatever `required` says, and no child is open (`body.parent_ref` = this work id, any
   scope of the tenant). The served control and the command agree (§12 M1).
7. **Wait outcome.** None recorded: the schema's own unknown/unknown/null values at the work
   item's first detection, omission `wait_outcome_unrecorded`. Several: the latest by
   `created_at`, then document id.
8. **Cash entries** are always `[]` with the omission `cash_entries_unlinked` on every non-empty
   page (no installed link from work to cash).
9. **Evidence refs.** The current `J1.WorkItem` versioned ref first (id, revision, body SHA-256:
   what an assignment names), then the `WorkEntry` documents, then the `WaitOutcome`; at most 998
   entries are shown (`work_entries_truncated`) within the contract's 1000.
10. **Filter and cursor.** `filter_ref` is an exact work id; the cursor is §10's.

### 2. Work assignment (`c201_ui16_7`, `engine/workbench/jobs/work_assignment.py`)

Installed through `JobsOwner.install` under `operations execution`. One READ COMMITTED act:
resolve → root check → hold the effect owners (kernel `lock_jobs` per scope, then outbox,
provider command and service notice `FOR SHARE`) → the item `FOR UPDATE` → children `FOR SHARE`
→ resolve again (same head, same owners) → owner principal and membership `FOR SHARE` → cited
records current → append a `J1.WorkItem` → compare-and-set update. It never writes a job, outbox or
ledger row.

- **Dispositions.** `assigned` → `triaged`/`ASSIGNED`; `waiting` → `waiting`/`WAITING`;
  `escalated` → `waiting`/`ESCALATED`; `failed` → `reopened`/`ATTEMPT_FAILED`; any of these on a
  resolved item → `reopened`. `completed_with_evidence` → `resolved`/`EFFECTS_EVIDENCED` only when
  `close_allowed` holds afresh, no child remains and the named receipts prove every effect; else
  `waiting` (or `reopened`) with `EFFECT_UNRESOLVED`, `CHILD_UNRESOLVED`, `RECEIPT_UNRESOLVED` or
  `CLOSE_NOT_ALLOWED` and `producer_state` `partial`.
- **Completion evidence (§12 M1, §13 N1).** A receipt is the finished `G4.Attempt` outcome
  document of the job's latest attempt, in state `committed`, `observed_complete` or
  `handoff_unknown` (the last reachable on a succeeded job only through reconciliation; the kernel
  settles only the latest attempt). Every named receipt must be known and be such evidence, and
  the proved jobs must equal the item's job effects exactly. No receipt kind is contracted for
  outbox, provider, notice or record effects, so such items never complete here (they stay
  waiting).
- **Other readings.** `next_action` is carried over; `delegation_ref` is dropped when the owner
  changes; `CommandContext.reason` is not stored in the work item; `next_readout_at` =
  `next_due_at`; the current use-evaluation and retention records are reused only while they are
  the latest revision, with no `supersedes`/`corrects` edge, closure or other head, and are locked
  `FOR UPDATE` in the document's own foreign-key order (409 `work_policy_superseded`, §12 m6); any
  active member may own work; the E201 result `StatusDocument` is represented by refs only, as the
  other commands; `Operation.job_id` is null and the target and result ref is the new head.
- **Refusals.** 404 `work_absent` (missing, hidden and withheld alike); 409 `work_head_differs`,
  `child_head_differs`, `budget_root_differs`, `work_policy_superseded`; 422
  `work_owner_ineligible`, `next_due_at_past` (database clock), `effect_receipt_unresolved`
  (outside a completion), `remaining_child_unresolved`; 400 shape; 503 `work_handler_unmapped`
  (a non-job trigger: no handler and no root binding in the rows) and `control_unavailable`.
  Durable principals have no producer yet (ADMIN02, D-FUND03-2): an actual owner is eligible
  only once one exists.

### 3. First-run defects corrected

- **(a) TOCTOU.** New kernel `lock_jobs` (public, read-only, the one lock order, the caller's
  transaction). Cancel, retry and reconcile re-read and compare the head inside the act. Retry
  checks current control (503), root exhaustion (429) and adoption (409 `budget_unadopted`) and the
  due time under the locks; reconcile's settlement keeps `expected_attempt_id`.
- **(b)** A read that cannot honour a filter or cursor refuses it (400): item reads, the
  attempts and effects filter, `arch_c12_4`, the capacity and cost frames without a producer.
- **(c)** Cursor comparisons use `COLLATE "C"` (tested in a naturally collating database).
- **(d) History.** A `J1.BudgetDecision` entry's operation is `budget_decision_record` and its
  actor `you` or the decision's recorded authority; a reservation is outstanding only while the
  root still holds it.
- **(e) Failure presentation.** `dead_letter`, `reconciliation_hold` (pending or exhausted),
  `quarantined`, `suspended`, `blocked_dependency`, an exhausted queued job and (§12 m3) a queued
  job past its deadline or out of attempts present a closed Problem in `Operation.failure`
  (`request_id` = job id; the detail names attempts and failure class only).
- **(f) The budget-decision invariant binds** (§4).

### 4. Recorded budget decisions (`arch_c12_5`, `c201_ui16_6`)

Kernel `engine/execution/decision_records.py` (`lock_root`, `record_decision`, `HeldRoot`) and
the command `engine/workbench/jobs/budget_decisions.py`.

- **Needs** an appointed owner (the mount's `budget_owners`, as before) **and** the new seam
  `DecisionEvidence` (`source_gate(grant, root) -> str | None`, `reviews(grant, root, refs) -> bool
  | None`; default absent) **and** known approved cash in USD, CAD or GBP (`DECISION_CURRENCIES`,
  unit `minor_currency`, `CASH_UNIT`).
- **Order of checks.** Decode 400; 404; 409 head; 412 revision; 409 `budget_root_differs` (a
  decision runs under its own root, as job commands do); 422 `limit_change_unsupported`,
  `unknown_dimension`, `cash_unit_differs`, `decision_expired`; 403 unappointed; 503
  `source_gate_unavailable` (no evidence seam); 422 `cash_unset`; 422 `limits_incomplete`; then
  the act.
- **Act** (one READ COMMITTED transaction): control scope `FOR SHARE` under current control →
  `root_budget` `FOR UPDATE` → re-read head (409), revision (412), `decision_unreadable` (503, a
  latest decision row security hides), expiry against the database clock, the cited F1/F6 records
  of the root's own `G4.Limits` still latest (409 `decision_policy_superseded`) → source gate →
  reviews (422 unresolved, 503 unanswered) → append the document and row → the adoption gate is
  asked again in the same transaction and must answer `adopted` (else 409 `budget_unadopted`,
  rolled back). A used identity is 409 `decision_identity_used`. Each external question runs under
  `SET LOCAL idle_in_transaction_session_timeout = '2s'`: a slow gate makes the server end the
  transaction (locks freed, late answer 503 `source_gate_unavailable`), so it can never hold the
  root against claims and heartbeats (§12 m8).
- **Readings.** The source gate is the server's answer about the root, never a client reference
  (`guard.authority_refs`/`evidence_refs` are not read as a gate); `next` = 0 in every dimension (a
  restatement reserves nothing); spent and reserved are the ledger's at recording; every counted
  dimension and the cash cap are restated exactly once (`limits_incomplete` otherwise);
  `authority_ref` is the caller's principal; the evidence seam decides whether an empty review
  list is enough and whether reviews are independent. Revision 0 is recorded under
  `limits.adoption_ref`, later ones under `scoped_ref("budget-decision", ledger, revision)`.
  Limits, spend and reservations never change (the budget document is asserted byte-equal before
  and after).
- **The revision is served** as the decision actions' `prerequisite_refs` (the E201 schemas are
  closed and `BudgetLedger` has no revision; ADR-123 §3's pattern): the latest
  `J1.BudgetDecision` as a versioned ref (id = the root budget id, version = the revision, digest
  = the body digest); no prerequisite means `expected_revision` `none`.
- **Action reasons:** `budget_owner_unappointed`, `source_gate_unavailable`, `cash_unset`,
  `budget_exhausted`, `decision_unreadable`, else available.
- **Adoption invariants** (`engine/execution/adoption.py`). The G6 `BudgetDecision` invariant
  ("Every dimension has finite nonnegative integer values and spent+reserved+next<=limit. Unset
  cash/price/charge maximum blocks paid act"; "each cash component must carry the same known
  supported currency and minor_currency unit"), G4's "spent+reserved<=adopted cap" and G4 section
  3's "finite adopted budget" bind. A decision is `decision_invalid` unless it has the exact
  `scope_ref`, one supported currency and unit, non-negative integers, spent + reserved + next ≤
  limit in cash, requests and review seconds, belongs to the root's tenant, and carries a JSON
  integer `revision` (`true` and `1.0` equal 1 in Python and were adopted before: §13). A decision
  cap below the approved limit is `limits_differ` (the kernel enforces only the approved limits,
  so a tighter adopted cap would not hold). Equality of the caps is stated by none of the sources
  checked (OPS02 packet roots, J1 schema, G6 record, G4 sections 2-4 and 7, G6 section 6, the
  core SQL), so a wider decision cap still adopts and the kernel keeps the tighter approved limit;
  the HTTP command restates the approved limits exactly anyway.

### 5. Origins and stage capacity (`c201_ui10_1`, `c201_ui10_2`, `engine/workbench/jobs/origins.py`)

The closed `RateInspection` names its producer authority "D201/G4/G5" and has no nullable policy,
window or count, so nothing may be projected from installed rows: an `OriginSource` seam supplies
the policy ref, window, counts, capacity and unknown codes; `queue_depth` and `active_workers` are
the kernel's (`inspection.lane_load`) for the lease keys the source names (G4 section 3: "Lease
key is the exact source/resource comparison scope for ingestion"). Reading: `queue_depth` counts
claimable jobs (`ready`, `retry_wait`), due or not. An incoherent or unanswered source is 503;
another tenant's or a hidden scope's origin is 404 / not listed. Without a source: 503 and the
unknown frame exactly as before.

### 6. Rate-policy proposals (`c201_ui10_3`, `engine/workbench/jobs/rate_policies.py`)

Behind a `RateReferences.resolve(grant, role, ref)` seam; not connected → the handler is not
installed (the protocol's 503 `handler_unavailable`, before any append). Refusals: 404
`origin_absent`; 422 `source_limit_evidence_unresolved`, `canary_plan_unresolved`; 503
unanswered; 409 `rate_policy_head_differs` (`expected_previous` compare-and-set); 400 closed shape.
Proposals live in an **in-process append-only store** (`RatePolicyProposals`) keyed by tenant,
realm and the origin's `(schema_uri, kind, id)`: a new origin version continues the chain (§12
m7). There is **no read route** for a proposal in the catalog (only `c201_ui10_1`/`_2` are reads),
so the latest one is served as `c201_ui10_1`'s `c201_ui10_3` action prerequisite; nothing can
review or accept one. `x-authoring-storage` asks for a `schema_catalog`/`validated_record` row,
which needs a catalog row and migration this ticket may not add (D-OPS02-12). It grants nothing.

### 7. Circuit action (`c201_ui10_4`): refused, a contract gap

Installed only with an `OriginSource`. 404 `origin_absent` (missing, hidden, other tenant alike) →
409 `origin_head_differs` → 422 `circuit_transition_undeclared`. `ControlInput` carries only
target, checkpoint and basis: no verb, no circuit record or state, no owner-declared transition
("append immutable proposal or execute owner-declared transition only"). The operator is asked
for the action encoding, the circuit record and its transitions (D-OPS02-14).

### 8. Cost readouts (`c201_ui16_4`, `engine/workbench/jobs/cost_readouts.py`)

Only behind an exact versioned `allocation_policy` Ref (else today's unknown frame and 400s). One
readout per visible root (filter and cursor = ledger id), at most 20 roots per page (§12 m10).
Lines: attempts (latest document per attempt, cash and time null, basis unknown), work (activity
rows naming the root, one per entry document) and cash (`J1.CashEntry.budget_ref` = the root;
paid or reconciled only; a refund negative; an inflow is no cost). Major units exact to the minor
(oracle F201-economics expected readout 8.0 USD; ISO 4217 exponent 2 for the three contracted
currencies). Period: the root's life (opening → observation), widened to contain every line; no
period parameter exists. `whole_cost_known` false, `correct_useful_count`/cost null, allocation
weights never applied. Omissions: `reconciliation_lookups_not_journaled` (always),
`cost_lines_restricted` (a hidden work item), `cost_readout_too_large` (over 1000 lines: the
whole readout withheld), `cost_readout_inconsistent` (a row that disagrees with its documents, or
one interval under two roots: that root withheld whole, never a partial subtotal, §12 m9). The
root ledger's cash is not added (it would double a payment).

### 9. What the mount provides

`JobsOwner.provides(op)` decides `Runtime.installed` and the operational capability GET
(`/v1/engine/capabilities`). Never provided: `arch_c11_4`, `arch_c11_5`, `c201_ui10_4`. Provided
only with a producer: `arch_c11_7` (a wake), `arch_c11_8` (reconcilers), `arch_c12_5`/`c201_ui16_6`
(appointed owners **and** decision evidence), `c201_ui10_1`/`_2` (origins), `c201_ui10_3`
(references), `c201_ui16_4` (an allocation policy). `JobsOwner.UNAVAILABLE` is replaced by
`ORIGIN_COMMANDS`.

### 10. Read transport (`engine/workbench/jobs/list_pages.py`)

1. **Cursor** = `<start>.<framed>.<epoch32>.<manifest64>.<mac64>` (at most 256 characters). MAC =
   `engine.security.DigestKey` (HMAC-SHA-256, a per-process random secret owned by `JobsOwner`)
   over engine-cjson of [operation, principal, tenant, realm, purpose, resource id, `filter_ref`,
   the carried parts]. Not bound to `limit` (the contract does not bind it). It dies with the
   process. No second codec, no key in the repository.
2. **Query manifest** = the ordered identifiers the query selects for this caller, keyed digest,
   re-selected in each page's own REPEATABLE READ snapshot (kernel `list_job_ids`,
   `list_ledger_ids`: same FROM/WHERE as the lists they page). The manifest is membership and
   order, not heads (heads would reset every page under an active worker); each page reports its
   rows as read.
3. **Refusals.** A cursor that does not verify (forged, another caller, query or process, an old
   raw id) is 400 `invalid_request` (`cursor_parameter`). A verified cursor whose policy epoch or
   manifest changed is 410 `expired` (guard `cursor_reset`, fixed detail text,
   `next_operation_ids` = [the list]): prose section 3's "expired retained cursor/result", never a
   refilled page. A missing or hidden item resource stays 404 before the cursor is looked at.
4. **Histories and attempts** are append-only: the cursor carries the first page's frame size,
   so later pages stay inside that frame (a prefix whose digest must match).
5. **`snapshot_ref`** of every page is the manifest (`kind:manifest[:16]`, epoch, manifest), the
   same on all pages of one frame.
6. **1 MiB.** A list or history page stops before `RESPONSE_BYTES` (measured as Django writes it:
   ASCII-escaped JSON, 16 KiB kept for the envelope); its cursor continues with the next item. One
   item too large for any page is withheld (`item_exceeds_response_bound`).
7. **Truncation is named:** only the latest 1000 attempts and receipt refs, with
   `attempts_truncated` and `effect_receipts_truncated` in `ResourceState.omissions` (`partial`)
   and in the page (unreachable through the kernel today: the G2 CHECK bounds attempts at 5).
8. **`ETag` header: not served.** FUND03's middleware strips every response `ETag`
   (`engine/security/middleware.py`; ADR-104 Consequences, ADR-105 §9, ADR-112 §4); the decision is
   D-ADMIN01B-5's (operator). `ResourceState.etag` stays in the body; `no-store, private` is served.
9. **Residual** (D-OPS02-10): no durable stable snapshot (job, root budget, lease and work-item
   heads are mutated in place, so a page's item states are as of that page's read); a list whose
   membership changes often resets often; the manifest re-reads every identifier of the selection
   per page; `filter_ref` is one exact identifier, not a saved typed query; cursors die with the
   process; OPS01's and FUND05's reads keep their raw cursors (their owners', unchanged byte for
   byte).

Job reads use the database clock (`database_now` in the read's own snapshot) for due times,
leases, failures and `observed_at`; grants and session expiry stay on the service clock.

### 11. Mounted view (`frontend/src/jobs/`)

1. A command the server lists as `unsupported` (pause, resume, circuit) has a form that sends it
   through the shared handler; the answer is the server's typed refusal. Elsewhere a control is
   offered only for an `available` action; a `blocked` one shows its reason and safe owner (the
   first run offered the decision form while it was blocked).
2. **Cursors.** The view keeps the served cursors and sends one back exactly (`listPath`);
   "previous" re-reads with the earlier cursor; nothing is built or parsed. A 410 `expired` shows
   the server's text and one control that reads the list from the start. `read-status.ts` is not
   changed (it words the registration read only; job reads show the Problem).
3. **Focus.** A re-read of the same page keeps its rows and takes no focus; a page move focuses
   the page line; opening a record focuses its heading; after a send focus goes to "Latest
   command" only when the control that had it is gone; focus moves only on an actual change (§12
   m12).
4. A record stays on screen while its own path is read again (nothing can be submitted from it
   meanwhile); a refusal removes it.
5. **Drafts.** A draft is bound to the base it was begun on: the head and, for a budget decision,
   the decision revision (for a rate proposal, the latest proposal) (§12 M4). Another base: a
   conflict notice, the draft kept, review and send disabled until the current base is
   explicitly taken. A draft whose action is no longer permitted is kept but cannot be sent. Any
   edit discards a prepared review (what is shown is what is sent). A stale record (90 s) disables
   Review **and** Send (§12 m1).
6. `expected_revision` is derived from `prerequisite_refs[0].version` or `none`, shown, never
   typed; limits are always the exact restatement with the cash row.
7. Budgets (ARCH-C12) and budget roots (C201-UI16) are two views of the same original roots, each
   through its own routes and command.
8. Work and cost records have no item route: the detail reads the list with the exact filter. The
   assignment's obligation is `evidence_refs[0]` (§1.9); its root is read from the trigger job;
   receipts are chosen from the job effects' recorded finished outcome documents; a child is
   found by its identifier on an explicit submit (§12 m13) to its own current observation.
9. **Predicates.** One `closed<T>` builder (members checked at compile time); `JobSpec`, `Lease`,
   `Attempt` and `Limits` tightened to their G4 enums, minima and zoned date-times; `OriginRef`'s
   two record-type enums exact.
10. Lists and records are read on demand; nothing is sent by polling.

### 12. Repairs of the first independent review (539318af..240ca3b1)

All four majors and minors 1-13 held and were repaired; none was rejected; minor 14 (documents) is
this record and its companions.

- **M1** (completion from receipts that evidence nothing; optional work without a settled
  effect): §2's evidence rule and §1.6's `close_allowed`.
- **M2** (an orphaned lookup reservation while the ledger said `known`): new kernel
  `charge_lookup(conn, job_id, lookup_id, context)` charges the lookup in its own act right after
  it returned or raised (no current control needed, any job state; lock order scope → ledger);
  `reserve_lookup` lists the reservation as unknown from the start; `reconcile(lookup=
  ChargedLookup)` never charges twice; any exception or non-finding is an unanswered lookup (202
  `outcome_unknown`). Same ledger, no G4 transition. G4 invariant: "Unknown effects retain
  maximum reservation"; G4-JOB-27.
- **M3** (a committed cancel answered unknown because a reference exceeded 256 characters): new
  kernel `document_identity` (readable up to 256 characters, else `<kind>-sha256:<digest>`, with
  disjoint prefixes) for `JobSpec`, `Limits` and `CancellationScope` documents; `status_url`
  percent-encoded, else the route pattern; `JobStore.act` checks every receipt with the protocol's
  own `require_owner_result` before the commit (422 `receipt_unrepresentable`, rolled back).
- **M4** (a decision draft silently rebased on another owner's decision): §11.5.
- **m1** Send disabled with Review. **m2** actions blocked `budget_exhausted`/`budget_unadopted`
  (owner "budget owner"); a hold's failure under any exhausted root (`_require_budget_root`
  untouched). **m3** retry of a queued job past its deadline or out of attempts is 409
  `deadline_passed`/`attempts_exhausted` under the locks, the action blocked, the failure
  presented. **m4** the receipt says "No job" (not "the job service is not connected").
  **m5** `receipt_refs` and the view offer finished attempt documents only. **m6** §2's cited
  records. **m7** §6's key. **m8** §4's 2 s bound. **m9** inconsistent rows withheld with an
  omission (§1.3, §8). **m10** attempts of a page or root in one statement, work heads in one, a
  page's shared root once, cost pages of 20 roots. **m11** the worker treats a witness that cannot
  be built as `CONTROL_UNAVAILABLE` for that tick (reclaim still runs), survives any exception in
  `run` and reports it through `on_fault`; a recording fault leaves the claim to expire.
  **m12, m13** §11.3, §11.8; the disposition is part of `dirty` and reset after admission, as is
  the decision expiry.
- Nits fixed on the way: projection no-op aliases; a rollback error no longer replaces a refusal;
  the close words no longer say "0 unresolved required effects" when a child or origin blocks.

### 13. Repairs of the second review (240ca3b1..361f84b7) and the fail-open nits

- **N1 (major, fail-open, a regression of the M1 repair).** A completion naming the item's
  succeeded job and another job's failed outcome resolved the work and listed the failed outcome
  as an effect receipt. Fixed: `covered` also requires every named receipt to be known
  (`known and bool(effects) and proved == effects`).
- **N2.** The cited records' `FOR UPDATE` could deadlock with the kernel's `cancel`, which inserted
  its `CancellationScope` document (foreign-key share locks on the same records) before locking
  leases and jobs. Fixed in the kernel: `cancel` locks its active leases, its jobs and (after the
  third review) its jobs' outbox effects before the document. The lock order of every other path
  is unchanged.
- **N3.** The lookup charge needed a witness and had one attempt. Fixed: the charge context is
  built with `CONTROL_UNAVAILABLE` (recording what ran needs no current control), and a charge
  refused before its commit (a lock wait) is tried once more. Residual: a process killed between
  the reservation and the charge leaves an unknown reservation no route settles (D-OPS02-11).
- **N4.** `ChargedLookup` is a plain value: only `charge_lookup` makes one, and, like the `Usage` a
  caller passes, it is the kernel caller's word (no row names the charge). Stated in its docstring;
  not sealed. After the third review `reconcile` refuses (`invalid_budget`) a `ChargedLookup` whose
  lookup is still reserved, i.e. was never charged.
- **N5.** A witness that raised inside a claim was skipped silently. Fixed: the worker reports it
  through `on_fault` (after rolling back, so no lock the witness took waits on the report); the
  skip code stays `handler_failed`.
- **Nits, judged for fail-open:**
  - A decision `revision` of JSON `true` or `1.0` equalled 1 and was adopted: **fail-open**
    (narrow; no writer produces it). Fixed: it must be an `int` (§4).
  - N1: **fail-open**, fixed (above).
  - A NUL in a filter or job id: **not fail-open** (psycopg `DataError` answered 503, fail closed).
    Now a read refuses a NUL in its identifier or query 400 `invalid_request`
    (`text_unrepresentable`) before any statement. Every database error stays 503: the first
    repair mapped psycopg's client-side `DataError` to 400, but psycopg also raises it for stored
    values it cannot load (an infinite timestamp), which is no fault of the request (third
    review). A command naming a NUL still answers 503 (fail closed; D-OPS02-16).
  - A witness factory that raises in `JobStore.context`: **not fail-open** (the key was held as
    `outcome_unknown`). Now unavailable control: positive acts are refused, cancel still works;
    the fault is reported through `JobStore(on_fault=...)` (default: dropped).
  - A job id holding `/` or a dot segment (`.`, `..`): the link is now the route pattern (no path
    segment routes it; a client resolves dot segments).
- **Nits recorded, not repaired** (each a row in DEFERRALS): a child inserted after the hold (a
  parent can resolve beside it; no child writer exists); a 2 s lock timeout or deadlock reported
  as `current_authority_unknown`; `reserve_lookup` maps every ledger refusal to one code and does
  not check that the held attempt is unresolved before charging; Enter twice on a loading filter
  loses the focus move; a same-tenant evidence document of the wrong record type is called
  `restricted`; `rowKey` by `JSON.stringify` can collide; duplicated browser helpers; a retry
  success says nothing about whether a handler for the kind exists; m6's residuals (a newer
  `F1.UseEvaluation` under another identity with no edge, closure or head; a phantom later
  revision or head, excluded only by its writer's control-scope lock); m10's missing statement
  timeout (statements still grow with distinct roots; `body->>'job_id'` unindexed); the rate
  proposal's `bound` has no test of its own.

### 13a. Third review (361f84b7..8f2664df) and the mutant survivors

A fresh reviewer read 361f84b7..8f2664df (read-only) and found no fail-open path. Repaired: the
members' outbox effects are locked before the cancellation document (N2 was incomplete: an act
holding an outbox effect `FOR SHARE` and locking the cited records could still deadlock with a
cancellation waiting on that effect); a NUL is refused by the read itself and every database
error stays 503 (psycopg's client-side `DataError` also covers stored values it cannot load);
`reconcile` refuses an uncharged `ChargedLookup`; the witness fault is reported; the worker rolls
back before reporting; dot-segment job ids link the route pattern. Each has a regression test
except the worker's report order (no test observes it; recorded in D-OPS02-16).

The mutant run on 8f2664df left four survivors:

- **"C bind principal"** (`list_pages.py`, the principal dropped from the cursor MAC): not a
  real survivor. It ran 0.4 s after "C bind operation", which removes a line of the same length
  in the same file within the same second, so Python reused that mutant's cached bytecode (a
  `.pyc` is keyed by source size and whole-second mtime). Run directly, the principal case of
  `test_a_cursor_is_one_callers` (two principals, same tenant and scope) is accepted under the
  mutant and fails; rerun without bytecode caching it is killed (run ledger).
- **"A covered exact (re)"** (`== effects` → `>= effects` in `_observe`): behaviourally
  equivalent in production. `covered` is evaluated only with `known`, which requires every job a
  receipt names to be one of the item's job effects, and `proved` (from `_evidenced`) is a subset
  of those jobs; so `{("job", j) for j in proved}` is always a subset of `effects`, and "superset
  of `effects`" is then exactly "equal to `effects`". No layer of the test world masks it: the
  subset relation is the production code's own.
- **"A receipts finished"** (a claim document accepted as a known receipt): masked in
  completions by `_evidenced` (a claim has no effect state), but not outside them. Killed by
  `test_an_unresolvable_receipt_outside_a_completion_is_refused[claim]`.
- **"F3"** (the charge built with the witness): survived because the test witness raised a
  non-database error, which `JobStore.context` maps to unavailable control. A witness whose own
  statement fails aborts any act that asks it; the charge must not ask. Killed by the new `db`
  case of `test_a_charge_needs_no_witness_and_is_tried_again`.

A fourth fresh reviewer read 8f2664df..edb244d0 and found no fail-open path and no new
deadlock (it checked the new outbox lock against every path that locks outbox rows, jobs, leases,
cancellation scopes or the cited records, and confirmed the equivalence argument above). Repaired
in 526c3e3a: the witness-charge cases assert the exact `outcome_unknown` again (the parametrized
version had weakened it to the status); the identifier half of the NUL refusal has its own test;
a finding still names its own charged lookup once that lookup is charged (the rerun showed the
open-reservation check had masked "E charge names its lookup"); the worker reports a fault even
when its rollback fails. Recorded, not repaired: D-OPS02-16 (j)-(o).

Mutant reruns without cached bytecode (`PYTHONDONTWRITEBYTECODE=1`, `python -B`) on edb244d0 of
the Python mutants that had run in under two seconds on 8f2664df (a different tree, so a changed
result is not put down to bytecode alone): "C bind principal" is now killed; "E charge names its
lookup", killed on 8f2664df, survived because the new open-reservation check refused first, and the
strengthened test kills it again on 526c3e3a; "F8" was not applicable (edb244d0 removed its code;
G3 is its successor); "E charged once" ended in a fixture ERROR (0.24 s), which the receipt
recorded as a kill: it is inconclusive there, and its rerun is below. A filtered work list is now
asserted to be exactly its one item, which kills the live mutant of the `list_ids` filter (receipts
`docs/build/reports/OPS02-proof/continuation-mutants-{g,h,h2}.json`).

A fifth fresh reviewer read 526c3e3a..44c24c7f (read-only) and found no fail-open path, no new lock
and no weakened assertion. Repaired: when the worker's rollback after a pre-claim fault fails, the
connection is now closed before the report (the server ends the transaction, so nothing the
witness locked waits on the reporter) and the tick ends with the rollback's error
(`test_a_failed_rollback_closes_the_connection_before_the_fault_is_reported`); the NUL test proves
no connection is opened, for the identifier and a query value; the default-limit filtered work read
is asserted again beside the `limit=1` one; the "E charged once" receipt is corrected and the
mutant, rerun in a copy, is killed by a FAILED assertion; the records above are reworded. The worker's report order after a
successful rollback still has no test (D-OPS02-16 (j)). Receipt of this round's mutants:
`docs/build/reports/OPS02-proof/continuation-mutants-r5.json`.

### 14. Hard holds that stay

- D-OPS02-8: `engine/workbench/commands/submission.py` `_require_budget_root` is byte-unchanged;
  cancel and reconcile under an exhausted root are still refused 429 by the shared protocol.
- D-OPS02-1 / F-018: no grant, role or row-security policy; tests act as the installation owner.
- D-OPS02-2: pause and resume are refused 422 `g4_transition_unapproved`.
- `c201_ui10_4`: refused 422 `circuit_transition_undeclared` (§7; contract gap, operator).
- The GET `ETag` header is not served (D-ADMIN01B-5, operator).
- No new G4 transition, table, catalog row or second scheduler, ledger or effect writer.

### 15. Shared code of other owners changed

- `CommandRefusal(..., detail=None)` (`commands/wire.py`) and `refusal.detail or
  COMMAND_DETAIL[...]` (`views/commands.py`): identical output whenever `detail` is None (every
  other owner); needed because the shared text of `expired` ("The retained command identity has
  expired.") is false for a page reset.
- `commands.require_owner_result` is public (was `_owner_result`, the same checks), so an owner
  whose effect is one transaction can check its receipt before it commits (M3).
- `resources.digest_of` digests a binary float as its exact decimal (`Decimal(repr(x))`; the
  codec encodes no float): value-preserving for every float-free input, so other owners' digests
  are unchanged; `WorkEntry` allocation weights are floats.
- `Runtime.installed` asks `JobsOwner.provides` (§9) instead of a fixed unavailable list.
- Frontend: `useRead` answers belong to their path (no one-frame mismatch; `null` clears),
  stricter for every panel; `CommandReview` takes an optional `check` and disables Send with
  Review (other owners' `disabled` flags are draft-completeness checks, so strictly stricter);
  `PagedTable`'s record view puts its action in a `dt`/`dd` group (an axe definition-list
  violation found by `job-lists.spec.ts`; affects every `PagedTable`); `receipt.tsx` says "No
  job"; CSS `.command-panel form` and a 44 px `.jobs` checkbox.
- Kernel (`engine.execution`) additions, each read-only or inside the caller's transaction and in
  the one lock order: `lock_jobs` (hold a scope's jobs for an act that writes elsewhere), `lock_root`,
  `record_decision`, `HeldRoot` (§4), `CASH_UNIT`, `DECISION_CURRENCIES`, `charge_lookup`,
  `ChargedLookup` (§12 M2, §13 N4), `document_identity` (§12 M3), `read_attempts_of`, `lane_load`,
  `list_job_ids`, `list_ledger_ids`; `budget_adoption` enforces the decision invariants (§4);
  `cancel` locks leases and jobs before its document (§13 N2). `engine.scheduling.JobWorker` takes
  `on_fault` (§12 m11, §13 N5). Each is a kernel duty the mount needed and no second kernel was
  added.

### Flagged existing-test changes

Several expectations below belong to tests written earlier in this same continuation (slices A-D)
and changed in the repair slices; they had never landed. Each was judged; none was weakened to
pass.

1. `test_budget_and_capacity_routes_pg.py`: `test_frames_without_their_producer_are_unknown_not_empty`
   loses its work-items case, and `test_origin_rate_state_and_uninstalled_commands_are_unavailable`
   loses `c201_ui16_7`. Both operations now have their producer (the installed rows) and are
   installed: an unknown frame or 503 would be false. The positive behaviour is asserted in
   `test_work_items_pg.py` and `test_work_assignment_pg.py`; the remaining cases are unchanged.
2. `test_jobs_routes_fail_closed.py`: `c201_ui16_7` is no longer listed as uninstalled (it is in
   `COMMANDS` and asserted installed); the partition assertion uses `ORIGIN_COMMANDS` instead of
   `UNAVAILABLE` (same partition). The shipped-runtime 503 test is unchanged.
3. `tests/support/jobs.py` `adopt`: the fixture decision hard-coded `request_limit` 10 and cash 0
   USD whatever the root's limits; it now restates the root's stored `G4.Limits` (`decision_body`;
   unset cash restated as a zero USD cap). The old body violates the now-enforced invariant; no
   expected value of a test changed.
4. `tests/engine/scheduling/test_worker_release_gate_pg.py` `_admit`: its decision omitted every
   amount (an invalid `J1.BudgetDecision`); it now uses the same complete builder. Assertions
   unchanged.
5. `test_origin_rate_routes_pg.py` paging: `next_cursor == origins.name` became `is not None`:
   cursors are opaque signed tokens (§10). The second-page assertion is kept, and the cursor's
   bindings are asserted in `test_list_pages_pg.py` (`test_a_cursor_is_one_callers`,
   `test_a_cursor_is_one_querys`).
6. `JobsWorld.admit` gains `changes` (default none) and the jobs test support gains
   `hide_latest_decision`, `count_statements`: builders, no expectation.
7. `jobs-budgets.spec.ts` ("a revoked permission disables its action..."): the Work items frame
   was expected to say "unavailable"; the read is served, so it is now asserted empty in its
   declared frame ("No records in the work items you can inspect"). Stage capacity and Cost
   readouts keep the unavailable assertion (producers unconnected): no fabricated row, honest
   frame.
8. `frontend/tests/unit/api/jobs.test.ts`: `isUnavailableFrame` is gone (rows are real now); the
   same page and the same departing row `{}` are asserted against the real rate and cost page
   predicates.
9. `budget-decisions.spec.ts` "made elsewhere": it asserted the silent rebase (the M4 defect); it
   now asserts the conflict, disabled review, an explicit base, then revision 1. Stronger.
10. `frontend/tests/unit/commands/rendering.test.ts` and `command-recovery.spec.ts`: "No job: the
    job service is not connected." became "No job" plus the absence of "job service": the old copy
    was false on every owner command without a job (m4).
11. `job-operations.spec.ts` "pause and resume": the unadopted retry was sent from the view and
    refused 409; the view now shows it blocked with its owner (m2), so the 409 is asserted over
    HTTP; "draft kept after a refusal" stays asserted in the 412 and 403 tests.
12. `work-and-costs.spec.ts` "completion needs": the child is found by Enter, not while typing
    (m13's explicit find).
13. `test_job_command_heads_pg.py::test_a_finding_that_current_control_refuses_leaves_an_unknown_outcome`:
    reserved 2 / spent 0 became reserved 1 / spent 1: the old values encoded the M2 orphan
    reservation; the lookup that ran is now charged.
14. `test_list_pages_pg.py` truncation: 4 receipts became 2 (claims are not receipts, m5), and all
    are asserted to be outcomes.
15. `test_origin_rate_routes_pg.py` `kept_apart`: another digest of one origin counted as another
    origin (the m7 defect); now another id, kind or schema does, and a new test covers a new
    version of one origin.
16. `test_work_items_pg.py` (`disagrees[8]`, `entry[3]`, first detection) and
    `test_cost_readouts_pg.py` (6 cases): 503 became withheld with its omission, the sound row
    still shown and nothing of the bad row in the page ("never shown" kept, m9).

Also strengthened, not weakened: `test_worker_liveness_pg.py::test_one_faulty_job_and_many_refused_ones_never_hide_a_due_job`
now also asserts the fault is reported.

### Corrections to ADR-125

ADR-125 is not edited; read it with these corrections.

- **Status.** It says `Proposed`; its decisions landed with the first run (merge 9b4b53ad) and are
  in force as amended here: read it as Accepted.
- **§1.** The kernel list lacks `abandoned_cancellations` (first run) and this continuation's
  `lane_load`, `list_job_ids`, `list_ledger_ids`, `read_attempts_of`, `lock_jobs`, `lock_root`,
  `record_decision`, `HeldRoot`, `charge_lookup`, `ChargedLookup`, `document_identity`,
  `CASH_UNIT`, `DECISION_CURRENCIES` (§15). The kernel surface added for decisions had no ADR
  before this one.
- **§3.** "an appointed one 503 `source_gate_unavailable`" holds only without the decision
  evidence seam, and "Nothing is recorded by any command" no longer holds: with an appointed owner
  and `DecisionEvidence`, a decision restating the approved limits is recorded (§4).
- **§4.** "`reconcile` settles that reservation": the lookup is now charged by `charge_lookup` in
  its own act and `reconcile(lookup=...)` settles without charging again; "An unanswered lookup is
  charged" was false on the M2 paths and is true now. "`c201_ui10_1`/`_3`/`_4` and `c201_ui16_7`
  ... are not implemented in this run and not installed" and "work items answer an unknown frame"
  are superseded by §§1, 2, 5-8 here. "serves 15 reads": the owner serves 16 (`READS`). Retry also
  checks control, exhaustion, adoption, due time, deadline and attempts under the locks (§3, §12
  m3).
- **§5.** A job's effect `receipt_refs` are its finished attempt outcome documents only (m5).
- **Consequences.** "the implemented routes" now covers all 26 operations as listed in the run
  ledger; the D-OPS02-8 hold is still true.
- **Alternatives.** "Writing a `J1.BudgetDecision` from the command: rejected" is superseded: the
  command writes one, but only for an appointed owner and with the source gate and reviews
  answered by the evidence seam; the rejected thing (the server fabricating a gate or cash) is
  still rejected.

## Consequences

- All 26 operations are mounted through the shared handler and the mounted view at the fixture
  layer: 23 serve their behaviour (eight of them only behind a producer seam: `arch_c11_7`,
  `arch_c11_8`, `arch_c12_5`, `c201_ui16_6`, `c201_ui10_1`/`_2`/`_3`, `c201_ui16_4`), pause and resume
  and the circuit action are typed refusals, and every route is a typed 503 in the shipped
  runtime.
- Seams without producers: `DecisionEvidence` (source-gate owner and reviews), `RateReferences`,
  `OriginSource`, `allocation_policy`, the budget owners and the reconcilers (D-OPS02-13).
- Rate proposals are process-local and unreadable except as the next proposal's prerequisite
  (D-OPS02-12). Cursors and the cursor key are process-local; no durable stable snapshot
  (D-OPS02-10).
- A reservation can still be left unknown by a process killed between lookup and charge; it is
  listed, counted toward the 100 outstanding and settled by nothing (D-OPS02-11).
- Ledger history still omits lookups (D-OPS02-5).

## Alternatives considered

- **Raw-id cursors as OPS01 and FUND05 use:** rejected; prose section 3 asks for an opaque cursor
  and an explicit reset, and a raw id lets a client walk another query.
- **Heads in the cursor manifest:** rejected; an active worker would reset every page.
- **Projecting origin rate state from installed rows:** rejected; `RateInspection` has no nullable
  policy, window or count, so any projected value would be fabricated.
- **A durable rate-proposal table:** rejected here; it needs a catalog row and migration this
  ticket may not add.
- **Answering 503 for a list with one inconsistent row:** rejected after review (m9); one bad row
  removed the owner's only view of all work.
- **Asking the source gate before the act and rechecking a version inside:** rejected; no version
  of the gate's answer exists to recheck, so the question stays under the locks with a 2 s server
  bound.
- **Sealing `ChargedLookup`:** deferred; the one caller is correct and the trust is stated, like
  `Usage`.

## Revisit trigger

The operator decides F-018, the G4 table (pause, resume, queued deadline), the circuit contract
gap or D-ADMIN01B-5; a producer is connected to any seam (source gate, origins, references,
allocation policy, budget owners, reconcilers); a durable store for proposals, cursors or the
command ledger lands; or a child-job writer appears (the phantom-child nit).
