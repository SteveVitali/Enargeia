# DATA00J2 — run ledger

- **Spec:** docs/tickets/139_DATA00J2__complete-d203-native-starting-state-factory.md
- **Base:** 0a4abb06 (coordinator dispatch on stevenvitali/enargeia-v09-data00j2; SEM02B tip 916fa494)
- **Branch:** data00j2-work (worktree /Users/stevenvitali/Enargeia-wt/data00j2)
- **Config:** implement-spec full preset; autonomous; committed build memory
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** ca89962
- **Started:** 2026-12-25T23:31:20Z
- **Closed:** 2026-12-26T00:08:10Z

## Deferrals read

DEFERRALS (≈580 KB) read by section index and by row: every row naming DATA00J2 (139) or D203 (only
D-DATA00J0-1), all D-DATA00J0-*, D-DATA00F1-*, D-SEM00F-*, D-DATA02B-*, D-DISC03B-* and D-DISC03C-* rows by id,
item and status, and D-DATA00J0-1 and D-DATA02B-2 in full. None of them is closed by this ticket: D-DATA00J0-1
stays OPEN (its native-slice static legs are executed here; the journey-layer legs stay with DATA00J3/PROOF04);
D-DATA02B-2 stays OPEN (no schema registered). Host CLEAR: targeted suites run normally; fail-before and removal
mutants through the coordinator's guarded runner; no local full `make test` (disk), CI is the full-suite gate.

## Requirements

No requirement id is owned (packet requirements-owner.json is empty; the chain row lists none). Goal: own the
complete D203 native starting state (source document, registry, native observations, batch, handles, bindings,
parent packet, receipt, current-policy authority, locators), preserving distinct clocks, native grain and
occurrence joins, validated through DATA00J0's registry and the existing native-admission owners, with no source
acquisition and no runtime acceptance fabricated; execute the companion's adverse seam cases.

## Acceptance criteria

- AC1 (fixture-verified): every owned selection exact and complete; assembly equals the complete original source.
- AC2 (fixture-verified): exact schema/ref/hash/body and complete oracle negatives pass; removing a decisive check
  fails a test.
- AC3 (engineered at this layer): current checks happen at the act in the original transaction/authority;
  unknown/stale/error/rollback outcomes and original root/effect reservations remain.
- AC4: review the ticket and companion again, resolve gaps, record CI/PR/evidence, append build memory; actual
  source/human/public/independent-truth claims stay gated.

## Plan

ADR-209 (written with the change): `engine.synthetic.native_starting_state` (source, assignments, problems,
owners, checks, factory); layer edges `synthetic → native_handles, canonical_commits, semantic_intake`;
`engine.native_handles` exports `SEED_MEMBERS` and `subject_binding`.

## Test matrix

| AC | tests |
|---|---|
| AC1 | test_exact_selection.py (companion selectors/bodies, journey members, three-producer assembly, other members unreachable, assignments, schema outcomes); test_state_seal.py (pin, copies, seal, caller validator, bytes refusals, view agreement and order seams) |
| AC2 | test_adverse_cases.py (the six companion failure tests at this layer; every mutant disagrees with the exact oracle); test_decisive_checks.py (one sole-reporter case per static check, owner cases, workload files, unevaluable, unregistered definition, changed schema digest); removal mutants |
| AC3 | dependency-rules layer table (no control/policy/current-control edge); recorded-binding cases in test_adverse_cases.py; act-time leg D-DATA00J2-1 |

## Progress

- Implemented and checkpoint-committed (b2903868, eda2e964, 8eefd669, 9b63d0cc); `make lint` PASS; mutants; targeted suites; closeout.

## Gap table

| item (spec §) | required | achieved | status | evidence |
|---|---|---|---|---|
| Goal: own the complete native starting state (12 members) | fixture-verified | fixture-verified | met | `source.OWNED_SELECTORS`; test_exact_selection.py (companion selectors and bodies, journey members) |
| Goal: distinct clocks, native grain, occurrence joins | fixture-verified | fixture-verified | met | `checks` clock:capture, clock:order, join:occurrences, join:native_identity; adverse WRONG_JOIN_GRAIN_CLOCK |
| Goal: validated through DATA00J0 and the native-admission owners | fixture-verified | fixture-verified | met | `factory.selection_problems` (one validator), `owners` (native_handles, semantic_intake); test_every_assigned_body_was_validated, OWNER_CASES |
| Goal: no source acquisition, no runtime acceptance fabricated | engineered | engineered | met | pinned committed files only; `STARTING_STATE_QUALIFICATION`; ADR-209 §6 |
| Deliverable: exact selection/body equality, schema shape, unchanged refs/digests | fixture-verified | fixture-verified | met | `_select` both views + order; registry_refs, locators, manifest, fingerprint, source document; test_state_seal view seams |
| Deliverable: arrays/order/nulls/types preserved | fixture-verified | fixture-verified | met | `typed_problems` with member order (test_each_member_is_the_exact_journey_member) |
| Deliverable: adverse seam cases executed | fixture-verified | fixture-verified (native layer) | met; journey legs met-engineered(D-DATA00J2-1) | test_adverse_cases.py (six groups) |
| Deliverable: no sampling, no absent body manufactured, no cached authorization | engineered | engineered | met | every item checked; `UNRESOLVED_IN_SOURCE` pinned; no control/policy edge |
| Expected/forbidden outputs | — | — | n-a here | `/forbidden_effects` is DATA00J3's member (OTHER_PRODUCER_SELECTORS) |
| AC1 exact/complete; assembly equals the original | fixture-verified | fixture-verified | met | test_the_three_producers_assemble_the_complete_journey |
| AC2 negatives; decisive-check removal | fixture-verified | fixture-verified | met | test_decisive_checks.py; 31/31 removal mutants killed |
| AC3 current checks at the act | engineered | engineered (static layer) | met-engineered(D-DATA00J2-1) | layer table; recorded-binding cases |
| AC4 closeout | engineered | engineered | met (CI pending at push) | this ledger, PR body, BUILD_INDEX, LEDGER |
| Out of scope: no production architecture/handlers | — | — | met | only `engine/synthetic/native_starting_state` + two exports |
| B45 layout: names, dependency rules, test mirror | engineered | engineered | met | ADR-209 §5; tests/architecture 348 passed; check_review live/map PASS |
| Invariant 9: every dictionary value read, lossless decode | fixture-verified | fixture-verified | met | test_each_member_is_the_exact_companion_body |

Gap found during the run: a selection holding another producer's member passed silently → closed (inventory
"not an owned member", mutant no-extra-member). An equivalent packet comparison was removed (decoder output always
equals its input). A handle member no relation reads (occurrence discriminator) is held by the exact oracle only
(test_a_member_no_relation_reads_is_held_by_the_exact_oracle).

## Evidence log

- `make lint` (worktree): exit 0 (ruff, format, mypy strict, frontend lint, check_review inventory/map/live PASS).
- `uv run pytest tests/engine/synthetic/native_starting_state`: 141 passed.
- `uv run pytest tests/engine/synthetic tests/engine/schemas tests/engine/native_handles tests/architecture`:
  1450 passed in 514.93s (PostgreSQL via the harness container).
- `uv run pytest tests/engine/acquisition tests/engine/semantic_intake`: 276 passed in 29.98s.
- Fail-before (guarded runner, archive of 0a4abb06 + the new tests, `engine.__file__` in the copy): exit 4,
  `ModuleNotFoundError: No module named 'engine.synthetic.native_starting_state'`.
- Removal mutants (scratch j2mut/drive.py; each on its own `git archive` copy, `engine.__file__` asserted in the copy,
  guarded `--bound`): 31/31 KILLED — the 14 `CHECKS` entries, owner handles/packet, workload files, schema issues,
  schema unavailable, seal content, validator identity, missing member, extra member, view agreement, order,
  pinned bodiless kept, correction locators, owner handle body, owner binding body, packet kind, pin type.
- Not run: full `make test` (disk; CI gate) and the browser suite (no frontend change).

## Evidence report

See docs/build/pr/DATA00J2.md.
