# CODEORG03A — engine.codec: canonical JSON, digests, refs, JSON pointer and pinned loading

Spec: docs/tickets/115g_CODEORG03A__engine-codec-package.md (incl. the 2026-11-26T06:27:26Z coordinator admission note)
Base: de745922 (local tip of stevenvitali/enargeia-v09-codeorg03a at dispatch: CODEORG02 ready + CODEORG03A dispatch record)
Branch: codeorg03a-work in /Users/stevenvitali/Enargeia-wt/codeorg03a (coordinator pushes stevenvitali/enargeia-v09-codeorg03a)
Config: implement-spec full preset; committed build memory; offline-only (no runtime surface: a package move, test and documentation change); Phase 5.3 is the scratch-copy control run, the wheel probe and the full-suite runs.
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills at a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-26T09:32:38Z (first clock read of the run; the worktree was created about 25 minutes earlier, file times 09:07Z)
Closed: 2026-11-26T11:17:26Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

Full docs/tickets/DEFERRALS.md read at start. No OPEN row is unblocked by this ticket. D-FUND02-1 (FUND05/ADMIN01), D-FUND02-2 (second runtime) and D-REPAIR01B-3 (REC.2) name the codec by its old path: a dated locator note (no status change) records `engine.codec`. D-CODEORG02-1 lists no codec landing (the codec tests' `test_recheck.py` still imports `test_review_corrections`; reported to the coordinator for CODEORG03B). None opened, none closed.

## Requirements

Deliverables 1–4: (1) `engine/codec/` with `canonical_json`, `digests`, `refs`, `literals`, `producer_codecs`, `conformance` (owner of the D201 contracts pin), new `pinned` (`load_pinned_json`, `PinnedSourceError`) and `json_pointer`; `__all__`, one import path per symbol; (2) `json_pointer` as the union of the copies, every consumer's results and exception types kept, differences as parameters, per-consumer differential; (3) every consumer moved (data00j0, data00f0, data00f1, sem00f, admin01a1, fund04, codec guard, AGENTS dated note), the local copies and the admin `load_source` callers on `engine.codec`; (4) codec tests moved to `tests/engine/codec/` unchanged except imports, new `test_json_pointer.py`.

## Acceptance criteria

AC1 `engine/foundation/fund02/` gone, `engine/codec/` modules present, `landed --ticket CODEORG03A` PASS; AC2 one pointer/typed comparison and one pinned loader in `engine/`, consumer results and exception types unchanged (differential), sole-owner guard and dependency rules pass and fail on seeded copies; AC3 codec vectors, digests and the D201 oracle byte-identical, wheel probe unchanged; AC4 universal phase gate.

## Plan

`git mv` the seven codec modules and data00j0's `pointer.py` into `engine/codec/` (renaming per module-map), adjust only the internal relative imports; write `pinned.py` from `conformance.load_source` and `json_pointer.py` as the union of the three copies with `error`, `key_order`, `unordered`, `sort` parameters; rewire each consumer to package-level imports (removes 30 known internal-import departures), keep data00f1/SEM00F `PointerError` subclasses through `error=`; replace inline unescapes with `unescape`; move the codec tests and rewrite imports mechanically; add the differential suite with a frozen oracle and the pointer/pinned-loader sole-owner scan; then gates, fresh-context review, scratch-copy controls, wheel probe, closeout.

## Test matrix

AC1 → `check_review.py landed`, `test_library_entry_points.py`, `test_ownership.py`. AC2 → `tests/engine/codec/test_json_pointer.py` (per-consumer differentials against the frozen copies, behaviour tests), `tests/architecture/test_codec_sole_owner.py` (scan + seeded copies + former owners with a copy appended), `test_dependency_rules.py`; removal/mutation controls in `reports/CODEORG03A-proof/controls.py`. AC3 → codec suite (`test_vectors.py`, `test_profiles.py`, `test_cjson.py`, ...), byte comparison of the moved modules, wheel probe. AC4 → `make lint`, `make test`, collected-id map, records.

## Progress

- Baseline at de745922 (separate detached worktree /Users/stevenvitali/Enargeia-wt/codeorg03a-base, own .venv): `make lint` exit 0 (inventory, map, live PASS); `make test` exit 2 (one pre-existing browser flake, passes standalone; Evidence log); collected 2650 ids; digests of the moved files in `reports/CODEORG03A-proof/before-sha256.txt`.
- Implementation in the worktree (uncommitted until the gates passed), then a fresh-context review (no major; minors fixed), scratch-copy controls, wheel probe, final gates (Evidence log).

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 codec package, public API | engineered | engineered | met | `engine/codec/{__init__,canonical_json,digests,refs,literals,producer_codecs,conformance,pinned,json_pointer}.py`; `__all__` symbols only (no submodule re-export); consumers import from `engine.codec` |
| D1 pinned loader | engineered | engineered | met | `engine/codec/pinned.py` `load_pinned_json`/`load_pinned_views`/`require_pinned_bytes`/`sha256_problems`, `PinnedSourceError(ValueError)` with the former message; `load_source` removed |
| D2 one pointer, parameters | engineered | engineered | met | `engine/codec/json_pointer.py`: `resolve_pointer(..., error=)`, `value_problems(..., key_order=, sort=)`, `typed_problems(..., unordered=)`, `escape`/`unescape` |
| D2 exception classes kept | engineered | engineered | met | data00j0/data00f0 catch the codec class (the moved module); `data00f1.sources.PointerError`, `sem00f.source.PointerError` subclasses passed as `error=` (`test_each_consumer_keeps_its_pointer_error_class`) |
| D2 per-consumer differential | engineered | engineered | met | `test_json_pointer.py` frozen oracle verbatim at de745922; equal result/type/message on the union of the former suites' cases; one documented message change for non-ASCII digit indices (ADR-075 §5) |
| D3 consumers moved | engineered | engineered | met | data00j0, data00f0, data00f1, sem00f, admin01a1, fund04 import `engine.codec`; codec guard owner `engine.codec`; inline unescapes → `unescape`; AGENTS dated note |
| D4 tests moved, new suite | engineered | engineered | met | `tests/engine/codec/` (13 files, imports only + ADR-075 §9 list); `test_json_pointer.py` |
| AC1 fund02 gone, landed | engineered | engineered | met | `check_review.py landed --ticket CODEORG03A --rev HEAD` → PASS at ee23bd9a (FAIL, 337 problems, at de745922) |
| AC2 sole owner, guards bite | engineered | engineered | met | `sole_owner_violations` scan; controls.json (seeds and removals fail, intact passes) |
| AC3 bytes, vectors, wheel | fixture-verified | fixture-verified | met | `canonical_json.py`, `literals.py` byte-identical to `cjson.py`/`values.py`; D201 contracts/fixtures and C202 digests unchanged; codec vector/profile suites pass; `reports/CODEORG03A-proof/wheel-probe.json` equal to baseline-support.json |
| Collected ids, no lost test | engineered | engineered | met | `reports/CODEORG03A-proof/test-id-map.json`: 2650 → 2695, 0 lost, 323 renamed, 45 new |
| Patch targets intercept | engineered | engineered | met | data00j0 decisive "digest" now patches `engine.codec.pinned.sha256_problems` (control `bypass-pin-seam` fails when the loader stops consulting it); `registry_module.value_problems` and `resolution.verify_fixture_identity` unchanged and passing |
| Editable import identity | engineered | engineered | met | Evidence log |
| Dependency rules / layout (B45 preflight) | engineered | engineered | met | layer table `engine.codec`; only removals of known departures (30 internal imports, 1 ticket name); new code follows architecture.md/conventions; deviations in ADR-075 |
| No alias, identity once | engineered | engineered | met | `git mv` of every module; no module under the old paths; `test_the_former_data00j0_class_is_the_codec_class` |
| CI at pushed head | engineered | — | pending (coordinator) | coordinator pushes and reads `ci-boundary.sh --pr <n> --stack` |
| Out of scope respected | — | — | met | no codec/profile/digest/ref/bound behaviour change; round-named tests not regrouped; no data/semantics/admin package moved |
| Clock, history, deferrals, harness | — | — | met | dates from `date -u`; protected records appended only; DEFERRALS locator note only |

## Evidence log

- Baseline at de745922 (detached worktree `/Users/stevenvitali/Enargeia-wt/codeorg03a-base`, own .venv): `make lint` exit 0 (inventory, map, live PASS); `make test` exit 2: 2650 pytest passed incl. PostgreSQL 18 (Docker, no skips), review self-test 356 passed, node 108 pass / 0 fail, Chromium 30 passed / 1 failed (`shell.spec.ts:134 › same browser account lifecycle`, toContainText under host load); rerun standalone at de745922 → 1 passed (30.8 s): pre-existing load flake, frontend untouched by this ticket.
- Implementation ee23bd9a. `check_review.py landed --ticket CODEORG03A --rev HEAD` → `landed: PASS (0 problems)`; at de745922 → FAIL (337 problems), so the check is not vacuous. `live` PASS.
- Final gates at ee23bd9a (+ uncommitted closeout docs only): `make lint` exit 0 (ruff, format, mypy 88 files, wire check, tsc+eslint, Prettier, review ruff/format/mypy --strict, inventory/map/live PASS); `make test` exit 0: 2695 pytest passed incl. PostgreSQL 18 (no skips), review self-test 356 passed, node 108 pass / 0 fail, Chromium 31 passed; `make test-pg-teardown` exit 0 (container and volume confirmed absent). An earlier full run was aborted and discarded: I had exported `ENARGEIA_WORKBENCH_PORT=8031`, which the workbench settings read, so the admin tests' fixed origin failed; I removed the PostGIS container that killed run left (label `enargeia-test=1`, created 09:53:00Z by it) and reran without the variable.
- Collected ids (`reports/CODEORG03A-proof/test-id-map.json`, script `test_id_map.py`): before 2650, after 2695, lost 0, renamed 323 (`tests/engine/foundation/fund02/` → `tests/engine/codec/`), new 45 (`test_json_pointer.py` 26, `test_pinned.py` 7, `test_codec_sole_owner.py` 12).
- Bytes: `canonical_json.py` and `literals.py` byte-identical to `cjson.py`/`values.py`; `digests.py`, `refs.py`, `producer_codecs.py` differ only in internal import names; `conformance.py` loses `load_source`. D201-contracts 716a8564…, D201-fixtures 9b7791cd…, C202 b6b6855f… unchanged (`before-sha256.txt`). No packaged resource moves.
- Scratch-copy controls (`reports/CODEORG03A-proof/controls.json`, script `controls.py`; each copy first on `sys.path`, `engine.__file__` and `tests.support.codec_guard.__file__` recorded inside the copy): seeded pointer copy, seeded pinned loader, seeded codec marker, seeded internal codec import and a stale known entry each fail the intended test; removing the pointer check or the loader check fails 6 / 8 seeded controls; mutating the leading-zero rule, the SEM00F `sort=False` site, the data00f1 `error=` binding and float refusal each fail the differential suite; making the loader bypass `sha256_problems` fails `test_each_check_is_decisive[digest]` (patch target intercepts); intact copy 109 passed. (The committed script renames one comprehension variable for Ruff after the run.)
- Wheel probe (`reports/CODEORG03A-proof/wheel-probe.json`, `probe_support.py`): `uv build --wheel --offline`, `--no-deps` into a fresh /tmp venv, locked deps via `.pth`, `python -I` outside the checkout: all 12 baseline entries equal (codec, core contract 645, storage 2, row security digest, security, isolation, use policy wheel-owned; schema/journey/workbench checkout-only failures as before); `engine.codec` pinned loader, pointer and conformance work; `engine.foundation.fund02` is gone.
- Fresh-context review (read-only subagent, 1862 offline tests run): no major issue; minors fixed — direct `test_pinned.py` added, ADR-075 §2 states the mismatch type is a `ValueError` subclass, AGENTS note says production code (tests may import modules) and the guard docstring lists two more known limits; nits accepted (`from None` leaves `__context__`; one extra hash on a mismatch).
- Original checkout, `UV_PROJECT_ENVIRONMENT` unset: `uv run --frozen python -c "import engine; print(engine.__file__)"` → `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- Observations for the coordinator: PR #39 (CODEORG02) is merged into main (09:00:06Z), so the PR base is main per the contract once reconciled; `tests/engine/codec/test_recheck.py` imports `test_review_corrections` (test-to-test import with no D-CODEORG02-1 landing; CODEORG03B regroups these files).
- ci: pending (coordinator records at push).

## Evidence report

See docs/build/pr/CODEORG03A.md (the PR body is this report).

## Repair round — 2026-11-26T12:31:58Z

Bounded repair after the independent review and the second whole-diff audit of PR #40 at 5ffdc0c9 (no major issue; a 3.9M-record old/new differential showed no byte, digest or code difference). Worktree `/Users/stevenvitali/Enargeia-wt/codeorg03a-fix`, branch `codeorg03a-fix` from `origin/stevenvitali/enargeia-v09-codeorg03a` (5ffdc0c9). Decisions: ADR-076 (ADR-075 is pushed and unchanged). Harness: claude-code/claude-opus-5-5/subagent. Closeout records stay as written, with no new PHASE LOG entry and no CURRENT STATE change. `resolve_pointer`'s index semantics are unchanged (Out of scope; routed as D-CODEORG03A-1).

| item | outcome | evidence |
|---|---|---|
| 1 parse order decisive | `test_a_strict_parse_failure_stays_a_codec_error_and_no_plain_view_is_read` spies on `pinned.json.loads` and requires no plain read on every strict-parse failure, now including `b"not json"`. It also requires the spy to see the plain read of good bytes | fail-before: with the plain read moved between the pin check and the strict parse, the 5ffdc0c9 `test_pinned.py` passes 7/7. The new test fails 5/5 |
| 2 exact bytes | `require_pinned_bytes` refuses anything but `type(data) is bytes` with `TypeError` before any hash. Both views read the one accepted object. ADR-076 §2 corrects ADR-075 §2: at 5ffdc0c9 a `memoryview` made `json.loads` raise `TypeError`, and a `bytes` subclass with its own `decode` produced `plain={'forged': 2}` beside the pinned `exact` (reproduced). Callers are unchanged: every one passes `read_bytes()`/`str.encode()`/`bytes` test data, and data00f1 refuses a non-`bytes` input first (`source-type`). The full suite is unchanged | `test_only_exact_bytes_are_hashed_or_parsed` covers a subclass, `bytearray`, `memoryview` and `str`, with a `hashlib` spy recording no hash. `test_both_views_come_from_the_one_accepted_bytes_object`. Fail-before with the 5ffdc0c9 loader: 4/4 fail. Removing the check: 4/4 fail. Weakening it to `isinstance`: the subclass case fails. The optional single-hash change was not made: a mismatch hashes twice so that the patched seam `sha256_problems` stays decisive (ADR-076 §2) |
| 3 guard | `StringFolder` folds `chr`/`str` of integer literals and of names bound to them. `_parses_json` finds the codec's dotted path and `json.JSONDecoder`. Five seeded shapes and two allowed shapes were added. Typed comparisons, run-time names and a hash and parse split across modules → D-CODEORG03A-3 (landing CODEORG03B) | fail-before with the 5ffdc0c9 guard: 5 new seeds fail. Removing the fold: 2 fail. Removing the dotted parse: 1 fails. Removing the decoder: 2 fail. The real engine tree still passes both scans |
| 4 test names | `test_pointer_resolution_agrees_with_the_sem00f_helper` → `test_the_sem00f_pointer_binding_resolves_as_the_codec_pointer`; `test_value_comparison_agrees_with_the_sem00f_helper` → `test_the_unsorted_value_report_holds_the_sorted_problems`. The section comment names the oracle, and the assertions are unchanged | collected ids 2695 → 2706: 0 lost, 2 renamed (these), 11 new (6 `test_pinned.py`, 5 `test_codec_sole_owner.py`) |
| 5 docs | `probe_support.py` probes `engine.codec` (with a dated docstring note). `test_ownership.py` imports the package as `codec`. AGENTS.md has a dated correction note for the pre-move codec bullet; the bullet is not rewritten. architecture.md's codec "Today" row and change exercise describe the landed layout and keep the `df428f29` locations | wheel probe with the committed probe (`reports/CODEORG03A-proof/wheel-probe-repair.json`): all 13 baseline entries equal. Values are compared after normalizing the venv root, by prefix, because the probe truncates at 110 characters and the temporary directory names differ in length |
| 6 deferrals | appended D-CODEORG03A-1 (pointer index grammar; coordinator-routed REPAIR01A scope note), D-CODEORG03A-2 (fund04 `schemas.py` → CODEORG08, sem00f `journey.py` → CODEORG10A) and D-CODEORG03A-3 (guard limits → CODEORG03B), all OPEN 2026-11-26 | `docs/tickets/DEFERRALS.md` 2026-11-26T12:14:49Z section. The behaviours were confirmed: `'/arr/١'` and `'/arr/１'` resolve to element 1, while `'/arr/²'` and a 5000-digit index raise a bare `ValueError` |

Evidence:

- Controls (`reports/CODEORG03A-proof/repair_controls.py`, `repair-controls.json`, run 2026-11-26 ≈12:20Z): 10 controls, each as expected.
  - Every copy was first on `sys.path`. `engine.__file__` and its realpath were recorded inside each copy (`/tmp/codeorg03a-fix-controls/<name>/engine/__init__.py` → `/private/tmp/...`).
  - The intact copy passed 422 tests.
  - After the run, the committed script splits one `print` line for Ruff.
- `make lint` exit 0 (inventory/map/live PASS).
- `make test` exit 0:
  - 2706 pytest passed, including PostgreSQL 18 (Docker, no skips);
  - review self-test: 356 passed;
  - node: 108 pass, 0 fail;
  - Chromium: 31 passed.
- `check_review.py landed --ticket CODEORG03A --rev HEAD`, `live`, build-memory history mode and editable import identity: see the next entry.
- ci: pending (coordinator records at push).
- Post-commit at bf8fda82 (2026-11-26T12:34:25Z):
  - `check_review.py landed --ticket CODEORG03A --rev HEAD` → PASS (0 problems); `live` → PASS.
  - build-memory history mode `--range origin/stevenvitali/enargeia-v09-codeorg03a..HEAD` → no violations (0 warnings, 644 protected lines judged).
  - Tree mode → no violations (18 pre-existing warnings, F-040).
  - From the original checkout, with `UV_PROJECT_ENVIRONMENT` unset, `import engine` → `/Users/stevenvitali/Enargeia/engine/__init__.py`.

### Coordinator adjustment — 2026-11-26T12:39:59Z: exact bytearray snapshot

- **What changed.** The coordinator asked that consumer behaviour be kept: an exact `bytearray` loaded at 5ffdc0c9. Snapshot rule (ADR-076 §2, edited in place before any push):
  - `require_pinned_bytes` accepts `type(data) is bytes` as is, or `type(data) is bytearray` copied once with `bytes(data)` before the hash.
  - It returns that snapshot, and both views parse it.
  - Subclasses of either, `memoryview` and everything else get a `TypeError` before any hash.
  - This supersedes the "exactly `bytes`" wording of item 2 above; the AGENTS note and PR body are updated to match.
- **New control.** `test_a_bytearray_loads_as_its_bytes_through_one_snapshot`:
  - a `bytearray` gives the same result as the equal `bytes`;
  - the hash, the strict parse and the plain read see one `bytes` object;
  - mutating the array after the call changes no view.
  - The refused set now also has a `bytearray` subclass with a forging `__bytes__`.
- **Controls rerun** against base 5ffdc0c9: 12 of 12 as expected (`repair-controls.json`; intact copy 423 passed). The two new controls fail as intended:
  - `remove-bytearray-snapshot` fails 1;
  - `refuse-bytearray` fails 1.
  - `weaken-to-isinstance` now fails both subclass cases.
- **Tests and lint.**
  - Targeted suites (`tests/engine/codec`, data00j0, data00f1, sem00f, `tests/architecture`): 921 passed.
  - Collected ids: 2707 (0 lost, 2 renamed, 12 new).
  - `make lint` exit 0.
  - The full `make test` above (2706, exit 0) predates this adjustment and was not rerun.
