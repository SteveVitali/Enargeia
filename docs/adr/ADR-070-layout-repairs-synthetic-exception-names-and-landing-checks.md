# ADR-070 — Layout repairs: the one synthetic-import exception, SQL vs JSON Schema names, Django-free installers and checkable landings

- **Date:** 2026-11-26
- **Status:** Proposed
- **Ticket:** CODEORG01 (115c), repair round after the grouped independent review; amends ADR-069
- **Requirement ids:** B45; CODEORG01 AC1–AC5 (no canonical REQ id changes owner)
- **Spec:** docs/build/planning/v09/code-organization/directive.md §2, §3, §6, §7; ADR-069
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The independent review of CODEORG01 found the ADR-069 layout coherent (no hidden cycle, no second
owner; §5–§8 safe) but raised points ADR-069 cannot be edited to fix, because it is pushed:

1. ADR-069 §2 says no production package imports `engine.synthetic`, yet its own Alternatives and
   D-DATA00F1-4 say DATA03B (production) consumes the prepared A3 generation inputs at its trusted
   adapter boundary. The rule and the plan contradict each other.
2. "schema" names three things: `engine.schemas` (JSON Schema), `engine.database.core_schema` /
   `storage_schema` (SQL DDL) and `engine.use_policy.record_schemas` (JSON Schema for policy
   records). Conventions §4 forbids one name with two meanings.
3. `database → security` is allowed for `tenant_transaction`'s sealed `Decision`. Today importing
   any `engine.foundation.fund03` module runs its `__init__`, which imports `identity` →
   `passwords` → Django. Moved as is, every installer import would load Django.
4. ADMIN02 will persist identity (D-FUND03-2). The layer table must say where that store lives.
5. The `check_review.py landed` gate could not verify most corrective tickets (delete rows always
   failed, test-only and frontend tickets had no rows, two tickets passed on the unchanged tree),
   and the planned map disagreed with some contracts.
6. The thirteen corrective contracts underestimated their runs (fixed reading and ADR loads were
   left out). Five are split.

## Decision

1. **One named exception to "production never imports `engine.synthetic`".** Exactly one production
   module may import from `engine.synthetic`: the fixed A3 fixture adapter that DATA03B creates.
   It may import exactly `prepare_generation_inputs`, `GenerationInputs`, `GenerationInputsError`
   and `HistoricalScopeUnavailable` from `engine.synthetic.corpus`, and nothing else. It receives
   the sealed corpus from its caller (a test or the synthetic-realm runner); it never loads the
   review journey or builds a corpus itself. `prepare_generation_inputs` still refuses any corpus
   that is not `passed`, so the exception cannot carry unsealed fixture data into production code.
   DATA03B records the adapter's dotted path in two places in the same commit: the
   `import_exceptions` row of `docs/engineering/review/module-map.json` and the exception table of
   `tests/architecture/test_dependency_rules.py`. CODEORG02 builds that table empty and makes it
   fail closed: an entry with no exact importer, other names, a second importer, or a missing ADR
   fails the test. The workbench and every other production package stay forbidden.
2. **One meaning for "schema" in package names.** In Python package and module names, "schema"
   means JSON Schema only (`engine.schemas`, `engine.use_policy.record_schemas`). The SQL
   installers are named after what they install: `engine.database.core_contract` (the J1 core
   contract objects in `g2_contract`/`j1_contract`) and `engine.database.storage` (the platform
   overlay and the D201 engine storage objects). The fixtures follow: `core_contract_db` /
   `CoreContractDb` (was planned as `core_schema_db`), `storage_db` (unchanged). The symbols follow:
   `CORE_CONTRACT_CHANGES`, `core_contract_change_problems`. In prose, PostgreSQL namespaces are
   "database schemas". Database identities (schema names, roles, SQL bytes, digests) do not change.
3. **Installers never import Django.** `engine/security/__init__.py` imports only Django-free
   modules eagerly (`permissions`, `limits`, `context`, `authorization`, `tokens`,
   `service_credentials`, `browser`). It exposes `IdentityAuthority` and the other identity names
   through a module-level `__getattr__` (PEP 562), listed in `__all__`. `engine.security.middleware`
   and `engine.security.passwords` are never imported by the package root. So
   `import engine.database.isolation` (which needs `engine.security.Decision`) and the other
   installers do not load Django. CODEORG06 adds a test that runs in a child process (the suite
   configures Django globally, CODEORG02). It imports `engine.database`, its four installers,
   `engine.use_policy`, `engine.control` and `engine.codec`, then asserts `"django" not in
   sys.modules`.
4. **The durable identity store lives in `engine.database`.** CODEORG07 gives
   `engine.security.identity` a store interface (`store.py`), with the in-process store behind
   it. ADMIN02 implements the PostgreSQL store in `engine/database/` (`database → security` is
   allowed: it implements a security interface on database connections). The workbench wires the
   store, so ADMIN02 adds `workbench → database` to the layer table by its own ADR. That edge is
   cycle-free (no package imports `workbench`, and `database` does not depend on `workbench`).
5. **Landings are checkable.** The module map gains `file` rows (move, merge, create, delete) for
   planned file moves, splits, test regrouping and frontend moves. Delete rows check that the old
   path is gone. `retained_references` names the few literals a ticket keeps on purpose (the
   historical pre-AM-01 overlay record and the old-`artifact_path` refusal test of §5 of ADR-069).
   `check_review.py map` simulates an ideal landing of every ticket in chain order on an in-memory
   copy of the reviewed tree. It fails if a row is already satisfied before its ticket (a vacuous
   check), if a row cannot be applied, or if the ideal landing still fails `landed`. CODEORG02
   runs `inventory`, `map` and `test_check_review.py` in `make lint` and CI.
6. **Ticket ownership aligned with the contracts.** CODEORG06 moves `identity.py` whole to
   `engine/security/identity.py`, and CODEORG07 replaces it with the `identity/` package.
   `engine/foundation/__init__.py` is deleted by CODEORG08 (with `fund04`, its last subpackage).
   `engine/data/data00f0/__init__.py`, `engine/data/__init__.py` and their removed re-export edges
   belong to CODEORG10, the ticket that removes the package. The D201 contracts digest has one
   owner, `engine.codec.conformance.D201_CONTRACTS_SHA256`. CODEORG09 makes its two other users
   (`engine.schemas.documents` and `engine.database.storage`) import it.
7. **Split corrective tickets.** CODEORG03, 05, 11, 12 and 13 become 03A/03B, 05A/05B, 11A/11B,
   12A/12B and 13A/13B, each at a coherent seam (production move vs test regrouping; migration
   modules vs PostgreSQL test support; schema tests vs synthetic tests). The chain is CODEORG02,
   03A, 03B, 04, 05A, 05B, 06, 07, 08, 09, 10, 11A, 11B, 12A, 12B, 13A, 13B, 14, then ADMIN01A2. IDs
   that are not split keep their numbers. The re-estimates are in
   `docs/build/planning/v09/code-organization/corrective/proposed-integration.md`.

Everything else in ADR-069 stands, including §5 (`artifact_path` re-pin), §6 (lock-key preimage),
§7 (no aliases) and §8 (single objects). ADR-069 §2's dependency list is read with §1 above. Its
"CODEORG02–CODEORG14" means the split chain in §7 above.

## Consequences

- The rule "production never imports `engine.synthetic`" holds with one audited, named exception
  that the dependency-rules test enforces by exact importer and exact names.
- A reader seeing "schema" in a Python name knows it is JSON Schema; SQL installers say what they
  install.
- Installers and the use-policy evaluator can be imported without Django, and a test proves it.
- Every corrective ticket's `landed` check is shown able to pass (ideal landing) and able to fail
  (each change row fails before its ticket; the self-test leaves one row unlanded) before any
  ticket starts.
- Eighteen corrective tickets instead of thirteen; each stays within the measured window.

## Alternatives considered

- **Redefine DATA03B so that only tests compose the inputs** (the adapter takes a structural value
  and never imports `engine.synthetic`). This is cleaner, but it changes an accepted DEFERRALS
  consumer description (D-DATA00F1-4), and DATA03B's contract is not CODEORG01's to rewrite.
  Rejected for now; DATA03B may still choose it, and then the exception row is removed.
- **Keep `core_schema`/`storage_schema` and document the two meanings.** Rejected: conventions §4
  exists to stop exactly this.
- **Lazy-import `Decision` inside `tenant_transaction`.** It would hide the edge from the
  dependency test and leave the package root heavy. Rejected in favour of a light package root.
- **Keep thirteen tickets and rely on preflight to stop oversized runs.** Rejected: the honest
  estimates exceed the window for five of them, and a split decided at preflight time is worse
  than one planned now.

## Revisit trigger

DATA03B decides not to import `engine.synthetic`; a second production consumer of synthetic
inputs appears; ADMIN02 chooses a different home for the durable identity store; or a corrective
ticket finds that a `landed` row or a split seam does not match the code.
