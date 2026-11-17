# AMEND01 — AM-01 page-token guard fix, AM-02 shared-writer path and engine tenant RLS

Implements `docs/tickets/110a_AMEND01__page-token-guard-shared-writer-path-and-engine-tenant-rls.md` (row 110a, run-time insert), including its dated 2026-11-17 amendment (operator rulings O1–O4 = LEDGER GATE DECISIONS B15–B18). Authority: B7 (AM-01), B9 (AM-02). Stacked on #10 (`stevenvitali/enargeia-v09-fund04`). Do not merge from here (mergePolicy OPERATOR).

**Requirement ids:** none owned. Contributes to **REQ-SEC-0002** (owner FUND03) at the fixture layer; staging/live layers stay with D-FUND03-1/OPS04.

## Summary
- **AM-01:** overlay statement 59 (`platform_contract.check_page_tokens()`) is packaged with exactly one declared substitution, the parenthesized `CASE`. The design source and the frozen packet stay byte-identical. The page-token guard now compiles and checks every `page_result` insert. `DEFERRED_BODY_CHECKS` is empty, `STORAGE_DEFINITION_SHA256` is re-pinned, and pre-AM-01 evidence and installations are refused.
- **AM-02:** new library/migration package `engine/foundation/amend01/` with 131 declared policies and 18 `ALTER TABLE … ROW LEVEL SECURITY` statements:
  - a writer-only tenantless path for the role bound to FUND03's `validated_writer`, on 5 J1 tables, 29 `platform_contract` tables and the 2 engine parents (B18);
  - forced tenant RLS on `engine_p2.query_session` and `engine_p2.engine_delivery`, and on their 7 child tables through scope-preserving parent joins (B17).
  - No GRANT, role, BYPASSRLS, SECURITY DEFINER, type, function or trigger.
  - `apply_amendment`/`dry_run` run as one locked transaction. `verify_amended_installation` composes FUND03's `verify_isolation` and pins `AM02_POLICY_DIGEST`.

## AM-01 delta (re-derived; every value equals the contract table)
| fact | before | after |
|---|---|---|
| file SHA-256 | `6ab3d5b1…c4f1` | `cdffa6b4…ad19` |
| bytes / lines / statements | 84755 / 1123 / 313 | 84757 / 1123 / 313 |
| statement 59 SHA-256 | `8d14ea95…0229` | `d3bdeba1…02fe` |
| `sequence_sha256` | `97a70b25…cb16` | `53833553…571a` |
| `STORAGE_DEFINITION_SHA256` | `56d6d7bc…c260` | `929cfb4a…2fec5` (fresh install; equals the planning probe) |

## What changed
- `engine/foundation/fund02_1/`:
  - `artifacts.py`: `SourceAmendment`/`AM_01`/`SOURCE_AMENDMENTS`/`apply_source_amendments`, `source_sha256` on identities, empty `DEFERRED_BODY_CHECKS`;
  - `sql/platform_overlay.sql`: the one substitution;
  - `definition.py`: re-pin;
  - docstrings.
- `engine/foundation/amend01/` (new):
  - `policies.py`: declared sets and generated statements;
  - `installer.py`: apply/dry-run/verify.
- `engine/foundation/fund03/isolation.py`: the stale docstring paragraph only.
- Tests:
  - `tests/engine/foundation/fund02_1/*`: page-token accept/reject, the amendment, the evidence refusal and the non-compiling body;
  - `tests/engine/foundation/amend01/*`: offline declarations, apply/verify/tampering and the behaviour matrix;
  - shared `amended_db`/`amended_factory` fixtures in `tests/conftest.py`.
- `AGENTS.md` engineering notes; ADR-014, ADR-015; `docs/adr/README.md`; DEFERRALS; build memory.

## Design decisions and deviations (ADR-014, ADR-015)
1. **Child scope condition.** This decision is within B17's "for example". A child is visible or writable only if its parent is visible to the caller and the parent's `tenant_id IS NOT DISTINCT FROM` the context.
   - Without the second condition, the writer under a t1 context could move a child between a t1 parent and a tenantless parent.
   - Under t1, the writer therefore sees t1 and tenantless parents but only t1 children.
2. **+7 restrictive writer DELETE policies on the children.** This deviates from B17's "+7".
   - The parent-join policy covers ALL commands, and the writer sees tenantless parents (B18).
   - So without these policies, the writer could delete children of tenantless parents. That breaks AC5 "no tenantless delete".
   - Total: 109 + 7 + 8 + 7 = 131 policies.
3. **Verifier composition.** In a rolled-back savepoint, the verifier drops exactly the AM-02 objects and requires `verify_isolation` to be complete. It then re-applies the declared statements to read PostgreSQL's own deparse. Live rows must equal that deparse, and the digest is pinned.
   - It also reports cluster-wide and owner default `app.*` settings (review finding).
4. **No grants.** The writer's grants belong to ADMIN01A (D-AMEND01-2). They must exclude TRUNCATE, which bypasses RLS. A role on a child table also needs SELECT on the parent.
5. **Residual surfaced for the operator: D-AMEND01-3.** `engine_delivery.tenant_id` is not tied to its result's query scope. A delivery and its parts can therefore reference another scope's result rows (no data becomes readable).

## Acceptance criteria → evidence
| AC | layer | status | evidence |
|---|---|---|---|
| AC1 | fixture-verified | met | `test_artifacts.py` amendment/delta/source tests; `DEFERRED_BODY_CHECKS == ()` |
| AC2 | fixture-verified | met | re-pinned digest verifies; `test_pre_am01_evidence_is_refused`; `test_a_non_compiling_overlay_body_is_named`; `test_apply_refuses_a_pre_am01_installation` |
| AC3 | fixture-verified | met | equal and distinct digests accepted; one-of-two, other-session, other-tenant and no-authority rejected; guard predicate isolated |
| AC4 | fixture-verified | met | catalog-derived 5/29/2 sets and 7-child FK closure; 131 policies and 18 ALTERs; `AM02_POLICY_DIGEST` |
| AC5 | fixture-verified | met | `test_rls_pg.py` writer matrix (with and without context, moves, deletes); owner and all 8 non-writer roles denied tenantless rows |
| AC6 | fixture-verified | met | engine parents and children isolated per tenant; wrong-tenant inserts, moves and deletes rejected or filtered; no context sees nothing |
| AC7 | fixture-verified | met | apply/dry-run/rollback/refusals; 14 tampering cases plus BYPASSRLS and default context; lock held; owner-only |
| AC-DISABLED | fixture-verified | met | library/migration entrypoints only; no GRANT in the package |
| AC-LAYERS | actual layers at their own gates | met-engineered(D-AMEND01-1) | no container result is claimed as runtime evidence (HUMAN-H101) |

## Verification
- `make lint`: clean (ruff, ruff format, mypy strict).
- `make test`: 886 passed at f9e9eda in the harness's own disposable `postgis/postgis:18-3.6` container (PostgreSQL 18.6). Local results only; hosted CI is recorded separately.
- Independent fresh-context security review (Claude Code subagent, Claude Opus 5.5, effort high): 0 blocker, 0 major, 3 minor, 3 nit. All six were fixed or dispositioned and then rechecked (`docs/build/runs/AMEND01.md`).
- Hosted CI is read at closeout and recorded in the run ledger and LEDGER.

## Deferrals
- Closed: D-FUND02.1-2, D-FUND03-4.
- Opened:
  - D-AMEND01-1 (P, HUMAN-H101);
  - D-AMEND01-2 (H, ADMIN01A);
  - D-AMEND01-3 (D, operator).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
