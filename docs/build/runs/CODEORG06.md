# CODEORG06 — engine.security and engine.control

Spec: docs/tickets/115j_CODEORG06__engine-security-and-control-packages.md (incl. the 2026-11-26T06:27:26Z admission note)
Base: f22ce217 (local tip of stevenvitali/enargeia-v09-codeorg06 at dispatch: F-043 resolution, CODEORG05B ready, CODEORG06 dispatch)
Branch: codeorg06-work in /Users/stevenvitali/Enargeia-wt/codeorg06 (coordinator pushes stevenvitali/enargeia-v09-codeorg06; PR base stevenvitali/enargeia-v09-codeorg05b while #44 is open)
Config: implement-spec full preset; committed build memory; offline-only (package move, renames, tests, docs). Phase 5.3 is the full PostgreSQL suite, the mounted workbench in Chromium, the scratch-copy controls, the child-process Django probe and the wheel probe outside the checkout.
Harness: claude-code/claude-opus-5-5/subagent
Skills: /Users/stevenvitali/agent-skills at a135161 (implement-spec, build-memory adr-index; used unchanged)
Started: 2026-11-26T19:09:09Z (git reflog: branch codeorg06-work created)
Closed: 2026-11-26T19:34:51Z (provisional; coordinator confirms after independent review and CI)

## Deferrals read

Full docs/tickets/DEFERRALS.md read first. No OPEN row is unblocked by this move. D-FUND03-1/-2/-3,
D-CODEORG01-3 (security paths), D-FUND04-1/-4 and D-REPAIR01A-1 (the witness name) get a dated
locator note; D-CODEORG02-1's security part (conftest helpers, `test_challenge_transitions`
imports) stays CODEORG07's. No row opened or closed.

## Requirements

1. `engine/security/` per module-map.json (permissions, limits, context, authorization, identity.py
   whole, tokens, passwords, service_credentials, browser, middleware with the ADR-008 pin note).
2. Light package root: Django-free modules eager, identity names lazy (`__getattr__`, in `__all__`),
   never imports middleware or passwords; one import path per symbol.
3. `engine/control.py`: `CurrentControl`, `CONTROL_UNAVAILABLE` (same object as the former
   `UNAVAILABLE_UNTIL_OPS01`, renamed everywhere incl. the identity default); fund04 imports it.
4. `context_problem` exported; the mint seal one object in `engine.security.context`.
5. Dotted strings: workbench settings and the security test configuration name
   `engine.security.middleware.BrowserSecurityMiddleware`.
6. `SERVICE_ROLES`, `CAPABILITIES`, `RUNTIME_FUNCTIONS` checked equal by a test.
7. Tests to `tests/engine/security/`; identity-only workbench tests and the reader `_current` test to
   their owners; threat coverage by a registered marker over collected items; packet loading in
   fixtures.

## Acceptance criteria

- AC1 fund03 gone; engine/security and engine/control.py exist; `landed` PASS; no use_policy→security edge.
- AC2 seals/sentinels single objects; installers and policy evaluator load no Django (child process, seeded control).
- AC3 security, browser and workbench suites pass, no lost test; misfiled identity tests under security.
- AC4 verification green; removal-sensitive controls; B45 + ACs stamped; deferral rows for anything unverifiable; ADRs; architecture.md and AGENTS note; records advanced.

## Plan

1. Baseline (lint, make test, collected inventory, fund03 SHA-256, `map`). 2. `git mv` fund03 →
engine/security; split catalog/limits and browser/middleware; engine/control.py. 3. Consumers
(isolation, fund04, workbench, tests/support/django.py). 4. Tests moved; identity-only and reader
tests moved; threat marker; packet fixtures; new checks (child-process Django, runtime lists,
single objects). 5. Dependency-rules tables. 6. Docs, ADR-084, notes. 7. Full verification,
controls, wheel probe, teardown, closeout.

## Test matrix

| AC | tests |
|---|---|
| AC1 | `check_review.py landed --ticket CODEORG06 --rev HEAD`, `map`, `live`; `tests/architecture/test_dependency_rules.py` (layer table, KNOWN_EDGES without use_policy→security) |
| AC2 | `tests/architecture/test_django_free_imports.py` (child process + seeded eager-middleware copy); `tests/engine/security/test_single_objects.py`; existing `Decision.sealed`/`is_minted`/`_AUTHENTICATED` tests |
| AC3 | full `make test`; collected before/after with `test-id-map.json` |
| AC4 | `make lint`, `make test-pg-teardown`, scratch-copy controls, wheel probe, build-memory validators |

## Progress

- 2026-11-26T19:14Z baseline green (lint 0; 3103 pytest incl. PG18, 356 self-test, 108 node, 31 Chromium); `map` PASS; `landed` FAIL (253) at base.
- Move, consumers, tests, guards, docs: commits on codeorg06-work; full verification green; controls 14/14 as expected.

## Gap table

| item | required | achieved | status | evidence |
|---|---|---|---|---|
| D1 layout | engineered | engineered | met | engine/security/*.py; `landed` PASS at HEAD; module-map rows 27–35, 185–187 |
| D2 light root | engineered | engineered | met | engine/security/__init__.py (`__getattr__`, `TYPE_CHECKING`); child-process test; wheel probe: `import engine.security` without django |
| D3 control | engineered | engineered | met | engine/control.py; identity default; fund04/evaluate.py imports engine.control; test_single_objects |
| D4 context_problem / seal | engineered | engineered | met | authorization `__all__`; root `__all__`; seal-holder scan (only `engine.security.context`) |
| D5 dotted strings | engineered | fixture-verified | met | engine/admin/admin01a1/settings.py, tests/support/django.py; mounted Chromium suite 31 passed |
| D6 three lists | engineered | engineered | met | tests/engine/database/test_runtime_function_lists.py (+6 seeded drifts) |
| D7 tests | fixture-verified | fixture-verified | met | tests/engine/security/; test_identity_owner_eligibility.py; test_acknowledgement_representation.py; admin test_reader_control_witness.py; `threat` marker; packet fixtures; 0 lost (test-id-map.json) |
| AC1 | engineered | engineered | met | `landed` PASS; KNOWN_EDGES has no use_policy→security; control `use-policy-to-security-edge` fails |
| AC2 | engineered | engineered | met | test_django_free_imports (fail-before: base isolation and fund04 load Django, fail-before-django.txt); test_single_objects |
| AC3 | fixture-verified | fixture-verified | met | 3122 passed (0 skipped), 356, 108, 31; 379 moved ids mapped, 0 lost |
| AC4 | engineered | engineered | met | lint 0; controls.json 14/14; wheel-probe.json equals baseline; teardown pass; ADR-084; notes; records |
| Out of scope: identity split, SafeFailure/Decision status, permission/refusal/transport/settings values | — | — | not done (correct) | identity.py body unchanged except imports, two docstring lines, the default name; no value changed |
| Dependency rules / naming / tests conventions (B45 preflight) | engineered | engineered | met | no ticket id in new paths; tests mirror; new test modules import no test module; ADR-084 §5 records the two retained internal imports |
| Operating rules: clock, CI at pushed head, layers, history, deferrals, reporting, context | — | — | met / CI pending | dates from `date -u`; CI read by the coordinator at push; append-only notes |

## Evidence log

- Baseline (f22ce217): lint exit 0; `make test` exit 0: 3103 passed (297 s, PG18 tmpfs container via ENARGEIA_TEST_PG_DSN), 356 self-test, 108 node, 31 Chromium; collected 3103; fund03 SHA-256 of 9 tracked .py files (no non-Python resource); `map` PASS; `landed --ticket CODEORG06` FAIL 253.
- Final: lint exit 0 (ruff, format, mypy strict, wire, ESLint, Prettier, checker inventory/map/live); `make test` exit 0: 3122 passed, 0 skipped (273 s), 356, 108 (0 skipped), 31 Chromium; collected 3122 = 3103 + 19 new; 379 ids moved (one renamed: the threat-coverage test), 0 lost (`docs/build/reports/CODEORG06-proof/test-id-map.json`).
- `landed --ticket CODEORG06 --rev HEAD` PASS (0 problems).
- `passwords.py` and `tokens.py` (opaque) are byte-identical to the base files (git R100).
- Controls (`controls.json`, rev a15bbfb2, `git archive` copy, engine.__file__ in the copy for every run): intact 77 passed; 13 seeded mutations each fail exactly as expected (eager middleware import in the root; fund04 importing security; child Django detection removed; marker removed; marker comparison removed; unmapped-marker check removed; runtime role added; runtime check removed; seal bound in the root; seal scan removed; second witness copy; workbench internal security import; use_policy→security edge).
- Fail-before (`fail-before-django.txt`): at f22ce217 importing `engine.database.isolation` or `engine.foundation.fund04` loads Django.
- Patch targets (`patch-targets.json`): `identity._hash`, `identity._mint`, `identity.passwords.verify_password`, `identity.require_transition` patched to raise are each hit; `reader.LIMITS`, `accounts.ROLE_PERMISSIONS`, `identity._Credential.__setattr__`, `identity.current_authority` keep their module-global/class targets and their tests pass.
- Wheel (`wheel-probe.json`): `uv build --wheel --offline`, `--no-deps` venv under /tmp, locked deps via .pth, `python -I` from /tmp: results equal `baseline-support.json` (security probe `ok: IdentityAuthority`; checkout-only entries fail as before) plus `control witness ok: False`; `import engine.security` loads no Django, `engine.security.middleware` does.
- `make test-pg-teardown` (default harness): pass; container and anonymous volume confirmed absent.

## Evidence report

All seven deliverables and AC1–AC4 met at their required layers (see the gap table). Deviations and
owned decisions: ADR-084 (identity.py whole, not identity/; public API = Django-free modules' names
+ lazy identity names; middleware imports Django at module level; two known internal imports kept
with the moved target under CODEORG12A; moved tests use local workbench-configured fixtures and
copied constants). ci: pending (coordinator records at push).
