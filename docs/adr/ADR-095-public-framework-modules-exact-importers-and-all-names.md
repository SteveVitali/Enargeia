# ADR-095 — Public framework modules: exact workbench importers and `__all__` names only

- **Date:** 2026-11-27
- **Status:** Proposed
- **Ticket:** CODEORG12A (115p), B45 (repair round of PR #53)
- **Requirement ids:** B45; CODEORG12A AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115p_CODEORG12A__engine-workbench-package.md; ADR-094 §12 (narrowed here,
  not rewritten); ADR-084 §2–§5; ADR-070 §3 (no Django below the workbench); conventions rules
  1, 10, 23, 25 and 31
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

ADR-094 §12 made `engine.security.middleware` and `engine.security.passwords` public framework
modules and excused every import of them from outside the security package
(`if found.target in tree.public_modules: continue`). The independent review and a second
security audit of PR #53 found the exemption checked neither the importer nor the imported
names. Each of these was flagged by the base tree's known-internal-import rule and passed at the
pushed head: `from engine.security.passwords import hash_password, check`;
`from engine.security.middleware import _django_csrf_ok, _headers, django_settings`;
`from engine.security import middleware` then `middleware._django_csrf_ok`;
`from engine.security.middleware import browser` (an internal module through a re-export); and an
`engine.database` module importing `engine.security.middleware`. The review also found that
`tests/engine/workbench/test_page_copy.py` kept its own eleven-prefix ticket pattern and scanned
only the public GET pages.

## Decision

1. **Exact importers.** Each `PUBLIC_FRAMEWORK_MODULES` entry is a `FrameworkModule(reason,
   importers)`. Only the listed production modules may import it from outside its package:
   `engine.workbench.settings` for `middleware`, `engine.workbench.account_forms` for
   `passwords`, the two importers that need them. This is narrower than a layer rule (any
   workbench module), which was the other option. Inside the package nothing changes
   (`identity.sessions`/`signup` import `passwords`). Tests and `tests/support` stay free to
   import anything (ADR-069 §2).
2. **`__all__` names only.** An excused import takes only names of the target module's own
   literal `__all__` (the last top-level binding, a list or tuple of strings; a computed one
   excuses nothing): imported names (`from M import a, b`; `*` is never one), or for a module
   bound to a simple name (`from engine.security import middleware`,
   `import engine.security.middleware as m`) the attributes read through it, provided the name
   is used for nothing else (no `getattr(m, ...)`, no passing it on). A dotted plain or dynamic
   import of the module binds no name the scan can follow and is not excused. A name that is a
   submodule or a re-export (`browser`) is not in `__all__` and is refused.
3. **The table stays honest** (`public_framework_module_problems`, in addition to ADR-094's
   checks): each entry declares a literal `__all__`; each listed importer is in the workbench
   layer (`FRAMEWORK_IMPORTER_LAYER`, the one layer that loads Django, architecture.md "No Django
   below the workbench") and actually imports the module (a stale importer is reported).
4. **One ticket-ID token.** `TICKET_PREFIXES`/`TICKET_TOKEN` move from the dependency-rules
   module to `tests/support/ticket_ids.py` (rule 23: shared test code is imported from
   `tests.support`, never from another test module); the dependency-rules test imports it and
   keeps its manifest/design-contract proof, and `test_page_copy.py` uses it. The copy check
   scans the copy tables (`messages.TITLES`/`MESSAGES`/`ERRORS`/`PASSWORD_ENTRY_ERROR`), the
   real module labels (`routes.MODULES`), every served shell module page, the reauthentication
   and sign-out forms, the pages after each POST (signup, sign-in, reauthentication, sign-out),
   the failed sign-in and reauthentication and the lost-session state.

## Consequences

- Tests only; runtime bytes are unchanged. The live tree passes; the six ADR-094 controls are
  kept (three of them now seed `FrameworkModule("seeded", frozenset())` instead of a string).
- Eleven seeded unexcused imports (the five review probes plus aliased-module, star, handed-on
  module object, dotted, dynamic and unlisted-workbench-module forms), two importer-list
  controls, a computed-`__all__` control and a positive control are added; each probe fails
  with the narrowing reverted on an isolated copy (run ledger, repair round).
- A future workbench module that needs a framework module adds itself to that entry's
  importers in the same change; ADMIN01A2/ADMIN01B do so if they need one.
- The copy check now catches every manifest prefix (`RUNTIME02`, `READ01`, ...), not eleven.

## Alternatives considered

- **Layer rule (any `workbench` module may import them).** Rejected as wider than needed: two
  exact importers exist and a new one is a reviewed table change.
- **Names only, any importer.** Rejected: an `engine.database` importer would load Django below
  the workbench (ADR-070 §3) without a layer violation (`database → security` is allowed).
- **Import the token from the dependency-rules test module.** Rejected by rule 23.

## Revisit trigger

A third public framework module or a new importer of one; a public framework module whose
`__all__` stops being a literal; a Django adapter moving into `engine.workbench`; CODEORG12B
regrouping the workbench tests (the copy check keeps its states).
