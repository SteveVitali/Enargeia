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

## Repair round 1 (ADR-210)

- **Branch:** data00j2-fix1 from the PR #84 head eb731ac2; **Harness:** claude-code/claude-opus-5-5/subagent; **Closed:** 2026-12-26T01:36:42Z
- **Inputs:** review (READY WITH MINORS: MINOR-1..5, nits a-c, M11/M12), audit (HIGH-1, MEDIUM-2..4, LOW-5..8, mutants A-E/G/O), coordinator `c.require` mutants (26/60 survived).

| Item | Fix | Test (fails without it) |
|---|---|---|
| K1 | the intake owner's static rules on the sealed packet (`owners.intake_problems`: new `SemanticIntake.packet_refusal`, `admission`, `batch_binding` over owned-only seams); the journey's conflict pinned (`SOURCE_CONFLICTS`: admission and batch locators, receipt `accepted`), carried in `source_conflicts`, `passed` only with exactly those; other refusals and a pin no longer holding are problems; D-DATA00J2-3 for the operator | test_intake_owner.py (pinned set, stream kind behind the locators, unpinned refusal, pin no longer holds, receipt, batch identity) |
| K2 | seal of every field `passed` reads plus a private exact copy of the bodies (`typed_problems`; MappingProxyType, member order) | test_state_seal.py rewritten-state cases (member order, tuple, owned order, mutable mapping, outcomes, conflicts, qualification, selectors), validator flag, problems cleared, short sealed state, read-only bodies |
| K3 | `engine.native_handles.use_binding` (the validator's own rule, now public; `_binding` calls it) on each handle's derive binding; authority/stream/catalog of one resource | test_condition_coverage `derive-binding-not-of-the-handles-resource`, `handle-of-another-resource`, `*-of-another-resource` |
| K4 | `join:packet_bindings` (epoch, coverage and completeness, continuity epoch/key, stream contract, admission locator); handle batch ref and contract owner; parser/projection/field-policy refs; permit and validity windows; evidence refs of any kind | test_condition_coverage.py (each of the audit's 11 cases and every new condition, exact check/pointer/detail) |
| K5 | a case per condition (26 survivors + new), M11, M12, strict instants, mutants A-E/G/O; the tautological oracle test replaced by exact-output cases | test_condition_coverage.py, test_state_seal.py, test_adverse_cases.py `test_the_exact_oracle_reports_exactly_the_change` |
| K6 | one `unevaluable` wrapper for every leg; non-mapping selection; members bounded (127 containers, 100,000 values; blocks cross-member legs); `read_checkout_file` (relative, inside root, regular, non-blocking, 16 MiB) | test_bounds_and_inputs.py |
| K7 | oracle refuses a `JsonNumber` for the original int; `_instant` strict RFC 3339 `...Z` | test_bounds_and_inputs.py oracle cases; test_condition_coverage strict instants |
| K8 | ADR-210 §6 (layering exact; why not `engine.acquisition`); AGENTS correction (eight); order-exact companion and assembly tests (shared bodies equal); RFC 6901-escaped pointers | test_exact_selection.py; escaped-pointer cases |

Changed assertions (intent kept, flagged): `test_the_named_check_alone_reports_its_case[clock-order]` moves its
instant from 11:00 to 11:55 (11:00 is now also outside the extract binding's window, a second reporter);
`test_each_member_is_the_exact_companion_body` and `test_the_three_producers_assemble_the_complete_journey` are
stricter (order-exact). `test_every_changed_member_disagrees_with_the_exact_oracle` is removed (tautological) and
replaced.

Evidence:
- Targeted (worktree): `tests/engine/synthetic/native_starting_state` 232 passed; `tests/architecture` +
  `tests/engine/synthetic` (not pg) 994 passed; guarded `tests/engine/native_handles` + `tests/engine/semantic_intake`
  (PostgreSQL) 294 passed, no trip.
- `make lint` exit 0 (ruff, format, mypy strict, frontend, check_review inventory/map/live PASS).
- Fail-before (guarded, `git archive` of eb731ac2 + the new tests, `engine.__file__` in the copy): 84 failed,
  1 collection error (test_intake_owner), 138 passed.
- Coordinator mutants rerun (its `run.py`, COPY = `git archive` of bede67c5; scratch m-data00j2-fix1): 75/75 `c.require` conditions killed (was 34/60; the round adds 15 conditions).
- Repair removal mutants (same runner, own archive copy): 35/35 removal mutants killed (a first pass on 7ae71cd0 had 5 survivors: two implied `passed` conjuncts and a backslash path, now tested; an absolute-path and a separate `Z` condition, removed as subsumed by the empty-step rule and the instant pattern). Bound-removing mutants (guarded `--bound`,
  one archive copy each, `engine.__file__` asserted): 5/5 killed, no trip (value bound, depth bound, unbounded member not blocking, workload size bound, non-blocking regular-file open).
- Not run: full `make test` (brief: CI is the full-suite gate); browser suite (no frontend change).

## Repair round 2 (ADR-211), 2026-12-26T17:03:10Z

- **Branch:** `data00j2-fix2` from the PR #84 head 4fd5f30e. Harness: claude-code/claude-opus-5-5/subagent.
- **Input:** focused re-review of repair round 1 (READY WITH MINORS: MINOR-1, MINOR-2, nits a-c).

| Item | Fix | Test (fails without it) |
|---|---|---|
| T1 (MINOR-1) | `_sealed` also requires `not _number_types(...)` per member: a `JsonNumber` for a sealed `int` fails `passed` | test_state_seal.py `test_a_rewritten_sealed_state_never_passes[json-number-for-int]` |
| T2 (MINOR-2) | journey-spelling relations kept and justified (ADR-211 §2: not the owner's rule; the value-free pin cannot see a further change; the owner never reads the handles' citations); the full change set named in a dated D-DATA00J2-3 note (probed on the committed bytes) | no code change; existing cases `packet-bindings`, `admission-id`, `handle-batch-locator`, `handle-batch-id` |
| nit a | docstring states what the test asserts (the oracle reads the rewritten bodies) | n/a |
| nit b (R13) | condition cases `batch-epoch-a-string`, `packet-epoch-a-str-subclass` | test_condition_coverage.py |
| nit c | AGENTS note names the three pinned reports exactly (admission, batch, receipt) | n/a |

No existing assertion changed. No fixture, digest or pin edited.

Evidence:
- Targeted (worktree): `tests/engine/synthetic/native_starting_state` + `tests/architecture` 583 passed (580 + 3 new).
- Fail-before (guarded, `git archive` of 4fd5f30e + the two new test files, `engine.__file__` in the copy): exit 1,
  1 failed (`json-number-for-int`), 93 passed, no trip.
- Removal mutants (guarded, one `git archive` copy of d7d78924 each, `engine.__file__` in the copy): T1 seal
  conjunct removed → 1 failed (`json-number-for-int`); R13 both type guards removed → 2 failed
  (`batch-epoch-a-string`, `packet-epoch-a-str-subclass`). 2/2 killed, no trip. Copies removed.
- `make lint` and the validator: see the PHASE LOG worker-close entry.
- Not run: full `make test` (brief); browser suite (no frontend change).
