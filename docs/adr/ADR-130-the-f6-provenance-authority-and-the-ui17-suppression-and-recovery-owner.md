# ADR-130: The F6 provenance authority and the C201-UI17 suppression and recovery owner

- **Status:** Accepted
- **Date:** 2026-12-21
- **Ticket:** OPS03 (121), branch `ops03-work` from dcfb5fc8
- **Requirement ids:** REQ-POL-0002, REQ-POL-0005 (engineered and fixture-verified layers only; the
  staging-verified and live-executed layers stay at their gates, D-OPS03-4, D-OPS03-5)
- **Spec:** docs/tickets/121_OPS03__controlled-copy-retention-policy-lineage-and-propagation.md;
  packet `docs/build/planning/v09/packets/OPS03/` (F6 `/design_schema`, `/semantic_invariants`,
  `/propagation_matrix`, `/operation_bridge`, `/synthetic_worked_examples`; E201 C201-UI17).

## Context

OPS03 is the sole F6 lawful-retention, all-input policy lineage and propagation-run authority, with
the barrier before cleanup through OPS01's current control, and the owner of the four C201-UI17
operations and their mounted view. Physical copy/disposition handlers (DATA06B) and semantic
impact/recompute (RES04) are consumers, not second F6 writers. No grant may be added (F-018 open,
D-OPS02-1). The F6 design fixes the records and the invariants, not executable readings for
several of them; this ADR records the readings chosen.

## Decision

1. **Package and layer.** New package `engine.provenance` (layer `provenance -> use_policy,
   control`). F6 records are checked by the sole policy-record validator
   (`engine.use_policy.validate`, which already holds the whole F6 `/design_schema`) plus each
   kind's semantic invariants (`manifest_problems`, `barrier_problems`, `disposition_problems`,
   `outcome_problems`, `run_problems`, `repair_problems`), and frozen on acceptance. No second
   validator, evaluator, gate, control witness or scheduler: the release check calls
   `engine.use_policy.gate` (reached through the package, ADR-087 §5) and every control question
   is `engine.control.is_available`. New edge `workbench -> provenance` for the UI17 owner.
2. **Barriers.** A proposal is version `1`; each state change appends the next decimal version of
   the same ID (history never rewritten). Installation needs the current-control witness's exact
   `True` (else nothing changes); it records the current policy epoch or `null` (fail closed,
   never inferred, and `null` for an epoch the codec cannot seal, ADR-131); with no containment
   evidence the state is `containment_unverified`, still effective. Cited control basis is kept
   apart (`control_basis_refs`); only per-gate containment evidence from a gate's owner makes a
   barrier `installed`. Installation is never earlier than `learned_at`. An unknown extent needs a containing
   precision (not `artifact_set`). A product barrier also covers a release whose product is
   unknown; a tenant barrier never covers a tenantless release.
3. **Layers and consumers.** `LAYERS` are the twelve `/propagation_matrix` rows with their owners
   verbatim, a consumer responsibility (acquisition and job fencing; physical copy and
   disposition; semantic impact and recompute; serving and query; customer correction and notice;
   tenant-private records; evaluation and model artefacts) and the controlled copy classes a
   completed or restricted report must inventory (caches, debug logs, evaluation artefacts,
   exports and backups among them). A layer without a registered adapter is `unavailable`
   (`consumer_adapter_missing`) and the run cannot complete.
4. **Run state.** Derived by `settle`: `requires_decision` when any layer requires one or when the
   directive asks for `delete` and a controlled layer (all but P01 and P08) reports
   `restricted_retained` or `uncontrolled` (a kept required deletion is escalated, never hidden in
   limits); else `failed`; else `in_progress` while any layer is pending, running or unavailable,
   the impact is not `complete_for_declared_scope`, or a recipient duty is open; else
   `completed_with_limits` with every layer's evidence and the uncontrolled-copy limits
   (uncontrolled layers and unknown-onward/unavailable-history recipients). A run starts and
   advances only behind its own effective barrier, under available current control and an
   unexpired non-zero worker budget; the barrier is always the book's current version (never a
   caller-built object). A report that is completed, retained or uncontrolled must name every
   requested action, and under an exact artifact scope its affected refs must lie inside it; a
   rejected report or an adapter fault is an honest `failed` outcome, retried by the next bounded
   step; settled layers are not asked again; one step per run runs at a time (`run_busy`).
   Recipient duties enter a run only through `add_repair`, which itself applies
   `accept_repair` with the sealed notice evaluation, under current control, never on a completed
   run, and never as a notice when the run's notice budget is zero.
5. **Residuals.** The residual classes are `subject_selector`, `lookup_hash`, `recoverable_map`
   (subject-level), `coarse_scope` and `process_outcome` (coarse). `subject` precision permits
   all, `coarse` only the coarse ones, `none` nothing; the class must be listed in the
   disposition's retained classes, which must be retaining (`retain`/`restrict_retained`); a
   passed `review_at` or `hard_expiry` refuses (a fresh disposition is needed). A layer report
   whose residual its disposition does not permit fails that layer (AC2).
6. **Impact.** The lineage traversal is bounded by depth, nodes and edges; any bound reached, an
   unknown root or a missing parent is an omission. The semantic leg is a `SemanticImpact` seam;
   absent or incomplete, the impact is `incomplete` (AC4). A run's impact state is derived by the
   authority (`start_run`, `advance`) from its directive's affected lineage within the run's own
   node and edge budget (zero nodes: incomplete), never taken from a caller. Through HTTP an impact
   is `partial` with no total; complete, `succeeded`. A caller sees only shared and own-tenant
   manifests (`impact_for`); another tenant's are left out, unnamed and uncounted, and the readout
   says `outside_caller_scope`.
7. **Restore and replay.** Decided from current state only (`SnapshotItem` carries no control
   state): current control and policy, lineage completeness, barriers at the `restore`/`replay`
   gates and the manifest's disposition (`delete` -> erased; precision other than `subject` ->
   `precision_lost`, the uncertain scope stays offline; not currently retaining -> withheld). An
   item is at most `rebuild_eligible`. A manifest named by a correction directive replays as
   `corrected`, never its old body.
8. **Release.** `ProvenanceAuthority.release` withholds (`Withheld`, carrying the exact F3
   failure) on incomplete lineage, on any tenant-private manifest in the closure of another tenant
   than the release audience (`tenant_scope`), or on any effective barrier covering anything in
   the closure at the stage's gates, then calls the one gate with the manifest's disposition
   (`retention_allowed` only while it currently retains).
9. **Recipients.** A notice basis is exactly a sealed `notify_correction` evaluation from the sole
   evaluator (a copy or rewrite is refused); unknown-onward and unavailable-history duties invent
   no identity and are never fulfilled.
10. **UI17 owner.** `engine.workbench.containment` installs `c201_ui17_1/3/4` with
    `with_handler` under the purpose `operations containment` and serves `c201_ui17_2`.
    Containment (`ControlInput`) targets a `ServingBarrier` (install the proposal) or a
    `PropagationRun` (advance one bounded step); `checkpoint_ref` must name the inspected version
    or run revision of the same target (else 428; a moved head is 409). Every UI17 command asks
    the current-control witness for the caller's own tenant (else 503); a barrier or run scoped to
    another tenant is absent (404). Cited `basis_refs` become control basis, so a containment
    command reports `partial` until a gate owner supplies containment evidence. Recovery plans are an
    in-process append-only book (expected-previous CAS, 409 on a moved head or a reused version);
    the RecoveryPlanDraft decoder is shared with the rehearsal owner (`decode_recovery_plan`).
    The recovery-runs read shows each plan head with its creating receipt, `manifest` and
    `readiness` `null` (no restore owner), empty canary readouts and the missing prerequisites in
    a fixed order. The catalog has no read for barriers, runs or the impact readout; their state is
    shown through the operation receipt (D-OPS03-7). The shipped runtime connects nothing.

11. **Independent review (fresh context, before push).** The repairs above in §§2, 4, 6, 8 and 10
    answer its majors 1-5 and minors 7, 9, 10 and 12; its remaining minors are recorded as
    DEFERRALS notes (D-OPS03-6, D-OPS03-8): retry bounds and the worker-seconds budget, a decision
    route out of `requires_decision`, `cut_ref` not pinning a knowledge cut, and the checkpoint's
    digest and schema URI not compared (version only).

## Consequences

The F6 authority exists at the engineered/fixture layer with 40 decisive single-check removals
killed on the repaired tree (docs/build/reports/OPS03-proof/mutants.log). No run can complete in any real deployment
until every layer consumer lands (D-OPS03-3) and the semantic impact owner connects. The store is
in-process (D-OPS03-1, D-OPS03-2); no table is written and no grant added. The readings in §§2-7
and §10 are provisional (D-OPS03-6).

## Alternatives

- Drive barrier installation through a G5 control mutation (OPS01's protocol): rejected for this
  ticket; the F6 barrier is a serving restriction checked at every gate, and OPS01's witness is the
  control answer it needs. A composed G5 semantic-barrier binding stays with OPS04/PROOF04.
- Register F6 in `engine.schemas`: unnecessary; the policy-record validator already owns F6.
- Accept a missing adapter as `unavailable` but completable: rejected (unknown coverage never
  completes the whole claim).

## Revisit trigger

A layer consumer or the semantic impact owner lands; the durable F6 store; the operator's REC.2
reading of D-OPS03-6/-7.
