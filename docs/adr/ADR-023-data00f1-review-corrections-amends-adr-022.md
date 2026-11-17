# ADR-023: DATA00F1 review corrections (amends ADR-022)

- **Status:** Accepted
- **Date:** 2026-11-17
- **Ticket:** DATA00F1
- **Requirement ids:** none owned
- **Spec:** ticket 114; ADR-022; the DATA00F1 independent-review findings on
  `stevenvitali/enargeia-v09-data00f1` @ `075d77e`.

## Context

The in-ticket independent review returned CHANGES REQUIRED with two major findings, five
minor findings and a set of nits. All were verified mechanically before fixing. This ADR
records the corrections; ADR-022's landed text is untouched except a dated amendment note
under §2 (append-only rule).

## Decisions

1. **Correction `artifact.digest` is verified under `logical-artifact/1` (amends
   ADR-022 §2).** The original reading checked the wrong subjects
   (`fixture-python-json-ascii/1` over the entry / the entry minus `artifact`) and
   wrongly concluded the digest is not derivable. Mechanically verified: every one of
   the 25 `correction_registry` entries satisfies
   `verify_logical_artifact(VersionRef(artifact), entry)` — the sole-owner verifier
   (`engine.foundation.fund02.producers`, subject = entry minus `/artifact/digest`).
   `FixtureFactory` now calls it for every correction record; `computed_body_digest`
   carries the verified subject digest and a mismatch is a `body-digest` problem.
   Mutation tests pin both a changed body and a changed declared digest failing.
2. **No second digest implementation.** `factory.py` now calls FUND02's
   `fixture_python_json_ascii_sha256` (the sole owner of the declared fixture codec,
   `allow_nan=False` included); the local reimplementation is removed.
3. **The resolver consults every layer before answering.** `_versioned` collects all
   hits: a digest-matching layer beside a digest-mismatching claim is `ref-conflict`;
   equal-digest claims with different bodies are `ref-ambiguous`; identical claims
   resolve at the earliest layer. The docstring now describes the implemented truth.
   Scenario additions still key by registry name (the id), but the ref's `kind` must
   agree with every kind that id is claimed under in the versioned layers — a
   `{kind, id}` ref cannot borrow an id owned by another kind.
4. **`a3_binding` requires the resolver.** Missing/conflicting current bodies fail
   preparation; the consumed-field closure check was previously optional
   (`resolver=None` skipped it while `passed` could still be true). The parameter is
   now mandatory.
5. **The AGENTS.md consumer note documents the real API** (`FixtureFactory.load`
   keyword-only with `f0_registry()`/`f0_validator()` defaults, `corpus.record()`,
   `body_digest`/`computed_body_digest`, `factory.resolver(accepted=…)`, mandatory
   `a3_binding(corpus, resolver)`), replacing invented names.
6. **Nits fixed:** `_schema_name`/`_declared_digest` guard non-dict/missing fields;
   `_entry_kind` maps only the four known selector collections (anything else is
   `unknown` and carries a `selector` problem, no shape/digest claim); `resolve_pointer`
   failures are collected as `Problem`s (placeholder record, never dropped);
   `test_factory.py` pins bound schemas by full URI.

## Consequences

The clean corpus still surfaces exactly the two pinned `schema-validation` problems
(D-DATA00F1-1). The correction layer is now digest-verified end-to-end; tampered
correction entries cannot pass silently. The suite is 74 tests.

## Revisit trigger

- D-DATA00F1-1 or D-DATA00F1-2 closes: re-run the corpus and re-assert the pinned
  problems and binding table.
- A correction entry with a non-`logical-artifact/1` digest rule appears: extend
  `_correction_digest` to the named profile rather than relaxing verification.
