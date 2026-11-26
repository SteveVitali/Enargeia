# ADR-073 — Test support package and live dependency guards: layer table, known departures and the empty synthetic-exception table

- **Date:** 2026-11-26
- **Status:** Accepted
- **Ticket:** CODEORG02 (115f), B45; implements ADR-069 §2–§4, ADR-070 §1 and §5, ADR-071 §1
- **Requirement ids:** B45; CODEORG02 AC1–AC6 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115f_CODEORG02__test-support-guardrails-and-tooling-foundation.md
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

CODEORG02 turns the reviewed organization rules into checks that run on the live tree before any
engine package moves. The contract fixes the deliverables; it leaves these readings to the
implementation: how the layer table maps today's ticket-named packages, how today's departures
from the target rules are tolerated without weakening the rules, how the empty synthetic-import
exception table fails closed, how one codec allowlist table serves the guard's existing adverse
tests unchanged, which Django settings become the one test configuration, and where the
PostgreSQL harness's fault-injection seams live once `tests/conftest.py` declares fixtures only.

## Decision

1. **Layer table.** `tests/architecture/test_dependency_rules.py` maps today's module prefixes to
   the target layers of architecture.md (longest prefix wins). Packages map as a whole. A module
   maps on its own only where module-map.json gives it a different target layer *and* its
   package re-exports it, so the departure is an edge the plan already removes:
   `fund01_1.apply` (test support), `data00f0.adapter`/`assignments`/`member_order`
   (synthetic) and `data00j0.pointer` (codec). `fund03.isolation` stays with its package
   (security) until CODEORG04 moves it (`PENDING_LAYER_MOVES`), so today's
   security → database imports of the installers are visible known edges, as CODEORG04's
   acceptance criterion expects. A test compares every mapped module with module-map.json's
   target layer, and every table prefix must still name code. The "root" containers
   (`engine`, `engine.foundation`, `engine.data`, `engine.semantics`, `engine.admin`) match only
   themselves, so a new package missing from the table is reported, never silently "root".
   Imports include function-local ones and `import_module`/`__import__` calls with a constant
   name.
2. **Known departures, each owned.** Today's rule departures are listed, not allowed:
   `KNOWN_EDGES` (the module-map `removed_edges`, the security → database installer imports
   and `fund04.evaluate` → `fund03.authorization`), `KNOWN_INTERNAL_IMPORTS` (53 production
   imports of another `__all__`-declaring package's internal module) and `KNOWN_TICKET_NAMES`
   (the 12 ticket-named package directories). Every entry names a corrective ticket from
   module-map.json `tickets`. An internal import names the later of the importer's and the
   target's move tickets; an earlier move renames the entry. An entry that no longer occurs
   fails, so the ticket that removes a departure deletes its entry. The internal-module and
   synthetic rules apply to every module under `engine/` (production code, whatever its target
   layer, including `fund01_1.apply`); tests may import anything (ADR-069 §2). The owning
   package of an internal module is its parent package. A known edge may reach the synthetic
   layer only if it is one of the three pinned schema re-exports of the case harness
   (`SYNTHETIC_REEXPORT_EDGES`, a subset of module-map `removed_edges`); any other known edge
   with a synthetic target fails, so the known lists cannot bypass the exception table.
3. **Ticket-ID token.** A ticket prefix of the manifest followed by its number
   (`fund0…`, `data00…`, `ops01`, `human-h101`, `cap.1`, `gate-accept`, …), case-insensitive, in
   any production path segment: every file under `engine/` is scanned, not only Python. A test checks that every manifest ticket matches and that no
   design-contract ID (C201, D201, E201, F1, J1, A3, O207, …) does.
4. **The synthetic-import exception table is empty and fails closed.** A row may name only
   `engine.synthetic.corpus` and a non-empty subset of exactly the five ADR-071 §1 names; at most
   one row may exist; its importer must be an existing production engine module outside the
   synthetic layer (or under `engine/synthetic/`); it must cite ADR-070 and ADR-071; its names
   must equal exactly the names its importer takes from the module (an unused or over-broad row
   fails); and its importer may import only those names with
   `from engine.synthetic.corpus import …` (a module or dynamic import, or any other name,
   fails). The table must equal (names and ADR included) the module-map.json `import_exceptions` rows that record a dotted importer,
   so DATA03B adds its row to both in one commit; today the module-map importer is a placeholder
   and the table is empty. A production import of today's synthetic modules or of the future
   `engine.synthetic` package fails unless covered.
5. **One codec allowlist table.** `tests/support/codec_guard.ALLOWLIST` maps each reviewed module
   path to `ReviewedModule(reason, sites)`. `DUMPS_DIGEST_ALLOWLIST` and `DUMPS_DIGEST_SITES` stay
   as read-only views of it, so the codec's existing adverse tests keep their assertions with
   only the import line and the now-public names (`DigestScan`, `needs_digest_review`) changed.
   The codec owner is read from the codec package's module object, not a string.
6. **One test Django configuration.** `tests/support/django.base_settings()` is the
   configuration a full run used before (the security tests' settings, which always won), minus
   the four keys only the security tests need: `ALLOWED_HOSTS`, `ROOT_URLCONF`,
   `ENARGEIA_ROUTE_TABLE`, `ENARGEIA_TRUSTED_ORIGIN`. The security conftest adds those in a
   per-test `override_settings` layer and registers its `fund03_test_urls` module with
   `monkeypatch`. The workbench conftest keeps its `override_settings` layer and no longer
   configures Django. Consequence: running the workbench tests alone now uses the same base as
   the full run (MD5 hasher, no workbench `LOGGING`), where before it used the workbench settings
   module; the full-run behaviour is unchanged.
7. **Harness seams.** `pg_dsn` stays a fixture in `tests/conftest.py` (its `__wrapped__` is what
   the teardown tests run); its body is `tests.support.postgres.session_server`. The patch
   targets `_docker`, `_wait_ready`, `DSN_ENV` and the `shutil`/`subprocess` the body calls move
   to `tests.support.postgres`, and both consumers (`tests/harness/test_pg_teardown.py`, the
   `anonymous_volume.py` probe) patch that module.
8. **The `pg` marker rule.** A test whose fixture closure contains `pg_dsn` or `pg_cluster` and
   lacks `pg` fails collection (`pytest.UsageError`); the rule is
   `tests.support.postgres.unmarked_server_tests`.
9. **Library entry points.** The six checks become `tests/architecture/test_library_entry_points.py`
   with every original assertion; the `main` attribute check, which only the row-security tests
   had, now covers all five packages.

## Consequences

- Each move ticket updates the layer table, the known lists, the codec allowlist keys and the
  pending-move map in the same change; a forgotten entry fails as stale, a missing one as a
  violation.
- `make lint` runs Prettier `--check`, mypy on `tools/` and `tests/support/`, and the review
  checker's `inventory` and `map` (plus Ruff and strict mypy on `docs/engineering/review/`);
  `make test` runs the checker's self-test (about four minutes).
- Conventions rule 23's test-to-test import scan stays a planned check: today's
  `from .conftest import` uses belong to the area tickets (FOUNDATION-TESTS-04).

## Alternatives considered

- **Map every module individually from module-map.json.** Precise, but it would classify
  `fund03.isolation` as database before it moves and hide the security → database edge that
  CODEORG04 is required to remove. Rejected for the package-level table with named exceptions.
- **Allow today's departures through the rules (for example `use_policy → security`).** It
  would leave the rule permissive after the departure is removed. Rejected for owned, stale-
  checked entries.
- **Assert the exception table is empty.** It would force DATA03B to delete an assertion.
  Rejected for the equality with module-map.json, which is empty today for the same reason.
- **Keep the workbench's own Django configuration when its tests run alone.** That is the
  directory-dependent behaviour FOUNDATION-TESTS-06 removes. Rejected.

## Revisit trigger

A move ticket finds a departure the table cannot express; DATA03B records its adapter; a second
consumer of the codec guard needs a different allowlist shape; or a later ticket needs a
package-specific Django base setting that an `override_settings` layer cannot provide.
