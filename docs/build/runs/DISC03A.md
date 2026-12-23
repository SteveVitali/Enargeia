# DISC03A — versioned native contracts and connector qualification

Spec: docs/tickets/125_DISC03A__versioned-native-contracts-and-connector-qualification.md (incl. the 2026-11-17 amendment and the 2026-12-23T07:48:34Z coordinator dispatch note)
Base: 0c66acff (SEC01 tip 304223da + the coordinator's DISC03A dispatch commit)
Branch: disc03a-work (worktree /Users/stevenvitali/Enargeia-wt/disc03a); PR: opened by the coordinator (ticket-pr.py) → stevenvitali/enargeia-v09-sec01 while #69 is open
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent
Started: 2026-12-23T07:55:33Z (the run's first recorded `date -u`)
Closed: 2026-12-23T08:35:06Z
ci: pending (coordinator records at push)

## Deferrals read

docs/tickets/DEFERRALS.md: the row index and a keyword scan (DISC03A, DISC03, connector, native
contract, C201-UI03, c201_ui03, EgressPlan, D-SEC01-2, D-DISC01B-7, stream contract, native schema,
capability probe), every note naming them in full. Rows naming this work: D-DISC01A-6 (stream
member resolver), D-DISC01A-9 (stream member versions; the resolver must receive the tenant),
D-DISC01B-7 (readiness past `rights_reviewed`), D-DISC02-3 (acquire handler), D-DISC02-4 (no
networked source), D-SEC01-2 leg (a) (`EgressPlan` from qualified plans). LEDGER head read through
CURRENT STATE, OPEN FINDINGS, GATE DECISIONS and the last three PHASE LOG entries.

## Requirements

REQ-P2-DISC-0005 (owner DISC03A): MET-ENGINEERED(D-DISC03A-4) — engineered and fixture-verified,
mounted fixture (staging-verified) for AC-UI only; the runtime, source, native, human and autonomy
legs and the test refs stay at their gates.

## Plan

One library named by responsibility (dispatch note; never `engine/discovery/disc03a`),
`engine.native_contracts` (`-> admission, source_catalog, use_policy, egress, codec`): vocabulary,
documents (closed C201 decoders over the catalog's `C201Reader`), identity, registry
(`NativeContracts`), qualification (sealed `Qualification`, observation seam), egress_planning
(`plan_egress`, route seam). The C201-UI03 owner `engine.workbench.native_contracts` on the shared
protocol, mounted in the catalog module, typed 503 in the shipped runtime. The catalog's
`MemberResolver` gains the tenant. In-process store (D-DISC03A-1).

## Acceptance criteria and layers

| AC | What it became | Evidence | Layer |
|---|---|---|---|
| AC1 | `NativeContracts.qualify` (engine/native_contracts/registry.py:683) issues a sealed `Qualification` only for a `qualified` claim of the stream's own deployment with re-read matching observations, current schema at the stream's epoch, current connector claiming it, and the use review permitting now; every other status/state a typed refusal; connector and probe claims documentation only (registry.py:627) | tests/engine/native_contracts/test_qualification.py (26), test_stream_contracts.py, test_drafts.py | fixture-verified |
| AC2 | Native schema revisions recorded as stated, unresolved meaning kept, never changing the stream, `none` drift refused on changed fields (registry.py:486, :517); `decode_preservation_profile` refuses canonical predicates and semantic consts (documents.py:256, :280); no semantic owner reachable | test_native_preservation.py, test_documents.py:207 (the three R2 corrections) | fixture-verified |
| AC-UI | 17 routes over one handler for HTTP and the mounted panel: success, empty, unknown (503), stale (412), denied (403), partial (unqualified/unbound omissions), conflict (409), outcome_unknown with lookup and no new replay, history; permission, scope (other tenant 404), schema/digest (400/422), currentness, heads, wrong kind (404) | tests/engine/workbench/native_contracts/test_native_contract_routes.py (16; :62, :100); frontend/tests/browser/native-contracts.spec.ts (4: :67, :87, :187, :217) | staging-verified (mounted fixture only) |
| AC-AUTH | The transitive `$ref` closure of every C201 definition interpreted is exactly the decoded set plus the one C201 base reader's; E201 drafts reach C201 only through `Capability`; member sets and enums equal the pinned contracts; an unbound schema or connector blocks qualification | test_documents.py:278 (+ seeded control), test_documents.py (member/enum test, oracle agreement) | engineered |
| universal | Verification green locally; DEFERRALS rows D-DISC03A-1..6; ADR-150; requirement stamped in the PR body | below | agentic |

## Verification (local)

- `make lint`: PASS (ruff, format, mypy strict engine/tools/tests/support, TypeScript, ESLint,
  Prettier, E201 wire check, review checker inventory/map/live).
- `uv run mypy --platform linux`: Success, 300 source files.
- pytest (non-pg) over tests/engine/native_contracts, tests/engine/workbench, tests/engine/source_catalog,
  tests/engine/egress, tests/architecture, docs/engineering/review/test_check_review.py,
  tests/engine/discovery, tests/engine/admission, tests/engine/review_decisions: 2630 passed, 369
  deselected (pg; CI runs them). New tests: 162 (library 146, routes 16).
- Frontend unit: 234 passed. Playwright: native-contracts.spec.ts 4 passed;
  layout-accessibility, common-inspection, source-catalog, discovery-campaigns,
  candidate-admission: 33 passed. Transfer budget: 1,445 + 147,872 + 1,955 = 151,272 of 153,600
  compressed bytes (D-DISC03A-6).
- Full `make test` not run (shared disk; CI carries it).

## Mutants (worker; git archive copies, engine from the copy)

22 mutants, one per key guard; all killed (m16 and m22 survived the first pass and were killed by
added tests): status not checked, observation epoch, deployment not the stream's, schema epoch,
policy not re-judged, connector claims beyond documentation, canonical predicates, stream member
tenant, plan seal, route origin policy, `none` drift, own-tenant record, qualification seal,
connector currency, plan byte lowering, retire target is the path's (m16), resolver tenant dropped,
placeholder digests, policy coverage, claim not in connector, native namespace fixed, an
observation answered for another tenant (m22).

## Gap table (operating clauses and conventions)

| Clause | Disposition |
|---|---|
| Only the authorized build executes; offline fixtures only | No network, DNS, socket, source, paid call or held data; probes are plans |
| Sole owners consumed, never duplicated | codec digests; one C201 reader; one evaluator (`evaluate_use`); shared command protocol; SEC01 `EgressPlan`; the one catalog's resolver hook |
| No grant, role or policy (F-018, D-OPS02-1) | none added |
| No reduced union under a producer URI; no packet registered | none; the oracle extends the registry in tests only |
| Tenant scope (ADR-133 §5, ADR-139 §1) | tenant-private records; no tenant: 403 `platform_scope_required` |
| Native preservation precedes semantics | AC2 above |
| Naming, layers, module map, review checker (B45) | responsibility names; `LAYERS`/`ALLOWED`, module-map, architecture guide updated; checker PASS |
| Delegated validators landed and invoked | ADMIN01B protocol and E201 `Ref` reader, DISC01A catalog, DISC01B desk, FUND04 evaluator, SEC01 plan type |
| Nonautomatic legs recorded | D-DISC03A-2..5 |

## Residual risks

- Shell bundle headroom is about 2.3 KB (D-DISC03A-6).
- Qualification and planning are proved over fixture observation and route seams only
  (D-DISC03A-2, D-DISC03A-3).
- `qualification_states` re-judges the policy per claimed capability on every stream read
  (bounded by the claims list; no cache by design).

## Repair round 1 (first `date -u` read 2026-12-23T14:49:55Z; ADR-151)

Harness: claude-code/claude-opus-5-5/subagent (fresh repair worker). Branch `disc03a-fix1` from
5ea43054 (PR #70 head), worktree /Users/stevenvitali/Enargeia-wt/disc03a. Inputs: the independent
review (CHANGES REQUIRED: F1 MAJOR, F2-F6 MINOR, N1-N7) and the adversarial audit (no unsafe
finding; latent L1-L7, U1, D1) of 5ea43054; their probes were reused as tests.

| finding | repair (file) | test (fails on 5ea43054 unless marked "pin") |
|---|---|---|
| F1, L3 coverage | every publisher, dataset, distribution and data service must be a candidate of the use review (registry.py `_policy_problems`, `COVERED_OBJECTS`) | test_policy_coverage.py (6; the fixture check is a pin) |
| L1 stale plans, F4 public builder | `plan_egress` removed; `egress_plan` qualifies, asks the bound route seam and builds with private `_build_plan` under one lock; no validity on SEC01's plan: consumer re-asks (registry.py `egress_plan`, egress_planning.py) | test_egress_plans.py: four stale cases (connector revised, stream retired, source hold, deployment superseded), the lock race, the API shape; test_library_boundary.py builder scan (+ seeded control, a pin) |
| L2 forgery, F4 route | `Qualification` sealed by identity (`_issue`, `_ISSUED`, `sealed`); route seam bound at construction; exact-type route check (qualification.py, egress_planning.py) | test_egress_plans.py forgeries (replace, copy, deepcopy, pickle, rebuilt slots, setattr) and the route-answer checks (5) |
| L4 origin policy | exact versioned `OriginPolicy` (registry.py `_origin_policy_problems`); route keyed by origin and deployment, `AdmittedRoute.deployment_ref` | test_drafts.py (3), test_egress_plans.py (another origin / deployment), routes `test_an_unversioned_origin_policy_and_nul_text_are_refused` |
| F2, L6 connector claims | only `documented_only` for the stream's deployment counts, in qualify and probe plans (registry.py `_connector_claims`) | test_qualification.py (4), test_drafts.py (2) |
| F3, L5, N4 currency | every listed object current at qualification; caller's tenant passed (registry.py `_objects_current`) | test_qualification.py (6) |
| L7, N1 observations | exact cited id, `observed_at` not after now (registry.py `_observations_of`) | test_qualification.py (2) |
| U1 retirement basis | panel: operator-chosen E201 kind + entered ID, disabled until both; server: `RETIREMENT_BASIS_KINDS` under its E201 URI (owner.py `retire_stream`, native-contracts-panel.tsx) | routes `test_an_undefined_basis_or_a_checkpoint_refuses_a_retirement`, `test_the_retirement_basis_kinds_are_e201_definitions` (pin); browser `a retirement sends only the operator's basis, of an E201 kind` |
| F6 survivors | tests only | r9 `test_an_observation_of_another_connector_version_is_refused` (pin), r10 `test_a_qualification_ends_no_later_than_its_observations` (pin), d2 `[locator-and-clocks]` (pin), r27 `test_a_connector_or_probe_claims_each_capability_and_deployment_once` (pin), r29 `test_selectors_and_claims_are_listed_once` (pin), o2/o6 `test_probe_bounds_and_failure_preservation_are_enforced` (pin), o3 (in the retirement test), o4 `test_history_shows_only_the_readers_own_receipts` (pin) |
| F6 E201 oracle | ADR-150 §2 narrowed to C201 (ADR-151 §2); no second validator | — |
| D1 NUL, drift, tenant | NUL refused in the registry (`_no_nul`); a new source epoch cannot claim `none` drift; library writes need a tenant | test_drafts.py, test_stream_contracts.py (NUL), test_native_preservation.py (epoch), test_qualification.py `test_the_library_acts_for_one_tenant_only` |
| N2 dead branches | removed (`reference_retired`, `{label}_retired`) | — |
| N3 | asserts 403 `forbidden` exactly | changed test |
| F5 dedicated forms | deferred: D-DISC03A-7 (bundle budget) | — |
| N5 | D-DISC03A-6 and D-ADMIN01A2-2 cross-referenced | — |
| N6 seams under the lock | kept and argued (ADR-151 §8: releasing it reopens the TOCTOU) | the lock-race test |

Proof on a `git archive` of 5ea43054 (engine from the copy, asserted) with the repair's tests and
three marked proof shims (the base takes no route seam, has no `AdmittedRoute.deployment_ref` and
names neither `_build_plan` nor `RETIREMENT_BASIS_KINDS`): of the 53 added test ids, 42 fail and
11 pass (the pins above). The fixes' failures are behavioural ("DID NOT RAISE", a 202 where 422 was
due, one currency read instead of four), except the egress-plan tests, which fail because the base
API requires a caller-passed route (the repair removes it). A separate base probe shows the
forgeries and the stale plan the repair closes: `dataclasses.replace` and `copy.copy` plus
`object.__setattr__` qualifications built plans, a caller route built a plan for
`attacker.example.invalid`, and a qualification issued before a connector revision still built one
(scratchpad fix1-proof/probes/base_forgery.out).

Mutants (one at a time on a `git archive` of the repair head d8ed1fb9, engine from the copy, suites
tests/engine/native_contracts, tests/engine/workbench/native_contracts and the egress boundary
test): 35/35 killed: 26 of this round's guards (at least one per must-fix item: coverage x3, lock,
expiry, seals x4, origin kind/version, route deployment/origin/type, connector status/deployment,
probe claims, object currency, tenant passed, observation id/future, basis kind/URI, NUL, epoch
drift, tenant scope) and the review's survivors r9, r10, r27, r29, d2, o2, o3, o4, o6. The review's
equivalents r11/r13 no longer exist (the branches are removed); o1 and o5 stay equivalent.

Records: ADR-151 (ADR-150 kept as written; its §§2, 3, 8 corrected there); DEFERRALS dated section
2026-12-23T14:51:15Z (new D-DISC03A-7; notes on D-SEC01-2, D-DISC03A-1/-2/-3/-6, D-ADMIN01A2-2);
AGENTS.md dated note. No grant, role or policy; no network or source contact; no held data.

Verification (repair head; local):
- `make lint` exit 0 (ruff check and format, mypy strict 300 files, wire check, tsc/eslint,
  Prettier, review checker inventory/map/live PASS); `uv run mypy --platform linux`: Success, 300
  source files.
- pytest tests/engine/native_contracts, tests/engine/workbench/native_contracts,
  tests/engine/egress, tests/engine/source_catalog, tests/architecture,
  docs/engineering/review/test_check_review.py: 1381 passed (220 in the three DISC03A suites, 53
  added this round).
- Frontend unit: 234 passed. Playwright native-contracts.spec.ts and layout-accessibility.spec.ts:
  18 passed (5 native-contracts, one new). Transfer budget 1,445 + 147,920 + 1,955 = 151,320 of
  153,600 compressed bytes.
- Full `make test` not run (shared disk; CI carries it).
- Build-memory validators at 6ce24d48: tree no violations (19 known reqindex warnings); history
  `--range 1fe7117a..HEAD` (the merge base with origin/main) no violations (191 record dates).
  To compute that merge base the worker ran one `git fetch -q origin` (a read of the GitHub
  remote's refs; no source, push or PR action).
