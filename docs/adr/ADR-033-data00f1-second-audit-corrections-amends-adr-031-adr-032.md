# ADR-033: DATA00F1 second-audit corrections (amends ADR-031, ADR-032)

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** DATA00F1
- **Requirement ids:** none owned (as ADR-031)
- **Spec:** ticket 114; the A3 binding's `current_resolution`; ADR-031 §1-§6; ADR-032 §1, §6

## Context

A second independent audit of PR #22 at `9e6e7d0b` returned PASS-WITH-FIXES: 0 blockers, 2 major,
3 minor and 3 nits. Two further items were a mutation-survivor list and an optional hardening.
The auditor's model and effort are unverified. ADR-031 and ADR-032 are immutable, so their
corrected statements are recorded here.

The two major findings:

- `FixtureCorpus.passed` was a stored-field predicate. `FixtureCorpus((), (), None).passed` was
  true. A `dataclasses.replace`d record with a forged wrapper also gave a passing corpus: `/body`
  and `body_sha256` were genuine, but kind was `FORGED`, realm was `production` and there was an
  extra member. `prepare_a3_inputs` then returned that forged wrapper as "the entire original
  wrapper", because A3 checked only `/body`. It also used the caller-supplied `corpus.resolver`
  as-is for the closure.
- `build_corpus(corpus=...)` iterated the caller's sequence twice. A sequence that yielded 29
  specs and then `CORPUS` produced a corpus that passed with 29 records.

## Decision

1. **`passed` is derived and sealed (finding 1a).** The audit offered two forms: a fully derived
   predicate, or a registry of the corpora `build_corpus` produced. A fully derived predicate is
   not cheap. It would have to re-run reference resolution and schema validation, which is the
   whole build. A cheap partial one would leave the stored `problems`, `references`,
   `schema_result` and `f0_validated` forgeable. For example, a corpus built over a withholding
   C202 registry, with its problems replaced by `()`, would keep genuine bodies and a resolver of
   the right type.

   **Chosen: the module-private seal, plus the cheap derived checks.** This is FUND04
   `evaluate`'s pattern. `FixtureCorpus` is now `eq=False, weakref_slot=True`. `build_corpus`
   records the corpus in a `weakref.WeakKeyDictionary`, keyed by identity, together with every
   field object of the corpus and of each record. It does this only when every source document
   is the module-pinned `sources.SOURCE_DOCUMENTS` entry, so a build with a bypassed pin
   (tests only) is never sealed.

   `passed` requires all of the following:
   - the seal, with each field still the same object;
   - `f0_validated is True`;
   - no corpus problem;
   - records that are exactly a tuple of the `CORPUS` spec objects, in order;
   - for each record: exactly a `CorpusRecord`, no problem, and a body that re-hashes to its
     pinned node SHA-256 through FUND02's `fixture_python_json_ascii_sha256`.

   So each of these is unsealed: a constructed corpus; a copy, even one whose every field is
   the genuine one's; a `dataclasses.replace`d corpus or record; a rewritten field, including
   one rewritten in place with `object.__setattr__`; a foreign resolver. A test re-seals
   in-place rewrites to simulate a forged seal, and shows that each derived condition is
   decisive on its own.
2. **A3 re-reads the committed wrapper (finding 1b).** After its existing `wrapper` and `corpus`
   checks, `prepare_a3_inputs` re-reads its own pinned documents
   (`sources.committed_documents()`, committed bytes only). Each failure here is
   `A3PreparationError('wrapper')`. It requires:
   - the record's spec to be the `CORPUS` records/150 spec object;
   - the record body to be typed-equal, with member order, to the committed node;
   - that node to re-hash to the spec's pinned node SHA-256.

   The wrapper that is digest-checked, mapped and returned is the committed node. A separate
   re-hash of the record body was dropped as redundant: typed-equal values have one fixture-codec
   hash, and the mutation pass showed the two hash checks covering each other.
3. **A3 resolves with its own resolver (finding 1c).** The closure and the historical lookup use
   a `ReferenceResolver` that A3 builds over the committed pinned bytes. Nothing else of
   `corpus.resolver` is used. The one input it takes from the sealed corpus is the caller's C202
   locator (`ReferenceResolver.c202_locator`), which ADR-032 §1 already verifies on every answer.
   There is no API change. `resolve_historical_scope_vector` now refuses a corpus that did not
   pass with `A3PreparationError('corpus')`, because it confirms the absence with that resolver.
4. **The corpus specs are read once (finding 2).** The `corpus=` parameter is kept. No contract
   consumer uses it, but the adverse tests do: a wrong schema, a substituted location, a repeated
   record and a re-pinned node. It is now safe:
   - `specs = tuple(corpus)` is taken once;
   - every entry must be exactly a `CorpusSpec`, and anything else is `FixtureFactoryRefusal`;
   - before materializing, the snapshot is compared by identity with the `CORPUS` spec objects;
   - anything else is still materialized, so its per-record problems are reported, but it never
     passes.
5. **The inventory reports a record the corpus lacks (finding 3).** `inventory_problems` reports
   `missing in corpus <file>#<selector>` for each pinned record the corpus does not hold, and
   `corpus records are not exactly the pinned CORPUS` when the record specs are not the `CORPUS`
   objects in order.
6. **Both views of every indexed body agree, and bytes are exactly `bytes` (finding 4).**
   `sources.load` refuses anything that is not exactly `bytes` with
   `FixtureSourceError('source-type')`. Copying with `bytes(data)` was rejected because it calls
   a subclass's `__bytes__`.

   `ReferenceResolver` now keeps the exact view of every indexed body (registry additions,
   correction rows and E201 records) and the typed comparison of its two views. A body whose
   views differ resolves as CONFLICT (`exact and plain views differ`). The same holds for the
   committed C202 node. So the plain body that `resolve` returns is always the view the owner
   rule verified.
7. **Documented errors, not raw exceptions (finding 5):**
   - a `sources` mapping missing a document is `FixtureSourceError('source-missing')`;
   - a non-mapping `sources`, or a `str` source, is `source-type`;
   - `binding_bytes="x"` is `A3PreparationError('binding-altered')`, through `load`;
   - a caller C202 registry that raises anything but `LookupError`, or answers with no record,
     is a reported CONFLICT (`the C202 registry failed`, `answered no record`), never a crash;
   - `ReferenceResolver.resolve(None)` is UNRESOLVED;
   - `inventory_problems` returns a problem for a non-list, a non-object entry or a non-corpus;
   - `prepare_a3_inputs(None)` is `A3PreparationError('corpus')`, and a corpus without records/150
     is `A3PreparationError('wrapper')`.
8. **Key order is relaxed only at the exact pointer (finding 6).** `KEY_ORDER_RELAXED` is now a
   mapping from a record to the exact pointers inside it: `{(E201 state, "/records/153"):
   {"/body"}}`. `sources.typed_problems` takes `unordered=` (pointers) in place of
   `key_order=`, and only those objects compare as member sets. A reorder anywhere else in
   records/153 is reported.
9. **Schema rows (finding 7).** The four D201 `/registry_additions` Schema rows (/10, /13, /16,
   /19) are in the current A3 closure. Their note now reads "registry Schema row (D201
   /registry_additions, kind Schema; in the current A3 closure); no JSON-Schema is declared for
   it" in place of the historical note.
10. **Receipts (finding 10, optional).** Receipt i must resolve to a committed body whose own
    `/artifact` is typed-equal to receipt i. The redundant `len` check is dropped: sorted-list
    equality already implies equal length.

    **The coordinator accepted the set-based receipt-location comparison** (ADR-032 §6) as sound.
    The binding's `receipt_body_selectors` are listed in index order, and the wrapper's order is
    enforced by the ordered candidate equality (`component_receipts`). The location check stays
    a multiset.
11. **First-pass survivors (finding 9) are killed by tests:**
    - the `digest_rule` filter (a non-whole-body record is never indexed);
    - the `/body/artifact` skip, which applies only to an E201 wrapper;
    - the leading-zero array-index guard;
    - each `exact_candidate_equalities` entry, each decisive on its own.

No honest-path result changed. The corpus has 30 records; 165 references resolve and 28 are
pinned. The A3 closure has 71 entries (C202 51, correction_registry 11, registry_additions 9). No
fixture, pin, canonical byte, packet, companion, binding or oracle entry changed.

## Consequences

- A forged, copied, constructed or field-rewritten corpus never passes. A3 never returns a
  wrapper other than the committed node and never resolves through a caller's resolver.
- A copy of a genuine corpus does not pass. Consumers pass the object `build_corpus` returned.
- Changed existing tests (the intent of each is kept):
  - `test_a3::test_a_body_under_the_missing_identity_would_be_refused_not_used` injects the
    holding resolver through `a3._own_resolver`, because a replaced corpus resolver now makes
    the corpus unsealed;
  - `test_a3::test_a_wrapper_record_passing_corpus_checks_is_still_digest_checked` now expects
    both forged records to be refused as `corpus` (unsealed). With `passed` forced, they are
    refused as `wrapper` (not the committed node). It used to expect `wrapper-digest` and the
    binding-digest message, which those records no longer reach. The digest check's own
    decisiveness stays in `test_wrapper_digest_is_checked_before_mapping`;
  - `test_a3::test_a_missing_current_body_fails_preparation` shows the replaced resolver
    refused as `corpus`, then injects the withholding resolver through `a3._own_resolver` to
    reach `current-closure`.

## Alternatives considered

- A fully derived `passed`, which re-runs the build: rejected as not cheap.
- A partial derived `passed` only: rejected, because stored problems and references stay
  forgeable.
- Removing `corpus=`: rejected. Adverse tests need it, and the snapshot makes it safe.
- Copying sources with `bytes(data)`: rejected, because it calls a subclass's `__bytes__`.
- Raising at index time on a view mismatch: rejected, because it would turn a reported problem
  (`test_views_that_disagree_are_reported`) into a crash.

## Revisit trigger

A consumer that needs to copy or serialize a corpus, an operator ruling on the receipt-selector
order, any change to the pinned sources, C202 bytes or A3 binding, or the REC.2 rulings already
named in ADR-032.
