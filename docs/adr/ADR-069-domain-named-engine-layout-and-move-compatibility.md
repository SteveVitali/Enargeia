# ADR-069 — Domain-named engine layout, dependency rules and move compatibility

- **Date:** 2026-11-26
- **Status:** Proposed
- **Ticket:** CODEORG01 (115c), B45; implemented by the corrective tickets CODEORG02–CODEORG14
- **Requirement ids:** B45; CODEORG01 AC2, AC3, AC5 (no canonical REQ id changes owner)
- **Spec:** docs/build/planning/v09/code-organization/directive.md §2, §3, §6, §7
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

Production packages are named after the tickets that created them: `engine/foundation/{fund01_1,
fund01_2,fund02_1,fund02,fund03,fund04,amend01}`, `engine/data/{data00j0,data00f0,data00f1}`,
`engine/semantics/sem00f` and `engine/admin/admin01a1`. Public symbols repeat the pattern
(`j0_registry`, `f0_validator`, `prepare_a3_inputs`, `run_c202_adapter`, `UNAVAILABLE_UNTIL_OPS01`).
Finding a capability needs the ticket crosswalk in AGENTS.md. The layering is also tangled: database
isolation sits in the security package and imports the storage installers, row-security imports it
back, the use-policy evaluator imports security (and so Django) for a one-method Protocol, and the
schema registry is split in two by ticket. The full evidence is in
`docs/engineering/code-organization-review.md` and `docs/engineering/review/findings.json`.

Two identities encode the current package location:

- `artifact_path` in the core-schema base/tail and storage-schema artifact identities
  (`engine/foundation/fund01_1/artifact.py:53`, `fund01_2/manifest.py:54`,
  `fund02_1/artifacts.py:60-77`). It is a binding field of the installation evidence that
  `verify_installation_evidence` compares, and `fund02_1` derives its resource name from it.
- `MIGRATION_LOCK_KEY`, the advisory-lock key hashed from
  `b"enargeia:fund01.2:j1-integrated-installation"` (`fund01_2/installer.py:65-69`).

Installation evidence is returned to the caller and never persisted: no installer writes it to the
database, and no deployment exists (D-FUND01.2-1, D-FUND02.1-1 are open). The bytes, SHA-256,
statement and sequence digests and the database definition digests do not depend on the path.

## Decision

1. **Target layout.** `engine/` holds one package per domain responsibility:
   `codec` (canonical JSON, digests, typed refs, literals, JSON pointer, pinned-document loading),
   `control` (the current-control witness interface), `database` (`core_schema`, `storage_schema`,
   `isolation`, `row_security` and the shared migration modules), `security` (permissions, context,
   authorization, identity, tokens, passwords, service credentials, browser transport policy and the
   Django middleware module), `use_policy`, `schemas` (pinned schema documents, one registry, one
   validator), `synthetic` (the synthetic-fixture realm: review journey, contract cases, corpus) and
   `workbench` (the Django engineering workbench). `engine/checkout.py` is the single locator for
   checkout-only repository files. The exact map is `docs/engineering/module-map.json`; the
   guide is `docs/engineering/architecture.md`.
2. **Dependency rules.** Allowed package dependencies (everything else is forbidden):
   `security → control, codec`; `database → security, control, codec`;
   `use_policy → control, codec`; `schemas → codec, checkout`;
   `synthetic → schemas, codec, checkout`; `workbench → security, schemas, control, codec, checkout`;
   `codec`, `control` and `checkout` depend on no engine package. No production package imports
   `engine.synthetic`. Tests may import anything; production never imports `tests`.
   CODEORG02 enforces this with one dependency-rules test over a declared layer table.
3. **Public API.** Each package's `__init__.py` declares its public API in `__all__`; code outside
   a package imports only from that package (one import path per symbol). Framework entry points
   named by dotted string (Django settings, URLconf, middleware, `python -m`) are public modules and
   are listed in architecture.md.
4. **Ticket IDs.** Production paths, module names and public symbols never contain ticket IDs.
   Design-contract IDs (C201, C202, D201, D202, E201, F1–F6, J1, G3, A3, O207/O208) are allowed as
   constants, data values and type names when they name the external contract (for example
   `C202ArtifactRef`, whose wire `kind` is the C202 identity), never as package names. Ticket IDs
   stay valid as data only in fields that are explicitly provenance (for example the schema
   selection provenance values `DATA00J0`/`DATA00F0`).
5. **artifact_path is re-pinned.** `artifact_path` keeps its meaning — where the packaged bytes
   live in the repository — and changes to the new path when CODEORG04 moves the SQL. Content
   identity (`sha256`, byte and line counts, statement counts, `sequence_sha256`, `source_path`,
   `source_sha256`) and every database digest stay byte-identical. Evidence recorded with an old
   path is refused by the existing evidence verifier with its existing error; CODEORG04 adds a test
   for that refusal and re-verifies every content pin before and after.
6. **The migration lock key keeps its preimage.** The bytes
   `b"enargeia:fund01.2:j1-integrated-installation"` are a frozen identifier, not a name. The
   constant moves to `engine/database/migration.py` with a comment saying so; its value never
   changes with a rename.
7. **No compatibility aliases.** Each corrective ticket moves code and every consumer (imports,
   dotted strings, resources, tests, Makefile/CI, AGENTS and guides) in one commit series and
   leaves no shim. Historical scripts under `docs/build/**` that import old paths are append-only
   records and are not rewritten; they are not supported entry points. A shim would need an actual
   consumer, one authoritative implementation and a removal condition (directive §7); none exists.
8. **Identity-sensitive objects move, never copy.** Seals, sentinels, singletons, caches and classes
   compared by identity (`context._MINT`, `authorization._SEAL`, `services._AUTHENTICATED`, the
   use-policy `_SEALED` map, `CONTROL_UNAVAILABLE`, `PROFILES`, the registry/validator singletons,
   the corpus seal) exist exactly once after each move; tests that assert `is` keep passing unchanged
   in intent.

## Consequences

- Navigation follows responsibility: `engine/security/identity/` for sessions, `engine/codec/` for
  digests, `engine/schemas/validator.py` for schema validation, `engine/workbench/views/` for the
  transport. The ticket crosswalk survives only as history in module-map.json and ADRs.
- Thirteen corrective tickets touch every engine module once or twice before ADMIN01A2. Each is
  independently reviewable and revertible by ordinary `git revert`.
- Evidence recorded before CODEORG04 with old `artifact_path` values no longer verifies. Only
  throwaway test databases and committed run ledgers hold such evidence, and the ledgers are
  history, not inputs.
- ADRs 001–068 and executed ticket contracts keep their old paths. Readers use module-map.json to
  translate; dated notes, not rewrites, point to it.

## Alternatives considered

- **Keep `artifact_path` as a frozen provenance string and look the resource up separately.** It
  would leave a field that names a path that no longer exists, forever. Rejected because no stored
  evidence needs it and content identity does not depend on it.
- **Re-derive the lock key from the new package name.** Changes a database-visible identifier for
  cosmetic reasons and would let an old and a new installer run concurrently without excluding each
  other. Rejected.
- **Temporary alias packages under the old names.** Two import paths and a second module object
  risk splitting singletons and seals; there is no external consumer to protect. Rejected.
- **Move all synthetic-fixture code to `tests/`.** Clean for today, but DATA03B (production) is
  planned to consume the generation inputs and the workbench serves the `synthetic-fixture` realm.
  Rejected in favour of a named `engine.synthetic` package that production may not import.
- **One ticket per package, or one giant move.** Per-file tickets fragment shared decisions; one
  move exceeds a fresh worker's context. Rejected in favour of thirteen cohesive tickets.

## Revisit trigger

A deployment or durable store starts persisting installation evidence; a second Django application
or a public HTTP API needs a shared web package; DATA03B decides not to consume
`engine.synthetic`; or a corrective ticket finds a consumer that requires a compatibility alias.
