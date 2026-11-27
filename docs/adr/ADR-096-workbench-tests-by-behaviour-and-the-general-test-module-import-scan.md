# ADR-096 — Workbench tests by behaviour and the general test-module import scan

- **Date:** 2026-11-27
- **Status:** Proposed
- **Ticket:** CODEORG12B (115p.B), B45
- **Requirement ids:** B45; CODEORG12B AC1–AC3 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115p_CODEORG12B__workbench-tests-by-behaviour.md (incl. its coordinator
  admission of 2026-11-26T06:27:26Z); D-CODEORG02-1; ADR-069 §7, §8; ADR-077, ADR-091, ADR-093
  (the discipline followed); ADR-094 (the workbench names and patch targets used, unchanged)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

After CODEORG12A the workbench tests in `tests/engine/workbench/` still had the admin layout:
`test_mount.py` held the form helpers and nine modules imported it; `test_reader.py` held the
registration-read fixture, which two modules imported with `# noqa: F401`/`F811`;
`test_error_precedence.py` imported a helper from `test_snapshot_and_terms.py`; both of those were
review-round files mixing the signup terms reference with the registration snapshot; the conftest
exported `ORIGIN`/`T0`; fixture names (`mount`, `client`, `reader`) were unqualified; two
`GrantScope`s and two `Evidence`s were built from twelve and nine positional arguments; one test
name carried a ticket id and one docstring narrated its review row first (APP-TESTS-01/-02/-05/
-14/-15/-20). D-CODEORG02-1 routes the general scan here: no module under `tests/` imports another
test module or a conftest (conventions rule 23).

## Decision

1. **Files named by behaviour.** `test_mount.py`, `test_reader.py`, `test_snapshot_and_terms.py`
   and `test_error_precedence.py` are gone. Their tests moved, bodies unchanged except the names
   below, to `test_account_forms.py` (form bindings, refusals before identity effect, safe errors),
   `test_session_lifecycle.py` (sign-in, rotation, step-up, sign-out, realm change, recovery
   revoking sessions), `test_signup_terms_reference.py` (the submitted reference against the
   server declaration), `test_registration_snapshot_loss.py`, `test_registration_read_disclosure.py`,
   `test_registration_read_refusals.py`, `test_registration_operation_guards.py` and
   `test_registration_release_boundaries.py`. The other workbench files keep their names
   (they were already named by behaviour). The four module-map `create` rows exist, both `delete`
   rows are satisfied, and the `absent` row holds (`check_review.py landed --ticket CODEORG12B`).
2. **Support and fixtures.** `tests/engine/workbench/support.py` holds `ORIGIN`, `T0`, `MAILBOX`,
   `PASSWORD`, `NEW`, `Fields`, `post`, `form`, `active`, `ControlWitness` (was `Witness`),
   `ScopedProvider` (was `Scoped`), `TextSubclass` and `unavailable_snapshot`. The conftest
   declares fixtures only, with qualified names: `workbench_mount` (was `mount`),
   `workbench_client` (was `client`) and `registration_reader` (was `reader`, moved from
   `test_reader.py`). Helpers used by one file stay private in it.
3. **Keyword construction.** The fixture grant and evidence (`registration_reader`,
   `ScopedProvider`), the browser server's `Provider.current`/`evidence` and
   `test_registration_release.py`'s grant are built by field name, with the same values.
4. **Names.** `test_registration_uses_fund03_kind_authority_…` is
   `test_registration_uses_the_security_kind_authority_…` (conventions rule 1). Parameter ids are
   unchanged. Every move and the rename are in `docs/build/reports/CODEORG12B-proof/test-id-map.json`
   (417 renamed, 69 new, 0 lost).
5. **Scoped state.** The class-wide `__setattr__` patches of the owner-eligibility tests
   (`store._Credential`, the principal's type) and their sibling patches now run inside
   `monkeypatch.context()` around the guarded request, so they end before fixture teardown.
   `T0` stays one process-wide instant a minute in the past: the runtime clock and every test's
   identity calls are pinned to it, and Django's session expiry reads the real clock, so a
   per-test clock would change what the tests were written against; it is documented in
   `support.py` (decision, not a deferral).
6. **Docstrings.** Each new module docstring states its invariants; the release-grant docstring
   states the invariant first with `REPAIR01D deliverable 5 row 8` last; three comments name the
   security package instead of a ticket. Exact production strings and expected values are unchanged.
7. **The general scan** (`tests/architecture/test_support_imports.py`,
   `imports_of_test_modules`). Every `.py` under `tests/` (test modules, conftests, support
   modules) is parsed and resolved with the shared `tests.support.imports.imported_modules`
   (relative forms against the file's dotted name; `import_module`/`__import__` under any alias,
   relative with a package argument, constant `fromlist` entries, keyword or positional), plus
   module-level `pytest_plugins` entries. A name is reported when it is a `tests.` name with a
   `conftest` or `test_*` component, or a bare top-level one; other distributions' names are not
   (so `_pytest.test_x`, `django.test` and `unittest` pass). The walk asserts it saw the workbench
   tests and a conftest. Seeded controls: 20 import forms × 3 importer kinds (test module, support
   module, conftest) are reported; 8 negative controls (area and cross-area support, third-party
   names, a `find_spec` lookup, a support plugin, look-alike names) are not. The narrower
   moved-support rules and their controls stay unchanged (their assertions are not altered; the
   general scan subsumes them). Conventions rule 23 is now **[checked]**.

## Assertions and patch targets

No assertion is removed, weakened or rewritten. The source inventory
(`docs/build/reports/CODEORG12B-proof/assertion-inventory.json`) matches all 460 old conditions
verbatim after the renames above (0 manual, 0 unmapped); distinct asserted conditions go from 383
to 387 (the general scan's four). The removal/mutation controls
(`docs/build/reports/CODEORG12B-proof/controls.json`, on an isolated copy with
`engine.__file__` inside it) are decisive for all 11 scan controls: the checker returning nothing,
the test-module predicate removed, dynamic importers not resolved, plugin entries not read, and
seeded relative, absolute, conftest, dynamic (relative `import_module`), `fromlist`,
`pytest_plugins` and outside-the-workbench imports in real tree files. Of the 33 patch-redirect
controls (every `setattr` of a moved test redirected to a throwaway object), 25 are decisive. The
other 8 (`test_closed_form_bounds_precede_identity_calls`, `guard_credential_use`,
`test_signin_mailbox_must_match_the_owner_evidence`, and five `visible_capabilities`/`subject`/
`json.dumps` "must not be reached" patches of the read refusals) patch a seam to fail only when
it is reached; on the passing path it is not, so redirecting them does not change the outcome.
Their target expressions are text-identical to the base (after the fixture rename), `engine/` is
unchanged (`git diff 83b6fe88 -- engine` is empty), and `monkeypatch.setattr`'s default
`raising=True` proves each target attribute still exists, so they intercept exactly as before.

## Consequences

- No module under `tests/` imports a conftest or a test module, and the architecture test
  enforces it for every form above; D-CODEORG02-1 is done.
- A new workbench test takes its helpers from `tests.engine.workbench.support` and its fixtures
  by the qualified names; a fixture named `mount`, `client` or `reader` no longer exists.
- Parameter ids generated by pytest (`value3`, `terms0`, …) are unchanged; naming them is left
  to a later readability pass (no deferral: conventions rule 22 applies to new cases).

## Alternatives considered

- **Fold the narrower moved-support rules into the general scan.** Rejected: their negative
  controls (an area helper from a local conftest is not *their* rule) would have to be rewritten,
  and the general scan already reports every such import; keeping them changes no assertion.
- **A per-test clock fixture in place of `T0`.** Rejected for this ticket: it changes the instant
  the identity calls and the Django session expiry were written against (a functional change).
- **Name every generated parameter id.** Not done: it renames ~60 ids without changing an
  invariant; the moved tests keep their ids so the map stays file/function only.

## Revisit trigger

A new import form that loads a module without an import statement or `import_module`/`__import__`
(for example by file path); a workbench suite long enough for credentials issued at `T0` to
expire; a second consumer of the workbench fixtures outside `tests/engine/workbench/`.
