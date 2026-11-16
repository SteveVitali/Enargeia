# ADR-007: FUND02 canonical codec, digest subject registry and typed references

- **Status:** Accepted
- **Date:** 2026-11-16
- **Ticket:** FUND02
- **Requirement ids:** none (contributor only)
- **Spec:** ticket 108 AC1–AC3, AC-DISABLED; D201 §4.2, §4.6; D202 §7.5; D201-contracts.json `/x-codec-vectors`, `/x-digest-profiles`; D201-fixtures.json `/digest_vectors`

## Context
FUND02 is the sole owner of the public engine codecs (manifest "FUND02 owns codecs"). Later
writers (DATA02–06, DISC01, SEM01, RES01, OPS01, ADMIN01) must consume one exact implementation.
The contract leaves several representation and boundary choices to the implementer, and two
source facts need an explicit reading.

## Decision
1. **Library only, one package.** `engine/foundation/fund02/` (`cjson`, `profiles`, `refs`,
   `values`, `producers`, `conformance`). No database, network, CLI or writer. Nothing else in
   `engine/` may carry engine-cjson or a registered profile id (a test enforces it).
2. **Exact numbers.** `cjson.parse` takes original bytes and turns every number token into a
   `JsonNumber` (sign, significant digits, exponent of the first digit) by string arithmetic, so
   no float and no `Decimal` context limit is involved; equal values are equal objects. `encode`
   refuses `float`, accepts `int`/finite `Decimal`/`JsonNumber`. The 4096-character token bound
   counts the whole token, sign included.
3. **LF prefix.** `x-digest-profiles` writes each prefix as `enargeia/<id>\n` with a literal
   backslash-n. §4.6 says "one LF byte" / "(actual LF)" and every vector preimage has 0x0a, so the
   prefix byte is LF. The test pins both the source notation and the LF byte. Prose and vectors
   agree, so the code follows them; the notation itself is reported to the coordinator as a
   source erratum candidate (canonical bytes unchanged).
4. **Subject builders project, never repair.** Each profile's subject is built from its owner
   record by the registered inclusion list or single exclusion; no recursive digest strip.
   Builders check the owner type where the contract fixes it (`CanonicalChangeProposal` version
   "2", `AcceptedAssertionEnvelope`, `EngineReleaseManifest`, `QueryRequest`,
   `SourceRecordHandleV2`) and enforce "compute first" orderings (semantic before record digest,
   manifest digest before effect, both before the release record). canonical-change/2 requires
   all 16 `CanonicalChangeEffect` fields ("All effect fields required"). Every list §4.6 gives a
   canonical order is verified, never repaired: knowledge vectors (1..256 cuts, D201
   `KnowledgeVector`), the effect's `owning_scope_ids`/`read_scope_ids`/`input_vector`, the
   release `scope_vector` (by scope_id) and `components` (by component_id), and normalize
   `base_snapshot`; `canonical_knowledge_vector` orders a fresh vector. Allocation-entry and
   participant ordering live in records this ticket does not build (DATA/RES writers). Errors
   name the list kind (`unsorted_vector`/`duplicate_scope` for scope lists,
   `unsorted_list`/`duplicate_entry` for components).
   **Deliberate narrowing:** D201 `KnowledgeCut.sequence` is an integer with minimum 0 and no
   maximum; the typed ref caps it at 2^63-1 because every knowledge sequence column in
   `engine/foundation/fund02_1/sql/d201_schema.sql` is PostgreSQL `bigint`. The bound is checked
   on the exponent before any integer conversion, so a short token like `1e100000000` cannot
   exhaust CPU (independent review finding). For
   normalize-effect the three named execution fields are removed when present; the
   ExecutionRequest shape itself is C202's to validate.
5. **Profile-bound digests.** `SubjectDigest(profile_id, hex)`; comparing digests of different
   profiles raises, so no bare hex stands in for another subject.
6. **Typed refs mirror their sources.** D201 `NativeRef` (8 kinds) and C202 `Port_D201_NativeRef`
   (7 kinds) are distinct classes and never compare equal, and the port union's version branch is
   `PortVersionRef` under the C202 URI, so no union is reported under another's schema URI; `ProducerVersionRef` is a true oneOf of
   D201 VersionRef, C201 Ref (structured digest) and C202 ArtifactRef. Constants are tested
   against the source definitions.
7. **Producer codecs.** `engine-cjson/1` is registered as production-design; the declared C202
   fixture codec as `fixture-python-json-ascii/1`, fixture-only, reproducing the 21 accepted
   fixture identities (D201 VersionRef or C202 ArtifactRef, over the stdlib-json view the fixtures
   were hashed from) and never claimed equal to engine-cjson. No C201 subject codec is registered:
   C201 digests are carried exactly, never recomputed.
8. **Conformance is reusable and read from the sources.** Tests read the accepted design files
   directly (SHA-256 pinned) rather than packaged copies; `conformance` returns problem lists so a
   later writer or runtime runs the same oracle.
9. **Earlier build pins are not codecs.** FUND01.x/FUND02.1 SHA-256 pins of packaged SQL bytes and
   installer evidence are byte identities of build artifacts, not D201 digest subjects; unchanged.
10. **Deferred.** B2014.1 registry cases and mounted ONT-REG tests go to FUND05/ADMIN01
    (D-FUND02-1); cross-runtime arbitrary-precision conformance before reliance (D-FUND02-2).

## Consequences
Writers get one exact codec and subject set with typed errors (`CodecError`, `SubjectError`,
`RefError`, `BindingError`, `LiteralError`). Fixture conformance is not production, runtime or
cross-runtime qualification. A future own-ref path or C201 subject codec needs a change to this
package (and an ADR), not a second implementation.

## Alternatives considered
- `Decimal` as the number type: rejected, its context exponent limits would refuse valid tokens.
- A generic JSON-Schema validator over the whole packet closure: rejected; the proposal and other
  C202 bodies are imported "no copy/redefinition" and validated by their owners; FUND05 owns the
  type registry.
- Packaging copies of the vectors: rejected; reading the pinned originals keeps them unadjusted.
- Leaving embedded list order to the writers: rejected after independent review; §4.6 makes the
  order part of the frozen subject, so the subject builder is where an unordered list must fail.

## Revisit trigger
A canonical amendment to §4.2/§4.6, `x-digest-profiles` or the vectors; a new own-ref path or
C201 subject codec; a second runtime (D-FUND02-2); or FUND05 needing a codec surface this lacks.
