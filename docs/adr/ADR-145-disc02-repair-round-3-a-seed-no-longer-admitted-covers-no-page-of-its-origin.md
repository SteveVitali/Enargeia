# ADR-145: DISC02 repair round 3: a seed no longer admitted covers no page of its origin

- **Status:** Accepted
- **Date:** 2026-12-22
- **Ticket:** DISC02 (124) repair round 3, branch `disc02-fix3` from a0e57973 (PR #68)
- **Requirement ids:** REQ-P2-DISC-0002, REQ-P2-DISC-0003 (unchanged layers; D-DISC02-6)
- **Spec:** C201 §5 (triage; "retirement stops future scheduling"), §6 ("already admitted"
  portals); ADR-143 §1 (the covering rule), ADR-144 §1 and its Consequences (amended here;
  ADR-143 and ADR-144 are immutable); ADR-140 (triage by a non-author)
- **Inputs:** the focused re-review of repair round 2 (f7824964..a0e57973): MINOR-1, MINOR-2
  and NIT-1

## Context

ADR-144 §1 bound a seed's locator to the version the object's latest independent triage approval
reviewed, the live object and its current head. `_covering` consulted that binding only when the
entry *was* the covering seed's own locator. Every other entry on that origin (tier-0 rechecks of
the candidates the seed found, carried entries, children found later in the run) was read under
the seed's review without asking whether the seed was still admitted. The re-review's probe
showed it in three ways: after retiring the object, after an independent approval of a version
without the seed's locator, and after a head revision dropping it, the next iteration refused the
seed page (`seed_locator_not_admitted`) but read `/dataset/permits`, `/dataset/inspections` and
`/dataset/archive-permits` (re-review MINOR-1). That contradicts C201 §5 ("retirement stops
future scheduling"), ADR-144 §1 ("a later approval of a version without it withdraws it") and
ADR-144's Consequences ("the pages of *those* origins").

Round 2's test-support change (`SEED_URL` recorded before the world's triage) also made
`test_admitted_locators_are_the_objects_metadata_refs_only` vacuous: its decoy locators (in
`names` and in a `source_observation` ref) were refused only because no approver had reviewed the
revision recording them, so the field and kind rule of `_records_locator` was no longer exercised.
The re-review's mutants "any ref kind counts" and "locator anywhere on the version" survived
(re-review MINOR-2).

The three MINOR-1 cases fail at a0e57973 under the new test below; so does the guard test for a
page another admitted seed covers (at a0e57973 the entry's own seed was chosen even after its
locator stopped being admitted, so its review was judged).

## Decision

1. **A seed covers its origin only while its locator stays admitted (MINOR-1).** `_covering`
   now asks `_admitted_locator(realm, seed.candidate_id, seed.locator)` of every current seed of
   the campaign on the entry's origin, for every entry. The rule:
   - The candidate covering seeds are the campaign's current seeds on the entry's origin: the
     entry's own seed first (when it is on that origin), then campaign seed order. This is
     ADR-143 §1's order.
   - The entry is read under the first of them whose locator is still admitted.
   - None on the origin: `review_not_covering` (unchanged). Some on the origin but none still
     admitted: `seed_locator_not_admitted`. The entry is kept unexpanded with that reason and
     carried, as for the seed page before.
   - A seed's own page (the entry at its own seed's normalized locator) is read only while that
     seed is admitted, never under another seed's review: reading it records an observation of
     that seed's object (`_admitted_locator`'s docstring: "only this binding lets a seed read be
     the object's observation"). This is the round-2 seed-page check, kept.

   **Why this is the narrowest rule.** The contract withdraws a *seed's* coverage: retirement stops
   future scheduling of what that object admitted, and a later approval (or head) without the
   locator withdraws that locator's admission. It does not withdraw the origin from another seed
   that an independent review still admits there: ADR-143 §1 and C201 §6 let a seed's review cover
   the other pages of an admitted portal. So the rule removes exactly the withdrawn seed from the
   covering candidates and nothing more. An entry that another current, still-admitted seed on
   the same origin covers is still read, under that seed's review (it is judged again at its own
   time, so its own policy holds apply). The re-review's one-line fix (check `covering`'s locator
   for every entry, with `covering` chosen as before) would have blocked those entries whenever
   the entry's own seed was withdrawn, although another admitted seed covered the origin.

   **One reading follows from it, stated for the operator.** A page at a locator that only
   *another* current seed of the campaign was withdrawn at is read as an ordinary page of an origin
   an admitted seed covers, like any other page there. Exactly one case was refused before and is
   read now: the entry's own seed is on another origin, the first current seed on the entry's
   origin is withdrawn at exactly that locator, and a later seed on that origin is still admitted.
   The page is then read under the admitted seed's review, never recorded as the withdrawn seed
   object's observation. The operator may narrow this further ("a locator withdrawn from any
   current seed is never read") by ruling on D-DISC02-6.
2. **The metadata-refs test is reviewed again (MINOR-2).**
   `test_admitted_locators_are_the_objects_metadata_refs_only` now has the independent approver
   triage the decoy revision. The test asserts that the reviewed version is exactly that revision
   and that both it and the head carry the decoys; `SEED_URL` is still admitted. So the decoys are
   refused only because neither is the `locator_id` of a `metadata_observation_refs` entry of
   kind `metadata_observation`. The re-review's two surviving mutants are now killed (below).
3. **NIT-1 is recorded, not changed.** The independent approver of ADR-144 §1 is any other member
   of the object's own tenant who holds `engine.catalog.triage` and never created or revised the
   object. No appointment and no platform role is checked (ADR-140). So two members of one tenant
   together (one revises, the other approves) can admit a locator. Under the ADR-140 model this is
   intended. The D-DISC02-6 note for the operator now names it.

### New tests (tests/engine/discovery/test_admission_binding.py)

- `test_a_seed_no_longer_admitted_covers_no_page_of_its_origin[retired | withdrawn_by_approval |
  removed_from_head]`: after the first iteration the seed stops being admitted. The next
  iteration reads nothing, and every entry on the origin, including the tier-0 rechecks, is kept
  `seed_locator_not_admitted`. All three fail at a0e57973.
- `test_a_page_another_admitted_seed_on_its_origin_covers_is_still_read`: two seeds on one origin,
  each on its own use review. Once the first seed's use is denied, its pages are
  `policy_blocked` while the second seed's own pages are still read under their own seed's
  review. Once the head also drops the first seed's locator, its page is
  `seed_locator_not_admitted`, but the rechecks of the candidates it found are read under the
  second seed's review. It fails at a0e57973.
- The test of item 2 changed (a triage added, assertions only added).

### Mutants (archive copies of the round's tip; `-m "not pg"` discovery, workbench-discovery and triage tests)

Killed:
- "any ref kind counts" (M1) and "locator anywhere on the version" (M2), both by the reviewed
  metadata-refs test.
- The round-2 `_covering` (only the seed page checked), killed by the three-way test.
- No own-page clause, no fallback to another admitted seed, a covering seed chosen regardless of
  admission, and the own seed not preferred, all killed by the two-seed test.
- The re-review's M3 to M6 and M8 are still killed.

Survived: M7 (no digest compare in `reviewed_version`) still survives. It is equivalent in process,
as the re-review agreed, and D-DISC01B-1 holds the durable obligation.

## Consequences

- ADR-144's Consequences sentence now holds for every read, not only for a seed page. Discovery
  reads only the locators an independent approver saw on the object's exact version that the
  live object still records, plus the pages of those locators' origins. Retiring the object, a
  later approval without the locator, or a head without it stops the seed's whole origin in the
  next step unless another still-admitted seed covers it. This holds for an open iteration too.
- A step now evaluates `_admitted_locator` for each current seed on the entry's origin. That is
  two in-process snapshots per seed per step, bounded by the campaign's seed count. The durable
  stores (D-DISC02-1, D-DISC01B-1) must answer the same question per step.
- The reasons and their meaning are unchanged: `seed_locator_not_admitted` now also covers a page
  whose origin no current seed is still admitted at.

## Alternatives considered

- **The re-review's one-line fix** (check the covering seed's locator for every entry): rejected.
  It blocks an entry that another still-admitted seed on the same origin covers, whenever the
  entry's own seed is withdrawn.
- **Block every entry descending from a withdrawn seed** (by `seed_id`): rejected for the same
  reason, and it would also block children on other origins that admitted seeds there cover.
- **Never read a locator any current seed was withdrawn at**, even as an ordinary page of an
  origin another admitted seed covers: not adopted as the default. It blocks a page an admitted
  review covers under ADR-143 §1. It is offered to the operator on D-DISC02-6.
- **Narrow ADR-144's Consequences and C201 §5's reading instead of fixing the code** (the
  re-review's other option): rejected. It would leave retirement unable to stop scheduling.

## Revisit trigger

The operator's ruling on D-DISC02-6 (seed admission, the independent-approver reading and the
withdrawn-locator reading), a sample-run readiness step, or the durable desk or discovery store
(D-DISC01B-1, D-DISC02-1).
