# ADR-211: Native starting-state repair round 2: exact number types in the seal, and the journey-spelling relations

- **Status:** Accepted
- **Date:** 2026-12-26
- **Ticket:** DATA00J2 (139), repair round 2, branch `data00j2-fix2` from the PR #84 head 4fd5f30e
- **Requirement ids:** none owned.
- **Spec:** the focused re-review of repair round 1 (READY WITH MINORS: MINOR-1, MINOR-2, nits a-c). Amends
  ADR-210 §§2 and 4 (ADR-210 is kept as written).

## Context

1. **MINOR-1.** `_sealed` compared each body with its sealed copy by `typed_problems` only, which takes an `int`
   and a codec `JsonNumber` of equal value as the same. A `JsonNumber` set in place of an `int` through `_bodies`
   kept `passed` true, although `oracle_problems` refuses that very value. ADR-210 §2 says "exact types".
2. **MINOR-2.** `checks.ADMISSION_LOCATOR` (`scenario://`) and `checks.HANDLE_BATCH_LOCATOR` (`synthetic://`)
   encode the journey's own locator spellings, which the semantic-intake owner refuses (D-DATA00J2-3). ADR-210's
   Alternatives rejects "a second locator rule in `checks`", and D-DATA00J2-3's verify step did not name these
   rules and their cases as part of the operator's change set.
3. **Nits.** (a) `test_a_reordered_body_is_not_the_oracle_original`'s docstring said the oracle stays the build's
   original after a rewrite; its assertion shows the opposite. (b) Removing the `type(...) is str` /
   `type(...) is int` guards of the policy-epoch condition in `check_packet_bindings` (mutant R13) failed no
   test. (c) The ADR-210 AGENTS note's "three reports" read as if the stream kind were one of them.

## Decision

### 1. The seal is type-exact for numbers

`_sealed` also requires `not _number_types(seal_copy, body)` for every member: an exact `JsonNumber` where the
sealed copy holds an exact `int` is not the copy, so the state does not pass. This is the oracle's own paired walk
(ADR-210 §7); no second comparison is added. Test: `test_a_rewritten_sealed_state_never_passes[json-number-for-int]`
(the batch's `policy_epoch` replaced by the codec's exact parse of the same digits).

### 2. The journey-spelling relations stay, as part of D-DATA00J2-3's change set

They are kept, not removed, because they are not the rule ADR-210 rejects:

- **Not the owner's rule.** ADR-210 rejected restating the owner's locator and stream-kind rules (the owner's
  spellings) in `checks`: that would be a second acceptance rule. These relations encode the opposite, the
  journey's own spellings, and decide no acceptance. The owner's rules still run unchanged
  (`owners.intake_problems`), and acceptance is theirs alone.
- **They are relations the members state** (readings in D-DATA00J2-2): the packet names its admission under that
  admission's own id (`scenario://<admission id>`), and every handle cites the batch under one ref whose locator
  is `synthetic://<batch id>` (the spelling the journey uses for all eight handles and its other batch citations).
- **They detect what the pin cannot.** `SOURCE_CONFLICTS` is pinned by owner code, not by value: a resealed
  admission locator `scenario://other-use` is still `admission_locator_mismatch`, so the pin still holds and the
  owner leg reports nothing new. `join:packet_bindings` reports it (decisive case `packet-bindings`, condition
  case `admission-id`). The owner's batch rule reads only `/parent_packet/accepted_batch/evidence_locator`, never
  the handles' `accepted_batch_refs`, which `join:batch_members` ties to the batch id (condition cases
  `handle-batch-locator`, `handle-batch-id`). Removing either would weaken the factory's own checks.

Their cost is recorded with the conflict: when the operator corrects the journey to the owner's spellings, these
relations fire beside the "pinned source conflict no longer holds" problems. Probed on the committed bytes
(resealed, plain selection):

| correction | reports besides the pin no longer holding |
|---|---|
| admission locator → `f1-use-evaluation:semantic-author-use` | `join:packet_bindings` at `/parent_packet/admission/evidence_locator` |
| packet batch locator → `native-batch:D203-batch` | none (the owner then reports `batch_stream_mismatch`) |
| all three (stream kind → `acquisition_stream` too) | `join:packet_bindings` (admission locator) and `join:receipt_packet` at `/consumer_receipt_boundary/consumed_refs` (the receipt's copy of the stream ref) |
| handles re-cited under `native-batch:D203-batch` | `join:batch_members` at each handle's `accepted_batch_refs` |

So the decision's change set is: `SOURCE_CONFLICTS` and `test_intake_owner.py`; `checks.ADMISSION_LOCATOR` and
`checks.HANDLE_BATCH_LOCATOR` with their conditions in `join:packet_bindings` and `join:batch_members`; the
decisive case `packet-bindings`; the condition cases `admission-id`, `handle-batch-locator` and
`handle-batch-id`; and, for the stream kind, the receipt's `consumed_refs`. Each changes by ADR with the decision
(DEFERRALS note on D-DATA00J2-3, 2026-12-26).

### 3. Nits

- (a) The docstring now says what the test asserts: the oracle reads the current (rewritten) bodies, so only a
  passing state's oracle is the original.
- (b) Two condition cases kill R13: `batch-epoch-a-string` (the batch's epoch as the string `"3"`, equal to the
  packet's text without the `int` guard) and `packet-epoch-a-str-subclass` (the packet's epoch as a `str`
  subclass equal to `"3"`). Other checks also report both (schema, policy bindings, plain JSON); the cases assert
  this condition's own problem.
- (c) The AGENTS note of this round says it exactly: the three pinned reports are the admission refusal, the
  batch refusal and the receipt's `accepted`; the stream kind stands behind the batch refusal and is not pinned.

## Consequences

- A state passes only if its bodies are the sealed copy with exact number types.
- The operator's D-DATA00J2-3 decision has a complete, named change set; no relation is removed.

## Alternatives considered

- Remove the two spelling relations: rejected. The value-free pin cannot see a further change of the admission
  locator, and the owner never reads the handles' citations (§2).
- Re-spell them to the owner's form now: rejected. It would fail on the committed bytes and restate the owner's
  rule (ADR-210 Alternatives).
- Make `selection`/`oracle_problems` read the seal's private copy (nit a's other option): rejected for this round;
  a rewritten state already fails `passed`, which DATA00J3 must check first.

## Revisit trigger

- The operator's decision on D-DATA00J2-3.
