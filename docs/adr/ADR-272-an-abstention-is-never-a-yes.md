# ADR-272: An abstention behind a relation is never a yes

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** RES01B (152), repair round 2, branch `res01b-fix2`
- **Requirement ids:** REQ-P2-RES-0001, REQ-P2-RES-0002 (engineered and fixture layers)
- **Spec:** 09 §4.5 steps 3, 5, 6, 8; canonical §12.2; C201 `F2_Clock`; C202 semantic constraints 2, 3, 22, 23, 24; D202 `x_required_semantic_checks` /2, /14; ADR-190 §3

## Context

The re-review of ADR-271's kernel found one major fault. An edge whose condition nobody could judge still let the relation
behind it be asserted, because the code asked whether the edge had *an* answer, not whether that answer stood. It also
found eight minor faults. This ADR extends ADR-270 and ADR-271 and corrects them where they differ.

## Decision

### 1. One rule says whether an edge's value stands

`_refusal` decides it for the edge's own assertion and for a relation the edge targets. An abstaining rule, an unknown or
failed condition, an absent cell, a conflict, a null literal and a subject handle do not stand. The pair is then refused
with the edge's own reason, for example `abstained:edge_condition_unknown`.

For each record of the pair, the edges behind the relation are judged in this order:

| Edges that apply to the record | Result |
|---|---|
| one with an abstaining rule that targets the relation or reads a key cell | refused `relation_edge_abstains:<edge>`, also when its own condition is unknown |
| at least one that targets the relation, stands and may state its target | this record allows the pair |
| some target the relation, none stands | refused with the first one's reason, in program order |
| edges target the relation, none applies | refused `relation_edge_does_not_apply` |
| no edge of the program targets the relation | the approved contract alone carries it, as in the pinned journey |

**Several edges: one that stands is enough.** 09 §4.5 step 6 says "true OR unknown=true", and C202 constraint 23 "only
true selects positive branch". The kernel already makes one assertion of a value however many edges stand. The packet
does not say this of relations in so many words, so it is on the operator's list.

### 2. A pair is stated once its proposal is made, not before

- When the first contract's proposal abstains, the next contract is tried. `relation_already_stated` is written only
  about a pair that has a proposal.
- Pairs that are one relation by the contract's witness keys are tried in order. The first that can be stated, or that
  another contract stated, settles the group. `join_pair_collapsed` is written only after that. This corrects ADR-271 §5,
  which collapsed them before any was stated.
- The grouping compares the declared keys directly. `deduplicate_witnesses` answers only which witness comes first.

### 3. Every refused pair names both records

`_relate` and `_propose` return their reason, and the caller writes the abstention and `join_pair_unsupported`. ADR-271 §5
said this of every refusal; until now it was untrue of those made after the join. A join that abstains whole judges no
pair; it names its records on each side.

### 4. An edge is judged by every cell it reads

The cells are all those its source expression reads for the record's alias, in every branch. They decide whether an
abstaining edge touches a key, and they are what `mapping_edge_out_of_scope`, `observation_superseded` and every other
abstention of the edge name. Cells that only a condition rule reads are not among them: the condition says when the edge
applies, not what it is about. The abstention's reason is the edge's; the exact cell of a missing value is in `values`.

### 5. An empty list in an edge's scope restricts nothing of its own

ADR-190 §3: "an empty list claims no restriction". The landed owners compile such an edge. Each empty list is read as the
activation's own list, then `require_scope` judges as before. An edge is therefore never wider than the activation.
ADR-271 §1 still holds the other way: what a *placement* leaves unsaid covers no restriction.

### 6. What is too large is over a limit, not unknown

- An accepted batch over the answer bound is refused `exhausted native_batch_too_large`: asking again gives the same batch.
- A fresh result is read as a replay would read it, before it is recorded. Over the bound it is refused `exhausted
  result_values_exhausted`, so no recorded effect is unservable.
- Any other owner's answer over the bound stays an unknown answer (ADR-271 §6).

### 7. Nothing is said of a correction outside the request

Canonical §8: "every partial/budget-truncated/unavailable result exposes its limitation; restricted results must not leak
existence/count through history, aggregates, degree or cache". D202 check 2 says that diagnostics "may not leak restricted
input". Nobody judged such a correction for this run's use, scope or base, so it is treated as restricted:

- The corrected observation still abstains as `observation_superseded`, because the result must expose its limitation.
- The diagnostic names only that observation and says "not current": no ID, no number, and no word on where the correction is.
- Two worlds that differ only in the number of such corrections give the same result.

This replaces "names every correction" in ADR-271 §4. A request that itself names a correction is still refused, with a
pointer to it.

### 8. A corrected capture is no witness and stops no other

Canonical §12.2: "Source correction closes its precise scope". So a pair stands or falls by the other captures of its two
records. A key counts only when a current capture of each side states it. The dropped capture is named in
`join_witness_superseded`. A pair with no current capture left is refused `observation_superseded`. This replaces "supports
no pair" in ADR-271 §4 for a record that has another capture. In the whole frame a corrected capture still counts as a
match: what it was corrected to is not there, so a second match is not ruled out.

### 9. A clock bound nobody can read makes only that clock unknown

C201 allows any nonempty text as a bound, so one such text is a legal record and does not refuse the whole run. 09 §4.5
step 3 keeps unknown inputs visible, and step 5 leaves a time without a known zone incomparable. Therefore:

| Bound | What the run does |
|---|---|
| an instant, date or local time that begins after the inference anywhere on earth | refused `inference_precedes_capture` |
| `null` | unknown, as the source states it |
| any other text (`2026-W46`, `2026-11-12T12:00`, `yesterday`) | the clock is unknown: it supports no pair (`time_unknown`), values keep it unchanged, and `observation_clock_unreadable` names the observation |
| empty, or no text | refused `not_an_instant`: C201 does not allow it |

Each bound is judged by itself. Whether an unreadable one precedes the inference is not known; the extraction time, which
is always an instant, is still required to. ADR-271 §8 did not say that these forms refused the run.

### 10. Two more values that were present and not judged

Found by listing every `None` and truth test of the package (run ledger):

- A key cell whose parse the source reader marked `invalid` is a missing key (09 §4.5 step 6: invalid operands are
  unknown). `unparsed` is the ordinary state of a native text and stays a key.
- An extraction that names no jurisdiction is covered by no use. C201 forbids it; the subset test accepted it.

"Nothing is recorded" on a refusal rests on the caller's rollback, and the module now says so.

### 11. Changed assertions

| Test | Was | Now |
|---|---|---|
| `test_frames_and_corrections.py`, four tests of corrections | each correction is named in the reason and the diagnostic | the reason is the plain code, and no correction is named or counted anywhere (§7). That nothing is mapped, and that chains and cycles end, is kept |
| `test_normalization_pg.py`, a correction in another batch | the diagnostic lists three IDs | one ID, the corrected observation's; no correction in the result |
| `test_owner_answers.py`, a bound that is no time (`yesterday`, `2026-13-01`, `12:00:00Z`) | the run is refused | that clock is unknown and told of (§9). The empty text is still refused |
| `test_native_admission.py`, "a clock that is none" (`T`) | refused | the refused case is now the empty text; `T` moved to the test above |

## Consequences

- Some pairs that were lost are now stated, and some that were stated are refused.
- A result carries more diagnostics when a pair is refused late or a clock cannot be read. Execution-AB's is unchanged.

## For the operator

None of these is settled by the packet in so many words. The kernel follows the reading given until someone decides.

1. One use binding covers one policy epoch, so a base at two epochs is refused (ADR-271 §3).
2. Grain texts are not compared (D-RES01B-9 (1)).
3. An empty list in an edge's scope restricts nothing of its own (§5).
4. Of several edges behind a relation, one that stands is enough; and with none, the approved contract is (§1).
5. Nothing is said of a correction outside the request, but the abstention itself shows that some correction exists. The
   alternative is a reason that does not tell "corrected" from any other limitation (§7).
6. An unreadable clock bound does not refuse the run (§9).
7. A corrected capture does not stop another capture of the same record (§8).
8. Who states a consequence class (D-SEM04E-4).

## Alternatives considered

- **All edges must stand.** Rejected: an unknown alternative would then undo an edge that is known to hold.
- **Refuse the run on an unreadable clock.** Rejected: one legal record would stop every other record of the run.
- **Name corrections after judging them for the use.** Rejected here: it would admit records nobody requested.

## Revisit trigger

An operator answer to one of the eight points, or an owner that states how a relation's edges combine.
