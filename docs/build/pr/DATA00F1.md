# DATA00F1 — exact shared immutable data fixture factory

Implements `docs/tickets/114_DATA00F1__exact-shared-immutable-data-fixture-factory.md` (row 114) and its packet `docs/build/planning/v09/packets/DATA00F1/`, including the operator-approved A3 binding. Stacked on #14 (`stevenvitali/enargeia-v09-data00f0`).

**Requirement ids:** none owned (`requirements-owner.json` has no roots; `schema.sql` is empty). Fixture producer contribution.

**Layer:** fixture-verified, static only. Nothing here is runtime eligibility, source truth, human truth, current approval or authorization. A prepared A3 input is not A3 success.

## Summary

New library `engine/data/data00f1/` (no database object, grant, route or operation):

- `load_corpus(realm="synthetic-fixture")` produces the 30 selected records in companion order from the SHA-256-pinned committed bytes of E201 fixture state, D201 fixtures, D202 fixtures and E201 journeys, all or nothing.
  - Each record keeps the whole original node (an E201 wrapper entire), deep-copied.
  - Its registry's own identity is verified with FUND02 and pinned: E201 `whole_body` fixture codec, a registry addition's declared codec, D201 `logical-artifact/1`.
  - Where the source declares a registered schema, the record passes DATA00F0's `f0_validator`: 15 of 30. Thirteen declare no schema in any contract. Two EffectAllocationManifest records have a source schema that is not registered (D-DATA00F1-2).
- `corpus_problems` is the complete ordered oracle against the decoded companion.
- `corpus.resolver(c202)` gives exact typed-reference resolution, in the order of E201 `/reference_resolution`:
  - C202 (SEM00F's loaded fixture, passed in), then D201 additions, then D201 corrections, then E201 records by whole-body hash;
  - natives resolve to their exact owner;
  - closed reference forms only; every body is verified; missing, conflict and unsupported references are refused; resolution is transitive.
- `prepare_generation(corpus, fixture, operation="arch_c04_4")` applies the fixed A3 binding:
  - keeps the complete `/records/150` wrapper and checks its pinned whole-body digest `5d66c8be…` before mapping;
  - gives the four fixed current fields and their fully resolved closure (17 references);
  - checks the three exact candidate equalities and the static identity agreements, including receipt-to-component agreement;
  - lists the 16 unversioned F1 policy references as authority inputs it does not resolve.
- `historical_resolution(..., selector="/body/scope_vector")` walks the historical closure and always raises `HistoricalUnavailable` for the missing `fixture-content/1`. Nothing is substituted, and any other outcome fails closed.

## Design decisions

ADR-022. Highlights:

- Pins are the committed bytes, not the planning "effective" hashes.
- No schema is registered here; the gap is recorded as D-DATA00F1-2.
- The D202 `CommitGroupReceipt` alias validates against its sole `$ref` target.
- Self-digests inside E201 bodies are owner semantics and are not checked.
- The companion's member reorder in `/records/153` is compared by object equality only.

## Verification

See the evidence report in `docs/build/runs/DATA00F1.md#evidence-report`: the AC table, tests, author mutation probes, the independent review and CI.

## Deferrals

- Opened:
  - D-DATA00F1-1 (H): A3 adapter validation/negatives, A4 continuity and composed A0→A6; owners DATA03B, A4, DATA08/PROOF04.
  - D-DATA00F1-2 (D): EffectAllocationManifest schema not registered.
  - D-DATA00F1-3 (D): canonical-defect candidates, recorded and not corrected.
- Closed: none. D-DATA00J0-2 stays OPEN because today is its opening date (F-005).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
