## FUND02 — Exact canonical codecs, typed references and accepted digest subjects

Implements `docs/tickets/108_FUND02__exact-canonical-codecs-typed-references-and-accepted-digest-subjects.md`
(packet `docs/build/planning/v09/packets/FUND02/`). Stacks on #5 (FUND02.1).

**Requirement ids:** none owned. The ticket is "Contributor only; no additional sole requirement
ownership", and `requirements-owner.json` has no nodes.

### Summary
`engine/foundation/fund02/` is the sole owner of the public engine codecs (D201 §4.2, §4.6,
D202 §7.5). It is library-only: no database, network, writer, registry or admission.
- **engine-cjson/1** (`cjson`). `parse` takes the original UTF-8 bytes and rejects:
  - a BOM or invalid UTF-8;
  - duplicate decoded keys;
  - lone surrogates;
  - NaN or Infinity;
  - numeric tokens longer than 4096 characters.

  Numbers become exact `JsonNumber` values (string arithmetic, never float). `encode` sorts keys
  by Unicode scalar value, escapes only quote, backslash and C0 controls, writes the canonical
  number form (`1200` → `1.2e3`), and refuses `float`.
- **The 14 registered digest profiles** (`profiles`). Payload text is verbatim from
  `x-digest-profiles`, with an LF domain prefix. A `SubjectDigest` is bound to its profile.
  Owner-record subject builders:
  - project exactly the registered inclusion or the single exclusion, with no recursive strip;
  - check the owner type and version;
  - compute dependent digests first (semantic before record, manifest before effect before
    record);
  - require all 16 effect fields;
  - verify the canonical order of scope sets, vectors and component lists, and never repair it.
- **Exact typed refs** (`refs`):
  - D201 VersionRef, NativeRef, LogicalRef, ProducerVersionRef and KnowledgeCut;
  - C201 Ref with its structured Digest;
  - C202 ArtifactRef;
  - the C202 port union (`PortVersionRef`, `PortNativeRef`), kept distinct from the D201 union.
- **Exact decimal and currency literals** (`values`).
- **Producer codecs** (`producers`):
  - engine-cjson/1, registered as production-design;
  - the declared C202 fixture codec, registered as fixture-only; it reproduces the 21 accepted
    fixture identities.

  It also has binding checks for logical artifacts and V2 native handles. C201 digests are carried
  exactly and never recomputed.
- **Reusable conformance oracle** (`conformance`) over the SHA-256-pinned accepted sources.

### Verification
- All 6 positive and 5 negative codec cases, and all 14 digest vectors, are read from
  `D201-contracts.json` / `D201-fixtures.json` unadjusted. Each vector matches its UTF-8
  preimage, hex and SHA-256, and the declared relations hold. Mutation tests show the oracle
  flags any altered expectation.
- Owner records from the same corpus reproduce their recorded digests:
  - 4 canonical-change proposals;
  - 2 accepted envelopes (semantic and record digests);
  - the release manifest, effect and record;
  - query, normalize and repair effects;
  - 43 logical artifacts;
  - 2 native-handle body hashes.
- The ticket packet's 78 roots reconstruct the tested source selectors exactly.
- The PostgreSQL seam test runs against the FUND02.1 storage database: digests fit
  `engine_p2.digest`, and a JSONB rendering is not the preimage.
- `make lint` is clean, and `make test` passes on PostgreSQL 18.6 (counts are in the run
  ledger). Hosted CI is read at closeout.
- One fresh-context reviewer (Claude Opus 5.5, high effort) found 0 blockers, 2 majors, 6 minors
  and 4 nits. All were fixed, and its recheck found all resolved; 3 further small points were
  also fixed.

### Acceptance criteria → evidence
| AC | layer reached | status | evidence |
|---|---|---|---|
| AC1 | fixture-verified | met | `test_vectors.py`, `test_profiles.py`, `test_refs.py`, `test_producers.py`, `test_cjson.py`, `test_values.py` |
| AC2 | fixture-verified | met | `test_ownership.py` (no second codec, library-only), `conformance`, ADR-007 |
| AC3 | fixture-verified | met | `test_vectors.py::test_the_declared_case_set_is_complete` + per-case tests |
| AC-DISABLED | fixture-verified | met | `test_ownership.py::test_the_package_is_library_only` |
| AC-LAYERS | agentic | met | Engineered/fixture layers only; the owed legs are D-FUND02-1 and D-FUND02-2 |

**Deferrals:**
- Opened D-FUND02-1 (kind H): the B2014.1 registry cases go to FUND05, and the mounted ONT-REG
  tests to ADMIN01.
- Opened D-FUND02-2 (kind V): cross-runtime arbitrary-precision conformance before reliance.
- The H101 rows are unchanged; a pure library triggers no runtime leg.

**ADRs:** ADR-007.

**Deviations:**
- Canonical bytes are not changed.
- The contract's prefix notation (a literal backslash-n) is read as one LF byte, as §4.6 and
  every vector state. This is reported as a source erratum candidate.
- `KnowledgeCut.sequence` is capped at 2^63-1 to match the `bigint` storage columns. This is a
  recorded narrowing (ADR-007).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
