# REPAIR01C — DATA00F0 validator and adapter boundary repairs

- **Sequence:** 113b · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** DATA00F0, DATA00J0, SEM00F, FUND04 (deliverable 6 compares FUND04's validator), FUND02, REPAIR01B (its codec-bound, J0-resolution and `j0_registry` lock changes are this ticket's base). Chain position after REPAIR01B (B27): deliverable 8 re-checks the DATA00F0 consumers landed at the run's base.
- **Run:** `implement-spec spec=docs/tickets/113b_REPAIR01C__data00f0-validator-and-adapter-boundary-repairs.md`
- **Gate status:** none for authorized isolated engineered/fixture work. Authority: the operator's repair approval quoted in the manifest `## Plan extensions` entry for this insert, which the coordinator records in `docs/build/LEDGER.md` GATE DECISIONS; the coordinator adds the B-number here as a dated amendment once it is recorded.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200. Plan-method estimate 107,261 (below the 115,200 screen; see `## Context admission`; profile `docs/build/planning/v09/context-profiles/REPAIR01C.json`). About 500 changed lines, mostly tests. Actual preflight governs, not the changed-line count.

> Run-time insert (decompose-spec mode=extend, scoped), Round 1, 2026-11-17. It repairs the confirmed findings of the E1 evaluation in the landed DATA00F0 code (unit E1-02, rounds 1 and 2; all minor or nit). E1 audited `17a70a8`, before the post-audit repair `af8815f` (ADR-021). The E1 records were reverted from `main` by operator B23 and are kept on branch `stevenvitali/enargeia-v09-eval-e1` (commit `090d283`, `docs/build/reports/audits/2026-11-17_E1.*`); this contract restates every finding it repairs. See the manifest `## Plan extensions` and `## Decomposition decisions`. REPAIR01A (117a) repairs FUND04; REPAIR01B (113a) repairs FUND02 and DATA00J0.

> Amended 2026-11-17 (coordinator, 2026-11-17T23:58:43Z): re-placed from row 117c to row 113b, after REPAIR01B (now 113a) and before DATA00F1, on operator decision B27 (LEDGER GATE DECISIONS); the insert's own authority is B25. File renamed from `117c_…` to `113b_…`; the `Depends on` line's chain-position sentence was rewritten for the new position (it had listed DATA00F1 and ADMIN01B as landed consumers); no other contract text changed. Consequences: it forks from REPAIR01B's branch; rows 114–117a have NOT landed at its run, so deliverable 8's consumer re-check covers the DATA00F0 consumers actually landed at its base (none outside DATA00F0's own tests unless REPAIR01B changed one), and DATA00F1 and ADMIN01B later build on the repaired validator and adapter. The `## Load` note "rows 114–117b land first" is superseded: only REPAIR01B lands first. FUND04 (landed) is still the comparison target of deliverable 6; REPAIR01A (117a) runs later.

## Goal
Make the composed fixture-schema validator and the C202 adapter report their boundary inputs instead of crashing, hanging or silently keeping one of two records:
- lone surrogates and cycles are reported;
- concurrent first use builds one registry;
- duplicate, extra and member-reordered forgeries are reported;
- every decisive adapter and registry-composition check has a test that fails when the check is removed.

Its records state exactly what it verifies. Canonical bytes, the companions, every registered body and every pinned original row digest stay unchanged.

## Load (read these — do not re-read others)
Line numbers are as of `main` `c1918b3`; re-confirm at build time, because only rows landed at the run's base, REPAIR01B among them, precede it.
- Authority:
  - the manifest `## Plan extensions` entry for this insert, and LEDGER GATE DECISIONS B23;
  - DEFERRALS rows D-SEM00F-2 and D-DATA00J0-2.

  The contract restates every finding. Only if a scenario is ambiguous, and within the code-read reserve, consult the `E1-02-*` rows of the findings dataset on the E1 branch: `git show 090d283:docs/build/reports/audits/2026-11-17_E1.findings.jsonl | grep '"E1-02-'`.
- ADRs: the Decision and Consequences sections of ADR-019 and ADR-021, and ADR-009 §1 (FUND04's closed record validator).
- Code:
  - `engine/data/data00f0/validator.py` 100–260 and 330–463;
  - `adapter.py` 110–340;
  - `registry.py` (full);
  - `assignments.py` lines 1–60;
  - `engine/foundation/fund04/schemas.py` (the `validate` entry and its `format` handling, about 160–220).
- Tests: `tests/engine/data/data00f0/conftest.py` (full); lines 1–60 of `test_validator.py` and `test_adapter.py`, for style; and the `SEAM-VIEW-NEG` expectation at `test_adapter.py` line 40.
- `AGENTS.md` lines 226–240 (the DATA00F0 paragraph). The header of `docs/build/runs/DATA00F0.md`, for the dated note.
- Re-read this complete ticket at implement-spec 4.1.

## In scope — deliverables
**Step 0:** re-confirm on the run's base that each finding below still reproduces. `af8815f` already fixed E1-02-r2-007 (the `schema_path` docstring, `validator.py` 187–190) and part of E1-02-007 (the `composition_problems` terms are tested). A finding that no longer reproduces is recorded in the run ledger as closed by its commit, and it carries no fail-before requirement; its decisive test is still added where missing. Each other regression test is first run on the pre-repair code, where it must fail (or hang, under its timeout guard), and the run ledger records the test id and that outcome. Tests of existing checks (items 5(a)–(c) and the item 6 differential) are characterization or decisiveness tests: they carry no fail-before requirement and are proven by removing the check they cover. New tests go in `tests/engine/data/data00f0/test_e1_repairs.py`. No existing assertion is weakened.

1. **Lone surrogates** (E1-02-001, E1-02-r2-002). `instance_problems`/`json_instance` refuse any string containing a lone surrogate, as a member name or as a value, as a non-JSON instance before any `pattern` is applied. `UnicodeEncodeError` never escapes `validate`. `run_c202_adapter` reports a surrogate-forged case as a problem instead of aborting. Tests: a surrogate on a `pattern` path and on a non-pattern path; the adapter with one forged body.
2. **Cyclic instances** (E1-02-002, E1-02-r2-005). `instance_problems` reports a self-referencing dict or list, directly or through a longer cycle, and terminates. The test carries a timeout guard. `json_instance` also refuses a cyclic or over-deep value with `InstanceError`; no `RecursionError` escapes.
3. **Single construction under concurrency** (E1-02-003). `f0_registry()` and `f0_validator()` build exactly once on concurrent first access, guarded by a lock in place of the bare `functools.cache`. It relies on REPAIR01B's lock on `j0_registry()`. Test: N threads behind a barrier after the cache is cleared; every result is the same object and the builder is counted once. Because the lock replaces `functools.cache`, the test runs in a fresh subprocess or through a module-private `_reset_for_tests()`.
4. **Duplicate, extra and reordered records** (E1-02-004, E1-02-r2-001). The adapter reports a duplicated record pointer, an artifact record outside the pinned assignments, and a consistent member-reorder forgery of any case body; it no longer keeps the last duplicate (`records = {r.pointer: r …}`), and it does not ignore order.
   - Member order is preserved (cross-cutting invariant 9). The order check uses no serializer, so FUND02 stays the one codec (ADR-007). For each case it pins the ordered sequence of member pointers, in document order, of the case body as FUND02's order-preserving `cjson.parse` reads it from the committed C202 bytes. The pin is stored as that sequence, or as a SHA-256 over the pointers joined by line feeds, and the adapter compares the presented body's sequence with it. It neither calls `json.dumps` nor adds a hash over a JSON serialization.
   - The existing row digests and `C202_ASSIGNMENTS` are unchanged. The order pins are a separate mapping keyed by `case_selector` (for example `C202_MEMBER_ORDER`), not a field of `FixtureSchemaAssignment`, because `AdapterReport.passed` compares `C202_ASSIGNMENTS` by equality.
   - Tests: each forgery is reported, and the 83 original cases still pass.
5. **Decisive tests** (E1-02-005, E1-02-006, E1-02-007, E1-02-008, E1-02-r2-003, E1-02-r2-006):
   - (a) `meta_schema_problems`: a validator over a registry holding one body that is invalid against the 2020-12 meta-schema yields a problem naming it, and the test fails if bodies are not validated. J0's `shape_problems` refused every meta-invalid body the Phase-4 review tried, so the test may build that registry with J0 shape checking (or `_META`) patched out in the test only; the branch is recorded as defence in depth.
   - (b) The construction walker (`_walk_schemas`/`_subschemas`) finds an unsupported keyword and an invalid `pattern` nested several levels deep (in `properties`, `items` and `anyOf`).
   - (c) The `SEAM-VIEW-NEG` case asserts its exact failing `entry_uri` and `keyword_location`, not an empty location.
   - (d) Mutation pass. Every problem-reporting branch is removed one at a time, at least one test must fail for each, and survivors get killing tests. The branches are those in `adapter.py` (`require_fixture`, `run_c202_adapter`, `evaluate_case`, `AdapterReport.passed`) and in `registry.py` (`inventory_problems`, `composition_problems`). The run ledger lists each branch, its mutation and the killing test, with equivalent mutants named with a one-line reason. This closes the unnamed survivors of E1-02-005 and E1-02-007 by construction.
6. **Validator statements** (E1-02-009, E1-02-r2-004, E1-02-r2-007).
   - Correct the `schema_path` docstring, which says it "starts with /$ref". Verify only: `af8815f` already corrected it (`validator.py` 187–189).
   - The `AGENTS.md` sentence "is the only schema validator" becomes "the only fixture-schema validator". It also names FUND04's closed record validator (ADR-009 §1), which asserts F2 `format: date-time` for FUND04's own records, while `f0_validator` treats `format` as an annotation (the 2020-12 default).
   - A differential test covers the F2 definitions registered in both validators, FUND04's vendored `$defs` and J0's F2 entries. Instances pass through `json_instance` for `f0_validator`. It shows that FUND04's validator is never more permissive than `f0_validator`: every instance FUND04 accepts, `f0_validator` accepts. The corpus is: the six shared F2 definitions (`PolicyBinding`, `F1UseEvaluation`, `F1UseScope`, `F1VersionRef`, `F1KnownValue`, `VersionRef`); FUND04's fixture bindings and evaluations from its conftest `World`; and their mutants (missing required member, extra member, wrong type, bad date-time, enum violation). Any instance where the stricter FUND04 rejects and `f0_validator` accepts is recorded, with date-time as the named example.
   - If FUND04 is found more permissive anywhere, stop and route it to the coordinator. REPAIR01C does not edit FUND04.
7. **Records.**
   - **ADR (next free number), "E1 repairs for DATA00F0" (amends ADR-019 and ADR-021).** It records each corrected behaviour, the lock and the order-sensitive pin of item 4. It corrects ADR-019's statements that non-JSON instances are refused and that ECMA semantics apply, which lone-surrogate and cyclic inputs contradicted. The worker regenerates `docs/adr/README.md` with `build-memory adr-index`. Landed ADRs are not edited.
   - **Dated note in `docs/build/runs/DATA00F0.md`.** It names the actual pushed code head, verified with git, instead of the two commits (1ca3c72, a1dd019) the ledger names (E1-02-010). It names both code heads, the audited one and the post-repair `af8815f`. It also corrects the "every non-equivalent mutant is killed" claim (E1-02-008).
   - **D-DATA00J0-2.** Re-run `meta_schema_problems`/`ref_agreement_problems` on the repaired tree (after REPAIR01B and this ticket). Append a dated note qualifying the row's "applies ECMA semantics" sentence (E1-02-009: lone-surrogate and cyclic inputs contradicted it), then flip the row to DONE with that evidence and a date the row does not already contain.
8. **Consumer re-check.**
   - Record in the run ledger the importers of `engine.data.data00f0` at the run's base, found with `rg` over `engine` and `tests`: at `c1918b3` only DATA00F0's own tests; DATA00F1, ADMIN01B and any other row landed by dispatch time are added.
   - Run the full repository suite, non-PG and PG. Every consumer passes unchanged.
   - A consumer that relied on a crash path or on the last-duplicate behaviour may be changed only to the repaired interface. Each such change is listed in the ADR.
   - Anything wider is a stop for the coordinator.

## Out of scope
- FUND04, FUND02 and DATA00J0 code (REPAIR01A, REPAIR01B), SEM00F code, and D-SEM00F-2's SEM04E/SEM05 legs.
- Any change to canonical bytes, the companions, the packets, a registered body, `C202_ASSIGNMENTS` or a pinned original row digest. A second validator, registry or loader; calling `jsonschema` outside the validator.
- LEDGER edits, which are the coordinator's.
- If a repair needs canonical text, stop and route it to the operator.

## Acceptance criteria
- [ ] AC1: Lone surrogates and cycles are reported as non-JSON instances, never as a crash or a hang, through `validate` and through `run_c202_adapter`. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC2: `f0_registry()` and `f0_validator()` are built once under concurrent first access. *(deterministic · layer: engineered)*
- [ ] AC3: Duplicate-pointer, extra-record and member-reorder forgeries are each reported. The 83 original cases pass with unchanged row digests and assignments. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC4: Deliverable 5 (a)–(c) hold, and every listed branch has a recorded mutation killed by a test, with equivalents justified. *(deterministic · layer: engineered)*
- [ ] AC5: The validator statements are corrected and the FUND04-versus-F0 differential test passes, with FUND04 never more permissive. *(deterministic · layer: engineered)*
- [ ] AC6: Records. The new ADR and the run-ledger note are in place. `git diff` touches nothing under `docs/design/`, `docs/2_canonical_design_spec_*`, `docs/build/planning/v09/packets/`, `engine/semantics/sem00f/` or `engine/foundation/`. *(deterministic · layer: engineered)*
- [ ] AC7: Consumer re-check. The importer list is recorded and the full suite (non-PG and PG) is green. Any consumer change is limited to deliverable 8's list and appears in the ADR. *(deterministic · layer: fixture-verified)*
- [ ] AC-DISABLED: Only isolated test and library entrypoints exist. *(deterministic · layer: fixture-verified)*
- [ ] AC-LAYERS: The repairs are structural and fixture-verified only. Schema validity is never runtime rejection, source truth or authorization (D-SEM00F-2 stays as it is). *(agentic · applicable actual layers remain at their own gates)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR

None owned. This insert owns no requirement ID and re-binds none. DATA00F0 owns none either, so there is no contribution to cite.

## Cross-cutting invariants
- The manifest's complete Cross-cutting invariants apply, especially 8 and 9: lossless values and order, and earlier-owner interfaces used as landed. One fixture-schema validator.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Operation ownership
None operational.

## Notes
- The audit's probe scripts for E1-02 are not in the repository. Deliverable 5(d)'s mutation pass replaces the audit's unnamed survivor list.
- Ordering (2026-11-18, operator B27): this insert runs before DATA00F1, which builds on the repaired validator and adapter; deliverable 8 re-checks only rows landed at its base.

## Final ownership and dispatch record
- Sole operation handlers: none. DATA00F0 stays the sole fixture-schema validator and composed registry; this ticket changes their behaviour only as listed.
- Context record: `docs/build/planning/v09/context-profiles/REPAIR01C.json` (run-time insert profile). Preflight actual model, harness, memory and code sizes before dispatch.

## Context admission
- Method: the AMEND01/SEC01 insert method (byte proxy, prose/4.0, code/3.6; tiktoken was unavailable offline). Profile: `docs/build/planning/v09/context-profiles/REPAIR01C.json`.
- **Plan-method total 107,261** at insert time: fixed 54,407 + companions 14,398 + ticket ×2 7,364 + work reserves 28,500 + reread 1,440 + uncertainty 1,152. That is below the 115,200 screen.
- **Empirical calibration:** landed Opus 5.5 runs peaked at about 2–3× their plan figures. B14 assigns Claude Code / Opus 5.5 (1M).
