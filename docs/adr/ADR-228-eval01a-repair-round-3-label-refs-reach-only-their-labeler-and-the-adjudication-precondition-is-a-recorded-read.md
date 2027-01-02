# ADR-228: EVAL01A repair round 3: label refs reach only their labeler, and the adjudication precondition is a recorded read

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** EVAL01A (142), repair round 3 on branch `eval01a-fix3` from 0c649e2f
- **Requirement ids:** REQ-QUALITY-0001 (still a partial contribution, as ADR-226; D-EVAL01A-5)
- **Spec:** the EVAL01A packet (prose 18.2: labeling "blind to arm/model answer", "a second
  independent person labels ...; a third accountable adjudicator resolves disagreement"; E201
  `LabelDecision`, `Wire_e201_eval_1`/`_2`, the shared `resource_and_admission` precondition);
  ADR-225; ADR-226; ADR-227
- **Corrects:** ADR-227 §2 and §3 (ADR-227 is immutable; this ADR carries the correction). Amends
  ADR-226 §2 and §9 (what the corpus and the workload name of labels)

## Context

The second focused re-review of PR #87 at 0c649e2f (READY WITH MINORS) found:

- MINOR-1: a verdict was recoverable from a served ref without a recorded read. Once labeling closed,
  the corpus (`e201_eval_1?filter_ref=`, `e201_eval_2`) served the appointed adjudicator the current
  labels' refs, and the adjudication precondition's `owner_head_refs` (and its ETag, cut from the
  digest) served a label's head to any member who knew its ID. A label ref's digest is the unsalted
  `logical-artifact/1` digest of `(kind, id, version, body)`, and the unknown part of the body is
  small (5 verdicts × 3 original truth verdicts × a small `active_seconds`). Probe H4 inverted both
  verdicts of a disagreement from the corpus alone; the adjudicator then labeled (202) and counted as
  a third independent labeler. The refs also appeared only once the set disagreed, so the corpus told
  the adjudicator, unrecorded, that labeling had closed.
- MINOR-2: mutants S5 (a superseded label indexed twice), S7 (a read on one opportunity bars the claim
  on every opportunity) and S9 (`labels_in` walks only the first opportunity) survived.

## Decision

1. **Corpus and workload: own labels only.** The opportunity corpus member names, as related refs,
   only the reader's own current labels. The frame workload names evidence omissions
   (`evidence_inaccessible:<label>:<pointer>`) only of the reader's own labels. Every other reader,
   an appointed adjudicator who may read the label included, is named no label ID, ref or omission
   by any corpus or workload read. Their corpus is therefore the same before and after labeling
   closes (only the read time and the page snapshot digested over it differ).
2. **The adjudication precondition is a read.** `EvaluationDesignOwner.target_head` of
   `e201_evaluation_labels_decide` reads the label through `EvaluationDesigns.read_label` as the
   caller, at the owner's `clock` (a new keyword; the runtime that connects the owner passes the
   shared service's clock). A caller `label_readable` refuses gets `None`: the shared protocol's safe
   absent 404 (`target_absent`), with no head ref and no ETag, the same body as an unknown label.
   A caller it allows is handed the head ref and ETag, and the hand-over is recorded as a read by
   anyone but the labeler, so that caller never labels any form of the claim on that opportunity
   (ADR-227 §1). The labeler is handed its own label's head (its adjudication is still refused
   403 `adjudicator_not_independent`).
3. **Correction of ADR-227 §2.** "Corpus or workload reads (they name label refs and evidence
   pointers, never a verdict) record nothing" overstated the guarantee: a served ref is the verdict
   to a dictionary. Corrected: a non-labeler obtains a label's ref only through `read_label` (the
   label read or the adjudication precondition), and every such hand-over is recorded. The corpus and
   workload reads still record nothing, because they serve a label's ref only to its labeler.
4. **Correction of ADR-227 §3.** "No such label exists to count" held only for verdicts the server
   served as bodies. With (1) and (2), no label digest reaches a principal the read rules refuse, or
   a non-labeler without a recorded read, so the statement now holds for every served value. No
   counting rule is added.
5. **No nonce.** The brief's fallback, binding a served digest to a per-record secret nonce, is not
   needed: after (1) and (2) no label ref digest is served to anyone who may not read the body.
   Every pinned digest profile is unchanged.
6. **Discovery (a reading, D-EVAL01A-6 (e)).** The packet defines no listing of a label set, and the
   corpus no longer names one to an adjudicator. An adjudicator is handed the IDs of a disagreement's
   labels outside the corpus (for example by the labelers or the operator who appoints the
   adjudicator), then reads each through the recorded label read and the precondition. The route
   journey now takes the label IDs from the labelers' own command results. ADR-226's "an HTTP-only
   client can adjudicate" holds once the IDs are handed over.
7. **A read bars one opportunity's claim (a reading, D-EVAL01A-6 (e)).** A label set is one
   opportunity and claim (ADR-226 §9, prose 18.2), and the packet sets no wider bar. A principal who
   read a verdict on one opportunity therefore labels the same claim on another opportunity.
8. **Tests.**
   - Probe H4 over HTTP: after a disagreement, a dictionary over (verdict, original truth verdict,
     `active_seconds` 0-299) against every 64- and 32-hex string the adjudicator's corpus and workload
     reads serve recovers nothing (the dictionary does hold each real digest); the adjudicator then
     labels blind (202) and counts as independent.
   - The second leak: the adjudicator's, author's and freezer's corpus and workload reads, with
     another's hidden evidence, are equal before and after the set closes.
   - The precondition: 404 with no head or ETag before closure, and for an unappointed member and a
     labeler of the set; after closure the adjudicator is handed the head and is then refused a
     label (403); a refused precondition records nothing (the adjudicator then labels, 202).
   - S5: `labels_on` and `labels_in` after two supersessions hold each label once; a refused
     re-supersession adds none; over HTTP each superseded label's omission is named once.
   - S7: a reader of o1's verdict is refused claim-1 on o1 and labels claim-1 on o2.
   - S9: `labels_in` over labels on o4, o1, o3 and o2 returns all four in frame order; over HTTP a
     label on the last opportunity is named.
9. **Changed assertions, intent kept.**
   - The route journey: the adjudicator's opportunity read names no label (it named both); the
     labeler and the unappointed member are refused at the precondition (404, the head withheld)
     instead of at submission (403); the label stays undecided.
   - `test_the_corpus_names_only_the_labels_the_reader_may_read` is now
     `test_the_corpus_names_only_the_readers_own_labels`: after closure the adjudicator is named
     neither label (it was named both).
   - `test_a_labeler_of_the_claim_is_refused_its_adjudication_and_the_other_verdict`: the other
     verdict's precondition is 404; the 403 is now asserted on the labeler's adjudication of its own
     label, whose head it may be handed.

   No expected value, pinned fixture or digest changed.

## Consequences

No served value lets a principal recover a verdict without a recorded read, and no corpus read tells
a non-labeler that labeling has closed. An adjudicator needs the label IDs from outside the corpus.
Asking for an adjudication's precondition counts as reading the verdict.

## Alternatives considered

- Recording a read whenever a corpus read serves a readable label's ref (the re-review's first fix).
  Rejected: the brief keeps label refs out of the corpus. A recorded corpus read would also bar a
  principal from labeling merely for listing the corpus.
- Serving label refs with a nonce-bound digest. Rejected as unnecessary (5): it would need a digest
  that is not the ref's own, and nothing is served that needs it.
- A precondition answering 200 without a head for a caller the read rules refuse. Rejected: its ETag
  would change on each adjudication, which reveals closure.

## Revisit trigger

The operator answers D-EVAL01A-6 (e) (discovery and the per-opportunity bar); a packet revision
defines a label-set listing or blind-labeling rules between labelers; the durable store
(D-EVAL01A-1) records label reads.
