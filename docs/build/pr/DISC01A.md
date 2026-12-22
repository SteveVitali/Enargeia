PR-Identity: DISC01A

## DISC01A — catalog identity and frozen source groups

Contract: `docs/tickets/122_DISC01A__catalog-identity-and-frozen-source-groups.md` (with the
2026-11-17 D-REPAIR01A-2 amendment and the 2026-12-22T03:34:23Z dispatch note). Base: abec246d
(OPS03 tip 559859ea + dispatch). Requirement stamped: **REQ-P2-DISC-0001** (engineered and
fixture-verified layers; staging, relation, runtime, source, native, human and autonomy legs stay at
their gates: D-DISC01A-2, D-DISC01A-7).

### Summary

- **`engine.source_catalog`** (new layer `source_catalog -> codec`): closed decoders of the C201
  `CatalogObject` and `SourceGroup` (every single mutation checked against the one schema
  validator over an extended registry in tests); opaque catalog identities that never collapse on
  equal names, URLs, native identifiers or bytes; `logical-artifact/1` version identities and
  membership digests through the sole codec; head compare-and-set, retirement, parents (exact,
  object kinds only, no cycles); source groups frozen over exact current members with per-member
  eligibility on resolution and no authority union; immutable read snapshots; a pseudonymous
  producer; `bind_source`, the catalog's record of which policy resource ids are one source.
- **`engine.use_policy`**: `PolicyRegistry.record_source_identity` and
  `PolicySnapshot.same_source` (resources joined through recorded sources); the evaluator asks
  every hold with the whole source, so a protected hold on R1 blocks a catalog-identical R1′
  recorded under a new id (D-REPAIR01A-2), through the sole registry with no second hold store.
- **`engine.review_decisions`** (new layer `review_decisions -> codec`): the one review-target
  registry (one owner per exact kind) and decision book: typed `ReviewInput` → C202
  `SemanticReviewDecision` with exactness, independence, rubric, evidence, kind-permission and
  kind-validator checks; unlanded kinds are 503 before any reference is read.
- **Workbench**: `engine.workbench.source_catalog` owns the 13 C201-UI01/UI04 operations (purpose
  `source catalog`), `engine.workbench.review_decisions` the one `sem_review_decisions_create`
  handler (purpose `semantic review`), both on the shared command protocol; the catalog module
  mounts `CatalogPanel`, the evaluation module `ReviewDecisionPanel`. Nothing is connected in the
  shipped runtime: every new route is a typed 503. No grant, role or policy (F-018).

### Acceptance criteria → evidence

| AC | layer required → achieved | verdict | evidence |
|---|---|---|---|
| AC1 distinct identities | fixture-verified → fixture-verified | met | `tests/engine/source_catalog/test_catalog_identity.py`, `tests/engine/workbench/source_catalog/test_catalog_routes.py`, browser |
| AC2 frozen groups, no union | fixture-verified → fixture-verified | met | `tests/engine/source_catalog/test_source_groups.py`, route tests, browser |
| AC3 shared review handler | fixture-verified → fixture-verified | met | `tests/engine/review_decisions/test_review_decisions.py`, `test_review_decision_routes.py`, browser |
| AC-UI | staging-verified → fixture-verified | met-engineered(D-DISC01A-2) | direct HTTP route tests; `frontend/tests/browser/source-catalog.spec.ts` (5 tests, axe) |
| AC-AUTH | engineered → engineered | met | `tests/engine/source_catalog/test_documents.py` |
| D-REPAIR01A-2 | fixture-verified → fixture-verified | met-engineered(D-DISC01A-6) | `tests/engine/use_policy/test_hold_source_identity.py` (both backends) |

### Decisions and deviations

ADR-136 (identities, decoders, groups, holds that follow the source), ADR-137 (UI01/UI04 owner),
ADR-138 (the shared review-decision handler). Readings recorded for the operator: readiness and
health are not set through revisions (DISC01B), `abstain` has no C202 value and is refused
(D-DISC01A-5), a wrong source identity can only over-restrict and is not removable
(D-DISC01A-4), the C201 catalog selections are decoded, not registered (D-DISC01A-8).

### Verification

`make lint` exit 0; full `make test` (see run ledger); 19/19 removal mutants killed on isolated
copies; one fresh independent review (0 blockers, 5 major, 6 minor, 2 nits; repaired in
03962d7c). CI: pending (the coordinator records it at push).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
