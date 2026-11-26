# CODEORG07 — engine.security.identity by flow

Spec: docs/tickets/115k_CODEORG07__security-identity-package-by-flow.md (incl. the 2026-11-26T06:27:26Z admission note and the 2026-11-26T20:11:31Z coordinator routing note on the seal scan)
Base: 2e694c76 (local tip of stevenvitali/enargeia-v09-codeorg07 at dispatch: CODEORG06 review/audit recorded, CODEORG07 dispatched)
Branch: codeorg07-work in /Users/stevenvitali/Enargeia-wt/codeorg07 (coordinator pushes stevenvitali/enargeia-v09-codeorg07; PR base stevenvitali/enargeia-v09-codeorg06 while #45 is open)
Config: implement-spec full preset; committed build memory; offline-only (module split, test regrouping, docs). Phase 5.3 is the full PostgreSQL suite, the mounted workbench in Chromium, the scratch-copy controls, the child-process Django probe, the differential identity corpus, the patch-target probe and the wheel probe outside the checkout.
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills at a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-26T20:11:50Z (git reflog: branch codeorg07-work created)
Closed: 2026-11-26T22:26:06Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

Full docs/tickets/DEFERRALS.md read first. No OPEN row is unblocked by this split (D-FUND03-2 and
D-CODEORG01-3 stay ADMIN02's; D-FUND03-1/-3 unchanged). D-CODEORG02-1's security part (conftest
helpers, `test_challenge_transitions` imports, module-map `absent` row) is done here; the row stays
OPEN for CODEORG12B's general scan. Dated locator note appended (2026-11-26T21:11:03Z). No row
opened or closed.

## Requirements

1. `engine/security/identity/` replaces `identity.py`: lazy `__init__` (eight names, PEP 562,
   imports nothing that imports `passwords`), `authority.py` façade, Django-free `store.py` (rows,
   lock, rate windows, record readers, threat model stated once; no flow/passwords/middleware/Django
   import; hashes as values), `signup`, `sessions`, `api_keys`, `account_actions`, `recovery`,
   `email_change`, `generations`, `challenges`; method names, private attribute names and lock
   semantics unchanged; public API and import path unchanged; no alias.
2. A documented read-only inspection seam (store snapshot); remaining patch targets named and shown
   to intercept.
3. Identity tests by flow under `tests/engine/security/identity/` (incl. `test_sessions.py`);
   `test_identity.py` and `test_repair01d_decisions.py` dissolved; redemption interval tested once;
   fault ladders parametrized; `stores`/`MAILBOX`/`PASSWORD` in `identity/support.py`; no test
   module under `tests/engine/security/` imports another test module (module-map `absent` row).
4. Child-process no-Django test imports `engine.security.identity` and its store, with seeded
   controls (eager façade in the root, `passwords` in the store).
5. Coordinator note: the seal scan imports every engine module first, with a seeded control that
   fails (i.e. detects) when the test runs alone.

## Acceptance criteria

- AC1 package exists, identity.py gone, no module mixes rows with wire shaping, public API/path unchanged, store Django-free (child process), `landed` PASS.
- AC2 every identity assertion survives (inventory map); patch targets intercept.
- AC3 full suites pass.
- AC4 verification green; removal-sensitive controls; B45 + ACs stamped; deferrals; ADRs; architecture.md and AGENTS note; records advanced; dates from the clock; CI at pushed head; harness in header.

## Plan

1. Baseline (lint, make test, collected inventory, SHA-256 of the files the ticket replaces, `map`).
2. Split identity.py into mixins over `store.IdentityStore` (bodies copied verbatim), lazy root.
3. Patch sites (workbench tests, browser fixture), test support modules, conftest fixtures only.
4. Regroup tests by moving whole functions (scripted, every function placed once), merge the two
   interval tests, `snapshot` seam, `test_store.py`, single-object scan, Django-free extension,
   retarget the dependency-rule controls.
5. Evidence: id map, assertion inventory, differential corpus, patch-target probe, controls,
   concurrency ×20, wheel probe. 6. Docs, ADR-085, notes. 7. Final verification, closeout.

## Test matrix

| AC | tests |
|---|---|
| AC1 | `check_review.py landed --ticket CODEORG07 --rev HEAD`, `map`, `live`; `tests/architecture/test_django_free_imports.py` (identity root + store, three seeded controls); `tests/engine/security/identity/test_store.py`; `tests/architecture/test_dependency_rules.py` |
| AC2 | `assertion-inventory.json` (708 old conditions mapped, 0 missing); `patch-targets.json`; `differential.json`; the identity suites themselves (fault injection through the named targets) |
| AC3 | full `make test`; collected before/after with `test-id-map.json` (0 lost); concurrency subset ×20 |
| AC4 | `make lint`, `make test-pg-teardown`, `controls.json`, wheel probe, original-checkout probe, build-memory validators |

## Progress

- 2026-11-26T20:30Z baseline green (lint 0; 3122 pytest incl. PG18 tmpfs container, 356 self-test, 108 node, 31 Chromium); collected 3122; `map` PASS; `landed --ticket CODEORG07` FAIL (21) at base.
- f199a376 checkpoint: package, consumers, regrouped tests; `landed` PASS; first full `make test` green (3125, 356, 108, 31).
- dc1ea410: snapshot reads, `test_store.py`, ADR-085, guides, notes, proof artifacts.
- Fresh-context review (subagent, diff + contract only): no behaviour regression; every old function body identical by `ast.dump` except the documented `_hash`/`session_rows`/`__init__` changes; 1 major (the dependency rule skips package targets, so `engine.security.identity` was unguarded) fixed by `INTERNAL_SUBPACKAGES` + two seeded controls + a staleness test (b086c483); minors/nits fixed (ADR-085 §2 durable-store import path, §4 narrower `require_transition` scope; `snapshot` docstring; readable `concurrency.txt`).

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 package by flow | engineered | engineered | met | engine/security/identity/*.py; `landed` PASS; identity.py deleted; every old method body once (differential corpus identical; independent review) |
| D1 lazy root / façade / store | engineered | engineered | met | identity/__init__.py `__getattr__` + `TYPE_CHECKING`; authority.py; store.py imports only `limits`, `tokens`; child-process test + `test_store.py::test_the_store_module_imports_no_flow_and_no_django` |
| D1 threat model once | engineered | engineered | met | store.py module docstring (FOUNDATION-SRC-30) |
| D2 inspection seam + patch targets | engineered | fixture-verified | met | `store.snapshot` (`SNAPSHOT_STORES`); test_store.py (4); `patch-targets.json` all intercepted; sensitivity: signup bypassing `sessions._hash` → not intercepted |
| D3 tests by flow | fixture-verified | fixture-verified | met | tests/engine/security/identity/ (12 test modules + support.py); test_identity.py, test_repair01d_decisions.py gone; interval tested once (5 forms × 12 cases); `absent` row PASS; conftest fixtures only |
| D4 Django-free extension | engineered | engineered | met | DJANGO_FREE_MODULES + 3 parametrized seeds; fail-before-django.txt (base identity loads Django; no store module) |
| D5 seal scan (coordinator note) | engineered | engineered | met | test_single_objects.py `import_engine_modules`; seeded unloaded-module control passes alone; removal control fails |
| AC1 | engineered | engineered | met | `landed` PASS (FAIL 21 at base); rows only in store.py, wire shaping only in signup.py; `engine.security.IdentityAuthority` unchanged (wheel probe `ok: IdentityAuthority`) |
| AC2 | fixture-verified | fixture-verified | met | assertion-inventory.json: 708 conditions, 696 verbatim, 12 manual (merged/parametrized), 0 missing; patch-targets.json; differential.json 5/5 identical |
| AC3 | fixture-verified | fixture-verified | met | 3132 pytest incl. PG18 (0 skipped; 2 load-timing tests rerun, see log), 356, 108, 31 Chromium at dc1ea410 and 30/31 under load at b086c483 (see log); 324 moved ids mapped, 0 lost; concurrency subset 40 tests × 20 runs green |
| AC4 | engineered | engineered | met | lint 0; controls.json 11/11 (intact + 10 mutations); wheel probe equals CODEORG06's; teardown pass; ADR-085; notes; records |
| Out of scope: durable store, rate-limit bounds, behaviour/message/code/timing | — | — | not done (correct) | no new store; RateWindow unchanged; differential traces identical |
| Dependency rules / naming / tests conventions (B45 preflight) | engineered | engineered | met | no ticket id in new paths; tests mirror `identity/`; no test-to-test or conftest import under tests/engine/security; ADR-085 §9 records the package-as-public consequence |
| Operating rules: clock, CI at pushed head, layers, history, deferrals, reporting, context | — | — | met / CI pending | dates from `date -u`; CI read by the coordinator at push; append-only notes |

## Evidence log

- Baseline (2e694c76): lint exit 0; `make test` exit 0: 3122 passed (284 s, PG18 tmpfs container via ENARGEIA_TEST_PG_DSN), 356 self-test, 108 node, 31 Chromium; collected 3122 (`collect-before.txt`); SHA-256 of the replaced module and the touched tests (`before-sha256.txt`; no packaged resource moves); `map` PASS; `landed --ticket CODEORG07` FAIL 21.
- Full runs (PG18.6 tmpfs container, 0 skipped): f199a376 `make test` exit 0 (3125, 356, 108, 31); dc1ea410 `make test` exit 0 (3129, 356, 108, 31); final head b086c483 (`make lint` 0): 3130 passed + 2 failed timing tests (`test_codec_sole_owner.py::test_a_fold_beyond_its_work_budget_fails_closed_and_fast`, `data00f0/test_repair01c_second_audit.py::test_a_deep_invalid_ir_chain_completes_quickly`; host load average 25–30; files unchanged since base; standalone base 2e694c76 also failed once of three, head passed three of three, `timing-rerun` in the scratch log), then the remaining stages run separately: 356 self-test, 108 node, Chromium 30/31 twice (one 5 s navigation wait in a `shell.spec.ts:134` account-lifecycle variant, a different variant each run, under load 27–31; the failing variant passed 3/3 standalone; all 31 passed at dc1ea410, whose identity code is identical). Hosted Linux CI is authoritative for these.
- `make test-pg-teardown` (default harness, DSN unset): pass; container and anonymous volume confirmed absent.
- Collected 3132 = 3122 − 324 old ids + 312 new ids they map to (`test-id-map.json`; the 12 public verify/reset cases of the two interval tests map onto the same merged id) + 22 added (two new seeded Django controls, the seeded seal control, four `test_store` tests, twelve restricted interval combinations, two internal-subpackage controls, one staleness test); 0 lost.
- Assertion inventory (`assertion_inventory.py` → `assertion-inventory.json`): 193 old functions, 708 conditions; 696 verbatim after the mechanical renames, 12 mapped by hand (the merged interval test and the parametrized Django control); 0 missing.
- Differential corpus (`identity_corpus.py` → `differential.json`): 5 seeds × (60 scripted journeys ≈ 1,190 calls + 4,000 random calls over 25 operations with row fault injection): traces and final store state identical to the base module; a 403→401 mutant changes 22 calls.
- Patch targets (`patch_targets.py` → `patch-targets.json`): `sessions._hash` (from signup, reset and password change), `sessions._mint`, `store._Credential.__setattr__`, `challenges.require_transition`, `passwords.verify_password` all intercept.
- Controls (`controls.py` → `controls.json`, copy under the scratch dir, engine.__file__ in the copy): intact 455 passed; 10 seeded mutations each fail as expected (identity subpackage not internal; eager façade in the identity root; `passwords` in the store; identity modules dropped from the Django-free list; seal scan without importing every module; seal bound in a flow module; snapshot not a deep copy; snapshot drops a row map; interval bound off by one; signup bypassing `sessions._hash`).
- Concurrency: the 40 concurrency and generation tests ran 20 times, all green (`concurrency.txt`).
- Wheel (`wheel-probe.json`): `uv build --wheel --offline`, `--no-deps` venv under /tmp, locked deps via .pth, `python -I` from /tmp: equal to CODEORG06's probe (normalised paths); `engine.security.identity` and its store import without Django from the wheel (`wheel-identity-probe.txt`).
- Original checkout, UV_PROJECT_ENVIRONMENT unset: `uv run --frozen python -c "import engine; print(engine.__file__)"` → /Users/stevenvitali/Enargeia/engine/__init__.py.

## Evidence report

All five requirement groups and AC1–AC4 met at their required layers (gap table). Owned decisions
and deviations: ADR-085 (layered mixins over one store; shared refusal/time vocabulary in the
Django-free store; `_hash` one seam in `sessions`; `snapshot` a module function including the
signup table; tests by flow with two whole-module moves kept for colliding fixture constants;
merged interval test stricter; seal scan imports every engine module; three dependency-rule
controls retargeted because the rule treats packages as public). ci: pending (coordinator records
at push).
