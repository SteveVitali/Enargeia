# ADR-097 — Import-scan limits, fixtures-only conftests, and the time limit under an ignored SIGINT

- **Date:** 2026-11-27
- **Status:** Proposed
- **Ticket:** CODEORG12B (115p.B) repair round, B45
- **Requirement ids:** B45; CODEORG12B AC1–AC3 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115p_CODEORG12B__workbench-tests-by-behaviour.md; D-CODEORG02-1;
  ADR-096 §7 and its Consequences, ADR-092 §1 (and the ADR-091 §5 assumption it kept), both
  amended here (ADR-096 and ADR-092 are pushed and stay unchanged); conventions rule 23
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

An independent review of CODEORG12B (draft PR #54, head 13727a7e) found no major issue and three
gaps in what ADR-096 and conventions rule 23 claim:

1. The general test-module/conftest import scan (`imports_of_test_modules`, through
   `tests.support.imports.imported_modules`) missed three in-scope forms, none present in the
   tree: `importlib.import_module(name="tests…test_x")` (only positional arguments were read),
   a relative `__import__("", globals(), None, ["test_x"], 1)` (a `level` above 0; the package
   argument resolver could not resolve `globals()`), and `pytest_plugins += [...]`. Rule 23 said
   "[checked] (any import form)", which loading by file path and computed names also contradict.
2. Rule 23's "conftest files declare fixtures only" half was not checked:
   `tests/engine/codec/conftest.py` held `DESIGN`, two SHA-256 pins and `_pinned_bytes`;
   `tests/engine/database/core_contract/conftest.py` held `RefusedInSavepoint` and
   `_refused_in_savepoint`.
3. `tests/support/deadlines.py`'s `time_limit` refused with `RuntimeError` ("needs a Python
   SIGINT handler") when `SIGINT` was ignored before the first limit (`SIG_IGN`, the disposition
   a non-interactive shell gives a job started with `&`): every timing test failed there.
   ADR-092 §1 kept that refusal as an assumption.

## Decision

1. **Scan forms.** `imported_modules` reads a dynamic importer's name positionally or as `name=`
   (and `package=`, `fromlist=`, `level=` likewise), maps each alias to the importer it is, and
   resolves an `__import__` whose constant `level` is above 0 against the importing module's own
   package (`_relative`, as for `from . import`): its `globals` argument is taken to be the
   module's own, the form the compiler emits. `fromlist` entries are read for `__import__` only
   (`import_module` has none). `_plugin_entries` reads a module-level `pytest_plugins`
   assignment, annotated or augmented assignment, and `append`/`extend`/`insert` call.
2. **Out of scope, stated.** Not checked, by design: loading a file by path
   (`importlib.util.spec_from_file_location`, `runpy.run_path`, `exec` of read source) and a
   module name computed at run time (an f-string, a concatenation, a variable not bound to a
   constant). Both are named in `tests/support/imports.py`, the scan's module docstring and rule
   23, whose "(any import form)" is replaced by the exact list. A future use of either form is
   a review matter (the revisit trigger below), not a silent pass.
3. **Fixtures-only conftests.** The codec pins and the pinned read moved to
   `tests/engine/codec/support.py` (`C201_CONTRACTS_SHA256`, `C202_CONTRACTS_SHA256`,
   `pinned_bytes`; `DESIGN` was an alias of `tests.support.paths.ENGINE_PHASE2_DESIGN`, now used
   directly); the savepoint check moved to `tests/engine/database/core_contract/support.py`
   (`RefusedInSavepoint`, `savepoint_refusal`, renamed so it does not shadow the
   `refused_in_savepoint` fixture). Values, digests, fixture names and behaviour are unchanged.
   The rule, checked by `test_conftests_declare_fixtures_and_hooks_only` for every conftest under
   `tests/`: at module level a conftest holds only its docstring, imports, `pytest_plugins`
   assignments, functions decorated `@pytest.fixture`/`@fixture` (with or without arguments) and
   `pytest_*` hook functions. Anything else — a constant, a type alias (assignment or `type`
   statement), a class, a helper function (private ones included: no exception is made), a
   non-fixture decorator, a conditional block — belongs in a support module.
4. **The time limit under an ignored `SIGINT`** (amends ADR-092 §1). Before the first limit,
   `SIGINT` may have a Python handler (as before) or be ignored (`SIG_IGN`); `SIG_DFL` or a
   handler not installed from Python is still refused. While armed, the limit installs its
   handler in either case, so the watchdog's own `SIGINT` is attributed to its `TimeoutError`
   exactly as in ADR-092 §2–§3. A real `SIGINT` that arrives while the previous disposition was
   `SIG_IGN` is dropped (ignored, as it would have been) both in the body and on the exit path,
   instead of being raised. The previous disposition, handler or `SIG_IGN`, is restored when the
   last limit ends. ADR-092's other guarantees are unchanged: no `SIGALRM`, main thread only,
   the owned exit path, nested attribution, at most one watchdog signal in flight.
5. **Child-session disposition.** `test_deadlines.py`'s child pytest sessions start through a
   launcher that sets `SIGINT` to `SIG_DFL` (the interpreter then installs its default handler)
   or `SIG_IGN` and `exec`s the child (an ignored disposition survives `exec`, as a shell job's
   does), so each control states the disposition it tests instead of inheriting the outer
   session's. New controls (`sigint="ignored"`): a 5 s sleep under 0.2 s and an endless loop
   under 0.05 s each raise their `TimeoutError`, and afterwards the disposition is `SIG_IGN`
   again (a `SIGINT` sent then is dropped by the operating system); a real `SIGINT` in the body
   is dropped and the body completes; a real `SIGINT` during the exit is dropped and the exit
   restores `SIG_IGN`. `SIG_DFL` is still refused, before anything is armed.
6. **Nits.** Three comments that named the removed `test_mount.py`
   (`tests/harness/anonymous_volume.py`, `test_owner_eligibility.py`, `test_public_results.py`)
   now name `tests/engine/workbench/support.py` or say why the probe name differs.

## Assertions and evidence

No assertion is removed, weakened or rewritten; existing seeded controls, expected values and
digests are unchanged. New: 8 positive import forms × 3 importer kinds and 3 negatives in the
general scan's controls; the tree-wide conftest check with 11 seeded definitions and one
negative control; 4 deadline tests. Fail-before and removal receipts are
`docs/build/reports/CODEORG12B-proof/repair-controls.json` (run by `repair_controls.py` on
isolated copies, `engine.__file__` inside each): 6/6 new controls fail on the pushed head, and
14/14 mutations are decisive (name keyword not read, `level` not read, augmented plugins not
read, conftest check emptied; seeded `name=`, relative `__import__`, augmented plugin, conftest
helper and conftest type alias in real tree files; `SIG_IGN` refused again, not restored, a real
`SIGINT` raised in the body or at exit, child disposition not set).

## Consequences

- Rule 23 is [checked] for exactly what it lists, including the fixtures-only half;
  D-CODEORG02-1 stays DONE with a dated correction note in DEFERRALS.
- The timing tests pass when the suite runs as a background job (`bash -c '… & wait'`).
- A new conftest helper fails the architecture test; it goes to the area's `support.py`.

## Alternatives considered

- **Allow private conftest helpers used only by their own fixtures.** Rejected: both cases moved
  in a few lines, and a no-exception rule is simpler to state and check.
- **Narrow rule 23 instead of moving the helpers.** Rejected: the move was small and keeps the
  convention true as written.
- **Make `time_limit` install a handler for `SIG_DFL` too.** Not done: no runner starts tests
  that way, and re-delivering the default (terminate) action from Python changes the exit status
  semantics; it stays refused.
- **Re-raise a real `SIGINT` as `KeyboardInterrupt` under `SIG_IGN`.** Rejected: the process had
  asked to ignore it; raising would make a background run fail on a stray interrupt.

## Revisit trigger

A test or conftest that loads a module by file path or by a computed name; a conftest that needs a
non-fixture definition pytest itself requires; a runner that starts tests with `SIGINT` at
`SIG_DFL`.
