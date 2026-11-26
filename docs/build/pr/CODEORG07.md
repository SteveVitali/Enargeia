PR-Identity: CODEORG07

## Summary

CODEORG07 (115k, B45) replaces the 1,653-line `engine/security/identity.py` with the package
`engine/security/identity/`, one module per account flow behind the same `IdentityAuthority`
façade, one Django-free store and one lock. It regroups the identity tests by flow. No method body,
refusal code, status or message, store-state transition, lock acquisition, seal or sentinel changes.
A differential corpus against the base module shows identical traces and final store state. The
public import path `engine.security.IdentityAuthority` and the eight lazily resolved identity names
are unchanged, and no alias is left. Decisions: ADR-085.

## What changed

- **`engine/security/identity/`**: `store.py` (rows, indexes, the one `RLock`, rate windows, record
  readers, the refusal/time predicates, the `snapshot` test seam, the re-validation threat model
  stated once; imports only `limits` and `tokens`), `challenges`, `generations`, `sessions`
  (`_hash`, `_mint`, `Grant`), `signup` (incl. the public-wire adapters), `recovery`
  (`ProofVerifier`), `api_keys`, `account_actions` (`ADVANCING`, `UNSUPPORTED_ACTIONS`),
  `email_change`, `authority.py` (the façade, composed from the flow mixins) and a lazy
  `__init__.py` (PEP 562, imports no flow module).
- **Patch targets**: `identity.sessions._hash` (every flow that sets a password calls it there),
  `identity.sessions._mint`, `identity.store._Credential`, `identity.challenges.require_transition`,
  `identity.signup._public_result_supported`. The workbench tests and browser fixture were
  retargeted.
- **Tests**: `tests/engine/security/identity/` holds `test_signup`, `test_sessions`,
  `test_api_keys`, `test_account_actions`, `test_recovery`, `test_email_change`,
  `test_challenges`, `test_generations`, `test_public_adapters`, `test_public_results`,
  `test_owner_eligibility` and `test_store`, plus `support.py`. `test_identity.py` and
  `test_repair01d_decisions.py` are dissolved into these files. The redemption interval is tested
  once, over 5 entry forms × 12 cases. The security conftest now declares fixtures only; its
  helpers moved to `tests/engine/security/support.py`. No security test imports a test module or
  a conftest. `test_passwords.py` holds the password-policy test.
- **Guards**:
  - The child-process no-Django test also imports `engine.security.identity` and its store, with
    three seeded controls.
  - The seal scan imports every engine module first (`pkgutil.walk_packages`). It has a seeded
    control that passes when the file runs alone (coordinator note).
  - `INTERNAL_SUBPACKAGES` keeps `engine.security.identity` internal to `engine.security`, with
    two seeded controls and a staleness test.
  - Three dependency-rule controls were retargeted to modules that are still internal.
- **Docs**: architecture.md update and current layout, conventions rule 11, the engine.security
  docstring, AGENTS.md dated note, DEFERRALS locator note, ADR-085.

## Verification

- `make lint` exit 0. `make test` at dc1ea410 exit 0: 3129 pytest, 356 self-test, 108 node, 31 Chromium (PostgreSQL 18.6 in an owned tmpfs
  container via `ENARGEIA_TEST_PG_DSN`, 0 skipped); final head b086c483: 3130 pytest + 2 known load-timing tests (unchanged files; pass standalone; base also flakes), 356, 108, Chromium 30/31 twice under load average ≈ 30 (one 5 s navigation wait in a `shell.spec.ts:134` variant, a different one each run; it passes standalone) — hosted CI decides. `make test-pg-teardown` passes on the default
  harness.
- `check_review.py landed --ticket CODEORG07 --rev HEAD` passes; it failed with 21 problems at the
  base. `map`, `live` and `inventory` pass.
- Collected tests went from 3122 to 3132: all 324 moved ids are mapped and none is lost
  (`test-id-map.json`).
- `assertion-inventory.json` covers 708 old conditions: 696 match verbatim, 12 are mapped by hand
  and none is missing.
- `differential.json`: 5 seeds, each with ≈ 1,190 calls over scripted journeys plus 4,000 random
  calls, give identical traces and state. A 403→401 mutant changes 22 calls.
- `patch-targets.json`: every target intercepts.
- `controls.json`: the intact copy passes, and 10 seeded mutations each fail as expected.
- The concurrency and generation subset (40 tests) passed 20 runs out of 20.
- The wheel probe outside the checkout equals CODEORG06's, and identity plus its store load
  without Django from the wheel.
- From the original checkout, `engine.__file__` resolves to `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- A fresh-context review found no behaviour regression, and every old body is identical by
  `ast.dump`. It raised one major item, that the identity subpackage was not guarded; that is now
  fixed. Its minor items and nits are fixed or documented in ADR-085.

## Requirement ids

B45; CODEORG07 AC1–AC4. No canonical REQ id changes owner.

| AC | layer | status | evidence |
|---|---|---|---|
| AC1 package by flow, identity.py gone, API/path unchanged, store Django-free, landed | engineered | met | `landed` PASS; `test_django_free_imports.py`; `test_store.py`; wheel probe |
| AC2 every identity assertion survives; patch targets intercept | fixture-verified | met | `assertion-inventory.json`; `patch-targets.json`; `differential.json` |
| AC3 full suites pass | fixture-verified | met | 3132 collected, green at dc1ea410; load-timing notes; `test-id-map.json`; concurrency ×20 |
| AC4 verification, controls, ADRs, docs, records | engineered | met | lint; `controls.json`; ADR-085; notes; run ledger |

ci: pending (coordinator records at push). Spec: docs/tickets/115k_CODEORG07__security-identity-package-by-flow.md.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
