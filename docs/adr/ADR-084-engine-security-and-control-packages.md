# ADR-084 — `engine.security` and `engine.control`: light package root, one witness, Django adapter isolated

- **Date:** 2026-11-26
- **Status:** Proposed
- **Ticket:** CODEORG06 (115j), B45
- **Requirement ids:** B45; CODEORG06 AC1–AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115j_CODEORG06__engine-security-and-control-packages.md; ADR-069 §2, §3,
  §7, §8; ADR-070 §3, §6; ADR-071 §4; ADR-073; ADR-074
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The security primitives lived in `engine/foundation/fund03`. Its package root imported
`identity`, which imports `passwords`, which imports Django, so the database isolation step (which
needs only the sealed `Decision`) and the use-policy evaluator (which needs only the
`CurrentControl` protocol from `fund03.authorization`) loaded Django. The browser module mixed the
framework-free transport policy with the Django middleware and Django's private CSRF API. The
deny-all witness was named after a ticket (`UNAVAILABLE_UNTIL_OPS01`). The dependency-rules test
listed sixteen known internal imports of security modules (fifteen workbench, one use-policy). Several decisions inside the move are not fixed by the
contract and are recorded here.

## Decision

1. **Layout as module-map.json.** `catalog.py` splits into `permissions.py` and `limits.py`
   (`Limits`, `LIMITS`); `opaque.py` → `tokens.py` and `passwords.py` move byte-identical;
   `services.py` → `service_credentials.py` with three section headers (service functions, support
   grants, agent sandbox); `browser.py` keeps the framework-free policy and `middleware.py` takes
   `DJANGO_SECURITY_SETTINGS`, `settings_problems`, `BrowserSecurityMiddleware` and the private
   CSRF API use with the ADR-008 pin note. `identity.py` moves whole to
   `engine/security/identity.py` (contract deliverable 1, ADR-070 §6, the module-map `module` row
   and CODEORG07's `delete engine/security/identity.py` row); CODEORG07 replaces it with the
   `identity/` package and its lazy `__init__`.
2. **Public API.** `engine/security/__init__.py` imports the Django-free modules eagerly and
   declares their public names in `__all__` (the union of each module's `__all__`, plus
   `context_problem`, now exported by `authorization`). The eight identity names are in `__all__`
   and resolve on first access through a module-level `__getattr__` (PEP 562); an
   `if TYPE_CHECKING:` import gives the type checker their real types, so `class
   PasswordEntryError(SafeFailure)` is not a subclass of `Any`. Module re-exports (`browser`,
   `catalog`, `identity`, … as package attributes) are dropped: one import path per symbol. No
   seal, no `_mint` and no `_sealed` is re-exported; `tests/engine/security/test_single_objects.py`
   checks that every seal is bound only in its owner module.
3. **One witness.** `engine/control.py` defines `CurrentControl` and `CONTROL_UNAVAILABLE` (the
   former `UNAVAILABLE_UNTIL_OPS01`, the same `_Unavailable()` object, now created once there).
   `authorization` and `identity` import them from `engine.control`; the identity default argument
   is `CONTROL_UNAVAILABLE`; `fund04/evaluate.py` imports `engine.control`, so the
   `use_policy → security` edge and its `KNOWN_EDGES` entry are gone.
4. **The middleware module imports Django at module level.** The middleware's Django imports were
   function-local in `browser.py`. In `middleware.py` they are module-level, so the module is the
   one Django adapter in substance and the contract's seeded control (an eager `import
   engine.security.middleware` in the package root) makes the child-process check fail. Only the
   moment Django modules are imported changes; the workbench settings module already imported this
   module while Django loads its settings, and the full suite, the mounted workbench and Chromium
   pass.
5. **Known internal imports.** Fourteen workbench and use-policy entries of
   `KNOWN_INTERNAL_IMPORTS` are removed because the imports now name `engine.security` or
   `engine.control`. Two edges cannot be removed this way and keep their entries with the moved
   target, as ADR-073 prescribes ("an earlier move renames the entry"), still owned by CODEORG12A:
   `admin01a1.accounts → engine.security.passwords` (`MIN_LENGTH`, `MAX_LENGTH`; the root may not
   import `passwords`) and `admin01a1.settings → engine.security.middleware`
   (`DJANGO_SECURITY_SETTINGS`; the root may not import `middleware`). No new departure is added.
   The seeded controls that used the removed entries now use the remaining ones.
6. **Tests.** The security tests move to `tests/engine/security/` as files. Identity-only workbench
   tests move to security: `test_acknowledgement_representation.py` as a file and nine tests that
   make no HTTP request (eight from `test_owner_eligibility.py`, one from `test_mount.py`) into
   `test_identity_owner_eligibility.py`. They use a local authority built as the workbench runtime
   builds it (default witness, local origin) and copied fixture constants, because test modules may
   not import other test modules. The acknowledgement render now applies the workbench's
   `TEMPLATES` explicitly. The registration reader's control-witness test moves to the workbench
   tests (`test_reader_control_witness.py`) with local fixtures equal to the security ones. Threat
   coverage is driven by a registered `threat` marker over the items a child pytest collection
   finds; the case→test map is kept as the oracle. The packet loads in session fixtures
   (`packet_roots`, `packet_root`), not at import. The security tests' URLconf module is
   `security_test_urls`.
7. **The three service-function lists** (`SERVICE_ROLES`, `CAPABILITIES`, `RUNTIME_FUNCTIONS`) are
   checked by `tests/engine/database/test_runtime_function_lists.py`: every service role has one
   envelope and every unprivileged one has one runtime role, with seeded drift controls. The test
   lives with the database package because that layer may depend on security, not the reverse.

## Consequences

- `import engine.security`, `engine.database` and its installers, `engine.control`, `engine.codec`
  and `engine.foundation.fund04` load no Django, proven in a child process with a seeded control.
- Changed assertions, intent kept: the fund04 tests use `CONTROL_UNAVAILABLE`; the dependency-rule
  controls name the remaining known entries; the threat-coverage test compares markers instead of
  grepping `def test_` lines; `test_catalog` reads the packet through a fixture.
- The `settings → middleware` entry describes a permanent, legitimate import of a public Django
  adapter module (ADR-069 §3). CODEORG12A cannot remove it by importing from the package; it must
  either keep it under its own ticket or teach the rule about public framework modules.

## Alternatives considered

- **`identity/__init__.py` now** (a brief's wording): rejected; the contract, ADR-070 §6 and the
  module map place the file at `identity.py`, and CODEORG07 owns the package.
- **Expose `MIN_LENGTH`/`MAX_LENGTH` or `DJANGO_SECURITY_SETTINGS` from the root lazily**: rejected;
  the contract says the root never imports `passwords` or `middleware`.
- **A public-module exemption in the dependency test for framework entry points**: deferred to
  CODEORG12A; it changes a guard beyond this move.
- **Keep the middleware's function-local Django imports**: rejected; then the module would not load
  Django and the contract's seeded control could not fail.

## Revisit trigger

CODEORG07 splits `identity.py`; CODEORG12A moves the workbench and decides the two remaining known
internal imports; a Django upgrade changes the private CSRF names in `middleware.py`; or the
current-control service lands and replaces `CONTROL_UNAVAILABLE` as the default witness.
