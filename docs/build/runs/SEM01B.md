# SEM01B — Source meaning profiles and evidence-backed knowledge packages

Spec: docs/tickets/132_SEM01B__source-meaning-profiles-and-evidence-backed-knowledge-packages.md (incl. the 2026-12-24T12:46:32Z coordinator dispatch note)
Base: 12489cf5 (the coordinator's SEM01B dispatch on the SEM01A tip 47007557)
Branch: sem01b-work (worktree /Users/stevenvitali/Enargeia-wt/sem01b); PR: opened by the coordinator
Config: full implement-spec, autonomous. Live stage offline-only; production mutations none.
Harness: claude-code/claude-opus-5-5/subagent (one fresh worker; its context was summarized once mid-run; the obligations carried forward)
Skills: implement-spec, build-memory (validator pin agent-skills ca89962, ADR-173)
Started: 2026-12-24T12:53:55Z
Closed: 2026-12-24T13:35:00Z
ci: pending (coordinator records at push)

## Inputs read

AGENTS.md (whole), SETUP.md, worker-context.md, the briefs (sem01b.md, worker-common.md), the ticket in
full with its dispatch note, the packet companions (requirements, requirements-owner, interface-contracts,
owner-sections in full; contract.factored.json decoded in full: 115 selections, delegated edges, URI
bindings), the LEDGER head through OPEN FINDINGS and the last PHASE LOG entries, manifest row 132 and
its global sections (How to build, phase gates, cross-cutting invariants, operating rules),
architecture.md and conventions.md, and the whole DEFERRALS file (read in full by a read-only helper
whose report listed every row naming SEM01B, profiles, packages, review kinds, the evidence view,
ontology, F6, platform scope, grants and the bundle; rows below).
Rule slips: ACTIVE_WORK.md and EXECUTION_PROTOCOL §2 were not re-read; the manifest's "Spec amendments
applied", "Decomposition decisions" and "Plan extensions" sections were not read.

## Deferrals read

D-DISC01A-3 (names SEM01B: first registered semantic review kind), D-SEM01A-2 (trigger names SEM01B),
D-SEM01A-5 (`profile_ref`/`knowledge_package_refs` readings), D-SEM01A-1, -3, -4, -6..-10, D-FUND05-1, -4,
-5, -6, -7, D-ADMIN01B-1, -2, -4, D-ADMIN01A2-2 (bundle; dependants D-DISC03A-6/-7, D-DISC03B-6, D-DISC04-6,
D-DATA02A-5, D-DATA02B-7, D-DISC03C-7, D-SEM01A-6), D-DISC01A-5, D-DISC01B-11, D-OPS03-3, D-OPS03-10,
D-OPS02-1 (F-018), D-AMEND01-2, D-CODEORG01-2, D-REPAIR01B-1, D-DISC03C-2, D-DISC01A-8, D-DISC02-5, D-SEM00F-1/-2.

## Requirements

| id | disposition |
|---|---|
| REQ-P2-SEM-0002 | MET-ENGINEERED / fixture-verified (C202 source meaning profiles keep unresolved, hypothesis and contradicted claims; evidence only from a cited, current SEM01A view; independent review through the one shared handler needs a validated view; SEM-C02 over the shared protocol); mounted-panel, staging and live legs D-SEM01B-2 |
| REQ-P2-SEM-0004 | MET-ENGINEERED / fixture-verified (C202 knowledge packages over exact, served ontology versions and exact artifact versions; retrieval in C202 precedence with contrary hits, unsearched space, no-candidate and truncation named, full bodies inspectable; SEM-C03 over the shared protocol); mounted-panel, staging and live legs D-SEM01B-2 |

## Acceptance criteria

| AC | layer achieved | evidence |
|---|---|---|
| AC1 | fixture-verified | test_profile_claims.py (unresolved and contradicted claims kept; hypothesis-as-documentation, contradiction without contrary, unsupported, resolved-but-required, authored activation and evidence outside the view refused), test_profile_review.py (approval needs a proposed head, a validated view and every claim's evidence in it; author refused; needs_evidence/reject recorded), test_intake_evidence.py (the real SEM01A views: an assembled view cannot be approved; a withdrawn use is refused) |
| AC2 | fixture-verified | test_package_versions.py (exact ontology version resolved and served, artifact digest, definition conflict, overlay scope, manifest entries in the package, immutable versions, retire), test_retrieval.py (precedence, counterexamples as contrary, `embedding_not_executed`, out-of-scope, no-candidate, truncation by entries and bytes, `instruction_authority` false, full bodies) |
| AC-UI | met-engineered at direct HTTP only; panels D-SEM01B-2 (measured need 206 gzip bytes, 6 left) | tests/engine/workbench/semantic_knowledge/ (binding of the 14 routes; typed 503 with no owner; empty complete lists; create/propose/review/history; package create/propose/retrieve/retire/history; 400/403/404/409/410/412/422 with field pointers; unknown authority 503; another tenant 404; tenantless 403 `platform_scope_required`; lost answer `outcome_unknown` with lookup `unknown`; same key same operation) |
| AC-AUTH | engineered | test_materialized_closure.py: every `$ref` of the SEM01B roots resolves to a packet selection with exactly its current body (64 definitions, 0 missing producer bodies) |
| universal | locally-green | commands below; ci pending |

## Plan

1. Library `engine.semantic_knowledge` (vocabulary, records, documents, profiles with the review target,
   packages, retrieval, intake evidence) with its tests and the closure test (daf04bfb).
2. Workbench owner `engine.workbench.semantic_knowledge`, view, routes, runtime and dispatch wiring and the
   route tests (b4faccdb, e4f61ba5).
3. Removal pass on an isolated copy; ADR-178; DEFERRALS; AGENTS note; closeout.

B45 layout preflight: the new code follows docs/engineering/architecture.md and conventions.md (named by
responsibility, nothing under `engine/semantics`; the layer is in the dependency-rules table, the module map
and the review checker in the same change; `check_review.py live` PASS).

## Commands and results

| command | result |
|---|---|
| `make lint` (ruff, format, strict mypy engine/tools/support/review, Prettier, tsc, ESLint, wire check, review checker inventory/map/live) | exit 0 |
| `uv run mypy --platform linux` | 0 issues, 393 files |
| `pytest tests/engine/workbench tests/architecture tests/engine/semantic_intake tests/engine/semantic_knowledge tests/engine/review_decisions` | 2148 passed, 0 skipped (15 min 34 s; PostgreSQL throwaway container) |
| `pytest tests/engine/semantic_knowledge tests/engine/workbench/semantic_knowledge tests/architecture/test_dependency_rules.py` (after the last test edits) | 171 passed |
| Bundle measurement (scratch build, esbuild as `npm run build`, gzip level 6) | a minimal SEM-C02/C03 `RecordPanel` configuration adds 206 bytes (149,860 -> 150,066); not shipped (D-SEM01B-2) |
| build-memory validator (pin ca89962), tree and history `--range 47007557..HEAD` | results in the PHASE LOG done entry and the hand-back |

The frontend is unchanged, so no frontend unit or Playwright run was needed.

## Mutants (isolated copy /private/tmp/claude-501/s/634250339942/scratchpad/sem01b-mut/tree, engine.__file__ = /private/tmp/claude-501/s/634250339942/scratchpad/sem01b-mut/tree/engine/__init__.py; runner sem01b-mut/run.py, log mutants.log)

27 of 27 killed after one added test. m01 hypothesis as documentation, m02 contradiction without contrary,
m03 required-but-resolved claim, m04 unsupported claim, m05 authored activation, m06 evidence outside the
view, m07 review needs a validated view, m08 only a proposed version is reviewed, m09 ontology version not
served, m10 ontology version unresolved, m11 artifact unresolved, m12 definition conflict, m13 unscoped
overlay, m14 manifest entry outside the package, m15/m15b retired blocks transitions, retrieval and
revision, m16 retire needs a disposition, m17 embedding never executed, m18 counterexamples are contrary,
m19 truncation named, m20 intake use not current, m21 owner tenantless 403, m22 typed concept query, m23
target kind, m24 target head (stale 412), m26 decisions in the profile history. m25 (no basis on a
proposal) survived the first pass. `test_a_proposal_takes_no_basis` was added: it failed for the wrong
reason at first (an incomplete ref, 400), was fixed, and then kills m25 for the right reason (the mutant
answers 202).

## Fixes and changes outside the new packages

- `engine/workbench/{routes,runtime}.py`, `views/dispatch.py`: the routes, the `semantic_knowledge` runtime
  field (`None` shipped), its purpose and installed checks.
- `tests/support/semantic_knowledge.py`: `knowledge_grant`, `KnowledgeProvider`, `KnowledgeWorld.tenant`.
- No existing assertion, fixture or digest changed.

## Gap table

| gap | disposition |
|---|---|
| Durable profile/package store | D-SEM01B-1 |
| SEM-C02/C03 panels (206 B needed, 6 B left) and browser/staging legs | D-SEM01B-2 (with D-ADMIN01A2-2) |
| Retrieval trace read route (E201 has none) | D-SEM01B-3 |
| Production artifact source; runtime connection | D-SEM01B-4 |
| Readings to confirm | D-SEM01B-5 |
| Durable review book; other review kinds | D-DISC01A-3 PARTIAL |
| Intake citing a profile or package in an assembly | D-SEM01A-5 (unchanged; consumer edge) |
| Shared-protocol same-key replay after a denial | D-SEM01A-9 (unchanged) |
