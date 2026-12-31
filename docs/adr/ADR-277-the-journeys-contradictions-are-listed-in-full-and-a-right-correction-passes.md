# ADR-277: The journey's contradictions are listed in full, and a right correction passes

- **Status:** Accepted
- **Date:** 2026-12-30
- **Ticket:** DATA00J1 (153), repair round 1, branch `data00j1-fix1` from 7af82192
- **Amends:** ADR-275 §1, §2 and §4; ADR-276 §3, §5, §6, its conflict table, its member table and three of its claims
- **Requirement ids:** none owned (requirements-owner.json is empty). ACs: AC1, AC2, AC3 (as ADR-276).
- **Spec:** the DATA00J1 contract and dispatch note; the independent review (2 major, 7 minor, 3 nits) and the audit
  (F1 to F8) of 7af82192. Places below are in `docs/design/engine-phase2/`: 07 is `07_semantic_agent_engine.md`,
  C202 is `C202-contracts.json`, D203 is `D203-execution-journey.json`.

## Context

The factory pinned 17 contradictions of the committed journey. The list was not complete, and the operator decides on it.
Two of the factory's own checks refused the right correction of a pinned conflict. An owner's refusal could leave the
factory as an exception. The member table counted "a pin no longer holds" as a finding, and called some members judged
that nothing judged.

## Decision

### 1. The list is complete for two generator faults

Two faults explain most of the conflicts: a list made for one join where the program has three, and a value copied from
the C202 review journey. I compared every string and every reference of the 59 bodies (their own `artifact` left out)
with every one in C202 `/x_review_journey`, and every number, boolean, null and empty list by kind and member path. I
did not compare parts of a string.

- **New conflicts, five:** the replay says `complete_scope: true` and names one of three joins; its two assertion ids are
  C202's; `unmapped_selectors` names a field of no D203 record, and the emission batch leaves none; the mapping's extent
  cites `synthetic-codebook` and its own rule the source document; manifest entry 33 calls the source document an
  `ArtifactDescriptor`. `SOURCE_CONFLICTS` is now 22.
- **New names without a body:** the 16 descriptors give `D203-fixtures.json#/x_execution_journey` as their place, and that
  file has no such member. The two assertion ids move to the conflicts. `UNRESOLVED_IN_SOURCE` is now 25.
- **Looked at and not pinned:** `affected_query_ids` names Q03 and Q05 of the bound Q03, Q05 and Q14, and both journeys do
  the same. No document says whether Q14 is affected (07:291 only says "Mapping correction is own semantic change").
- **Which name an affected assertion has is not stated.** The emission proposes `nyc-effect-0..7`; the accepted batch
  has `nyc-link-0..7`. The check takes either whole list. The C202 replay names one effect of its own emission
  (`expected-status`) and one that emission does not have (`expected-relation`).

### 2. A right correction passes every check and owner

- `closure:members` reads every citation, C201 references included (07:442: `requires` accepts "the closed union of the
  original C202 ArtifactRef and exact imported C201Ref"). An entry may state its body's citations one by one, as every
  entry of both journeys does, or each once. That one is left out altogether is the closure owner's refusal.
- An entry's label must be its kind where the closure owner has no rule: descriptors and other producers' documents.
- `test_source_findings.py` applies every repair these bodies allow, alone and together, and asserts that nothing at all
  objects. Two groups cannot be repaired here: the ontology needs a version in the one registry, and three profiles need
  three more reviews.

### 3. No refusal leaves the factory

- `_ask` turns a typed refusal, or any other failure, into a problem of that body and goes on. `_run_leg` does the same
  for a whole leg, keeps what it had found, and the other legs still judge. `read_contracts` reports whatever the given
  object raises.
- The compile record, the manifest, the walk and the projection are judged in that order. A second walk starts from every
  manifest entry, so an entry the program does not reach must state its citations too (`nyc-task`).
- The manifest leg stops after 32 refusals and says so. The citation and duplicate searches use sets.

### 4. What holds each member

`tests/engine/synthetic/semantic_artifacts/member_coverage.py` replaces the table of ADR-276. For each of the 297
members the test tries every other value of its enumeration or boolean, other texts of the same form, and for lists an
emptied, shortened, repeated, reordered and extended one. A finding counts only when it is about that member. That a pin
no longer holds never counts, and neither does a changed name of something already unresolved.

| what holds the member | members |
|---|---|
| an existing owner's rule | 81 |
| agreement among the bodies, or with another producer's member | 113 |
| a value typed into the check | 45 |
| the schema: no other valid value was found | 35 |
| only a pin of the same text: `effect_key`, `effect_fingerprint`, `schema_location`, `author_task_id`, `outbox_ref` | 5 |
| only the file's hash, for every value tried | 18 |

14 members of the first three rows also have some value that only the hash holds, so `ORACLE_ONLY` lists 32, each with
which values and why. 23 members are reported at another body that states the same thing. Agreement is no more than that:
the same other scope, locator or descriptor contract in every body passes, and a test shows it.

New relations: the activation's `policy_epoch` is the accepted batch's; the replay names every approved join and the
source profile, each once; a proposal under review is not a mere opportunity; an entry that states nothing is refused; the
endpoint types are the join's own grains; every member of the extent is its rule's; a review follows the receipt of what
it reviews; `population_count` is the number of native handles; the program's operators come from an operator registry.
What the other two producers state is pinned in `other_producers.py` and compared with the committed members by a test.

### 5. The seal is private

`seal_slice` was public, so any module could make an altered slice pass. The seal is now `JourneySlice._seal_build`. It is
exported nowhere, and `tests/architecture/test_journey_seal.py` names its two callers.

### 6. What the move into the shared package changed

ADR-275 §2 says the native factory's "problems and results are the same". Three things were not:

- a refusal reported twice or out of order was put back into the pinned order, so such a state could pass. The order and
  the repeats are kept again;
- the seal became public (§5);
- `check_policy` read `valid_until` before it reported "not a permit", so an unreadable end hid the refusal. The refusal
  comes first again.

### 7. Three claims of ADR-276 corrected

- "The oracle is not circular" holds for the rows its table lists. It does not hold for the 18 members of §4's last row,
  nor for the 45 typed values: they were written down from the same journey.
- "Every guard has a test that fails without it" was written before the mutants had run. They have now: 16 of 222
  survived the first pass, and each has a test since. The run ledger has the results.
- A changed order of members inside one body is reported by the exact oracle alone; no check reads it.

## What no document asks for

The profile review, the packet and the receipt have no manifest entry, and the C202 journey's manifest lists its own. The
closure rule (C202 `x_digest_contract.closure`) says the manifest "includes transitive runtime
rule/join/model/operator/schema/ontology dependencies" and names no review and no source record. So this is explained in
`check_closure`, not pinned.

## Consequences

- D-DATA00J1-3 is restated in full, with the choices and what each changes.
- Correcting the journey breaks the pinned set on purpose; nothing else then objects.
- DATA00J3 must build on `_seal_build` and be named in the architecture test.

## Alternatives considered

- Pin the missing manifest entry of the profile review: rejected. No document asks for it.
- Accept only one of the two names for an affected assertion: rejected. No document chooses.
- Repair every wrong entry of any manifest: rejected. Each repair asks the owner again from the first entry, so the work
  grows with the square of the entries.

## Revisit trigger

The operator's decision on D-DATA00J1-3; a document that says which assertions a replay names; or DATA00J3 sealing a slice.
