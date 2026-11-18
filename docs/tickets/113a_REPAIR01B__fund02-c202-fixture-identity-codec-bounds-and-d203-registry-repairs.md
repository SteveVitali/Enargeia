# REPAIR01B — FUND02 C202 fixture identity and codec bounds, and D203 schema registry repairs

- **Sequence:** 113a · **Phase:** engine-v09 · **Kind:** ticket
- **base_branch:** current checkout
- **Depends on:** FUND02, FUND02.1, SEM00F, DATA00J0, DATA00F0. Chain position after DATA00F0 (B27): deliverable 15 re-checks the FUND02 and DATA00J0 consumers landed at the run's base.
- **Run:** `implement-spec spec=docs/tickets/113a_REPAIR01B__fund02-c202-fixture-identity-codec-bounds-and-d203-registry-repairs.md`
- **Gate status:** none for authorized isolated engineered/fixture work. Authority: the operator's repair approval quoted in the manifest `## Plan extensions` entry for this insert, which the coordinator records in `docs/build/LEDGER.md` GATE DECISIONS; the coordinator adds the B-number here as a dated amendment once it is recorded. Actual runtime evidence keeps its scheduled gates.
- **Live stage:** offline-only
- **Production mutations:** none
- **Size budget:** fresh256k complete run; target89600, reviewed exception screen115200. Plan-method estimate 117,859 (just above the 115,200 screen, below 128,000; see `## Context admission`; profile `docs/build/planning/v09/context-profiles/REPAIR01B.json`). About 600 changed lines, mostly tests. Actual preflight governs, not the changed-line count.

> Run-time insert (decompose-spec mode=extend, scoped), Round 1, 2026-11-17. It repairs the confirmed findings of the E1 evaluation in the landed FUND02 code (unit E1-04) and DATA00J0 code (unit E1-07). The E1 records were reverted from `main` by operator B23 and are kept on branch `stevenvitali/enargeia-v09-eval-e1` (commit `090d283`, `docs/build/reports/audits/2026-11-17_E1.*`); this contract restates every finding it repairs. See the manifest `## Plan extensions` and `## Decomposition decisions`. REPAIR01A (117a) repairs FUND04; REPAIR01C (113b) repairs DATA00F0.

> Amended 2026-11-17 (coordinator, 2026-11-17T23:58:43Z): re-placed from row 117b to row 113a, after DATA00F0 and before DATA00F1, on operator decision B27 (LEDGER GATE DECISIONS); the insert's own authority is B25. File renamed from `117b_…` to `113a_…`; the `Depends on` line's chain-position sentence was rewritten for the new position (it had listed rows 114–117a as landed consumers); no other contract text changed. Consequences: it forks from the current chain tip (`main`, where DATA00F0 has landed); rows 114–117a have NOT landed at its run, so deliverable 15's consumer re-check covers the rows actually landed at its base (SEM00F, FUND04, DATA00J0, DATA00F0 and their tests), and DATA00F1, ADMIN01A, ADMIN01B, FUND06 and REPAIR01A later build on the repaired interface instead of being re-checked here. Line numbers in `## Load` are as of `c1918b3`; re-confirm on the run's base. REPAIR01C (now 113b) follows it; REPAIR01A stays at 117a.

## Goal
- FUND02's fixture-identity check verifies the real C202 artifacts under their declared logical subject.
- The codec is closed and stack-independent at its bounds, and the sole-owner guard detects a second codec.
- DATA00J0's registry refuses a mislabelled document root, a `$ref` that does not land on a schema and an ambiguous file `$ref` into a nested-root document, and it is built once under concurrency.
- The records stop overstating what they verify.

The major finding (E1-04-001) gets a regression test that fails on the pre-repair tree and passes after. Canonical bytes, packets, the C201/C202/D201/F2 companions, every registered body and every pinned digest stay unchanged.

## Load (read these — do not re-read others)
Line numbers are as of `main` `c1918b3`; re-confirm at build time, because only rows landed at the run's base precede it.
- Authority:
  - the manifest `## Plan extensions` entry for this insert, and LEDGER GATE DECISIONS B23;
  - DEFERRALS rows D-FUND02-1, D-FUND02-2, D-SEM00F-2, D-DATA00J0-1, D-DATA00J0-2, D-REPAIR01B-1 and D-REPAIR01B-2.

  The contract restates every finding. Only if a scenario is ambiguous, and within the code-read reserve, consult the `E1-04-*` and `E1-07-*` rows of the findings dataset on the E1 branch: `git show 090d283:docs/build/reports/audits/2026-11-17_E1.findings.jsonl | grep …`.
- Spec: `docs/design/engine-phase2/C202-contracts.json` `/x_digest_contract` (`logical_subject`, `fixture_codec`). The D201 §4.2 codec bounds as ADR-007 cites them.
- ADRs: the Decision sections of ADR-007, ADR-017 and ADR-018.
- FUND02:
  - `engine/foundation/fund02/producers.py` and `cjson.py` (full);
  - `refs.py` 94–106 (`_string`, `_id`), 154–180 (`NativeRef`, `PortNativeRef`) and 200–266;
  - `profiles.py` 240–254 (`logical_artifact_subject`);
  - `tests/engine/foundation/fund02/test_producers.py` and `test_ownership.py` (full);
  - `test_cjson.py` lines 1–60, for style.
- Consumer seams: `engine/semantics/sem00f/journey.py` 296–325 (it strips `/artifact/digest` before calling `verify_fixture_identity`) and `engine/semantics/sem00f/source.py` 136–200 (`typed_value_problems`, `resolve_pointer`) (pointer helpers, for the differential test).
- DATA00J0:
  - `engine/data/data00j0/sources.py` 120–165;
  - `registry.py` 60–125, 255–310 and 308–451 (`extend`, `selection_problems`, `register`, `j0_registry`);
  - `pointer.py` (full);
  - `engine/data/data00f0/validator.py` 263–292 and 375–379 (the standards projection deliverable 8 cites);
  - `tests/engine/data/data00j0/test_consumers.py` and `conftest.py` (full).
- The headers of `docs/build/runs/FUND02.md` and `DATA00J0.md`, for the dated notes.
- Re-read this complete ticket at implement-spec 4.1.

## In scope — deliverables
**Step 0:** re-confirm on the run's base that each finding below still reproduces. A finding that no longer reproduces is recorded in the run ledger with the commit that closed it, and its test is still added. Each regression test is first run on the pre-repair code, where it must fail, and the run ledger records the test id and that failure. Tests of existing checks (items 5, 10 and 12) are characterization or decisiveness tests: they carry no fail-before requirement and are proven by removing the check they cover. New tests go in new files, `tests/engine/foundation/fund02/test_e1_repairs.py` and `tests/engine/data/data00j0/test_e1_repairs.py`. No existing assertion is weakened.

### A. Major finding
1. **`verify_fixture_identity` uses the C202 logical subject** (E1-04-001; claim E1-04-006). C202 `/x_digest_contract/logical_subject` reads: "Entire immutable artifact record excluding only artifact.digest". The new behaviour:
   - When the ref is a `C202ArtifactRef` and the body carries an `artifact` object:
     - the subject is the body minus only `/artifact/digest`, the same shape as `logical_artifact_subject`;
     - the body's `artifact` `id`, `version`, `kind` and `schema_version` must equal the ref's;
     - its own `digest`, when present, must equal `ref.digest`.
   - A body without an `artifact` member (C202 registry-envelope bodies) and every D201 `VersionRef` keep today's whole-body subject.
   - It is still the fixture codec only, never production evidence.

   Tests:
   - (a) Every record of `/x_review_journey/artifacts` in `C202-contracts.json` (66) verifies against the `C202ArtifactRef` built from its own envelope, where today none does. An independent walker in the test finds every record in the file that carries a 64-hex `/artifact/digest`; the audit counted 71. The 5 others are refused, and the test names them: `/schema_instance_checks/{2,3,7,8}/instance`, which carry the all-zero `synthetic_fixture` digest, and `/x_review_correction_instances/6/instance` (an ActivationBinding). The run ledger records why each is refused. A designed-valid schema instance carrying the all-zero `synthetic_fixture` digest is a placeholder, not a stop (`/schema_instance_checks/2` and `/3`, SEAM-VIEW-POS and SEAM-PROFILE-POS, are `expected_valid: true` placeholders). Stop and report to the coordinator, as a possible canonical issue, only if one of the 5 carries a real 64-hex digest and is not a designed negative.
   - (b) Changing any non-digest field, the own digest, or the `kind`, `id`, `version` or `schema_version` is rejected.
   - (c) The tautological `test_fixture_identity_accepts_a_c202_artifact_ref` is replaced by a decisive test.
   - (d) SEM00F's journey, which pre-strips the digest, and the 21 accepted D201 fixture identities still verify.

   SEM00F is not edited.

### B. FUND02 minor findings
2. **Canonicalization is closed at the 4096-character token bound** (E1-04-002). Wherever `canonicalize(x)` succeeds, `canonicalize(canonicalize(x)) == canonicalize(x)`. `encode` refuses (`reject_numeric_token_limit`) any number whose canonical token would exceed `MAX_NUMERIC_TOKEN`. The parse bound stays exactly 4096 characters: D201 §4.2 (`08_data_platform.md` line 134) says parse rejects "numeric tokens longer than 4096 characters", and a canonical token can reach 4,102 characters, so admitting every canonical token at parse would contradict canonical text. Raising the parse bound needs a canonical change and goes to the operator. The ADR records this.
   - No D201 vector, corpus case or accepted fixture changes.
   - (Phase-4 review, 2026-11-18: D201 §4.2 fixes the parse bound, so the `encode` refusal above is the repair. Any other conflict with D201 §4.2 is a stop for the operator.)
   - Test: the audit token (`"1" + "0"*4094 + "1"`), plus a sweep of 4094–4096-character tokens with leading and trailing zeros, exponents and signs.
3. **One stack-independent nesting bound** (E1-04-003). `parse` and `encode`, and so `digest`, enforce one declared maximum depth, recorded in the ADR and at least the nesting depth of every committed document a landed consumer parses through `cjson.parse` (the deepest committed design JSON measured at review is 19; the ADR records the measurement), independent of the caller's stack.
   - `encode` is iterative or checks the depth before recursing. A value at the bound parses, encodes and digests when called from at least 450 frames deep, the tested caller depth from the audit's probe.
   - Bound+1 is refused with `reject_nesting_depth` by both.
   - No `RecursionError` escapes, and none is mapped from interpreter depth.
   - The ADR states that the bound is an implementation limit not stated in D201 §4.2. A dated note on D-FUND02-2 adds it to that row's cross-runtime corpus.
4. **The sole-owner guard detects second codecs** (E1-04-004; claim E1-04-007). Replace the substring heuristic in `test_ownership.py` with an AST-based check over every module under `engine/` outside `engine/foundation/fund02`. It flags:
   - string or bytes literals, including concatenations, that form a registered domain prefix `enargeia/<profile>`;
   - a module that both imports `hashlib` and calls `json.dumps` with `sort_keys=True`, under any import alias. The rule has an explicit reviewed allowlist, recorded with reasons in the ADR, and any new entry needs an ADR. Its two entries at `c1918b3` are `engine/foundation/amend01/installer.py` `policy_digest`, an installation-evidence digest over the policy manifest that backs the pinned `AM02_POLICY_DIGEST` and is not an engine digest profile, and `engine/foundation/fund01_2/installer.py`, where `MIGRATION_LOCK_KEY` (an advisory-lock key hash) and `InstallationEvidence.to_json` (an unhashed rendering) share a module; neither is a JSON digest. Neither is changed, and no digest is re-pinned;
   - a registered profile id used without importing `engine.foundation.fund02`;
   - a string literal containing `engine-cjson` or `x-digest-profiles`, today's markers. The existing three offender shapes, including `CODEC = "engine-cjson/1"`, stay flagged.

   The check's own test includes at least three shapes that evade today's heuristic (split prefix, aliased imports, profile id through a variable) and passes on the current consumers.
5. **Untested guards** (E1-04-005). A `C201Ref` id at its maximum length is accepted and one character longer is refused (`refs.py` `_id`). `verify_native_handle` refuses a `PortNativeRef` or another ref type (the `type(ref) is not NativeRef` guard) and refuses a wrong kind. To isolate the type guard, that test uses `PortNativeRef("D201.SourceRecordHandleV2", <the correct id>)`, built directly; a wrong-kind ref would be refused by the kind check instead.

### C. DATA00J0 minor findings and nits
6. **Exact nested-root identity** (E1-07-001). `register` and `extend` refuse a nested-root document whose URI is not exactly the one J0 declares for that file and root (F2 `docs/design/F2_artifacts/P01_contract.json` `/design_schema` → `urn:enargeia:schema:F2:1.0.0`); the version suffix alone no longer suffices. Test: the audit probe, which re-labels F2 with the F6 URI and with `urn:attacker:anything:1.0.0` through `dataclasses.replace(F2, uri=…)`, is refused. The probe registers only F2's six selections (for example `register("X", [Selection(bad, s) for d, s in J0_SELECTIONS if d is F2])`, adapted to the landed API) and asserts the identity refusal code, not a `closure` problem: with the full selection set, closure already refuses it before the repair. A nested-root document J0 does not declare is refused until an ADR adds it to J0's declared table.
7. **A `$ref` must land on a schema** (E1-07-002). `resolve_ref` and `closure_problems` refuse a target that is not a JSON Schema (object or boolean), such as a string or an array. Test: the audit probe, which adds `{"not": {"$ref": "#/$defs/Digest/type"}}` to C201 `Digest` in re-hashed source bytes, is reported.
8. **No file `$ref` into a nested-root document** (E1-07-003). Today J0 resolves a relative-file fragment against the nested root, and so does DATA00F0's standards projection (`validator.py` 263–292, `_projected` 375–379), which maps F2's `/design_schema` onto top-level `$defs`. RFC 3986 resolves it against the file root. The two cannot both be met without changing DATA00F0's projection, and no committed body uses such a ref. The decision, recorded in the ADR:
   - `resolve_ref` and `closure_problems` refuse any `$ref` whose file part names a nested-root document (F2 `P01_contract.json`), with a problem naming the ambiguity. A body must reach F2 through its URI (`urn:enargeia:schema:F2:1.0.0#…`).
   - DATA00F0's projection is unchanged. With no such ref registered, its `ref_agreement_problems` is unaffected.
   - Same-document `#…` refs keep their current resolution.
   - First prove that no registered body uses a file `$ref` into a nested-root document, so J0 closure and the DATA00F0 ref-agreement test stay green. If one does, stop and route it to the operator, because that would mean canonical bytes.
   - Test: the audit probe, from C202 `ArtifactDescriptor`, in both directions: `../F2_artifacts/P01_contract.json#/design_schema/$defs/VersionRef` and `…#/$defs/VersionRef` are both refused. Before the repair the second resolves.
9. **Import guard** (E1-07-004). J0's no-`sem00f`-import test catches every form the landed SEM00F guard catches, including `import engine.semantics.sem00f as x`, `from engine.semantics import sem00f` and `importlib.import_module("engine.semantics.sem00f")`. Each form gets a synthetic-source test.
10. **Helper drift** (E1-07-005). The duplication is accepted, because J0 production code must not import SEM00F (ADR-017). A differential test asserts that `pointer.resolve_pointer`/`value_problems` and the SEM00F helpers (`source.py` 136–200: `typed_value_problems`, `resolve_pointer`) agree on a shared corpus: escapes `~0`/`~1`, a missing member, array indices, `-`, and non-container steps.
11. **Single construction under concurrency** (the J0 leg of E1-02-003). `j0_registry()` is built exactly once on concurrent first access, guarded by a lock in place of the bare `@cache` (`registry.py` 446–447). REPAIR01C's `f0_registry()` lock relies on it. Test: N threads behind a barrier; one object, and one build. The lock replaces `@cache` and its `cache_clear`, and `j0_registry()` is already built earlier in the pytest session, so the test runs in a fresh subprocess or through a module-private `_reset_for_tests()`, and counts builds through a patched `register`/`extend`.
12. **Public immutability** (E1-07-009). A test shows that the values the public accessors return (`body()`, `lookup_*`, `require`, `resolve_ref(...).target()`) can be mutated without altering the registry; it starts from the audit's `_body` mutation case. The ADR corrects ADR-018's "cannot be altered in-process" to "cannot be altered through its public API".

### D. Records and consumer re-check
13. **ADR (next free number), "E1 repairs for FUND02 and DATA00J0"**, amending ADR-007, ADR-017 and ADR-018. It records:
    - each corrected behaviour and the choices in items 2, 3, 4 (the allowlist) and 8;
    - the corrected ADR-007 claims ("a test enforces" one codec owner; the reproduced C202 fixture identities: 66 of the 71 digest-carrying records verify, and the 5 named in item 1 do not);
    - the corrected ADR-017 SEM02A ownership sentence (E1-07-006). SEM02A owns only an operator registry, so the durable schema-registry successor has no owner; that is D-REPAIR01B-1.

    The worker regenerates `docs/adr/README.md` with `build-memory adr-index`. Landed ADRs are not edited.
14. **Dated notes.**
    - Append one to `docs/build/runs/FUND02.md` correcting the "C202 ArtifactRef fixture identities reproduced" and "m8 fixed" claims (E1-04-006).
    - Append one to `docs/build/runs/DATA00J0.md` correcting the PHASE LOG's "all fixed": n2 and n3 were kept and n5 was routed (E1-07-008). The LEDGER PHASE LOG itself is the coordinator's and is not edited.
15. **Consumer re-check.**
    - Record in the run ledger the importers of `engine.foundation.fund02` (excluding `fund02_1`) and `engine.data.data00j0` at the run's base, found with `rg` over `engine` and `tests`. At `aab665c` these are:
      - SEM00F: `journey.py` (`verify_fixture_identity`), and `source.py`/`registry.py` (`cjson`, refs);
      - FUND04: `cjson`, `NativeRef`;
      - DATA00J0: `cjson`, refs;
      - DATA00F0: `cjson` (including `MAX_NUMERIC_TOKEN`, used by `validator.json_instance`), `fixture_python_json_ascii_sha256`, and `data00j0` as its base registry. If deliverable 2 changes the token bound, `json_instance`'s behaviour at the bound is re-checked and recorded;
      - their tests.

      DATA00F1, ADMIN01A, ADMIN01B, FUND06, REPAIR01A and any other row landed by dispatch time are added.
    - Run the full repository suite, non-PG and PG. Every consumer passes unchanged.
    - A consumer that relied on the old C202 whole-record subject, the stack-dependent depth or the old resolution may be changed only to the repaired interface. Each such change is listed in the ADR.
    - Anything wider is a stop for the coordinator.

## Out of scope
- FUND04 (REPAIR01A) and DATA00F0 (REPAIR01C). SEM00F code.
- D-FUND02-2's cross-runtime leg, D-DATA00J0-1's journey legs and D-SEM00F-2's SEM04E/SEM05 legs.
- A durable schema registry (D-REPAIR01B-1). The REC.2 companion-reorder planning note (D-REPAIR01B-2).
- Any change to canonical bytes, the C201/C202/D201/F2 companions, the packets, a registered body or a pinned original digest. A second codec, registry or loader.
- LEDGER edits, which are the coordinator's.
- If a repair needs canonical text, stop and route it to the operator.

## Acceptance criteria
- [ ] AC1: `verify_fixture_identity` verifies every C202 artifact record carrying `/artifact/digest` against its own envelope ref under the C202 logical subject. Each altered field, envelope member or own digest is refused. D201 identities, registry envelopes and SEM00F's journey still verify, and the regression test fails before the repair. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC2: Canonicalization is idempotent wherever it succeeds at the token bound. One declared nesting bound applies identically in `parse` and `encode` when called from at least 450 frames deep, and no `RecursionError` escapes. Every D201 vector and corpus case is unchanged. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC3: The AST ownership guard flags each evading shape and passes on the current tree with only its reviewed allowlist. The C201Ref length and native-handle type guards are decisive. *(deterministic · layer: engineered)*
- [ ] AC4: J0 refuses a mislabelled nested-root URI and a `$ref` that does not land on a schema. It also refuses a file `$ref` into a nested-root document, with no registered body affected. `j0_registry()` is built once under concurrency. *(deterministic · layer: engineered and fixture-verified)*
- [ ] AC5: The import guard catches every listed form, the helper differential test passes, and public accessors cannot alter the registry. *(deterministic · layer: engineered)*
- [ ] AC6: Records. The new ADR and both run-ledger notes are in place. `git diff` touches nothing under `docs/design/`, `docs/2_canonical_design_spec_*`, `docs/build/planning/v09/packets/` or `engine/semantics/sem00f/`, and changes no pinned original digest. *(deterministic · layer: engineered)*
- [ ] AC7: Consumer re-check. The importer list is recorded and the full suite (non-PG and PG) is green. Any consumer change is limited to deliverable 15's list and appears in the ADR. *(deterministic · layer: fixture-verified)*
- [ ] AC-DISABLED: Only isolated test and library entrypoints exist. No operational surface is added. *(deterministic · layer: fixture-verified)*
- [ ] AC-LAYERS: The repairs are fixture-verified only. No fixture or codec result is reported as production, cross-runtime, source or runtime evidence. D-FUND02-2 and D-DATA00J0-1 stay OPEN. *(agentic · applicable actual layers remain at their own gates)*
- [ ] verification green; every new behaviour has a test that fails if it is removed; requirement ids stamped in the PR; anything not automatically verifiable is a `DEFERRALS.md` row with its compensating control; ADRs written for every deviation and owned decision; `BUILD_INDEX.md` row and `LEDGER.md` advanced; operating clauses met — dates from the clock, PR checks read and recorded, AC layers stated, no living-record pins, protected records only appended, gate words verbatim, harness in the run-ledger header. *(agentic — the universal phase-gate AC)*

## Requirement IDs to satisfy and stamp in the PR

None owned. This insert owns no requirement ID and re-binds none. FUND02 and DATA00J0 own none either, so there is no contribution to cite.

## Cross-cutting invariants
- The manifest's complete Cross-cutting invariants apply, especially 1, 8 and 9: exact identity and hash subject, lossless values and order, and earlier-owner interfaces used as landed. One codec and one registry.

## Operating clauses
- Cited from `docs/tickets/00_MANIFEST.md § Operating rules`; the gap table has one row per clause.

## Operation ownership
None operational.

## Notes
- D-REPAIR01B-1 and D-REPAIR01B-2 (E1-07-007, routed to REC.2) were appended to DEFERRALS when this insert was planned. This ticket does not close them.
- 113a does not flip D-DATA00J0-2; REPAIR01C (113b) re-runs its evidence on the repaired tree and flips it.
- The audit's probe scripts are not in the repository. The scenarios above restate them.
- Ordering (superseded 2026-11-18 by operator B27): this insert runs before DATA00F1 (114), which uses the repaired `verify_fixture_identity` (full record, C202 logical subject) with no workaround of its own. The earlier note that DATA00F1 runs first no longer applies.

## Final ownership and dispatch record
- Sole operation handlers: none. FUND02 stays the sole codec owner and DATA00J0 the sole D203 registrar; this ticket changes their behaviour only as listed.
- Context record: `docs/build/planning/v09/context-profiles/REPAIR01B.json` (run-time insert profile). Preflight actual model, harness, memory and code sizes before dispatch.

## Context admission
- Method: the AMEND01/SEC01 insert method (byte proxy, prose/4.0, code/3.6; tiktoken was unavailable offline): the fixed pool, the listed companions, the ticket ×2, work reserves, a 10% companion reread and an 8% unknown-tokenizer margin. Profile: `docs/build/planning/v09/context-profiles/REPAIR01B.json`.
- **Plan-method total 117,859** at insert time: fixed 54,407 + companions 20,534 + ticket ×2 10,722 + work reserves 28,500 + reread 2,053 + uncertainty 1,643. That is 2,659 tokens above the 115,200 screen and below 128,000, a recorded exception, accepted for the Opus 5.5 (1M) run by operator decision B27 (actual preflight still governs); the split seam is FUND02 (deliverables 1–5) | DATA00J0 (6–12), made by a reviewed scoped extend.
- **Empirical calibration:** landed Opus 5.5 runs peaked at about 2–3× their plan figures. B14 assigns Claude Code / Opus 5.5 (1M).
