# ADR-225: Evaluation design: frozen frames, independent labels and exact metric, split and rubric policies

- **Status:** Accepted
- **Date:** 2026-12-28
- **Ticket:** EVAL01A (142), branch `eval01a-work` from the dispatch commit 2803da91 (OPS04 tip 4cb858d7)
- **Requirement ids:** REQ-QUALITY-0001 (fixture-verified and engineered at the library and direct-HTTP
  layers; the durable store is D-EVAL01A-1, actual appointments and evidence access D-EVAL01A-2, the mounted
  panel and the staging leg D-EVAL01A-3, the human, keyboard and assistive legs D-EVAL01A-4)
- **Spec:** the EVAL01A packet (E201 `FrameDraft`, `LabelDecision`, `EvaluationMetricPolicy`,
  `EvaluationSplitPolicy`, `EvaluationSplitInspection`, `EvaluationRubric`, the six authored kinds,
  `/x-command-protocols/freeze`, `/x-authoring-storage`, the fifteen owned operation rows); ADR-104 (the
  command protocol), ADR-133 §5 and ADR-139 §1 (tenant scope), ADR-178 §2 and ADR-182 (closed decoders, the
  direct-HTTP precedent), ADR-183 §9 (exact numbers)

## Context

EVAL01A owns immutable typed frame, split, rubric and metric authoring and inspection, protected labels,
all-opportunity counts and actual independent-actor rules (deliverable 1), and no actual budget, threshold,
label, appointment or truth value configured by default: a null stays a draft and disables the act that
depends on it (deliverable 2). E201 is not a registered schema document. No appointment owner (H103) and no
evidence-access owner is connected. The shell bundle has about 6 compressed bytes left (F-054). The package
name `engine.evaluation` is a permission prefix in the module map's `not_modules`.

## Decision

1. **One library, `engine.evaluation_design`** (layer `evaluation_design -> codec`; Django-free, in process,
   tenant-private, per realm; D-EVAL01A-1 owes the durable store). `EvaluationDesigns` assigns opaque ids
   (`scoped_id` over the tenant and command identity), versions every record immutably (an E201 `VersionedRef`
   whose digest is the codec's `logical-artifact/1` over kind, id, version and body) and keeps an append-only
   history. Nothing recorded is changed or removed.
2. **Closed decoders.** The eleven E201 bodies are decoded by `documents` (closed members, types, bounds,
   enums and consts, exact numbers: an `int` as given, a codec `JsonNumber` or `Decimal` as written, a binary
   float as its own exact value). Tests check every decoder against the one validator over the one registry
   extended with the E201 closure, never a production selection (generated mutants agree with the oracle;
   the one stricter rule is that stored text never holds a NUL).
3. **Authored kinds** (`EvaluationOpportunityManifest`, `StrataPolicy`, `EvaluationRuleSet`,
   `MinimumSamplePolicy`, `ConfidenceMethod`, `PromotionPredicate`) are created through the generic authoring
   create under their own author permission (`engine.evaluation.create`) and only under the `evaluation
   design` purpose (the owner refuses any other, 403 `purpose_differs`). `expected_previous` null creates an
   artifact; otherwise it must be exactly the current head (409 `expected_previous_stale`) and each version
   label is used once (409 `version_exists`): the compare-and-set of the only mutable draft head.
4. **Metric policies** cite exact recorded minimum-sample, confidence and promotion versions. A gating metric
   (`at_most`, `at_least`) whose threshold is null keeps the policy a `draft` (`threshold_undefined:<pointer>`)
   and refuses every freeze citing it (422 `thresholds_undefined`). A null is never filled; `author_can_lock`
   is always false; `report_only` metrics need no threshold.
5. **Split policies** derive the assignment manifest, the three partition refs and the contamination check
   from the authored assignments (content digests; the server's refs). A group key in two partitions is a
   `failed` check recorded with every violating key, never refused; an opportunity assigned twice is refused.
   A frame must cite exactly its split's derived check.
6. **Freezing** follows `/x-command-protocols/freeze`: the E201 `ReviewInput`'s `candidate_ref` is the frame's
   exact head (the typed expected head; the admission token never substitutes); the freezer is a principal
   other than the author holding a current `freezer` appointment (the `ReviewerAuthorities` seam; unknown is
   503); `rubric_ref` is a recorded rubric; `readout_refs` are exactly the metric policy and the frame's split;
   `impact_ref` is the frame's contamination check. Every cited version must still be its head (409
   `reference_not_current`: a revised input needs a new draft). Eligibility is computed by the cited rule sets
   (a rule over an unknown member or an undecidable time refuses); the denominator counts every opportunity of
   the manifest (included, excluded with reasons, omitted refs) and an incomplete manifest is `partial`, never
   complete; every included opportunity must be assigned exactly once and every assignment must name an
   opportunity (422 `unaccounted_opportunities`); values of each grouping dimension must not cross partitions
   (422 `overlap`), and a dimension the manifest does not carry (`publisher`) refuses
   (`dependence_unverifiable:publisher`); strata below their minimum are `inconclusive`, never pooled.
   `approve` appends the immutable `frozen` version; other decisions are recorded (`reject` ends the draft). A
   frozen frame is never frozen again.
7. **Labels** cite an exact frozen, included opportunity (the server's `EvaluationOpportunity` ref), the rubric
   frozen with its frame and a truth basis the rubric permits. The labeler's current appointment is the seam's
   answer for the cited `reviewer_authority_ref`; every cited evidence and contrary item must be readable by
   the labeler now (the `EvidenceAccess` seam; inaccessible 422 at its pointer, unknown 503). One principal
   keeps one current label per opportunity and claim and replaces it only by superseding it (the earlier label
   is kept, `superseded`); another principal's label is never superseded. Only `independent_native` and
   `independent_human` count as independent truth; two labels of one principal are one labeler.
8. **Adjudication** needs a current appointed adjudicator who made none of the labels of that opportunity and
   claim, a disagreement among current labels of at least two principals, the label's rubric, the opportunity
   as impact and exactly the current labels as readouts; one settling decision per label set. It is recorded
   beside the labels (a `LabelAdjudication` ref); no label changes.
9. **The workbench owner** `engine.workbench.evaluation_design` installs the seven handlers with
   `with_handler` and the six kinds with `with_kind` under the `evaluation design` purpose and serves the eight
   reads after the shared current-scope check. Readings recorded for the operator: the three workload reads
   (`e201_eval_1`-`3`) serve each frame as an E201 `StatusDocument` (progress: labeled included opportunities
   of a frozen frame against all included ones; `total` null until frozen) and its history; the frame and
   label reads serve the bare `FrameDraft` and `LabelDecision` their response rows name; a label read keeps
   every evidence ref and the workload state names each item the reader may not read now
   (`evidence_inaccessible:<label>:<pointer>`), never dropping it. Refusals map absent 404, conflict 409,
   forbidden 403, invalid 422, stale 412, unavailable 503; a tenantless grant is 403 `platform_scope_required`
   (D-OPS03-10). Nothing is connected in the shipped runtime (`Runtime.evaluation_design` is `None`): every
   route is a typed 503. No panel is mounted (F-054): the HTTP leg is proved directly (D-EVAL01A-3).

## Consequences

The fifteen EVAL01A operations have one owner, one library and one authority each for independence
(distinct minted principals plus the appointment seam) and evidence access. Until H103 connects actual
appointments nobody can freeze, label or adjudicate in a real runtime, which is the honest disabled state.
The frozen-frame denominator, exclusion reasons and strata are owner-computed and immutable; EVAL02A/B
consume them by exact ref. The decide routes reject a review a client could not see (no guard in the
Problem body): tests check the record stays unchanged.

## Alternatives considered

- Registering frames and labels as `engine.review_decisions` targets: that book records C202
  `SemanticReviewDecision`s for `sem_review_decisions_create`; the freeze and adjudication are their own
  E201 operations with their own protocol, so a second review owner for one kind would arise. Rejected.
- Defaulting a null threshold or confidence level: forbidden by deliverable 2.
- Treating a role label or agent agreement as independence: forbidden by the dispatch note.

## Revisit trigger

An appointment owner (H103) or evidence-access owner is connected; the durable store lands (D-EVAL01A-1);
the shell bundle gains room for the panel (F-054); EVAL02A/B need a frozen-frame field this record lacks.
