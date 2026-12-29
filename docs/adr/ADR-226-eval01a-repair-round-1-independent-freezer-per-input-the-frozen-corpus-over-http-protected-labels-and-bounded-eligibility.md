# ADR-226: EVAL01A repair round 1: an independent freezer per input, the frozen corpus over HTTP, protected labels and bounded eligibility

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** EVAL01A (142), repair round 1 on branch `eval01a-fix1` from b534473c
- **Requirement ids:** REQ-QUALITY-0001 (a partial contribution: the authoring and labeling legs only;
  the readout, decision and reuse-recheck legs are D-EVAL01A-5)
- **Spec:** the EVAL01A packet (E201 `FrameDraft`, `EvaluationMetricPolicy` `author_can_lock`,
  `PromotionPredicate`, `ConfidenceMethod`, `StatusDocument`, `Wire_e201_eval_1`/`_2`,
  `/x-command-protocols/freeze`; prose 18.1, 18.2 and §2); ADR-225; ADR-151 (NUL is 400)
- **Supersedes in part:** ADR-225 §2 (oracle agreement), §6 (independent freezer, eligibility,
  strata, dependence), §7 (label sets), §9 (the label and workload reads)

## Context

The independent review (CHANGES REQUIRED: 4 majors, 8 minors) and the adversarial audit (2 high, 8
medium, 3 low) of PR #87 found: the freezer could author every input it froze; no route served the
frozen frame, so an HTTP-only client could not label; the decoders accepted a digest with a trailing
newline; ten plus nine removal mutants survived; REQ-QUALITY-0001 was overstamped; and gaps in
exclusions, strata, dependence, label sets, label protection, manifest evidence and the promotion
predicate.

## Decision

1. **Freeze independence, per input.** The freezer authored no version (up to the cited one) of any
   input it freezes. Each input is judged on its own and refused with its own code
   `independent_freezer_required:<input>` (403). The inputs are the five frame members, the rubric,
   the metric policy and its minimum-sample, confidence and promotion versions. The frame draft keeps
   `independent_freezer_required`. This enforces the metric policy's const `author_can_lock: false`:
   no author of the policy, or of what it cites, locks it. It applies to every decision, not only an
   approval.
2. **The frozen corpus over HTTP** (a reading routed to the operator, D-EVAL01A-6). The packet defines
   no frozen-frame document, so each member is served as the nearest exact E201 shape, a
   `StatusDocument`, through the workload reads. `e201_eval_1` with `filter_ref` set to a frame's ID
   lists the frame and then its corpus, paged (the cursor is the last member's key):
   - one `EvaluationOpportunity` per enumerated opportunity, in manifest order. Its `state.ref` is the
     server's ref, which a label cites. `lifecycle` is `included` or `excluded`. Each exclusion is named
     `excluded_by:<pointer>` (the rule's reason is readable at that pointer of the cited rule set) or
     `inclusion_rules_not_met`. Its partition ref, source refs and evidence refs are kept, and the
     current labels the reader may read are related refs. Progress is 1 of 1 once labeled, or 0 of 0
     when excluded;
   - one per omitted ref (`omitted`, progress total null);
   - one `EvaluationPartition` per partition (labeled of included members);
   - one `EvaluationStratum` per strata cell, in the strata policy's order (`sufficient` or
     `inconclusive`; progress is the count of its minimum).

   Counting members by lifecycle gives the enumerated, excluded and omitted counts. The page's
   `completeness` is the frozen denominator's. `e201_eval_2` answers one frozen opportunity by its ref
   ID. The route tests now find every ref they cite over HTTP alone.
3. **Decoders.** Every pattern uses `fullmatch` (the only pattern is the digest's). A JSON Schema
   `integer` accepts an integral number (`120.0` is 120, kept as the `int`). The agreement corpus adds
   a digest with a trailing newline and `120.0`, judged both ways.
4. **Eligibility and the denominator.**
   - A rule set combining `all` over no rules is refused (`rules_empty`).
   - An exclusion keeps its reasons and each deciding rule's pointer (`exclusion_rules`).
   - A frame that includes no opportunity is refused (`denominator_undefined`): prose 18.2 says "Zero
     denominator is undefined", and an undefined value blocks its dependent act. It never freezes as
     complete.
   - Manifest opportunities keep their source and evidence refs in the frozen record. Every evidence
     item must be readable by the freezer (inaccessible 422 at its pointer, unknown 503). The workload
     names, per reader, each item that reader may not read, and never drops it.
5. **Strata.** A cell with no opportunity is `inconclusive` whatever its minimum (a zero denominator).
   The brief's "insufficient" is read as the packet's own shortfall state: `MinimumSamplePolicy.
   on_shortfall` is const `inconclusive`.
6. **Dependence.** For a grouping dimension, an included opportunity whose value is unknown (a null
   cluster or document family, no source refs) refuses with `dependence_unverifiable:<dimension>`; the
   packet defines no partial freeze. A source is one dependence value whatever its version (prose 18.1:
   revisions stay in one split).
7. **The promotion predicate at freeze.** Every `required_metric_ids` entry must be a metric of the
   policy with a non-null threshold (`promotion_metric_undefined`). Every `required_strata_ids` entry
   must be a cell of the strata policy (`promotion_stratum_unknown`).
8. **Readings for the operator** (D-EVAL01A-6), besides §2:
   - the split dimension `domain` is judged by the opportunity's `family_id`;
   - labeling has *closed* for adjudication once the counting labels of two appointed principals
     disagree;
   - the packet names no other role that may read a label.
9. **Protected labels and label sets.**
   - A label set is keyed by the claim's complete typed identity: a `VersionedRef`'s five members or an
     `UnversionedRef`'s three, canonically encoded by the sole codec. Independence is judged over every
     form of the same claim (`schema_uri`, `kind`, `id`).
   - Only the labeler reads a label, plus an appointed adjudicator who labeled no form of the claim,
     once labeling has closed or after deciding the set (`label_readable`). Anyone else gets the safe
     absent 404, and an unknown appointment is 503.
   - The workload names evidence omissions only for labels the reader may read, so a label ID is never
     disclosed.
   - Only independent truth bases whose labeler is still appointed count toward a disagreement: a
     revoked labeler or a `model_proxy` never counts.
10. **Smaller corrections.**
    - A reused command ID is refused (`command_reused`) and never overwrites a record.
    - A NUL is 400 `nul_character` (ADR-151).
    - A grouped bootstrap's null `resamples` or `seed`, and a predicate's null `expires_after_seconds`,
      stay null. The authored read names them (`undefined:<pointer>`) and the frozen frame lists them
      in `undefined`. They block the readout or promotion that needs them (D-EVAL01A-5), not the freeze.
    - `freeze_blockers` reads under the lock.
    - The supersede rubric check is removed: it is unreachable, since both labels cite the rubric frozen
      with the one frame of their opportunity (the review's M08 and the audit's M17 are equivalent).
11. **Fixture changes, intent kept.**
    - The synthetic inclusion rule set now holds one rule (`task_kind eq relation`), since `all` over
      no rules is refused.
    - The synthetic metric is `precision at_least 0.5`, since the promotion predicate requires it.
    - Two library tests that built a second world over one registry now offset its command IDs.
    - The strata assertion pops the new `ref`.
    - The route tests read labels as their labeler, and the cross-tenant freeze asserts exactly 404.

    No expected value, pinned fixture or digest changed.

## Consequences

An HTTP-only client can freeze, label and adjudicate. The freezer is independent of every input. The
frozen denominator, exclusions, partitions and strata are inspectable. The 76 recorded mutants (the
review's 18, the audit's 22 and this round's 36) are reported in the run ledger.

## Alternatives considered

- A new frozen-frame document shape. Rejected: the brief allows only packet shapes.
- Freezing an all-excluded frame as `partial`. Rejected: a zero denominator is undefined.
- Dropping inaccessible manifest evidence at freeze. Rejected: never dropped.

## Revisit trigger

The operator answers D-EVAL01A-6; EVAL02A/02C/03 consume the corpus, the `undefined` list and the
labels (D-EVAL01A-5); a frozen-frame document is added to E201.
