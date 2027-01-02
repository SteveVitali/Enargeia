# ADR-227: EVAL01A repair round 2: labelers and adjudicator separate in both orders, and the corpus guards pinned

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** EVAL01A (142), repair round 2 on branch `eval01a-fix2` from 8283e783
- **Requirement ids:** REQ-QUALITY-0001 (still a partial contribution, as ADR-226; D-EVAL01A-5)
- **Spec:** the EVAL01A packet (prose 18.2: "A second independent person labels ...; a third
  accountable adjudicator resolves disagreement"; E201 `LabelDecision`, `Wire_e201_eval_1`/`_2`);
  ADR-225; ADR-226
- **Amends:** ADR-226 §9 (who reads a label, and what a read does) and §2 (a corpus read of a frame
  that is not the caller's)

## Context

The focused re-review of PR #87 at 8283e783 (CHANGES REQUIRED) found two majors and three minors:

- MAJOR-1: an adjudicator could read a label of a set, adjudicate it, and then label the same claim;
  its label counted as independent. ADR-226 §9 held in one order only.
- MAJOR-2: three decisive guards had no test (re-review mutants Q07, Q10 and Q29 survived).
- MINOR-1: the page byte bound, the freezer's evidence check on excluded opportunities and the
  corpus `progress.completed` counts were untested (Q09, Q12, Q20, Q21).
- MINOR-2: a workload read scanned every label of the tenant per label (about L² per frame).
- MINOR-3: D-EVAL01A-5 and -6 carry a bare `OPEN`.

## Decision

1. **Separation in both orders.** A label is refused (403) from a principal who, on the same
   opportunity and for any form of the claim (`schema_uri`, `kind`, `id`, as ADR-226 §9):
   - adjudicated it, whatever the decision (`labeler_adjudicated_claim`); or
   - read a label of it under the adjudicator standing (`labeler_read_verdicts`).

   Adjudication by a principal who labeled any form of the claim stays refused
   (`adjudicator_not_independent`, superseded labels included). Both orders are pinned in the
   library and over HTTP.
2. **A read is recorded.** `EvaluationDesigns.read_label(realm, label_id, *, tenant_id, reader, now)`
   is the one way to read a verdict. It answers only a label `label_readable` allows. A read by anyone
   but the labeler is a read under the adjudicator standing, and the registry records the reader for
   the set, so that reader never labels the set afterwards. The owner's label read goes through it. A
   refused read, the labeler's own read, and corpus or workload reads (they name label refs and
   evidence pointers, never a verdict) record nothing.
3. **"Never counts as an independent labeler."** A principal who read another's verdict can never
   label that set (1), so no such label exists to count. No separate counting rule is added: it would
   be unreachable.
4. **The packet's blindness.** Prose 18.2 requires labeling "blind to arm/model answer" and separates
   the independent labelers from a third accountable adjudicator. The packet defines no more exact
   blind-labeling rule between labelers, so this ADR reads the separation as above. The reading joins
   D-EVAL01A-6 (e).
5. **Corpus tenancy.** `e201_eval_1` with a `filter_ref` that names no frame of the caller's tenant is
   the safe absent 404 (`frame_absent`), for another tenant's frame and an unknown one alike. Before,
   it was an empty page. Every cross-tenant corpus read is now 404: the opportunity read
   `e201_eval_2/<opportunity ref id>`, the frame workload, its history, the label read and the filtered
   list.
6. **Labels indexed by opportunity.** The registry keeps each opportunity's labels in recording order.
   `labels_on`, `labels_of`, `related_labels` and `labeled_ids` read only the labels of the
   opportunities they serve. The workload's omissions walk the frame's own labels (`labels_in`), in the
   frame's opportunity order and then recording order. The bound the durable store must meet is
   recorded on D-EVAL01A-1.
7. **Tests for the untested guards:**
   - cross-tenant corpus reads (Q10);
   - corpus label refs per reader (Q07);
   - model-proxy, synthetic-expected and revoked disagreements never open a human label (Q29);
   - the page byte bound, with an item above it still shown alone (Q09);
   - evidence of an opportunity excluded by either rule set (Q12);
   - partition and opportunity `progress.completed` (Q20, Q21).

No expected value, pinned fixture or digest changed. No existing assertion changed.

## Consequences

An adjudicator who has read or decided a set is never one of its labelers, and a labeler is never
its adjudicator, whichever acts first. The filtered workload list of an unknown frame is 404 rather
than empty. A workload or corpus read costs time in the frame's members and their label sets, not in
the tenant's labels.

## Alternatives considered

- Refusing a label from anyone who *could* read the set as its adjudicator (appointed, labeling
  closed), whether or not they read. Rejected: the brief names an actual read, and an appointed
  adjudicator who read nothing labels blind.
- A counting rule that drops labels by earlier readers. Rejected: unreachable, given (1).
- Keeping the empty page for an unknown `filter_ref`. Rejected: the brief requires every cross-tenant
  corpus read to be 404.

## Revisit trigger

The operator answers D-EVAL01A-6 (e); the durable store (D-EVAL01A-1) records label reads; a packet
revision defines blind-labeling rules between labelers.
