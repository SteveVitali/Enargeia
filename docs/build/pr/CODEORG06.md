PR-Identity: CODEORG06

## Summary

CODEORG06 (115j, B45) moves the security primitive from `engine/foundation/fund03` to
`engine/security` with responsibility-named modules and gives the current-control witness its own
dependency-free home, `engine/control.py`. The package root is light: it imports only Django-free
modules and resolves the identity names lazily, so the database installers, the use-policy
evaluator, `engine.control`, `engine.codec` and `engine.security` itself load no Django (proven in
a child process). The Django adapter is isolated in `engine.security.middleware`. No permission,
refusal code, transport decision, Django setting value, seal or sentinel changes. Decisions:
ADR-084.

## What changed

- **`engine/security/`**: `permissions` (was `catalog`), `limits` (`Limits`, `LIMITS`), `context`
  (mint seal), `authorization` (`context_problem` now exported), `identity.py` (moved whole;
  CODEORG07 splits it), `tokens` (was `opaque`, byte-identical), `passwords` (byte-identical),
  `service_credentials` (was `services`, with section headers), `browser` (framework-free transport
  policy), `middleware` (`BrowserSecurityMiddleware`, `DJANGO_SECURITY_SETTINGS`,
  `settings_problems`, the only use of Django's private CSRF API, with the ADR-008 pin note).
- **`engine/control.py`**: `CurrentControl` and `CONTROL_UNAVAILABLE` (formerly
  `UNAVAILABLE_UNTIL_OPS01`, the same object; also the identity default argument). `fund04`
  imports `engine.control`: the use_policy→security edge is gone.
- **Consumers**: database isolation imports `engine.security.Decision`; the workbench imports from
  `engine.security` (one path per symbol); the workbench settings and `tests/support/django.py`
  name `engine.security.middleware.BrowserSecurityMiddleware`.
- **Tests**: `tests/engine/security/` (moved as files); identity-only workbench tests moved to
  security (`test_acknowledgement_representation.py`, `test_identity_owner_eligibility.py`); the
  reader control-witness test moved to the workbench tests; threat coverage by a registered
  `threat` marker over collected items; packet loading in session fixtures; new
  `tests/architecture/test_django_free_imports.py`, `tests/engine/security/test_single_objects.py`,
  `tests/engine/database/test_runtime_function_lists.py`, each with seeded controls.
- **Guards**: the dependency-rules tables map `engine.security`/`engine.control`; 14 known
  internal imports and the use_policy→security known edge are removed; two kept with the moved
  target under CODEORG12A (ADR-084 §5).
- **Docs and records**: ADR-084, architecture.md, conventions rule 11 (now checked), AGENTS.md
  and DEFERRALS dated notes, `docs/build/reports/CODEORG06-proof/`.

## Verification

- `make lint` exit 0; `make test` exit 0: 3122 pytest incl. PostgreSQL 18.6 (0 skipped), 356
  checker self-test, 108 node unit, 31 Chromium; `make test-pg-teardown` pass.
- Collected 3103 → 3122: 379 ids moved (one renamed), 19 added, 0 lost (`test-id-map.json`).
- `check_review.py landed --ticket CODEORG06 --rev HEAD` PASS (FAIL 253 at base); `map`, `live`
  PASS.
- 13 scratch-copy mutations each fail their check, intact copy passes (`controls.json`); base
  fail-before for the Django check (`fail-before-django.txt`); patch targets intercept
  (`patch-targets.json`); wheel probe outside the checkout equals the baseline
  (`wheel-probe.json`).

## Requirement ids

B45; CODEORG06 AC1–AC4. No canonical REQ id changes owner.

| AC | layer | status | evidence |
|---|---|---|---|
| AC1 fund03 gone, landed, no use_policy→security edge | engineered | met | `landed` PASS; dependency-rules tables; control `use-policy-to-security-edge` |
| AC2 single seals/sentinels; no Django on installer/policy paths | engineered | met | `test_single_objects.py`; `test_django_free_imports.py` + seeded eager-middleware copy |
| AC3 suites pass, no lost test, identity tests under security | fixture-verified | met | 3122/356/108/31 green; `test-id-map.json` |
| AC4 verification, controls, ADRs, docs, records | engineered | met | lint, controls 14/14, ADR-084, notes, run ledger |

ci: pending (coordinator records at push). Spec: docs/tickets/115j_CODEORG06__engine-security-and-control-packages.md.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
