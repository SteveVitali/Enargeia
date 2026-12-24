PR-Identity: SEM02A

# SEM02A — Typed rules, transforms and pinned operator registry (SEM-C05)

Implements docs/tickets/134_SEM02A__typed-rules-transforms-and-pinned-operator-registry.md (chain row 134),
including the 2026-12-24T17:28:20Z dispatch note. Decision: ADR-185 (typed rules, transforms and pinned
operator registry).

Requirements: none (the packet's `requirements.json` is empty).

Acceptance layers:

- AC1, AC2 and AC3 are fixture-verified.
- AC-UI is met-engineered at **direct HTTP only**, across its states and negatives. There is no panel: the
  6 bytes of bundle budget left cannot hold the measured 179 bytes (D-SEM02A-3, with D-ADMIN01A2-2 and the
  expression editor D-ADMIN01A2-3).
- AC-AUTH is engineered: the closure test finds all 75 producer bodies present and nothing outside it is
  interpreted.

No operator, rule or transform is executed. Synthetic fixture success supplies no source, runtime, human or
production evidence.

## What changes

- **`engine.semantic_rules`** (layer `-> schemas, codec`; in process, tenant-private):
  - C202 `OperatorRegistryVersion` versions bind each operator of the closed 23-operator vocabulary (IR,
    condition and emission; no SQL, Python, shell or network) once, to exact reviewed contract and
    implementation artifacts and exact pinned schemas; a model operator is never deterministic.
  - C202 `TransformRule` versions bind exactly the contract a recorded registry version of the tenant binds
    for their operator, with that operator's own closed parameter variant (closed decoder; lookup, decimal,
    date, unit and key consistency).
  - C202 `SemanticRule` versions: conditions bounded (depth 32, 1024 nodes) with typed reference slots; the
    `$source_record` handle never feeds a deriving operator; extents never invent a known interval.
  - Every reference resolves exactly (never a latest fallback); cited artifacts are judged again at every
    read (`partial` with named omissions; unknown authority never `available`).
  - Server identity and the `logical-artifact/1` digest; exact decimals, never `repr(float)`.
- **`engine.workbench.semantic_rules`**: the six operations `e201_semantic_{rules,transforms,operator_registries}_{post,get}`
  over the shared protocol (`with_handler`, purpose `semantic rules`).
  - The shipped runtime has no owner connected, so every route is a typed 503.
  - A tenantless grant is 403 `platform_scope_required`; another tenant's record is 404.
  - A stale If-Match is 412; a lost answer is `outcome_unknown`.
- `engine.workbench.resources.servable` is now the one JSON form of an exact decimal (SEM03A's private copy
  removed, behaviour unchanged).
- The layer is added to the dependency rules, module map, review checker and architecture guide.

## Evidence

See docs/build/runs/SEM02A.md for the commands, test counts, mutants on an isolated copy, measurements and
the gap table. No grant, role, policy, schema object, pinned SQL or frontend byte is added (F-018, F-054).

## Deferrals

- Opened:
  - D-SEM02A-1: durable store;
  - D-SEM02A-2: production `PinnedArtifacts` seam, runtime connection;
  - D-SEM02A-3: panels and the expression editor (179 B measured, 6 B left) and the staging leg;
  - D-SEM02A-4: readings to confirm;
  - D-SEM02A-5: transport limits (a 23-operator registry version is 20,137 bytes; F-055, F-056).
- Notes: D-ADMIN01A2-2, D-ADMIN01A2-3, D-REPAIR01B-1, D-ADMIN01B-4, D-SEM01B-8, D-SEM03A-5.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
