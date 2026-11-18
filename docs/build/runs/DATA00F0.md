# Run ledger — DATA00F0 Complete schemas for shared immutable data fixtures

- **Spec:** `docs/tickets/113_DATA00F0__complete-schemas-for-shared-immutable-data-fixtures.md` with its two binding "Amended 2026-11-17" notes (root approval of the A/E boundary via the A3 binding; shared registration with DATA00J0; scope correction; 83-case adapter; registry = DATA00J0's in-process `engine.data.data00j0`), and its packet `docs/build/planning/v09/packets/DATA00F0/` (companion.json decoded in full, every one of its 95 dictionary entries used; owning-sections.md; schema.sql (empty); requirements-owner.json (no roots); closure.json/budget.json as provenance)
- **Base:** `stevenvitali/enargeia-v09-data00j0` @ `8b98b3cf3dfabc2727b3ff62072db6d4916a6e3a` (chainTip; PR #13 → main; #3–#12 merged by the operator)
- **Branch:** `stevenvitali/enargeia-v09-data00f0`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-17T07:08:16Z (first clock read; the mandatory reads began a few minutes earlier)
- **Closed:** 2026-11-17T08:15:09Z
- **ci:** pass #14@a1dd019 (check 44044452099) · read at 2026-11-17T08:14:29Z via `ci-boundary.sh --ledger docs/build/LEDGER.md --pr 14 --stack`; hosted CI on the pushed code head a1dd019. Stack: #13 MERGED by the operator at 2026-11-17T07:19:48Z (its head 8b98b3c, this branch's base; pass #13@8b98b3c); #14's base was changed to `main` at 2026-11-17T08:14:05Z by the repo-owner account (not by this worker). The closeout commit is re-read with `--ticket DATA00F0 --stack`. Local results are locally-green only.

## Deferrals read

The full `docs/tickets/DEFERRALS.md` was read first (BM-DEFER-01). Rows this ticket unblocks:

- **D-SEM00F-2** (H): its DATA00F0 leg (schema validity of the 66 artifacts and the 10 + 7 structural negatives through the sole adapter over SEM00F handles) is discharged here and recorded as a dated note on the row. The SEM04E (eligibility in the caller transaction) and SEM05 (integrated ordered journey) legs stay owed, so the row stays OPEN.
- **D-DATA00J0-2** (V): its trigger ("the first ticket that adds a JSON Schema standards engine, for example DATA00F0's composed validator") is met. All three checks were run and verified (meta-schema on all 180 bodies, `$ref` agreement per reference, every `pattern` compiled as ECMA-262; one recorded disagreement, Python `re`'s `$`). The row was opened on 2026-11-17, and check-history refuses a same-day status flip (F-005). It is therefore grown with the verification and left OPEN, marked "ready to flip" for the first boundary dated after 2026-11-17.

Not unblocked: D-SEM00F-1 (P, H102/H103 → PROOF04); D-DATA00J0-1 (journey legs → DATA00J1/J2/J3); the FUND/AMEND runtime and human rows; D-FUND02-2 (no second runtime computes engine-cjson digests here).
**Opened:** none. **Closed (flipped):** none (D-SEM00F-2 leg discharged; D-DATA00J0-2 verified, flip owed to a later-dated boundary).

## Requirements

None owned (requirements-owner.json has no roots; schema.sql is empty). The owned duty comes from the ticket's "C202 static schema producer contribution" and root notes 1–3, plus the companion's `c202_static_validation_boundary`:
- register only the 66 own selections in DATA00J0's registry under their original URI/version/digest;
- consume the 110 shared selections with deep equality (`key_order=False` only for the four F-023 bodies);
- prove a 180-entry closed union with no partial registration;
- build the complete 83-case C202 fixture-schema adapter over SEM00F handles, with no second loader;
- expose the composed registry and validator to DATA00F1/SEM02A.

## Acceptance criteria

(As corrected by root note 3: the copied DATA00F1 text means "the exact schema registrations and closure the later records are validated against".)

1. Exact schema/body/ref/hash production: the 66 own registrations, the 110 consumed, source order/types/nulls preserved, and source hashes plus deep equality compared.
2. Validate actual schema shape. SEM00F retains the C202 corpus, and unavailable imported inputs block conformance; the generic loader fabricates nothing and executes no runtime effect.
3. Reject a changed body/digest, a wrong schema/version/ref, a missing record, a reordered oracle and a substituted scope; current service checks stay with their owners, never a static pass.
4. Preserve historical fixture-scope:1 fields and keep the A2/B2 fields separate; invent no old body. The A/E boundary is approved by root note 1 (A3): register nothing for record150 and validate neither `scope_vector` nor `release_candidate`.
5. C202 adapter: all 83 assignments, exact original structural outcomes, and rejection of missing/changed bodies, schema/version substitution, changed expectations and incomplete coverage; no runtime eligibility.
6. Tests, ticket reread, self-review/gap repair, CI/PR/evidence and build-memory append; source/human/public claims stay gated.

## Plan

1. `sources.py`: the D202 document (`$id`, version 1, committed-bytes SHA-256). The J0 documents are reused as the same objects.
2. `selections.py`: the 176 (document, selector, registrar) entries in companion order, generated from the decoded companion; the 66/110 split; `KEY_ORDER_RELAXED`, the four F-023 bodies.
3. `registry.py`: `f0_registry()` = one `j0_registry().extend("DATA00F0", 66)`; `inventory_problems`, the cross-registrar ordered oracle; `composition_problems`.
4. `validator.py`: a standards JSON Schema 2020-12 engine (jsonschema + referencing, pinned), with ECMA-262 `pattern` via regress. It works offline over projections of registered bodies only, has meta-schema, `$ref`-agreement and pattern evidence methods, and checks instance typing.
5. `assignments.py`, `adapter.py`: the 83 pinned assignments and `run_c202_adapter(fixture)`. The adapter consumes SEM00F handles through a structural protocol and never imports SEM00F.
6. Tests mirror these. Decisive-check removal is verified by mutation runs.

## Test matrix

| AC / case | tests (tests/engine/data/data00f0/) |
|---|---|
| AC1 inventory, split, bodies, identities | test_companion.py (every dictionary entry used; 176 in order; 110/66 per document; inventory oracle; exactly four relaxed bodies; D202 and C202/C201 identities vs planning records; uri bindings/local bases), test_registry.py (180, J0 entries identical, original URI/version/digest, `require` pins) |
| AC2 shape / closure / no fabrication | test_validator.py (meta-schema on all 180; `$ref` agreement incl. decisive identity; only registered bodies reachable; nested selection not projectable), test_registry.py (own 66 alone do not close; dropping a referenced own body leaves nothing registered) |
| AC3 rejections | test_registry.py (re-registering a shared selection, repeated registrar, changed D202 bytes, substituted identity, missing/extra/reordered/changed/relabelled inventory, extra own entry, rebuilt J0); test_validator.py (version/digest/unknown/foreign entry; non-JSON instances) |
| AC4 A/E boundary | test_companion.py (`test_record150_and_old_fixture_content_are_not_registered`; E201/F1 bases unreached) |
| AC5 adapter | test_adapter.py (all 83 at expected outcomes; each negative at its documented location; 66 SEM00F assignments validated; realm/authority/source refusals; missing/unassigned/non-list/no-instance/absent cases; changed body, forged consistent body, changed fixture expectation, changed pinned expectation, schema substitution, missing schema, record changes, outcome mismatch, reordered/repeated/incomplete assignments) |
| AC6 / interface | test_consumers.py (no SEM00F/DB/network/file reads in the package; one shared registry and validator; qualification); AGENTS.md consumer note |

## Progress

- 2026-11-17T07:08Z: branch forked from 8b98b3c; reads done. These were AGENTS, SETUP, worker-context, the ACTIVE_WORK selections (Bounded recovery … Additional exact source stops) and EXECUTION_PROTOCOL §2 (no source act in this ticket), full DEFERRALS, the manifest global sections, own row, Spec amendments, Decomposition decisions and Plan extensions, the LEDGER head through OPEN FINDINGS and the last three PHASE LOG entries, the ticket, the packet (decoded), ADR-016/017/018, and the data00j0/sem00f code.
- Baseline (8b98b3c): targeted `pytest -m "not pg" tests/engine/data tests/engine/semantics` 280 passed.
- Prototype: the composed registry is 180 entries with a closed closure; all 83 cases reach their expected outcomes on the first run with jsonschema + ECMA patterns.
- 31b1098: implementation plus tests. The author's mutation run killed 21 of 25 decisive-check mutants (1 mutant string not found). The 4 survivors were closed by new tests or by removing a redundant check, and re-run: all killed.
- Independent review round 1 on 31b1098, then corrections in 5ed4969 (ADR-020).

## Gap table

Re-read the whole ticket (both amendments) and the companion's `c202_static_validation_boundary`, `c202_fixture_schema_adapter` and `old_generation_scope_boundary` at gap closure.

| item | required layer | achieved layer | status | evidence | note |
|---|---|---|---|---|---|
| AC1 exact registrations (66 own, 110 consumed), order/types/nulls, hashes + deep equality | fixture | fixture-verified | met | test_companion.py, test_registry.py; `inventory_problems` | registers through J0 `extend`; no `Selection.expecting` at registration (bytes pinned; equality proven in tests) |
| AC2 schema shape; no fabrication; unavailable inputs block | fixture | fixture-verified | met | test_validator.py (meta-schema 180/180, ref agreement, projection-only), test_registry.py (closure refusals) | |
| AC3 rejections (changed body/digest, wrong schema/version/ref, missing record, reordered oracle, substituted scope) | fixture | fixture-verified | met | test_registry.py, test_validator.py, test_adapter.py | "substituted scope" = non-synthetic realm/authority refusal and registered-only projections |
| AC4 A/E boundary per root note 1 | fixture | fixture-verified | met | test_companion.py `test_record150_and_old_fixture_content_are_not_registered`, uri-binding/local-base test | wrapper preservation DATA00F1, adapter negatives DATA03B, E closure DATA06D (not owned) |
| AC5 / D-SEM00F-2 DATA00F0 leg: 83-case adapter | fixture | fixture-verified (static structural) | met; SEM04E/SEM05 legs remain OPEN on D-SEM00F-2 | test_adapter.py | 66+10+7 agrees with the source; prose "6/7/10" superseded by the list |
| Interface for DATA00F1/SEM02A | engineered | fixture-verified | met | `engine.data.data00f0` exports; test_consumers.py; AGENTS.md note | |
| D-DATA00J0-2 standards engine | fixture | fixture-verified | met (flip owed to a later-dated boundary, F-005) | `meta_schema_problems`, `ref_agreement_problems`, ECMA pattern test | |
| AC6 tests, reread, review, CI/PR/evidence, build memory | engineered | engineered | met at closeout | this ledger, PR body, ADR-019/020, DEFERRALS notes, BUILD_INDEX/LEDGER | |
| Scope: no DB objects (F-013 n/a), no second registry/codec/digest/loader, no SEM00F import, no runtime claim | — | — | met | library only; FUND02 fixture codec reused for row digests; SEM00F closure test passes | |
| Out of scope (source acquisition, held data, paid calls, deployment, publication, merge) | — | — | not done | none performed | |

Gaps found after first implementation and closed: the planning "68 refs" count had no counting rule (test asserts the invariant instead); 4 author-mutation survivors (projection guard, own-entry oracle, J0 identity, an unreachable whole-document check, which was removed); review findings below.

## Independent review

- **Reviewer:** one separate fresh-context subagent, Claude Code, Claude Opus 5.5 (`claude-opus-5-5`). The dispatch requested effort high; the reviewer reported its session was configured at **low** reasoning effort for both passes (recorded as reported). Read-only in this worktree; mutation work in a scratch copy. Given the contract (ticket + notes, packet, DEFERRALS rows, findings F-021..F-023, landed code/ADRs) and the diff, not the author's conclusions.
- **Round 1 (31b1098): PASS-WITH-FIXES — 0 blocker, 1 major, 5 minor, 3 nit; 43 mutants, 6 non-equivalent survivors.**
  - 1 (major): a fixture object whose exact and stdlib views were both rewritten passed. **Fixed:** pinned per-case row digests under the declared C202 fixture codec (ADR-020 §1).
  - 2: `projected()` exposed live schema nodes of the shared validator. **Fixed:** private.
  - 3: survivors M05, M11, M27, M40, M41, M43. **Fixed:** tests for each.
  - 4: assignment order unchecked. **Fixed:** order check.
  - 5: `referencing` undeclared. **Fixed:** declared.
  - 6: build memory not yet written. **Closed at closeout.**
  - 7–9 (nits): dependency ages, URN-base limitation, `selector`→`fragment`, `schema_path` doc. **Fixed** (ADR-020).
- **Recheck (5ed4969): PASS.** All findings 1–5, 7–9 closed (forged probe now fails; 83/83 digests recomputed independently); 10 of 11 mutants killed. New nit N2: the unencodable-row fallback was untested and a non-JSON body raised instead of being reported. **Fixed** in 1ca3c72 (reported as `body`; test added; the author neutered the fallback and the test failed).
- **Reviewer context (self-reported):** about 95k tokens round 1, about 130k peak cumulative; harness usage ≈208k subagent tokens.

## Evidence log

- Baseline (8b98b3c): `uv run pytest -q -m "not pg" tests/engine/data tests/engine/semantics` gave 280 passed.
- Prototype before the library: `j0_registry().extend("DATA00F0", 66, key_order=False)` produced 180 entries and `closure_problems() == []`. A jsonschema 2020-12 run with ECMA `pattern` over the projections gave all 83 cases equal to `expected_valid`. The 7 negatives fail at `/knowledge_commit`, `/environment`, `/accepted_batch`, `/semantic_activation_claim`, `''` (required `parent_packet_ref`), `/review_state` and `/auto_fetch_authority`.
- `make test`:
  - 1268 passed in 483.95s on 31b1098;
  - 1277 passed on 5ed4969 (that run overlapped one test-only edit);
  - **1278 passed in 444.65s on 1ca3c72**, the code head pushed.
  - Each run used PostgreSQL 18.6 (postgis/postgis:18-3.6). Afterwards no `enargeia-test`-labelled container remained. The two testcontainers-labelled postgis containers belong to another project and were left untouched.
- `make lint` on 1ca3c72: ruff, format and mypy strict all clean, 62 source files.
- Targeted: `uv run pytest -q tests/engine/data/data00f0` gave 111 passed.
- Author mutation runs:
  - 25 mutants on 31b1098: 21 killed, 1 not applied (string mismatch; verified separately as killed), 4 survived. The 4 survivors were closed and re-run: 3 killed, 1 removed as unreachable.
  - 6 mutants on the review fixes: all killed.
  - The N2 fallback mutant: killed.
  - Every run restored the source; `git status` stayed clean.
- Independent counts (author): 176 = 110 + 66; 180 entries; 83 = 66 + 7 + 10; 25 adapter schema targets (20 J0, 5 F0); 10 patterns; 0 meta-schema problems; 0 `$ref` disagreements over all references; the 4 F-023 bodies.
- Validators on a1dd019: `check-build-memory.sh .` 0 violations; `--range 8b98b3cf..HEAD` 0 violations (3 record dates, 398 changed protected lines judged). Re-run on the closeout below.
- CI: pass #14@a1dd019 (check 44044452099), read 2026-11-17T08:14:29Z.

## Evidence report

1. **PR:** https://github.com/SteveVitali/Enargeia/pull/14 (opened against `stevenvitali/enargeia-v09-data00j0`, stacked on #13; base since changed to `main` by the repo owner after #13 merged). Heads: code a1dd019; closeout commit follows.
2. **AC table:** the gap table above. Every AC is met at the fixture-verified static layer. The SEM04E/SEM05 legs of D-SEM00F-2 and every runtime, source and human leg stay owed (D-SEM00F-1, D-DATA00J0-1).
3. **Gap-analysis summary:**
   - The planning "68" count had no counting rule, so the test asserts an invariant instead.
   - 4 author-mutation survivors were closed.
   - The reviewer's major finding (a forged fixture passed) was closed with pinned row digests.
   - Live projections were made private; order checking was added; `referencing` was declared; untested branches were covered.
4. **Verification:** the evidence log above. Nothing was skipped. There is no runtime, staging or live surface: this is a library, and live verification is n/a.
5. **Deviations:**
   - New pinned dependencies (ADR-019/020).
   - `format` is annotation-only, and `patternProperties` is refused by design (ADR-019).
   - Registration does not pass companion bodies to `Selection.expecting`. Equality is proven against the companion in tests, and the registered bytes are SHA-256 pinned.
6. **CI:** the `ci:` field in the header.

**Interface (DATA00F1/SEM02A):** `engine.data.data00f0` — `f0_registry()`, `f0_validator().validate(instance, uri[, fragment], version=, digest=)`, `SchemaValidator`, `ValidationResult`/`ValidationIssue`, `run_c202_adapter(fixture)`, `C202_ASSIGNMENTS`, `inventory_problems`, `composition_problems`.

**Context (honest estimates):**
- Author peak: about 200k tokens. That covers the mandatory reads, the decoded packet summaries, the J0/SEM00F code, the implementation, the tests, two review handbacks and the closeout.
- Reviewer: self-reported about 130k peak; the harness counted ≈208k subagent tokens.
- Both exceed the ≈107k plan estimate. As with earlier Opus runs, that estimate does not fit a 256k Devin worker without a split.

## Repair — 2026-11-17 replacement-review findings 1–5

- **Why:** the in-ticket independent review ran at low effort, although high was requested.
  The coordinator replaced it with its own review of PR #14 at 07dea78. That review was a
  Claude Code subagent on Claude Opus 5.5; effort high was requested, and the subagent
  self-reported low. It found 2 minor issues and 3 nits.
- **Worker:** a fresh repair subagent (Claude Code, Claude Opus 5.5), working on the same
  branch and PR. Started 2026-11-17T08:40Z (approx.); repair code commit af8815f.
- **Decision record:** ADR-021, which amends ADR-019/020. Those two ADRs are unchanged.
- **Findings, fixes and tests:**
  1. (minor) `AdapterReport.passed` counted 83 outcomes but did not check that they were the
     pinned `C202_ASSIGNMENTS`.
     - Failures: a forged `/schema_instance_checks/5` (both SEM00F views rewritten) plus an
       assignment carrying the recomputed `row_sha256` gave `passed=True`. A dropped row plus
       its assignment gave `passed=False` with no problems.
     - **Fix:** `passed` requires `tuple(o.assignment …) == C202_ASSIGNMENTS`. The adapter emits a
       `coverage` problem for each pinned case not evaluated and for each unpinned assignment.
     - **Tests:** `test_a_forged_body_with_a_recomputed_assignment_digest_does_not_pass`,
       `test_a_dropped_row_and_assignment_is_reported` and
       `test_a_report_built_from_other_assignments_does_not_pass`. All three fail against the
       unfixed adapter.
     - `test_a_changed_pinned_expectation_is_reported` now also asserts the two new `coverage`
       problems; its per-case `metadata`/`outcome` counts are unchanged.
  2. (minor) The `schema_path` docstring claimed the path starts with `/$ref`; jsonschema omits
     `$ref` steps.
     - **Fix:** `ValidationIssue.entry_uri` and `keyword_location` give the absolute keyword
       location in the registered entry. They are found by projection object identity, and
       nested alternatives are located the same way. The `schema_path` docstring is corrected.
     - Limitation: an error from a boolean `false` subschema has no location. No registered
       body holds one where the engine descends; all 174 boolean subschemas are
       `additionalProperties: false`.
     - **Tests:** `test_an_issue_locates_its_keyword_in_the_registered_entry_across_refs` covers
       SEAM-BATCH-NEG: its `schema_path` does not resolve in its own body, and its location is
       `C201#/$defs/NativeAcceptedBatchRef/type`. The same test checks every issue of every
       negative against the original bytes.
       `test_issue_locations_cover_alternatives_and_a_false_subschema_is_unlocated` covers
       nested alternatives and the documented limitation.
  3. (nit) The documents and closure terms of `composition_problems` survived mutation.
     - **Tests:** `test_composition_problems_detect_documents_other_than_the_five` and
       `test_composition_problems_detect_an_open_closure`. Each builds a registry directly
       through DATA00J0's private constructor token, bypassing `extend`.
  4. (nit) The subschema walker skipped `contentSchema`.
     - **Fix:** `contentSchema` is now walked.
     - **Tests:** `test_a_pattern_under_content_schema_is_checked` (a `patternProperties` and a
       non-ECMA `pattern` are each refused) and
       `test_pattern_inventory_includes_content_schema_patterns`.
  5. (nit) There was no public FUND02-to-instance converter.
     - **Fix:** `json_instance(value)`, exported from `engine.data.data00f0` and noted in
       AGENTS.md. Integral numbers become `int`; other numbers become `float` only when that is
       exact; out-of-range numbers are refused. Every refusal raises `InstanceError`.
     - **Tests:** `test_json_instance_converts_exact_fund02_values` and
       `test_json_instance_refuses_with_instance_error`, which has 9 cases including `0.1`,
       `2.00000000000000000001`, `1e4096` and `1e-400`.
- **Mutation (self-review):** 16 mutants on the new checks, all killed:
  - finding 1: 4 mutants (`passed` with only the length check, `passed` without the table term,
    and each new `coverage` emission removed);
  - finding 2: 4 mutants (no locator, alternatives left unlocated, keyword dropped from the
    location, only top-level objects indexed);
  - finding 3: 2 mutants (each `composition_problems` term removed);
  - finding 4: 1 mutant (`contentSchema` not walked);
  - finding 5: 5 mutants (inexact float, no exponent guard, no member-name check, wrong error
    type, integral number converted to float).

  The source was restored after each mutant.
- **Verify:**
  - `make lint` is clean (ruff, format, and mypy strict on 62 source files).
  - `make test`: 1299 passed in 352s on PostgreSQL 18.6, nothing skipped. That is 1278 plus 21
    new DATA00F0 tests; `tests/engine/data/data00f0` went from 111 to 132.
  - Caveat on that run: it started before a comment-only docstring edit, and a ~5 s stash
    during the run counted the baseline. CI ran the whole suite on af8815f.
  - Containers: no `enargeia-test` container remained. The containers still present belong to
    other projects and were not touched.
  - No canonical bytes, fixture digests or expected values were changed.
- **ci:** pass #14@af8815f (check 44050120562), read via `ci-boundary.sh --ledger
  docs/build/LEDGER.md --pr 14 --stack`. This build-memory commit is read again after it is
  pushed.

## Dated note — 2026-11-18 (REPAIR01C, E1-02-010 and E1-02-008)

Appended by the REPAIR01C worker (harness devin-cli/claude-opus-5-5/subagent, model and effort unverified, F-025); earlier lines are unchanged.

- **Code heads, verified with git (E1-02-010).** The sections above name two commits as "the code head pushed": `1ca3c72` (tests and lint) and `a1dd019` (CI). They are different kinds of commit:
  - `1ca3c727` is the last commit on this ticket's branch that touches `engine/` or `tests/` (`git log 8b98b3cf..17a70a8 -- engine tests`). It is the code head of the original close.
  - `a1dd019e` changes only `docs/` (run ledger, PR body, DEFERRALS, ADR index). It was the pushed branch head when CI was read, so CI ran on the `1ca3c72` code tree.
  - `17a70a82`, the closeout and the head the E1 audit read, carries the same code tree: `git diff 1ca3c72 17a70a8 -- engine tests` is empty.
  - The post-repair code head is `af8815f0` (ADR-021). The branch's last pushed head is `0cd2d4c5`, docs only, with an empty code diff from `af8815f`. It is in `main`.
  - So the audited code head is `1ca3c72`, as closed at `17a70a8`, and the post-repair code head is `af8815f`.
- **Mutation claim (E1-02-008).** The PR body's line "every non-equivalent mutant is killed" (`docs/build/pr/DATA00F0.md`) is not supported: E1 found 12 non-equivalent decisive-check mutants surviving. REPAIR01C's mutation pass replaces that claim. It covers 42 problem-reporting branches of `adapter.py` (`require_fixture`, `run_c202_adapter`, `evaluate_case`, `AdapterReport.passed`) and `registry.py` (`inventory_problems`, `composition_problems`), plus 8 further checks. After the four survivors got killing tests, all 50 are killed, with no equivalents (`docs/build/runs/REPAIR01C.md`, mutation table; ADR-026).
