# ADR-074 — CODEORG02 repair: live map check, pinned names on known departures, synthetic re-exports and the run-time pg rule

- **Date:** 2026-11-26
- **Status:** Accepted
- **Ticket:** CODEORG02 (115f), B45; repair round after the independent review of draft PR #39 at c949bd53
- **Amends:** ADR-073 §1, §2, §8 (ADR-073 is pushed and stays unchanged; this record adds to it)
- **Requirement ids:** B45; CODEORG02 AC1, AC2, AC4, AC6 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115f_CODEORG02__test-support-guardrails-and-tooling-foundation.md
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

An independent review of the CODEORG02 draft found no major issue. It did find four gaps between
ADR-073's guards and the contract:

1. The contract's control "a seeded unmapped module fails `check_review.py map` from `make lint`"
   could not fire. `map` reads the reviewed commit `df428f29` through Git, not the working tree,
   so an added `engine/foundation/fund04/unmapped_new.py` still passed. The run ledger's evidence
   for this control (a map-data copy without one row) tested a different fact.
2. Deleting the stale-entry check for `KNOWN_INTERNAL_IMPORTS` left every test green.
3. Known departures were keyed by module pair, not by imported name. A new name behind a listed
   pair passed. Three probes showed it:
   - `fund03.isolation` taking `install` from `fund02_1`;
   - `admin01a1.urls` taking another name from `fund03.identity`;
   - the workbench taking `run_c202_adapter` from `engine.data.data00f0`. That import reaches the
     synthetic layer through the schema package's re-export, which the schemas layer allows.
4. The dated AGENTS.md note and the PR body said conftest files declare fixtures only. Area
   conftests still export helpers that tests import, and test modules still import other test
   modules.

## Decision

1. **A live map check in `make lint`: `check_review.py live`.** It reads every Python file under
   `engine/` in the working tree, tracked or not. Each module must be one of:
   - a module row's `old` or `new` name;
   - a planned file (a `file` row whose `new` is an engine `.py`);
   - inside a target-layout package (a `layers` prefix other than the root `engine`).

   A new module in a package that a move ticket will move fails. So does a new top-level module.
   New modules in the target packages pass, because they are already in their final place, and
   the dependency-rules test assigns them a layer. `map` is unchanged and still checks the plan
   against the reviewed commit. The contract's control now goes through `make lint`: with the seed,
   `map` passes and `live` fails. The self-test adds controls for the working tree, each seeded
   kind, the empty tree and the command line.
2. **Known departures pin the exact names they take.** `KnownEdge` gains `names`. These are the
   names its importer takes from the target today (`names_taken`):
   - for `from M import a, b`, the imported names;
   - for a module import bound to a simple name, the marker `(module)` plus every attribute the
     importer reads through that name.

   Both rules (`KNOWN_EDGES`, `KNOWN_INTERNAL_IMPORTS`) compare the names taken now with the
   pinned names. A name taken beyond them is a new violation. A pinned name that is no longer
   taken is stale, and the named ticket unpins it. A whole entry that no longer occurs is still
   reported as before. A plain dotted `import a.b.c` with no alias is pinned as `(module)` only,
   because attribute chains through it are not tracked. No such import exists in the known lists
   today.
3. **The case-harness re-exports are synthetic.** `SYNTHETIC_REEXPORTED_NAMES` lists the 12
   names that `engine.data.data00f0` re-exports from `adapter`, `assignments` and `member_order`.
   A test checks that the list equals what the pinned re-export edges take. Outside the package
   and the synthetic layer, production code must not:
   - take one of these names from the package;
   - star-import the package;
   - import the package as a module, unless it reads only non-synthetic attributes.

   Such an import is reported as a synthetic import. The workbench's existing
   `InstanceError, json_instance` import stays allowed (negative control). CODEORG10A removes the
   re-exports and these entries together.
4. **Other import-scan hardening.** `import_module` imported under an alias
   (`from importlib import import_module as load`) is a dynamic import. `ALLOWED` must equal
   module-map.json `allowed` exactly.
5. **The `pg` marker rule also runs when each test finishes.** The collection hook sees only the
   static fixture closure. A root autouse fixture, `_pg_marker_at_run_time`, fails a test that
   reached `pg_dsn` or `pg_cluster` without `pg`, through `request.getfixturevalue` or through a
   fixture that does so. The rule is `tests.support.postgres.unmarked_server_use`. The test reads
   `request.fixturenames` after it finishes. A subprocess pytest session loads this checkout's
   root conftest as a plugin, with stand-in server fixtures, so no server starts. It checks that
   the wired collection hook and the run-time fixture both reject unmarked tests, and that a
   marked test passes.
6. **One root, compared resolved.** Under a symlinked checkout, pytest's `rootpath` keeps the
   link path and `REPO_ROOT` is resolved. The root test now compares resolved paths, and the
   registered root conftest is found under either path. It failed before this change under
   `--rootdir <symlink>`.
7. **AC1 is partly met, not met.** The contract's sentence "conftest files declare fixtures only"
   is met for the support code CODEORG02 moved (root harness, repository root, codec guard,
   Django settings), and the support-import scan enforces it. It is not met for the area helpers:
   - conftests export helpers that tests import (fund04 21 top-level names, fund03 13 including
     `ROUTES` and `make_owner`, the workbench `ORIGIN`/`T0`, and the database, codec, schema and
     synthetic conftests);
   - nine workbench modules import `test_mount`;
   - other test modules import each other (fund03 `test_challenge_transitions`, the data00f0
     `test_adapter`/round chain).

   FOUNDATION-TESTS-04 lands them "CODEORG02 (support package, rule), area tickets". They are
   now the DEFERRALS row D-CODEORG02-1, with each area's landing ticket. Conventions rule 23 keeps
   its general import scan as a planned check, owned by the last of those tickets.

## Consequences

- Each move ticket now also updates the pinned names of the entries it touches. A new import
  behind a known pair needs its own justification and entry.
- `make lint` runs `check_review.py live`. Any new engine module outside the target packages
  needs a map row in the same change, until the old packages are gone.
- The `make test-pg-teardown` probe reaches `pg_dsn` through `request.getfixturevalue`, so the
  run-time rule caught it as unmarked. It now carries `pytestmark = pytest.mark.pg` and registers
  the marker with `--strict-markers -o markers=…` in its separate session. Its assertions are
  unchanged.
- Every test gets one more autouse fixture. It does nothing during setup and reads only the
  request's active fixture names at teardown.
- The PR body's AC1 row and the AGENTS.md note are corrected by a dated note. The old note is
  not rewritten.

## Alternatives considered

- **Record the `map` control as a deviation.** That would leave a new module in a moving package
  unchecked until its move ticket. The live check is small. It reuses the map data and the
  checker's module naming, so it was preferred.
- **Make `map` read the working tree.** `map`'s simulation and orphan-consumer checks are defined
  against the reviewed tree, and changing its input would invalidate them. Rejected.
- **Bar every module import of the schema package outside it.** That is stricter than needed.
  Reading the attributes is enough today, and every current module import in the tree has a
  simple binding.
- **Use `pytester` for the wiring control.** It enables a plugin for the whole suite. A subprocess
  session with the root conftest as a plugin tests the same wiring without that. Rejected.

## Revisit trigger

A move ticket needs a departure that the pinned names cannot express, for example a re-export
used through a dotted import chain. The old packages are all removed (CODEORG10B/12A), so `live`
reduces to the target-package test. A later ticket needs dynamic fixture use that the run-time
rule misreads.
