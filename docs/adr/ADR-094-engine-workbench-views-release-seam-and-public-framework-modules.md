# ADR-094 — engine.workbench: a URL table, views by area, one template per page, a release seam and public framework modules

- **Date:** 2026-11-27
- **Status:** Proposed
- **Ticket:** CODEORG12A (115p), B45
- **Requirement ids:** B45; CODEORG12A AC1–AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115p_CODEORG12A__engine-workbench-package.md (incl. its dated coordinator
  notes of 2026-11-26T06:27:26Z, 2026-11-26T20:11:31Z and 2026-11-27T07:20:20Z); ADR-069 §5, §7,
  §8; ADR-070 §3; ADR-071; ADR-084 (the deferred public-module decision); ADR-088 (the checkout
  locator)
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The workbench lived in `engine/admin/admin01a1`: a ticket-named path, a package named like Django's
admin, views and copy inside `urls.py`, one `account.html` serving six pages through about twenty
path conditionals, `parents[3]` checkout roots in three modules, a registration read object that
built its own Django response and checked its provider with `assert`, account rows chosen by
positional slices and `request: Any` throughout (APP-01/-05/-06/-14/-15/-16/-17/-19/-21/-23/-26,
FOUNDATION-SRC-11/-21). The Playwright server was a test-directory script the browser spec ran by
file path (APP-TESTS-08). The dependency-rules test still carried two known internal imports
labelled for this ticket, `admin01a1.accounts → engine.security.passwords` and
`admin01a1.settings → engine.security.middleware`; ADR-084 deferred their decision here because
`middleware` is a public Django adapter module that the package root may not import.

## Decision

1. **Layout (module-map.json).** `engine/workbench/`: `urls.py` (the URL table only), `views/`
   (`dispatch`: the one fixed callable per route and its transport checks; `accounts`, `shell`,
   `assets`; `problems`: the problem response), `messages.py` (titles, messages, errors and the
   other copy), `account_forms.py` (was `accounts.py`), `account_operations.py` (was
   `account_contract.py`), `capability_catalog.py` (was `catalog.py`), `registration.py` (was
   `reader.py`), `documents.py` (new: the pinned-document reader both readers share), `routes`,
   `runtime`, `terms`, `settings`, `__main__`. `engine/admin/` is deleted. No alias is left.
2. **Package root.** `engine/workbench/__init__.py` declares `__all__` with the Django-free
   catalog and registration names (`catalog`, `Catalog`, `read_registration`, `RegistrationRead`,
   `ReadFailure`, `DiscoveryProvider`, `GrantScope`, `Subject`, `Evidence`); importing it loads no
   Django (proven in a child process with seeded controls). `account_operations()` is not
   exported: its module has the same name and a root binding would shadow it. The wire tool
   imports `catalog` from the root.
3. **Views.** The dispatcher keeps every check and its order (route, method and route-table
   identity, then host, multi-process, engine-key header) and calls `runtime()` exactly where the
   old view did (before the account page; after the asset branch for the shell), passing the
   runtime to the page views. Patch targets move with it: `engine.workbench.views.dispatch.runtime`
   (was `urls.runtime`) and `engine.workbench.views.shell.read_registration` (was
   `urls.read_registration`).
4. **Release seam (APP-15).** `RegistrationRead.response()` becomes `release()`: it rechecks and
   returns the encoded bytes when they fit one release chunk, else the chunk iterator that
   rechecks before each chunk. `views.shell` builds `HttpResponse`/`StreamingHttpResponse`, so the
   registration module imports no Django. The buffered release point the tests patch is
   `RegistrationRead.release` (same moment: before the recheck). The `assert provider is not
   None` is an explicit `ReadFailure("current_authority_unknown", 503, "control")`, the refusal
   `_current` already gives for a missing provider.
5. **Templates (APP-26).** `account.html` is the shared layout with three blocks (`script`,
   `continue`, `form`); each page is `templates/account/<page>.html`. The pages keep the blank
   lines the old conditionals rendered, so each page and state renders byte-identically.
   Rendering `account.html` directly (the browser server's inert acknowledgement, the security
   test of public results) is unchanged. `password_input.html` and `password_entry_help.html`
   move byte-identical; `workbench.html` changes only the copy below.
6. **Copy (APP-19).** "Current control is unavailable until OPS01." becomes "Current control is
   unavailable: the current-control service is not connected." No test asserted the old text;
   `tests/engine/workbench/test_page_copy.py` asserts the new one and that no served account page
   carries a ticket identifier.
7. **Parse once (APP-17).** `documents.pinned_document(path, sha256)` is
   `json_instance(load_pinned_json(bytes, sha256, name))`: the pin check, one strict parse, then
   the plain-JSON conversion. It replaces `load_pinned_views(...).plain` (a strict parse plus a
   stdlib parse) in the catalog and the account operations. For these pinned documents the values
   are identical (they hold no non-integral number; integral numbers become `int`, member order
   is kept); the differential shows every catalog view and every account operation equal.
8. **Selection by id (APP-16).** `account_operations` selects the rows whose `operation_id` is one
   of `FORM_OPERATION_IDS` (derived from `routes.ACCOUNT`), in document order, each exactly once
   (`ValueError("account operation rows differ")` otherwise). A test proves the selection equals
   the reviewed slices `[:7]` and `[18:25]`.
9. **Checkout (APP-05).** The catalog, the account documents and the served bundle are located
   through `engine.checkout.repository_root()`; nothing counts parents. The bundle directory is
   resolved on first request and cached; outside a checkout there is no bundle, so the asset view
   answers the same 503 "not built" response as before.
10. **Port and dotted names (APP-21).** The settings parse `ENARGEIA_WORKBENCH_PORT` once (new
    setting `ENARGEIA_WORKBENCH_PORT`; the trusted origin is built from it); `__main__` serves on
    it after Django setup. `__main__.SETTINGS_MODULE = "engine.workbench.settings"` is the one
    production string; the test server imports it. `ROOT_URLCONF = "engine.workbench.urls"`;
    `make workbench` runs `python -m engine.workbench`.
11. **Types and imports (APP-14, APP-23).** Views and form adapters take `HttpRequest`;
    `account_forms` imports `engine.codec` and `engine.schemas` (`InstanceError`, `json_instance`)
    at module level and the password bounds explicitly from `engine.security.passwords`.
12. **Public framework modules (the CODEORG06 routing note).** Rather than a lazy root re-export
    (ADR-084 rejected it: the root never imports `passwords` or `middleware`), the rule is: a
    package whose root must stay Django-free exposes its Django-loading modules by their own path.
    The dependency-rules test lists them in `PUBLIC_FRAMEWORK_MODULES`
    (`engine.security.middleware`, `engine.security.passwords`) and
    `public_framework_module_problems` checks each entry is a scanned module of a package with
    `__all__` that imports Django and that its package root never imports. Both known internal
    imports and the last known ticket name are deleted; the tables are empty.
13. **Test server (APP-TESTS-08) and tests.** `tests/engine/admin/admin01a1/browser_fixture.py` is
    `tests/support/workbench_server.py` (typed for mypy strict), run as `python -u -m
    tests.support.workbench_server` by the one constant `WORKBENCH_SERVER_MODULE` in
    `frontend/tests/shell.spec.ts`; `test_workbench_server.py` ties the constant to the module.
    The workbench tests move to `tests/engine/workbench/` unchanged except imports, module aliases
    and patch targets (regrouping is CODEORG12B's). The catalog oracle `registry_inputs` is loaded
    with `importlib.util.spec_from_file_location`, without touching `sys.path` (APP-TESTS-07).

## Consequences

- Changed assertions, intent kept: `test_snapshot_and_terms` asserted `prepared.response()
  .status_code == 200` and now asserts `prepared.release()` is the whole body (bytes); two direct
  `read.response()` refusal calls are `read.release()`; eight patch sites (seven tests and one fixture helper) use `RegistrationRead.release`
  instead of `.response`; `test_source_pin_and_typed_overlay_before_images` calls
  `documents.pinned_document` (the pin check moved there) instead of `capability_catalog._document`.
  In the dependency-rules test the three pinned-name controls use a seeded known internal import
  of `engine.security.tokens` (no live entry is left) and `internal-module-import-from-package`
  imports `tokens` (`passwords` is public now); six controls are added for the new rule.
- Every route, status, header (CSP, no-store), cookie, body, CSRF/Origin/Fetch-Metadata decision,
  session behaviour and registration release decision is unchanged: a seeded, clock-fixed
  differential over 315 exchanges differs only in the seven shell pages, by exactly the copy
  above (docs/build/reports/CODEORG12A-proof/).
- A pinned workbench document holding a non-integral number would now be converted by
  `json_instance` (or refused when inexact) instead of read by stdlib `json`; none does, and a
  change to one changes its pin.
- `engine.security.middleware` and `engine.security.passwords` are public API: renaming them is
  a public change (conventions rule 12).

## Alternatives considered

- **Expose the password bounds and the security settings from `engine.security` lazily.**
  Rejected: the contract of the security root (ADR-084) is that it never imports either module,
  and `BrowserSecurityMiddleware` is named by its module path anyway.
- **Keep the two known internal imports under a later ticket.** Rejected: no later ticket owns
  them; they describe permanent, legitimate imports.
- **Normalize the template whitespace.** Rejected: the contract requires byte-equal pages.
- **Keep `response()` on the read object.** Rejected: APP-15 moves response building to the view.

## Revisit trigger

ADMIN01A2 or ADMIN01B change the shell copy or templates; a third framework-loading public
module; ADMIN02's durable identity adds the `workbench → database` edge; CODEORG14 types the
server protocol.
