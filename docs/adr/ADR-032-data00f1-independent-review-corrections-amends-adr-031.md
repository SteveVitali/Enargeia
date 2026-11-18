# ADR-032: DATA00F1 independent-review corrections (amends ADR-031)

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** DATA00F1
- **Requirement ids:** none owned (as ADR-031)
- **Spec:** ticket 114 (with its B27 seam note); E201 `/reference_resolution`; the A3 binding's
  `current_resolution`; ADR-031 §1, §5 and §6; operator decision B33

## Context

The independent review of PR #22 at `3ee0cb2e` returned PASS-WITH-FIXES: 0 blockers, 2 major,
6 minor and 4 nits. The reviewer's model and effort are unverified. ADR-031 is immutable, so its
corrected statements are recorded here.

The first major finding was that the factory trusted the caller's C202 registry. `_from_c202`
checked only the record's own identity against its own body, never against the reference being
resolved. `require_fixture` compared only attributes, and `prepare_a3_inputs` never checked
`corpus.passed`. A registry that answered every C202 ArtifactRef with one genuine record gave
`passed True`. In that run, 24 C202 references "resolved" to a body with another identity, and
the A3 closure shrank from 71 to 39 entries, every one reported as resolved.

The second major finding was against ADR-031 §5, which added an E201 inner-artifact registry,
recorded as MET-DIFFERENTLY. E201 `/reference_resolution` reads: "E201 fixture-state refs
resolve only against records whole_body hashes." The coordinator put this to the operator as
**B33**. The operator's choice, verbatim: **"Follow the text (Recommended)"**.

## Decision

1. **The C202 registry is never trusted (finding 1).** The caller's registry only locates a
   record. `_from_c202` now refuses (CONFLICT) in each of these cases:
   - the record identity is not a `C202ArtifactRef`;
   - its kind, id, version or digest is not the reference's (for a C201 `Ref`, the digest
     `hex`; for a C202 `ArtifactRef`, also `schema_version`);
   - it does not verify through FUND02 `verify_fixture_identity` under the C202 logical subject
     (unchanged);
   - its pointer is not a C202 registry body location (`/x_review_journey/artifacts/<i>/instance`
     or `/x_review_journey/scenario_registry/<i>/body`);
   - the committed identity at that location (the instance's `/artifact`, or the scenario row)
     is not the record identity. The C202 scenario registry holds rows with identical bodies, so
     this check is not implied by the next one;
   - `record.body()` is not typed-equal, with member order, to the node at that location.

   The committed bytes are read through DATA00F0's own registered document
   (`f0_validator().registry.document(uri=C202_SCHEMA_ID)`, never a caller's validator): path and
   SHA-256 are checked before the parse, and the bytes are parsed by FUND02 (`sources.load`). The
   resolved body is the committed node.

   `prepare_a3_inputs` refuses with `A3PreparationError("corpus")` unless `corpus.passed`,
   after the existing per-record `wrapper` check. This also closes finding 3: a corpus built
   with a caller's validator is refused. Every genuine SEM00F record equals the committed bytes
   (a test covers all of them), so there is no stop.
2. **B33: E201 fixture-state references resolve only against whole-body hashes (finding 2).**
   This supersedes ADR-031 §5's MET-DIFFERENTLY. The `E201.records/body/artifact` registry, its
   index entries, its `_verify` branch and `_Body.wrapper` are removed. `REGISTRY_ORDER` is now
   C202, D201 registry_additions, D201 correction_registry, E201 records.

   **Pinned-oracle change, forced by B33** (`EXPECTED_UNRESOLVED`, 26 → 28 entries). Exactly
   these four entries change; every other entry is unchanged:
   - `E201-backend-fixture-state.json#/records/216/body/delivery_ref`: resolved → pinned
     UNRESOLVED (new entry);
   - `#/records/178/body/last_transition_ref`: resolved → pinned UNRESOLVED (new entry);
   - `#/records/177/body/plan_ref`: CONFLICT → UNRESOLVED;
   - `#/records/178/body/plan_ref`: CONFLICT → UNRESOLVED.

   The reason names B33. For the plan refs it also keeps the D-DATA00F1-3 digest-subject
   finding.

   The question of what an inner D201 artifact identity is goes to REC.2 as a candidate erratum
   (D-DATA00F1-5).

   **A3 is unaffected.** Its 71-entry closure resolves through C202 (51), D201
   correction_registry (11) and D201 registry_additions (9), and none through the removed path,
   at `3ee0cb2e` or now (test). Corpus totals: 193 occurrences, 165 resolved, 28 pinned.
3. **Locations dereference (finding 7).** A registry addition's `Resolution.location` is now
   `D201-fixtures.json#/registry_additions/<i>/body`, the indexed node. Transitive `at` pointers
   now dereference, for example `/registry_additions/9/body/canonical_manifest`. A test
   dereferences every `at` and `location` of the corpus and the A3 closure in the committed
   bytes. This changes A3 closure `at` strings only, not any status or count.
4. **No mutable state behind the handles (finding 10).** `CorpusRecord`, `A3GenerationInputs`
   and the resolver's index hold frozen values (`sources.freeze`: `MappingProxyType` over a
   fresh dict, arrays as tuples). `body()`, `wrapper()`, `current()` and `resolve()` return fresh
   plain values (`sources.thaw`).
5. **Floats are refused on purpose (finding 11).** `typed_problems` treats every plain `float`
   as a non-number, including an exactly representable `0.5`. The stdlib view is the subject the
   declared fixture codec hashes, and a float there is a binary approximation whose text the
   codec re-renders. Exact non-integers stay comparable as FUND02 `JsonNumber`s. The corpus has
   no floats; a test pins the behaviour.
6. **Finding 12 is not applied (stop condition).** An in-order comparison of receipt locations
   would refuse the genuine binding. The wrapper's receipts resolve to correction_registry 13,
   15, 16, 14, while the binding lists `receipt_body_selectors` as 13, 14, 15, 16. The order is
   already checked by the candidate equality (`component_receipts`). The location check stays
   an exact multiset (same members, same count), and a test pins both orders. Reported to the
   coordinator; no A3 result changed.
7. **Records-only findings.** Findings 4/9 and 5 are dated notes on D-DATA00F1-1 and
   D-DATA00F1-3. Finding 8 (five C202-envelope seam records that verify under neither subject)
   is D-DATA00F1-6. Finding 6, the surviving mutant M1 at `resolution.py:334`, is moot because
   that code is removed.

## Consequences

- A lying, swapping, relocating or reordering C202 registry can no longer make a corpus pass,
  and A3 inputs come only from a passed corpus.
- Two E201 references that used to resolve (repair transition and delivery) are now pinned
  unresolved until REC.2 decides the inner-identity question. Their consumers (RES04B, DATA06D)
  must not claim those closures statically resolved (D-DATA00F1-1, D-DATA00F1-5).
- Changed existing tests:
  - `test_a_wrong_reference_is_reported` and `test_the_pinned_unresolved_set_is_an_exact_oracle`
    now use records/150 `component_receipts/0`, because records/178 `last_transition_ref` is now
    pinned;
  - `test_every_reference_is_resolved_or_pinned` no longer expects the removed registry;
  - `test_equal_digest_bodies_that_differ_are_a_conflict` now builds the reordered body as a
    duplicate D201 registry addition, because a C202 answer is now always the committed node.

## Alternatives considered

- Keeping ADR-031 §5's inner-artifact registry: rejected by the operator (B33).
- Trusting SEM00F's own identity check (the old comment): rejected. The registry is caller
  input, and this package may not import SEM00F to check its type.
- Comparing receipt locations in order (finding 12 as written): not applied, because it would
  refuse the genuine binding (Decision 6).
- Comparing floats exactly through `Decimal(float)`: rejected. It would admit some plain floats
  whose fixture-codec text is not the source text.

## Revisit trigger

REC.2 ruling on the E201 inner-artifact identity (D-DATA00F1-5) or on the five seam records
(D-DATA00F1-6); an operator ruling on the receipt-selector order (Decision 6); SEM00F changing its
record pointer layout; any change to the pinned sources, C202 bytes or the A3 binding.
