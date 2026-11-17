# Run ledger — AMEND01 Page-token guard fix, shared-writer path and engine tenant RLS

- **Spec:** `docs/tickets/110a_AMEND01__page-token-guard-shared-writer-path-and-engine-tenant-rls.md` (including the dated "Amended 2026-11-17" block, operator rulings O1–O4 = B15–B18)
- **Base:** `stevenvitali/enargeia-v09-fund04` @ `90cd71af3a37139f0ab083b55dfe782f87c934c0` (PR #10 → main; #3–#9 merged by the operator)
- **Branch:** `stevenvitali/enargeia-v09-amend01`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-17T01:28:28Z
- **Closed:** 2026-11-17T02:38:54Z
- **ci:** pass #11@cfb5b36 (check 44004045370) · stack: #11 is the only open stack PR; base #10 is MERGED (operator) with pass #10@90cd71a (check 43995733715) (read 2026-11-17T02:38:15Z via ci-boundary.sh --ledger docs/build/LEDGER.md --pr 11 --stack and --pr 10 --no-wait). Hosted CI ran on the pushed code head cfb5b36; the closeout commit's head is re-read by the coordinator. Local results are locally-green only.

## Deferrals read

The full `docs/tickets/DEFERRALS.md` was read first (BM-DEFER-01).
- **Closed by this run:** D-FUND02.1-2 (AM-01, operator B7) and D-FUND03-4 (AM-02, operator B9/B15–B18),
  both opened 2026-11-16, flipped DONE 2026-11-17 with fixture-layer evidence.
- **Opened:** D-AMEND01-1 (P, HUMAN-H101: runtime/deployment/independent verification) and D-AMEND01-2
  (H, ADMIN01A: writer grants + amendment-aware verifier).
- Not unblocked: D-FUND01.1-1, D-FUND01.2-1, D-FUND02.1-1, D-FUND03-1, D-FUND04-1 (P, H101 PENDING);
  D-FUND03-2 and D-FUND04-2 (durable stores) — the policy path now exists, but they also need grants
  (D-AMEND01-2) and their own writer tickets, so they stay OPEN; D-FUND03-3, D-FUND02-1/2, D-FUND04-3/4/6
  and the later-activation skeleton rows are untouched.

## Requirements

None owned. Contributes to REQ-SEC-0002 (owner FUND03) at the fixture layer.
- A1 one substitution in overlay line 537 (statement 59); A2 sources byte-identical, `SourceAmendment`
  record; A3 `DEFERRED_BODY_CHECKS = ()`; A4 re-pin `STORAGE_DEFINITION_SHA256`, refuse pre-AM-01 evidence;
  A5 page-token accept/reject tests replacing the two deferred-body tests, plus a non-compiling-body test;
  A6 no upgrade path (ADR).
- B7 writer = `RoleBinding.role("validated_writer")`, no role created; B8 table sets (5/29/2, plus the
  7 children per B17) with catalog-derivation test; B9 declared statements, offline no-GRANT/role/type test;
  B10 `apply_amendment`/`dry_run`; B11 `verify_amended_installation`/`require_amended_installation` by
  composition with `AM02_POLICY_DIGEST`; isolation docstring update; B12 no grants; B13 behaviour,
  verifier and apply tests, `amended_db` fixture; B14 ADR-014 + index; B15 DEFERRALS.
- Amendment block: O3/B17 seven child tables with ENABLE/FORCE RLS and parent-join policies; O4/B18 writer
  path on `query_session`/`engine_delivery`; tests and verifier extended to them.

## Acceptance criteria

AC1–AC7, AC-DISABLED, AC-LAYERS and the universal phase-gate AC, as in the contract.

## Plan

1. AM-01 first (AM-02's precondition is the exact isolated AM-01 installation): substitute, recompute and
   compare every pinned value, declare `SOURCE_AMENDMENTS`, empty the deferrals, re-pin from a fresh
   install, rewrite the fund02_1 tests.
2. AM-02 as a new package `engine/foundation/amend01/` (`policies.py` declarations and statement
   generation; `installer.py` apply/dry-run/verify), composing FUND03's `verify_isolation` and FUND01.2's
   migration lock; no fork of any installer or verifier.
3. Tests: offline declaration tests; grant-free apply/verify/tamper tests; one behavioural database with
   test-only grants; shared `amended_db` / `amended_factory` fixtures.
4. ADR-014, DEFERRALS, independent security review, closeout.

## Test matrix

| AC | tests |
|---|---|
| AC1 | fund02_1/test_artifacts.py: packaged = source + amendments; AM-01 exactly one substitution, old/new statement digests, line, sequence; amendment refused on other bytes / non-unique old bytes; no deferred body; deferral mechanism still bound to exact bytes |
| AC2 | fund02_1/test_install_pg.py: re-pinned digest verifies; pre-AM-01 evidence refused; reinstalled pre-AM-01 body named "does not compile"; amend01/test_apply_pg.py: pre-AM-01 installation refused |
| AC3 | fund02_1/test_schema_pg.py: equal and distinct matching digests accepted; one-of-two, other session, other tenant, no authority rejected |
| AC4 | amend01/test_policies.py (counts, text, no GRANT/role/type/function); test_apply_pg.py catalog-derived sets and child FK closure, applied objects, digest |
| AC5 | amend01/test_rls_pg.py writer reads/inserts/updates/deletes with and without context; scope moves; owner + 8 non-writers denied |
| AC6 | amend01/test_rls_pg.py engine parents and 7 children: per-tenant visibility, wrong-tenant inserts/moves rejected, no context nothing, tenantless invisible to non-writers |
| AC7 | amend01/test_apply_pg.py apply/dry-run/refusals/rollback on failure; verifier tamper matrix; lock held; owner-only |
| AC-DISABLED | test_policies.py entrypoints and no GRANT in package |

## Progress

- 2026-11-17T01:35Z AM-01 substitution applied; every contract delta value re-derived and equal.
- 2026-11-17T01:45Z fresh-install storage digest 929cfb4a… equal to the planning probe; fund02_1 suite green (138).
- 2026-11-17T01:55Z amend01 package + tests; first behavioural run found that the FOR ALL child policy
  let the writer DELETE children of tenantless parents → added the restrictive writer DELETE policy on
  each child (131 policies), digest re-pinned.
- 2026-11-17T02:00Z checkpoint commit 4f9ffe4; independent review dispatched; full suite 872 passed.
- 2026-11-17T02:18Z review: 0 blocker, 0 major, 3 minor, 3 nit (see Evidence log). Fixes in 08d9808
  (default-context check, lock wording, restored test, added tests, D-AMEND01-3, ADR-015); recheck sent.
- 2026-11-17T02:40Z recheck: findings 2–6 closed, 1 deferred adequately but option (a) incomplete; one new
  minor (RLS tests committed to the shared world via `conn.transaction()` on an idle connection). Fixed in
  f9e9eda (force_rollback + factory always opens the transaction; D-AMEND01-3 option (a) completed).
  Final check of f9e9eda: both closed, no regression.

## Gap table

Re-read the whole contract (including the amendment block) at gap analysis; the fresh list matched the
Requirements above.

| item | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| A1 one substitution, delta pins | fixture-verified | fixture-verified | met | fund02_1/artifacts.py `AM_01`, `apply_source_amendments`; test_artifacts.py `test_am01_is_exactly_one_substitution_in_overlay_statement_59`, `test_packaged_bytes_are_the_unchanged_source_plus_exactly_the_declared_amendments`; all five delta values equal the contract table (ADR-014) |
| A2 sources byte-identical, `SourceAmendment` | fixture-verified | fixture-verified | met | same tests: source == packet copy, `source_sha256` 6ab3d5b1…; recipe test pins source digests; D201 byte-equal |
| A3 `DEFERRED_BODY_CHECKS = ()` | fixture-verified | fixture-verified | met | `test_no_body_check_is_deferred_after_am01`; mechanism test with a monkeypatched declared deferral |
| A4 re-pin, refuse pre-AM-01 evidence | fixture-verified | fixture-verified | met | definition.py 929cfb4a…; `test_the_installation_verifies_completely`; `test_pre_am01_evidence_is_refused` |
| A5 page-token tests | fixture-verified | fixture-verified | met | test_schema_pg.py `test_matching_page_tokens_are_accepted` (2), `test_mismatching_page_tokens_are_rejected` (4), `test_the_guard_itself_rejects_another_tenants_token`; test_install_pg.py `test_a_non_compiling_overlay_body_is_named` |
| A6 no upgrade path | engineered | fixture-verified | met | ADR-014; `test_apply_refuses_a_pre_am01_installation`; non-compiling-body test |
| B7 writer role, no role created | fixture-verified | fixture-verified | met | policies.py `WRITER_FUNCTION`; test_policies.py no ROLE/GRANT |
| B8 table sets + catalog equality | fixture-verified | fixture-verified | met | `test_the_declared_table_sets_equal_their_catalog_rules` (5/29/2 + 7-child FK closure, no prior engine RLS) |
| B9 statements (plus B17/B18) | fixture-verified | fixture-verified | met (differently: 131 policies, see ADR-014) | test_policies.py counts/text/no-GRANT/role/type/function/trigger |
| B10 apply/dry_run | fixture-verified | fixture-verified | met | test_apply_pg.py apply, dry-run, rollback on verify/statement failure, refusals (autocommit, busy, superuser, probe, writer, already amended, non-isolated, pre-AM-01) |
| B11 verifier (a)–(f), docstring | fixture-verified | fixture-verified | met | `verify_amended_installation`; tamper matrix (14 cases incl. extra/missing/widened/retarget/PUBLIC/unforce/disable/grant/type/function), BYPASSRLS writer, default context, lock held, owner-only; isolation.py docstring |
| B12 no grants | fixture-verified | fixture-verified | met | test_policies.py; verifier composes `verify_isolation` runtime-privilege check |
| B13 behaviour matrix | fixture-verified | fixture-verified | met | test_rls_pg.py (writer with/without context, owner + 8 roles, engine parents and 7 children, scope moves, deletes); `amended_db`/`amended_factory` fixtures |
| B14 ADR + index | engineered | engineered | met | ADR-014, ADR-015, docs/adr/README.md regenerated |
| B15 DEFERRALS | engineered | engineered | met | D-FUND02.1-2, D-FUND03-4 DONE 2026-11-17; D-AMEND01-1/2/3 opened |
| AC1–AC7 | fixture-verified | fixture-verified | met | rows above |
| AC-DISABLED | fixture-verified | fixture-verified | met | `test_only_library_and_migration_entrypoints_are_published`, no GRANT in package |
| AC-LAYERS | actual layers at own gates | fixture-verified | met-engineered(D-AMEND01-1) | runtime/deployment/independent verification owed to HUMAN-H101 |
| Universal AC | agentic | agentic | met at closeout | BUILD_INDEX, LEDGER, PR body, CI read below |
| Out of scope | — | — | respected | no J1/D201 byte change, no grant/role/LOGIN, no writer function/store, F-018 tables untouched |
| Invariants 2, 7, 8 | — | — | respected | canonical bytes change only by AM-01; no owner/BYPASSRLS bypass; layers stated |

## Evidence log

- AM-01 recomputation (uv run python over the packaged file before/after): sha256 6ab3d5b1…→cdffa6b4…, 84755→84757
  bytes, 1123 lines, 313 statements, stmt 59 lines 535–540 8d14ea95…→d3bdeba1…, sequence 97a70b25…→53833553…;
  substring count 1 on line 537. All equal the contract table.
- Fresh-install probe (PG 18.6/PostGIS 3.6.4, digest-pinned image): `install` refused only with "definition
  digest 929cfb4a… is not the pinned storage definition"; after re-pin `verify_installation` complete.
- AM-02 probe: `apply_amendment` on a fresh isolated database first reported only the unpinned policy digest;
  pinned f0f63163…; behaviour tests then exposed the child DELETE gap; added 7 restrictive policies; pinned
  5c9b6931…a9aa (the old pin rejected the new set — the digest check works).
- Independent review (Claude Code subagent, claude-opus-5-5, effort high, fresh context, read-only, own
  container): 0 blocker / 0 major / 3 minor / 3 nit. (1) engine_delivery cross-scope linkage + FK oracle →
  D-AMEND01-3 (operator); (2) unrelated FUND02.1 test removed by mistake → restored; (3) cluster-wide/owner
  default app.tenant_id undetected → verifier check + 3 tests; (4) lock-duration wording → corrected
  (ADR-015); (5) test gaps → non-writer t2 engine writes/deletes and guard-predicate test added; (6) TRUNCATE
  bypasses RLS → constraint recorded for D-AMEND01-2 (ADR-015). Reviewer mutation checks: removing the child
  scope condition, restrictive update scope or child DELETE restriction each fails tests.
- Recheck (same reviewer context, resumed): 4 closed, 1 closed (old ADR-014 sentence corrected by ADR-015),
  1 deferred (D-AMEND01-3) with an incomplete option (a) → completed; new minor: tests committing through
  `conn.transaction()` on an idle connection → fixed (f9e9eda). Final check: closed, no regression.
  Reviewer self-reported usage: ≈223k tokens first pass, ≈241k cumulative after the recheck.
- Local suites: `make lint` clean (ruff, format, mypy strict 43 files); full `pytest` 872 passed at 4f9ffe4
  against the pinned image via ENARGEIA_TEST_PG_DSN (443.9 s).

## Evidence report

- **PR:** https://github.com/SteveVitali/Enargeia/pull/11 (base `stevenvitali/enargeia-v09-fund04`; that
  branch's PR #10 was already merged into main by the operator when this PR opened). Code head cfb5b36.
- **ACs:** AC1–AC7 and AC-DISABLED met at the fixture-verified layer (gap table); AC-LAYERS
  met-engineered(D-AMEND01-1): no container result is runtime evidence (HUMAN-H101 PENDING).
- **AM-01 delta (actual = contract):** file 6ab3d5b1…→cdffa6b4…ad19; 84755→84757 bytes, 1123 lines, 313
  statements; stmt 59 8d14ea95…→d3bdeba1…02fe; sequence 97a70b25…→53833553…571a; storage definition
  56d6d7bc…→929cfb4a…2fec5 (fresh install, equals the planning probe).
- **AM-02 objects:** 131 policies (5×4 J1 + 29×3 platform + 2×(1 tenant + 4 writer) engine parents + 7×(1
  parent-join + 1 restrictive writer DELETE) children) and 18 ALTER TABLE (9 tables × ENABLE/FORCE).
  Contract 109/4 + B17 7/14 + B18 8 = 124/18; the extra 7 restrictive DELETE policies are ADR-014's recorded
  deviation. `AM02_POLICY_DIGEST` 5c9b6931…a9aa.
- **Gap analysis found and closed:** the FOR ALL child policy let the writer delete children of tenantless
  parents (found by the first behaviour run → restrictive DELETE policies); the literal parent-join example
  would allow writer child moves across scopes (→ scope condition); review/recheck findings above.
- **Verification:** make lint clean; make test 886 passed at f9e9eda (harness container, PG 18.6; earlier
  872 at 4f9ffe4); validator tree and history 0 violations; hosted CI pass on #11@cfb5b36.
- **Deviations/deferrals:** ADR-014 (child scope condition; +7 child DELETE restrictions), ADR-015
  (default-context check, lock wording, TRUNCATE grant constraint); D-AMEND01-1/2/3 opened;
  D-FUND02.1-2, D-FUND03-4 closed.
- **Context (estimates, not measured by a tokenizer):** this worker's peak ≈230k tokens (Opus 5.5 1M
  window; above the 119k plan figure, inside the 2–3× calibration); reviewer ≈223k first pass, ≈246k
  cumulative after two rechecks (self-reported subagent usage).
