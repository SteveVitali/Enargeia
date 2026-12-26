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

## Repair round 1 (ADR-210)

From the review (READY WITH MINORS), the audit (1 HIGH, 3 MEDIUM, 4 LOW) and the coordinator mutants (26/60
`c.require` survivors):

- **Intake owner (HIGH):** the packet also runs through the semantic-intake owner's static consumption rules.
  The committed journey breaks them: the admission locator is `scenario://…` (the owner requires
  `f1-use-evaluation:…`), the batch locator is `synthetic://native-ready-outbox-1` (the owner requires
  `native-batch:D203-batch`), and behind it the stream kind is `stream_contract` (the owner requires
  `acquisition_stream`). The three reports are pinned (`SOURCE_CONFLICTS`), carried by the state and never
  vouched for. The conflict goes to the operator as D-DATA00J2-3. No fixture or digest was edited.
- **Seal:** it binds every field `passed` reads, plus an exact private copy of the bodies.
- **Handles:** each handle's derive binding is judged by the registration's own `use_binding` rule (now public).
- **Relations:** the packet's bindings to its batch, coverage, continuity, stream and admission; parser,
  projection and field-policy refs; permit and validity windows; evidence refs of any kind.
- **Never raises:** bounded members, one `unevaluable` wrapper, and a safe workload-file reader.
- **Strict values:** strict RFC 3339 instants; the oracle is type-exact for numbers.
- **Tests:** a case for every condition.

Verification (round 1):

- Targeted: 232 passed (package), 994 passed (architecture and synthetic), 294 passed (guarded: native handles
  and semantic intake, with PostgreSQL).
- `make lint` PASS.
- Fail-before: 84 failed and 1 collection error.
- Mutants: 75/75 `c.require` conditions killed (was 34/60; the round adds 15 conditions) (coordinator `c.require` rerun); 35/35 removal mutants killed (a first pass on 7ae71cd0 had 5 survivors: two implied `passed` conjuncts and a backslash path, now tested; an absolute-path and a separate `Z` condition, removed as subsumed by the empty-step rule and the instant pattern) (repair removal mutants); 5/5 killed, no trip (value bound, depth bound, unbounded member not blocking, workload size bound, non-blocking regular-file open)
  (bound-removing mutants, guarded).

ci: pending (coordinator records at push)

🤖 Generated with [Claude Code](https://claude.com/claude-code)

## Repair round 2 (ADR-211)

- **Seal (MINOR-1):** a `JsonNumber` in place of a sealed `int` now fails `passed` (the oracle's own number-type
  walk, applied in `_sealed`).
- **Journey-spelling relations (MINOR-2):** `checks.ADMISSION_LOCATOR` and `HANDLE_BATCH_LOCATOR` are kept. They
  are the journey's own relations, not the owner's rule. The code-only pin cannot see a further change of the
  admission locator, and the owner never reads the handles' batch citations. D-DATA00J2-3 now names the full
  change set (constants, the `packet-bindings` decisive case, the condition cases, the receipt's `consumed_refs`)
  and what fires when the journey is corrected.
- **Nits:** docstring corrected; two cases kill mutant R13 (epoch type guards); AGENTS wording exact.
- Fail-before 1 failed; 2/2 removal mutants killed (guarded); 583 targeted passed.
