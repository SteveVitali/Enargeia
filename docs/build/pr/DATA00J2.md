PR-Identity: DATA00J2

# DATA00J2 — Complete D203 native starting-state factory

Implements docs/tickets/139_DATA00J2__complete-d203-native-starting-state-factory.md (chain row 139), including the
coordinator dispatch note at 0a4abb06. Decision: ADR-209.

Requirements: none owned (packet requirements-owner.json is empty). A fixture contribution to D203 and PROOF04.

Acceptance layers:

- AC1 and AC2 are fixture-verified.
- AC3 is engineered at the static layer. The factory makes no current check and caches none. The act-time leg
  (the original handlers refusing a current head, control or policy change) is DATA00J3's, then PROOF04's
  (D-DATA00J2-1).
- AC4: the closeout below. Actual source, human, public and independent-truth claims stay at their gates.

## What changes

- New synthetic package `engine.synthetic.native_starting_state` (production never imports it):
  - `build_native_starting_state()`: the twelve owned members of the SHA-256-pinned `D203-execution-journey.json`,
    selected exactly, in the journey's member order, both parsed views equal;
  - schemas: each observation, the batch, each handle, each binding, the packet and the receipt through exactly
    `schema_validator()` at the original URI, version and digest (the packet as the registered C201
    `SemanticPacket`; C201 `NativeBatchReady` is unregistered);
  - owners: the handles' seeds through `engine.native_handles.decode_plan`, each handle and binding rebuilt by
    `handle_body` / `subject_binding`; the packet through `engine.semantic_intake.decode_packet`;
  - relations (`checks.CHECKS`, fourteen): the recipe's source-document hash, preservation and extraction digests,
    packet/receipt binding and native-identity join, plus the members' own digest, reference, membership,
    occurrence, extraction, capture-clock, clock-order and policy-binding relations, and the workload-binding files;
  - `NativeStartingState.passed` (sealed build only), `selection()` copies, `oracle_problems()` the exact original;
    `selection_problems()` the same checks over a caller's selection.
- `engine.native_handles` exports `SEED_MEMBERS` and `subject_binding`.
- Layer table: `synthetic → native_handles, canonical_commits, semantic_intake` (dependency-rules test,
  `module-map.json`, `architecture.md`).

## Verification

- New tests `tests/engine/synthetic/native_starting_state/` (141): exact companion selections and bodies, the
  three producers' assembly equal to the complete journey, the seal, byte refusals, the six companion adverse
  cases, one sole-reporter case per static check, owner cases, unregistered definition and changed digest.
- Fail-before: the new tests on the base 0a4abb06 fail to import the package (guarded runner, exit 4).
- Removal mutants: 31 of 31 killed, each on its own `git archive` copy with `engine.__file__` in the copy, through
  the guarded runner.
- Targeted suites: `tests/engine/synthetic`, `tests/engine/schemas`, `tests/engine/native_handles` (PostgreSQL) and `tests/architecture`: 1450 passed; `tests/engine/acquisition` and `tests/engine/semantic_intake`: 276 passed.
- `make lint` PASS (ruff, format, mypy strict incl. `--platform linux`, frontend, review checker inventory/map/live).
- Not run locally: the full `make test` (disk; CI is the full-suite gate) and the browser suite (no frontend change).

## Acceptance → evidence

| AC | layer required → achieved | status | evidence |
|---|---|---|---|
| AC1 exact, complete selections; assembly equals the original | fixture-verified → fixture-verified | met | test_exact_selection.py |
| AC2 exact schema/ref/hash/body and oracle negatives; decisive checks | fixture-verified → fixture-verified | met | test_adverse_cases.py, test_decisive_checks.py, 31 mutants |
| AC3 current checks at the act; outcomes and reservations remain | engineered → engineered (static layer) | met-engineered(D-DATA00J2-1) | layer table; ADR-209 §6 |
| AC4 review, gaps, CI/PR/evidence, build memory | engineered → engineered | met (CI pending at push) | this record |

## Deferrals

Opened D-DATA00J2-1 (act-time and journey-layer legs, DATA00J3 then PROOF04) and D-DATA00J2-2 (readings beyond the
recipe, operator). Notes on D-DATA00J0-1 and D-DATA02B-2 (both stay OPEN).

ci: pending (coordinator records at push)

🤖 Generated with [Claude Code](https://claude.com/claude-code)
