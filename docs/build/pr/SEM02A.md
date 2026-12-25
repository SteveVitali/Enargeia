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

## Repair round 1 (ADR-186)

The independent review (CHANGES REQUIRED) and the adversarial audit found invariants ADR-185 claimed that did not
all hold. Fixed, each with a test that fails on 55842ad8 and a removal mutant on an isolated copy:

- **Operator binding re-judged** (MAJOR-1, F1): a transform's `operator_contract_ref` must be reviewed and at least
  one registry version binding it must be current, at create (`operator_registration_stale`, `reference_*`) and at
  every read (`cited_stale:<registry id>`). A record citing a stale record of this owner is refused `cited_stale`;
  one that can no longer be bound reads `unavailable` with the reasons named (E201 has no `disabled`).
- **Trusted handle** (MAJOR-2, F3): selectors are parsed structurally (`[alias ":"] ("$source_record" | JSON
  pointer)`, anything else `selector_malformed`) in expression reads, `compose_key` transform components, extent
  endpoints and evidence selectors; the handle never reaches a key or an extent.
- **Served numbers** (F2, F8, NIT-1): a non-integer is recorded only as its float's shortest form, so the served
  document re-hashes to its digest and re-sending it round-trips; numbers are bounded at 64 digits of exact
  expansion (`1e4000` refused at decode).
- **Typed slots** (MINOR-1, F4): measure and uncertainty rules are pinned artifacts only; M16 killed.
- **Grammar agreement** (F5, F6) and **plain-input guards** (F7: shared, cyclic, tuple and over-deep inputs refused
  before any walk).
- D-DATA00F1-1 note (MINOR-2): SEM02A resolves none of the four references; the coordinator leg moves to SEM02B
  (138); the reference-form policy stays the operator's.

Three existing assertions changed with their intent kept (listed in ADR-186). Evidence: docs/build/runs/SEM02A.md,
"Repair round 1". Deferrals: notes on D-SEM02A-2, -4, -5, D-SEM03A-5 and D-DATA00F1-1; none opened or closed.

## Repair round 2 (ADR-187)

The focused re-review (READY WITH MINORS) found one new MINOR: a chain of `case` citations recursed once per link
with no bound, so a create past the interpreter's stack answered 503 `outcome_unknown` with nothing recorded and a
deeper read was a 500. Fixed: a record's citation depth (1, else one more than the deepest record it cites, a
transform counting its binding registry versions) is fixed at create, and a record deeper than
`MAX_CITATION_DEPTH` (32) is refused 422 `citation_too_deep` at the citing pointer before its chain is re-judged;
every read re-judges at most 32 records. Tests in process and over direct HTTP (a chain one past the bound, the tail
at the bound reads 200); five removal mutants killed on isolated copies. NIT-3: a further D-DATA00F1-1 note
(activation is SEM04A, 168; the trigger stays SEM02B, 138). NIT-1, -2, -4, -5 are listed in the run ledger,
unchanged. Deferrals: notes on D-SEM02A-4 and D-DATA00F1-1; none opened or closed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
