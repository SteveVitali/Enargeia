# ADR-085 — `engine.security.identity` by flow: one store, one lock, lazy root, named seams

- **Date:** 2026-11-26
- **Status:** Proposed
- **Ticket:** CODEORG07 (115k), B45
- **Requirement ids:** B45; CODEORG07 AC1–AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115k_CODEORG07__security-identity-package-by-flow.md; ADR-069 §7, §8;
  ADR-070 §4, §6; ADR-071 §2, §4; ADR-073; ADR-084
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

`engine/security/identity.py` (1,653 lines, moved whole by CODEORG06) held one
`IdentityAuthority` class with every account flow, the private rows, the lock, the rate windows,
the wire adapters and the record readers (FOUNDATION-SRC-06). Its `vars()`/`type() is` row
re-validation was unexplained (FOUNDATION-SRC-30). Its tests were grouped by review round
(`test_repair01d_decisions.py`, FOUNDATION-TESTS-02/-34), read about a hundred private store
names (FOUNDATION-TESTS-07), imported other test modules and conftest helpers (D-CODEORG02-1) and
used if/elif fault ladders (FOUNDATION-TESTS-17). ADMIN02 must implement the store interface in
`engine/database/` without loading Django (ADR-071 §4). The contract fixes the module names and
forbids any behaviour, message, code or timing change. Several choices inside the split are not
fixed by the contract and are recorded here.

## Decision

1. **Flows as layered mixins over one store.** `store.IdentityStore` creates the rows, indexes,
   effects, actions, signup table, rate windows and the one `RLock`, and owns the record readers
   (`principal_record`, `membership_record`, `tenant_generation`, `recovery_request`,
   `_recovery_record`, `_metadata`). Each flow module defines one mixin that subclasses exactly
   the layers it calls: `ChallengeFlows(IdentityStore)` (challenge issue/redeem/consume, mailbox
   proof `verified_mailbox`, owner eligibility `_eligible_owner`/`_sole_membership`, send throttle,
   effect key, neutral link), `GenerationFlows(IdentityStore)`, `SessionFlows(ChallengeFlows)`
   (login, step-up, authenticate, logout, revoke, credential issue, `authorize`,
   `current_authority`), `SignupFlows(ChallengeFlows)` (signup, verification and the public-wire
   adapters `_wire_challenge`/`_committed_challenge`/`_acknowledge`/`_prior_account_effect`),
   `RecoveryFlows(SignupFlows, SessionFlows, GenerationFlows)`, and `ApiKeyFlows`,
   `AccountActionFlows`, `EmailChangeFlows` over `(SessionFlows, GenerationFlows)`. The façade
   `authority.IdentityAuthority(RecoveryFlows, ApiKeyFlows, AccountActionFlows, EmailChangeFlows)`
   validates the origin first, sets `_key`, `_origin`, `control`, `_proof_verifier` and then the
   store (the original attribute order). No two layers define the same name, so the MRO decides
   nothing; every method body, method name, private attribute name and lock acquisition is the
   original's. The digest key stays with the authority, not the store (`DigestKey` is "held apart
   from the verifier store"); the mixins declare `_key`, `_origin`, `control` and
   `_proof_verifier` as annotations only. One local variable in `_mutate` is renamed
   (`sessions` → `session_rows`) because it would shadow the `sessions` module the method now
   calls.
2. **The store module is the Django-free vocabulary.** `store.py` also holds `SafeFailure`,
   `_refuse`, `_utc`, `_generation`, `_utc_clock` and `RateWindow`: the refusal shape and the row
   predicates every layer needs, Django-free. It imports only `limits` and `tokens`, no flow,
   `passwords`, `middleware` or Django; password hashes are values. Its docstring states the
   re-validation threat model once (inconsistent or foreign rows fail closed; `vars().get` never
   falls back to a dataclass class default; `type() is` so no subclass or lookalike vouches).
   The store interface is `IdentityStore`'s attributes and readers; no `Protocol` class is added
   (D-FUND03-2/ADMIN02 shapes the durable interface). `engine.security.identity.store` is an
   internal module of a package that declares `__all__`, so ADMIN02's `engine/database/` store
   importing it is an internal import the dependency rule reports: ADMIN02 either exports the
   interface names from the package (lazily, keeping the root Django-free) or records the edge,
   by its own ADR.
3. **Lazy package root.** `identity/__init__.py` declares the eight names in `__all__`, gives the
   type checker their real types under `TYPE_CHECKING` and resolves each on first access through
   `__getattr__` with a function-local import of only its home module (constant, so the
   dependency scan sees it). `engine.security`'s own lazy lookup is unchanged. A consequence:
   `engine.security.SafeFailure` and `RateWindow` now resolve without loading Django (only the
   moment Django is imported changes).
4. **Named patch targets.** `_hash` is defined once in `sessions` and every flow that sets a
   password (signup verification, reset, password change) calls it as `sessions._hash`, so one
   patch target intercepts all three, as `identity._hash` did. The other targets move with
   their objects: `sessions._mint`, `store._Credential`, `challenges.require_transition` (the
   binding `_consume` reads; narrower than the old module-wide name, since `signup` and
   `account_actions` hold their own bindings for the principal transitions, and the one test that
   patches it needs only the consume step), `signup._public_result_supported`; `passwords.verify_password` is
   patched on the `passwords` module. `docs/build/reports/CODEORG07-proof/patch-targets.json`
   shows each intercepts (for `_hash`, from all three flows).
5. **Inspection seam.** `store.snapshot(store)` is a module function (the façade's public API is
   unchanged): a deep copy, under the lock, of every row map and index (`SNAPSHOT_STORES`, twelve
   names), each dataclass row as its recorded field dict. It replaces the `stores()` test helper
   and the pure read assertions of the regrouped identity tests. Fault injection that mutates
   live rows keeps the private names (they are the seam being exercised). The helper compared
   eleven maps; the snapshot also compares the signup table, a stricter assertion (all pass).
6. **Tests by flow.** `tests/engine/security/identity/`: `test_signup`, `test_sessions`,
   `test_api_keys`, `test_account_actions`, `test_recovery`, `test_email_change`,
   `test_challenges`, `test_generations`, `test_public_adapters` (was `test_account_effects`),
   `test_public_results` (was `test_acknowledgement_representation`), `test_owner_eligibility`
   (was `test_identity_owner_eligibility`; its workbench-default fixture constants differ from the
   others', so it stays one module) and `test_store`; the password policy test is
   `tests/engine/security/test_passwords.py`. Test functions keep their names (the threat map is
   by function name). Helpers: `tests/engine/security/support.py` (origin, clock, route table,
   test views, packet decoder, `AlwaysAvailable`) and `identity/support.py` (`Owner`,
   `make_owner`, `MAILBOX`, `PASSWORD`, `refused`, `issue`, `redeem`); the conftest declares
   fixtures only, and no security test imports a test module or a conftest (the database
   isolation test imports the support modules).
7. **The redemption interval is tested once.** `test_redemption_interval_and_boundaries` and
   `test_fresh_interval_decides_each_entry_form` merge into one test over five entry forms
   (verify and reset, public and restricted; email change) × twelve cases. Every old case keeps
   its assertions; the union adds twelve restricted combinations and asserts the diagnostic of
   every refusal (stricter). The oracle: public forms keep the code pending and answer 410
   `expired` when elapsed, else 403 `proof_required`; restricted forms answer 400 `invalid_code`
   and record `expired` for an elapsed pending code.
8. **Seal scan independent of load order** (coordinator note 2026-11-26T20:11:31Z).
   `test_single_objects.holders` first imports every engine module (`pkgutil.walk_packages`,
   `__main__` entry points excepted) and asserts it inspected some; a seeded control adds a
   module that no test imports to `engine.__path__` and requires the scan to report its seal
   binding, which passes when the test file runs alone and fails if the import step is removed.
9. **Checks retargeted, none weakened in intent.** The Django-free child-process test also imports
   `engine.security.identity` and `engine.security.identity.store`; its seeded control is
   parametrized with the eager façade and the `passwords`-in-store seeds (fail-before: on the base
   tree `engine.security.identity` loads Django). Three dependency-rule seeded controls named
   `engine.security.identity` as an internal module; the rule treats packages as public (by design
   for `engine.database`'s step packages), so they now name `engine.security.identity.challenges`
   and `engine.security.passwords`, still reported as internal modules. That rule skips package
   targets (on purpose, for `engine.database`'s public step packages), so the split would have
   let production code import `engine.security.identity` from outside security. A one-entry
   table, `INTERNAL_SUBPACKAGES = {"engine.security.identity"}`, keeps that subpackage internal to
   `engine.security`; two seeded controls (`from engine.security.identity import
   IdentityAuthority`, `from engine.security import identity`) and a staleness test keep it able
   to fail. No known-departure entry is added or removed.

## Consequences

- One flow per module; storage rows are defined only in `store.py`; wire shaping only in
  `signup.py`. The differential corpus (5 seeds × 4,000 scripted calls over 25 operations with
  fault injection) gives identical traces and final store state against the base module.
- Changed assertions, intent kept: the merged interval test (stricter); `stores()` → `snapshot`
  (stricter by the signup table; dict keys lose the underscore); the identity constants the
  tests read through `identity.` (`API_KEY`, `SESSION`, `LIMITS`, `CONTROL_UNAVAILABLE`) come from
  their owners; the three retargeted dependency-rule controls; the parametrized Django control.
- One import path for the identity names stays checked: production code outside
  `engine.security` importing `engine.security.identity` or any module under it is reported.

## Alternatives considered

- **Flow functions over a store object** (`store.principals` instead of `self._principals`):
  rejected; the contract keeps private attribute names, and the workbench tests read them.
- **One linear inheritance chain:** rejected; it invents dependencies between unrelated flows.
- **`_hash` imported by name into each flow:** rejected; a test patching one module would not
  intercept the other flows.
- **`snapshot()` as an `IdentityAuthority` method:** rejected; it would add to the façade's
  public API.
- **Dissolving `test_identity_owner_eligibility.py` and `test_account_effects.py` too:** rejected;
  their fixture constants (local origin, a current clock, another mailbox) collide with the
  flow files' and their bodies would need rewriting, not moving.

## Revisit trigger

ADMIN02 implements the durable store behind `IdentityStore`'s interface (and may extract a
`Protocol`, or export it from the package); another package gains an internal subpackage; a flow
needs a method of a layer it does not subclass.
