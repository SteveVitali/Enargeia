# SEM00F — exact populated C202 semantic fixture library and validator

Implements `docs/tickets/111_SEM00F__exact-populated-semantic-fixture-library-and-validator.md` (row 111). Stacked on #11 (`stevenvitali/enargeia-v09-amend01`).

**Requirement ids:** none owned (contributor only; packet `requirements.json` is `[]`).

**Layer:** fixture-verified (AC1, AC2) and engineered (AC-AUTH). Static fixture integrity only: this grants no runtime eligibility, source use, human truth or production activation (D-SEM00F-1).

## Summary
- New test-only library `engine/semantics/sem00f/` (no operation, route, writer, database object or grant):
  - `source.py` pins the committed `docs/design/engine-phase2/C202-contracts.json` bytes (SHA-256 `b6b6855f…9786`). It parses them strictly with the FUND02 codec and also through the stdlib view the fixture codec hashes, and the two views must agree value for value. It also handles the nine packet selections, RFC 6901 pointers and the realm guard (only `synthetic-fixture` loads).
  - `journey.py` runs every check of the adopted `/x_journey_consistency_recipe` over FUND02's fixture codec and typed refs, and collects every problem with a guard code. On top of the recipe it adds typed and conservation checks:
    - unique ids;
    - the typed form of every reference;
    - schema version and C201 digest subject;
    - native and evidence refs;
    - registered copies;
    - sidecars;
    - inline policy bindings;
    - non-empty, cross-referenced input and expected state;
    - synthetic claims;
    - the remap clock;
    - current authority kept outside the compiled manifest.
  - `registry.py` holds immutable handles for all 129 identities. Lookup takes the complete typed identity and accepts only a reference form the journey itself uses. Each of the 66 artifacts records its schema-source assignment for DATA00F0. It also rebuilds the C201 NativePreservationProfile.
- No adopted fixture body or digest was edited. The library reproduces the source's own recorded deep walk: 696 reference occurrences, 129 identities, 66 artifacts, 63 registry records.

## Verification
- `make lint` clean; `make test` 1017 passed at 7ba8b7b (PostgreSQL 18.6 harness container; 886 before this ticket + 131 new); SEM00F tests in `tests/engine/semantics/sem00f/`.
- Differential oracle: the verbatim recipe, run from the pinned bytes in tests only, returns the same result on the positive fixture. It also rejects every mutation it covers, including the seven mutation readouts the source records.
- Independent review (Claude Code fresh-context subagent, Claude Opus 5.5, effort high):
  - Round 1: 4 major, 8 minor, 2 nit, all fixed.
  - Recheck: everything closed or accepted with a recorded residual. Nits fixed.
  - The reviewer's 2,991-case fuzz found no mutation that the recipe rejects and the library accepts.
- Validators: build-memory tree and history `8d9ccb2..HEAD` VALIDATORS.

## Deferrals
- Opened D-SEM00F-1 (P, HUMAN-H102/H103 → PROOF04). It covers actual source, human and runtime evidence for the journey's designed expectations.
- Opened D-SEM00F-2 (H, DATA00F0 / SEM04E / SEM05). It covers schema validation and runtime enforcement of the R1 mutation guards.
- Closed: none.

## Decisions
- ADR-016:
  - Library location and realm guard. The guard is a declared intent; an import-lint test is the compensating control.
  - The recipe is reimplemented over FUND02, with problems collected.
  - Added checks.
  - Lookup by form.
  - Dict-only claim locators.
- The ticket's proposed `workbench/meaning/` and `tests/engine/sem00f/` anchors are not used: there is no operation to mount, and tests follow the repo's mirror layout.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
