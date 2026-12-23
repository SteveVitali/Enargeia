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

### Repair round 1 (ADR-139)

Inputs: the independent review (7 minors, 4 nits) and the adversarial audit (MAJOR-1, 4 minors,
3 nits) of abec246d..4880c510. ADR-139 corrects ADR-136..138.

- **Tenant scope (audit MAJOR-1).** A catalog record keeps the tenant that created it; only that
  tenant changes it (another tenant 403 `record_of_another_tenant`; a shared record 403
  `platform_scope_required`, the ADR-133 §5 rule, D-OPS03-10 extended). Source groups are read
  only by their own tenant (404 otherwise); other tenants read catalog objects with their
  provenance withheld (`provenance_withheld`), every action blocked and no foreign group links.
- **History and producer.** Lifecycle basis frozen on record; `producer_id` scoped to the record's
  tenant, with a reader-tenant pseudonym for other readers.
- **Resolvers** run outside the catalog lock; a resolution re-checks the head.
- **Review decisions.** Target ArtifactRefs must name exactly what was checked (503
  `review_target_invalid`); every decision is validated by the one schema validator before it is
  recorded (layer `review_decisions -> schemas, codec`); targets receive each cited item's role;
  one decision per reviewer and candidate version (409); decisions read per tenant.
- **Views.** The review panel mounts in the `meaning` module (E201 SEM-C02/C04); the native
  identity's epoch is operator-entered.
- **Recorded.** Group members are catalog-object versions, not C201 §4 stream versions, and the
  UI04 per-member admission/cost preview is owed (D-DISC01A-9). DEFERRALS annotate D-OPS03-9,
  D-REPAIR01A-2 and D-DISC01A-7 (holds follow catalog objects until DISC05 relations) and correct
  D-DISC01A-6's filter owner (ADMIN02).
- **Changed existing tests (call sites only):** `tenant_id=` in the catalog library tests,
  `decisions(realm, tenant)`, the review-route tests moved to tests/engine/workbench/review_decisions/,
  the browser spec's review form at `/workbench/meaning`.

Verification: fail-before on a copy of 4880c510; 22/22 Python and 3/3 frontend removal mutants
killed on isolated copies; the audit's probes re-run (closed or held by design, run ledger);
`make lint` exit 0; explicit suites 1437 passed (both policy backends); frontend unit 227; Chromium
source-catalog 6/6 and the meaning-module specs 25/25; full `make test` in the run ledger.
CI: pending (the coordinator records it at push).

## Coordinator verification

- Coordinator scratch mutants (copies, `engine.__file__` inside the copy), all killed: first run e600acd6 (the review handler's
  stale-candidate refusal removed; the source join stopped after one hop); repair round 1 690fa39a (another tenant's authority
  claims not withheld; a second decision allowed by a different verdict).
- Independent review of abec246d..4880c510: READY WITH MINORS (deferral coverage checked: D-REPAIR01A-2 the only owned row, correctly
  PARTIAL). Adversarial audit: unsafe path, latent (another tenant could change shared and other tenants' catalog records). Both
  repaired in round 1 (ADR-139); a fresh focused re-review: READY WITH MINORS, every earlier finding closed, the 404/403 split
  consistent and non-disclosing; its minors are recorded on D-DISC01A-3, D-DISC01A-9 and the new D-DISC01A-10.
- CI: 50980825963 on 4880c510 (Python 5937, review checker 356, Chromium 138; 36 min) and 50993216876 on 7def100d (Python 5987,
  review checker 356, Chromium 139; 30 min): success.
- Ready for the operator. Held for the operator: D-OPS03-10 (platform scope, now also the catalog's shared records), F-018/D-OPS02-1
  (grants); DISC01B owns the production caller of the source binding (D-DISC01A-6, D-REPAIR01A-2).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
