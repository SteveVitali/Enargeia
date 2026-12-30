# ADR-263: One count of independent groups, everywhere

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** EVAL02B (150), repair round 3, branch `eval02b-fix3`
- **Requirement ids:** none solely owned; contributes to REQ-P2-EVAL-0002, REQ-P2-EVAL-0004, REQ-P2-REFINE-0002, REQ-P2-EPI-0006
- **Spec:** E201 `StudyOpportunity`, `StudyIntervalPlan`, `x-study-protocol.guard_order`, SP-AUTHOR, SP-LOCK, SP-CLAIM; 11 §3; the EVAL01A and EVAL01B packets
- **Amends:** ADR-230 (power units); ADR-246 (independent groups; a missing report on a later read); ADR-248 §2; ADR-256 §6 (the lock's recount); ADR-261 §1; ADR-262 §1 (what is held), §2 (what joins), §3 (the counts it left)

## Context

Strata and power plans joined rows by the split's key and grouping dimensions. The study readout and the lock
counted split keys. None used the clusters a protocol row states, so two declared copies were two units with a
lower bound of 0.5 (second re-review, MAJOR-1; D-EVAL02B-6). It was not reachable as shipped.

## Decision

### 1. What joins two rows

The packet's words:

- EVAL01B: "Every opportunity retains stratum, design, sampling unit, dependence/copy/entity/revision/correction
  groups"; "Interval plans carry confidence/alpha, tail, dependence/group dimensions, minimum independent groups".
- EVAL01A: "publisher/copy/source/entity/revision/correction dependence groups".
- 11 §3: "row bootstrap of revisions/copies is invalid"; "Small numbers of independent clusters produce
  descriptive results/inconclusive promotion, not invented effective N."
- E201 guard order: "exact binomial requires actual independent-unit evidence".

Two opportunities are in one group when they share one of these values, directly or through others:

| value | from | joins for |
|---|---|---|
| split group key (`dependence_group_id`) | split policy | every count |
| any value of the split's grouping dimensions | frame manifest | every count |
| `copy_cluster_id`, `entity_cluster_id`, `revision_family_id`, `correction_family_id` | protocol row | every count |
| `sampling_unit_id` | protocol row | every count |
| a dimension the interval plan names, such as `publisher_lineage` | protocol row | that plan's count |

`sampling_unit_id` is this repair's addition: the brief did not list it. Rows of one sampled unit were drawn as one
unit, and the packet lists it with the other groups.

**A missing value joins nothing. It does not show independence.** A null cluster says only that the protocol names
none. No row has a member for `source_cycle`, so a plan that names it joins nothing more by it. A claim over such
rows rests on the `independence_evidence_refs` its plan must cite. A missing value does not remove a bound. This is
a reading for the operator (D-EVAL02B-2).

Values are compared within one member. A manifest's `entity_cluster` and a row's `entity_cluster_id` are not known to
be the same names.

### 2. One implementation

`engine/evaluation_design/independence.py` joins the whole frame before any filter. The read
`EvaluationDesigns.study_groups(realm, protocol_ref, tenant_id=)` gives a recorded protocol's groups from exactly the
manifest and split versions its frame cites.

| count | now |
|---|---|
| required strata of a comparison | the untouched groups that reach the cell |
| a power plan's `n` | at most the fewest groups any interval plan of its estimand counts; judged on the body, then on the frame |
| a readout's `independent_group_count`, minimum, units check and exact-binomial bound | the groups its counted rows reach under its own plan |
| the lock's and the comparison's recount | the same read |

`dependence_groups` and `untouched_groups` are gone, and so are the separate counts in the power check, the metric and
the lock. A frozen stratum's `count` still counts rows and says so. The arms' `frame_identity` compares group keys and
counts nothing. When the design owner has no answer, the act is 503 `independent_groups_unavailable`.

### 3. Linked rows get no bound

When an exact-binomial plan's counted rows outnumber their groups, confidence is null with `invalid_sampling_design`, or
`insufficient_independent_groups` below the minimum. ADR-262 §3 says "one unit gives 0.25"; no such bound is served,
because it would need an invented outcome for the group (ADR-248). The lock refuses a confidence bound over linked rows.

### 4. Existing records

Frozen records keep their bytes and digests. Two counts are equal only when the grouping of the counted rows is the
same, so a readout changes only when its rows are linked. One counted by the old rule is 409
`readout_not_frozen:independent_group_count:<estimand>` at the lock and at the comparison. It is never recomputed or
reread, and its own read still serves the stored bytes. A protocol already recorded is not judged again.

### 5. A producer that says nothing

On a later read, no report is 503 `observations_unreported:<arm>/<opportunity>`, and an emitted output without its claim
is 503 `claim_missing:…`. An answer the contract does not declare (its status, claim reference, harm stop or instant) is
503 `observation_authority_unknown`, also when a run is produced. None of these ends a proposal. Only a declared answer
that is not `emitted` invalidates; its reason is `invalidated:observation_changed:<id>`, renamed from
`observation_unavailable`.

### 6. References of an investigation

Every reference of a draft is typed as an exact E201 `VersionedRef` before anything uses it (422 at its pointer). A
version holds a reference only when all five members are equal. A lapsed reference that is held may still be cited in a
decision, and the read names it (ADR-262 §1).

## Consequences

- A protocol whose power `n` counts copies, revisions or rows of one unit apart is refused when authored.
- `compute_metric`, `metric_problems` and `check_readout` need the groups or the design owner.
- Test helpers changed, no expected number did: direct metric and lock tests pass the groups their protocol states;
  `_count` in `test_independent_groups.py` uses the new read, and its rows carry the new members.
- One assertion is extended: the linked rows of `test_untouched_rows_linked_to_an_exposed_row_support_no_claim` also make
  each readout inconclusive, so the comparison names that beside the stratum.

## Alternatives considered

- *Treating a null cluster as unknown and refusing every bound*: it changes readouts of frames with no links, and the
  packet asks for cited independence evidence instead.
- *Joining by publisher lineage always*: the packet leaves it to the interval plan.
- *Recomputing old readouts on read*: it would replace a recorded result silently.

## Revisit trigger

An operator answer to D-EVAL02B-2 or D-EVAL01B-3 that differs, or a protocol member that names a source cycle.
