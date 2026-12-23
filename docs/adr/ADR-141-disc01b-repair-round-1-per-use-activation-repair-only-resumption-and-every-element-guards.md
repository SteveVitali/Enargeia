# ADR-141: DISC01B repair round 1: per-use activation, repair-only resumption and every-element guards

- **Status:** Accepted
- **Date:** 2026-12-22
- **Ticket:** DISC01B (123) repair round 1, branch `disc01b-fix1` from ee7c68b3
- **Requirement ids:** REQ-POL-0007, REQ-P2-DISC-0004 (unchanged layers; D-DISC01B-2, D-DISC01B-4)
- **Spec:** the DISC01B contract and packet (C201 §5 lifecycle; E201 `x-semantic-guards`,
  `x-command-protocols/review`); ADR-140 (corrected here, it is pushed and immutable); ADR-108,
  ADR-109 (use-policy readings); D-OPS03-10
- **Inputs:** the independent review (MAJOR-1..3, MINOR-1..5, nits) and the adversarial audit
  (MAJOR-1, MINOR-2..7, NIT-8) of ee7c68b3

## Context

The review and the audit found that ee7c68b3 activated per resource version rather than per
use (audit MAJOR-1), resumed a paused use with no repair (review MAJOR-1), admitted on a retired
candidate (review MAJOR-2), and left eleven guards untested on their second element or as a whole
(review MAJOR-3). Every finding was reproduced on a copy of ee7c68b3 before repair (probes and
the new tests fail there).

## Decision

1. **An active version admits only the uses its activation named (audit MAJOR-1).** F1 keeps
   one lifecycle per resource version and its `LifecycleTransition.use_scope_ref` names no record
   the evaluator can resolve, but every transition into `active` cites `decision_versions` (the
   registry requires them). The sole evaluator (`engine.use_policy`, FUND04's owner) now admits an
   operational or sharing act on an `active` version only when a decision version the version's
   activation transition cited covers the exact requested tuple (`scope_covers` over that cited
   version's recorded scope, even when a later version superseded it, so a superseding version
   never widens what was activated); otherwise it adds the existing reason
   `lifecycle_not_admitted`. `PolicySnapshot.activations` (new, required) maps each active
   version to its activation transition's decisions. This is only ever more restrictive: every
   FUND04 test passes unchanged on both backends, as do the provenance, containment, ontology and
   workbench consumers. Consequences: another use with its own effective decision stays denied
   until its own activation; a suspension of use A is not lifted by a resumption for use B (B's
   resumption admits B only). Limitation: the desk's activation cites decisions of exactly one
   scope, and a version is active once, so one version serves one activated use at a time;
   several concurrent uses of one version need a per-(version, use) F1 activation fact
   (D-DISC01B-9).
2. **Resumption is a repair (review MAJOR-1; corrects ADR-140 §§6-7).** A `quarantined` or
   `suspended` version resumes through `c201_ui06_7` only with: an admission proposal drafted
   after the pause (`created_at` later than the pause transition; this also refuses the paused
   proposal itself, drafted before its activation and never revisable), citing evidence the
   paused proposal did not (`repair_evidence_required`), relying on decisions the paused
   activation transition did not cite (`decision_not_new`), and a current use review (the pause
   moved the epoch, so any earlier review is stale). Otherwise `repair_required`. ADR-140 §6's
   "or a resumption" now reads with these conditions, and §7's "resumption needs a new current
   review and a new decision" is what the code enforces.
3. **A retired candidate takes no further admission (review MAJOR-2).** `review_use` (any
   candidate its resources are bound to), `propose` (new or revised) and an approving activation
   refuse `candidate_retired`, like `bind` and `triage`. A `reject` that suspends the active use of
   a retired candidate stays possible (a narrowing). The projection blocks `c201_ui06_5` and
   `c201_ui06_6` with `record_retired` and keeps `c201_ui06_7` available.
4. **Every element and every whole guard is pinned (review MAJOR-3).** Tests now kill each
   reviewer survivor X1-X7, X11, X13, X14, X15 and X17 (field policies, cited decisions, use-review
   resources, triage citations and bound versions, binding conflicts, the other scope resources,
   control at activation, bind on a retired candidate, a repeated resource, the stage check, an
   expired decision). Two stay as equivalent mutants: X10 (`evaluation.sealed`: every recorded
   review holds an evaluation `evaluate_use` sealed) and X18 (a decision naming the resource: its
   scope must equal the proposal's requested scope, which `propose` requires to contain the
   resource). The ledger's earlier "a test for every guard" claim was not true at ee7c68b3; it is
   corrected in the run ledger.
5. **What an activation relies on (audit MINOR-2..7).**
   - It cites only decisions of the relied-on review's purpose class (`decision_not_relied_on`).
     The audit also proposed requiring a permit's cited set to equal its governing set: rejected
     as written (a governing set may hold broader decisions the exact-scope rule forbids citing,
     so equality could never hold) and redundant as a subset (an exact-scope current decision of
     the review's class at the review's own epoch is a match of the review; a match with any
     problem would leave a reason beyond the lifecycle step's), so no second check is added.
   - The evaluator reports `empty_projection` beside the lifecycle reasons
     (`lifecycle_not_admitted`, `resource_unavailable`) alone, so a review whose use would project
     nothing is never admissible (more restrictive; FUND04 green).
   - `PolicyRegistry.record_transition(..., expected_epoch=)` is a compare-and-set
     (`EpochChanged`, a `HistoryError`); the desk passes the epoch its review was judged at and
     answers `evaluation_stale`.
   - Bindings are keyed by resource id alone (one realm and one candidate per id: the registry is
     shared by every realm).
   - An activation whose transition outcome is lost is recorded first (`Activation.outcome_unknown`)
     and the unknown outcome re-raised: reliance lists it, a revision of its proposal is refused,
     and the registry has failed closed. The durable desk reconciles it (D-DISC01B-1 note).
   - A triage `approve` refuses `source_held` while an active protected hold names a live bound
     version or any resource of its source.
6. **Review minors and nits.**
   - A cited reference whose digest is all zeros is refused (`reference_digest_placeholder`) in
     triage, use-review instruments, proposal evidence and activation basis. Resolving rubric,
     readout, impact and instrument references against their owners is not done here: no owner
     of instruments or readouts exists, and binding triage rubrics to DISC01A's decision book is
     a design change of its own (D-DISC01B-11).
   - The relied-on use review is made by neither a proposal author nor the candidate's content
     author (`self_review`), giving the three-way independence ADR-140 §6 claimed.
   - The first-tenant lock-in of a shared resource id is recorded (D-DISC01B-10).
   - `bind` makes its shared identity writes first (restrict-only), then all of the desk's own
     records: a refusal leaves no desk record (the module docstring now says so).
   - `CandidateAdmission.purpose_classes` is a read-only property over a read-only map, fixed at
     construction.
   - The projection never truncates a link: a link with a field over 256 characters is withheld
     with the omission `link_withheld` (and `availability` partial).
   - `propose` answers an unresolvable resource citation `resource_unbound`, as an unbound one.
   - At most 64 instrument references per use review (`instrument_refs_excess`).
   - Not changed (audit NIT-8): one reviewer may take the three metadata steps in three commands;
     each is backed by its own recorded F1 stage (D-DISC01B-6 covers the reading).

## Consequences

- Changed existing tests (intent kept, flagged): `test_a_policy_change_requires_review_before_resumed_use`
  resumes through a repair proposal (the same proposal is now `repair_required`); the
  `test_activation.py` and `test_use_review.py` fixtures pass their purpose-class map at
  construction instead of reassigning it (the unknown-purpose case reviews an unmapped purpose);
  the route journey's use review is made by a third member (`evaluator`) of the author's tenant;
  `tests/support/admission.py` reviews as `evaluator` by default and gives cited fixture
  references an illustrative non-zero digest.
- Interfaces: `PolicySnapshot.activations`, `record_transition(expected_epoch=)`,
  `engine.use_policy.EpochChanged`, `Activation.outcome_unknown`, the read-only
  `purpose_classes` (AGENTS.md note).

## Alternatives

- Desk-only refusal of the cross-use effect (refuse an activation while another decision covers
  the version): rejected, a decision recorded after the activation would still permit its use.
- Matching the activation by the governing decision's id: rejected, a superseding version could
  widen the scope without a new activation.
- An F1 schema change (a per-use activation record): out of this ticket's scope; D-DISC01B-9.

## Revisit trigger

An F1 per-use activation fact (D-DISC01B-9), the platform scope (D-OPS03-10), the durable desk
(D-DISC01B-1) or an operator ruling on the readings (D-DISC01B-6).
