# Run ledger — SEM00F Exact populated semantic fixture library and validator

- **Spec:** `docs/tickets/111_SEM00F__exact-populated-semantic-fixture-library-and-validator.md` (no dated amendment) and its packet `docs/build/planning/v09/packets/SEM00F/` (contract.factored.json, owner-sections.md, interface-contracts.json, requirements.json, requirements-owner.json)
- **Base:** `stevenvitali/enargeia-v09-amend01` @ `8d9ccb203dff4a76993e57e497a67f4dc1c7535e` (PR #11 → main; #3–#10 merged by the operator)
- **Branch:** `stevenvitali/enargeia-v09-sem00f`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** claude-code/claude-opus-5-5/subagent
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-17T04:51:24Z
- **Closed:** 2026-11-17T05:36:35Z
- **ci:** pass #12@f231a5b (check 44024740029) · stack: #11 MERGED by the operator at 3030675 with pass #11@3030675 (check 44004600562); #12 is the only open stack PR (read 2026-11-17T05:36:00Z/05:36:16Z via ci-boundary.sh --ledger docs/build/LEDGER.md --pr 12 --stack and --pr 11 --no-wait). Hosted CI ran on the pushed code head f231a5b; the closeout commit is re-read with --ticket SEM00F --stack. Local results are locally-green only.

## Deferrals read

The full `docs/tickets/DEFERRALS.md` was read first (BM-DEFER-01). No OPEN row is unblocked by SEM00F:
D-FUND02-1 needs FUND05/ADMIN01; D-FUND02-2 needs a second runtime (this run adds none: the fixture
codec runs only in CPython through FUND02); the P rows under HUMAN-H101..H105 stay PENDING; the
durable-store, writer-grant and delivery rows (D-FUND03-2, D-FUND04-2, D-AMEND01-2/3) belong to their
writer tickets. **Opened:** D-SEM00F-1 (P, HUMAN-H102/H103 → PROOF04) and D-SEM00F-2 (H, DATA00F0 /
SEM04E / SEM05). **Closed:** none.

## Requirements

None owned (ticket: "Contributor only; no additional sole requirement ownership"; requirements.json `[]`).
Deliverables 1–4 of the contract; no operation (deliverable 2: "No new operation").

## Acceptance criteria

AC1, AC2, AC-AUTH and the universal phase-gate AC, as in the contract.

## Plan

1. Source: pin the committed C202 bytes, strict FUND02 parse plus stdlib view with typed agreement, the
   nine packet selections, realm guard (`source.py`).
2. Journey: every check of the original recipe over FUND02's fixture codec and typed refs, collected
   per check unit, plus typed/conservation checks (`journey.py`).
3. Handles: complete-identity registry, schema-source assignments, C201 reconstruction (`registry.py`),
   loader (`__init__.py`).
4. Tests: source refusals, positive + differential recipe oracle, every source mutation readout, a guard
   table of mutations, malformed inputs, registry, closure and owner seams.
5. ADR-016, DEFERRALS, AGENTS consumer note, independent review, closeout.

## Test matrix

| AC | tests (tests/engine/semantics/sem00f/) |
|---|---|
| AC1 load/reconstruct | test_source.py: every declared selection equals the pinned source; handles are copies. test_registry.py: every body resolves by its own identity and equals the source node; C201 NativePreservationProfile `{ref, **body}` complete against C201's property list |
| AC1 recipe + integrity | test_journey.py: positive report == verbatim recipe == source `consistency_check.deep_walk`; guard table (digest subject, nested ref, scope/act/epoch, clock/validity, input/expected state, typed form/value, inline bindings, synthetic claims, remap); collected problems |
| AC2 rejections | test_source.py: corrupted byte, wrong path, wrong source/`$id`, strict-parse refusals (duplicate key, BOM, NaN, lone surrogate), lossy number, every non-synthetic realm (before any read); test_journey.py: the seven source mutation readouts, wrong kind/version/digest/schema_version, unresolved, duplicated and cross-origin ids (recipe blind to the first), missing nodes, malformed nodes never raise; test_registry.py: differing identity fields, forms the journey never uses, registry over a tampered journey |
| AC-AUTH | test_closure.py: library selections == packet s0 selections with equal bodies; E201 s1 selections delegated, not read; interface audit has no unresolved interpreted root; fixture codec is FUND02's declared one; no serializer/hash/digest code in the library; FUND02 ownership guard (fund02/test_ownership.py) passes over the new package; fixture PolicyBindings never seal into a FUND04 Binding; no production module imports the library |

## Progress

- 2026-11-17T04:51:24Z — branch from 8d9ccb2; reads complete (AGENTS, SETUP, worker-context, ACTIVE_WORK and EXECUTION_PROTOCOL selections, full DEFERRALS, manifest global sections and own row, LEDGER head, packet in full via decode, C202 selections, FUND02/FUND04 APIs).
- 9c82908 — library and tests (92 SEM00F tests).
- Full suite 1: 1 failure — FUND02's ownership guard flagged the codec name in a sem00f docstring (the guard working as designed); docstrings reworded.
- Independent review round 1 (below); 2b7b91b closes its findings (136 SEM00F + ownership tests).
- Recheck (round 2) closed or accepted every finding; 7ba8b7b fixes its nits (path labels, exact J01 status) and ADR-016/D-SEM00F-2 record the residuals.

## Gap table

| item | verdict | evidence |
|---|---|---|
| Deliverable 1: producer types/protocol and semantic validation, reusing sole registry/codec | MET (fixture-verified) | FUND02 `verify_fixture_identity`, `fixture_python_json_ascii_sha256`, C202ArtifactRef/C201Ref/PortVersionRef/PortNativeRef; no second path (test_closure.py, fund02 test_ownership.py) |
| Deliverable 2: no new operation | MET | library only; no handler, route or writer; generic dispatch left to ADMIN01 |
| Deliverable 3: exact schema/URN/version/digest handling and complete fixtures | MET (fixture-verified) | `$id` == FUND02 `C202_SCHEMA_ID`; SHA-256 pin; schema-source assignments for all 66 artifacts == interface audit (test_registry.py); schema validation itself is DATA00F0's (D-SEM00F-2) |
| Deliverable 4: compound legs, downstream gates preserved | MET-ENGINEERED(D-SEM00F-1, D-SEM00F-2) | static integrity only; runtime R1 enforcement SEM04E/SEM05, actual proof PROOF04 |
| AC1 | MET (fixture-verified) | test_journey.py positive + differential; test_registry.py; test_source.py |
| AC2 | MET (fixture-verified) | test_source.py, test_journey.py, test_registry.py refusals |
| AC-AUTH | MET (engineered) | test_closure.py |
| Universal phase-gate AC | MET | this ledger, PR body, BUILD_INDEX, LEDGER, DEFERRALS, ADR-016; dates from `date -u`; harness in header |
| Operating rule BM-CLOCK-01 | MET | every new time from `date -u`; fixture times cite the source |
| BM-CI-01 | see ci line | read with ci-boundary.sh at the code head and after closeout |
| BM-STATUS-01 | MET | layers per AC above |
| BM-GATE-05–09 | N/A | no gate answered |
| BM-PROD-01 | MET | no production mutation |
| BM-TEST-01 | MET | the only pinned counts are the immutable adopted source's own recorded readout; tests derive the rest |
| BM-HARNESS-01 | MET | header, commits, PHASE LOG |
| BM-HIST-01 | MET | append-only: DEFERRALS rows and LEDGER entry appended; no landed record rewritten |
| BM-DEFER-01 | MET | read first; two rows opened; none closed |
| BM-DIGEST-01 | MET | evidence report below states layers and remaining duties |
| Read boundary | MET | only the build worktree; nothing under the original checkout |
| Context | see evidence report | estimates below |
| Extension | N/A | no plan extension needed |
| F-013 (new schema objects) | N/A | no database object, type or grant added |

## Independent review

- **Harness/model/effort:** Claude Code fresh-context subagent, Claude Opus 5.5 (`claude-opus-5-5`), effort high; given the contract, packet, sources and the diff, not the author's conclusions; read-only in this worktree.
- **Round 1:** 0 blocker, 4 major, 8 minor, 2 nit. It confirmed the recipe is complete and faithful (2,991-case differential fuzz: no mutation the recipe rejects is accepted by the library; 753 the recipe accepts are rejected). Findings and fixes:
  1. (major) inline policy bindings unchecked → each must equal exactly one registered PolicyBinding body; inference/produced times inside its validity.
  2. (major) empty collections and unbound expected state passed → non-empty proposals/supports/events/sidecars/receipts, emission envelope binds the request, observations/counts/subjects/manifest cross-checked.
  3. (major) C201 subject from the caller; ref forms unrestricted → lookups only in a form the journey uses for that identity (`ref-form`).
  4. (major) malformed input raised → per-unit sections record `malformed-node`/`missing-node`; parametrized tests.
  5. (minor) one missing node aborted a section → per row/triple/record/reference units; test that later rows stay indexed.
  6. (minor) RFC 6901 vs recipe split → dict-only traversal; divergence recorded in ADR-016.
  7. (minor) synthetic framing not asserted → journey evidence class, `integrated_J01`, activation environment, remap capture clock checked.
  8. (minor) missing evaluation id → required non-empty.
  9. (minor) public build over a tampered journey → `build` validates first.
  10. (minor) realm is caller-declared → recorded in ADR-016 with an import-lint compensating test.
  11. (minor) closure tests restated packet claims → E201 selections asserted delegated/unread; FUND04 seam now exercises SEM00F handles.
  12. (minor) missing negatives → added (registered packet/receipt copies, non-null locator_id, row/artifact id, sidecar act, R1-join/model/executable/truth); no-op mutation line removed.
  13. (nit) `ambiguous-ref` never asserted → dedicated test; unreachable-with-pinned-bytes checks kept as defence in depth.
  14. (nit) event path → fixed.
- **Round 2 (recheck of 2b7b91b, same reviewer context):** 12 of 14 closed, #2 closed with a residual (proposal-internal effect fields, event names, request mode, native-subject-binding internals and `budget_ref` not statically cross-checked: beyond the recipe, recorded in ADR-016 and D-SEM00F-2), #10 closed with a nit (substring import scan; a dynamic import evades it — accepted, ADR-016 calls the realm a declared intent), #11 partly closed (two closure tests largely restate FUND04/packet behaviour; accepted as minor, the other closure tests carry AC-AUTH). Fuzz rerun: recipe-rejects-but-library-accepts 0, crashes 0, library-only rejections 753 → 1,131. New: (minor) broad exception catch in check units → kept fail-closed and recorded in ADR-016; (nit) two path labels and the J01 prefix check → fixed in 7ba8b7b; (nit) C202-form lookup allowed for every body → ADR-016 wording corrected (the envelope itself is a C202 ArtifactRef). Verdict: AC1 met, AC2 met, AC-AUTH met at the engineered layer.

## Evidence log

- 2026-11-17T05:02Z make test at 9c82908: 977 passed, 1 failed (FUND02 ownership guard on a sem00f docstring; fixed).
- make test at 7ba8b7b: 1017 passed in 326 s (harness postgis/postgis:18-3.6, PostgreSQL 18.6); `make lint` clean (ruff, format, mypy strict 48 files). Leftover container from a stopped run removed; none left.
- Positive: `validate_journey` → 696 versioned ref occurrences, 129 identities, 66 artifacts, 63 registry records, equal to the verbatim recipe and to the source's `consistency_check.deep_walk`; forms 551 C202 ArtifactRef / 72 C201 Ref / 10 port VersionRef / 63 registry envelopes; 21 native and 50 evidence refs resolve to their exact kinds.
- Hosted CI: pass #12@f231a5b (check 44024740029).
- Validators: check-build-memory.sh tree 0 violations; --range 8d9ccb2..HEAD (closeout head) recorded in the PHASE LOG entry.
- Planning note: the effective index lists C202 effective_file_sha256 6ae3e371…, which is `json.dumps(indent=2, ensure_ascii=False)+LF` of the same value, not the committed bytes; the library pins the committed bytes (original_sha256 b6b6855f…).

## Evidence report

- **PR:** https://github.com/SteveVitali/Enargeia/pull/12 (base `stevenvitali/enargeia-v09-amend01`; its PR #11 was already merged into main by the operator at 3030675; the base head 8d9ccb2 carries coordinator records after that merge). Code head f231a5b.
- **ACs:** AC1 and AC2 met at the fixture-verified layer; AC-AUTH met at the engineered layer; deliverable 4 MET-ENGINEERED(D-SEM00F-1, D-SEM00F-2). No layer above fixture is claimed; HUMAN-H101..H105 stay PENDING.
- **Verification:** make lint clean; make test 1017 passed (PG 18.6); independent review 2 rounds (findings above); hosted CI pass #12@f231a5b; build-memory tree 0 violations.
- **Deviations/decisions:** ADR-016 (location/realm, recipe over FUND02 with collected problems, added checks, form-restricted lookup, dict-only locators); proposed `workbench/meaning/` and `tests/engine/sem00f/` anchors not used.
- **Deferrals:** opened D-SEM00F-1 (P), D-SEM00F-2 (H); closed none.
- **Context (estimates, not tokenizer-measured):** this worker's peak ≈215k tokens (Opus 5.5; above the 89.6k plan target, inside the 2–3× calibration of landed runs); reviewer ≈168k first pass, ≈204k cumulative after the recheck (self-reported subagent usage).
