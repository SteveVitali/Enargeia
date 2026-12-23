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
