# DATA00F1 — exact shared immutable data fixture factory

Implements `docs/tickets/114_DATA00F1__exact-shared-immutable-data-fixture-factory.md` (row 114). Forked from `origin/main` at `1583006` (DATA00F0 landed via #14; the unverified `-opus-wip` partial branch was not used, F-026). First ticket run under the Devin harness (`devin-cli/swe-2-high`, coordinator → subagent dispatch).

**Requirement ids:** none owned. The packet's `requirements-owner.json` decodes the `readable-json-object-overrides/1` rule only; `schema.sql` is empty. This is a static fixture producer contribution.

**Layer:** fixture-verified. It covers exact static schema registration, body materialization, ref resolution and hash conformance only. No current semantic validity, runtime transaction, production mutation, source truth, human truth or authorization follows; a static pass is never eligibility or authority.

## Summary

New library `engine/data/data00f1/` (no database object, grant, route or operation; no second registry, validator, codec, digest or loader):

- **Pinned sources** (`sources.py`): the three fixture documents `E201-backend-fixture-state.json`, `D201-fixtures.json`, `D202-fixtures.json`, each pinned by committed-bytes SHA-256 and loaded through the same pin → FUND02 exact parse → stdlib view path as DATA00J0. The packet's `closure.json`/companion record stale source hashes while all 30 embedded bodies equal the committed entries — pinned as canonical defect D-DATA00F1-2, factory pins committed bytes.
- **Selected corpus** (`selections.py`, `factory.py`): `F1_SELECTIONS` pins the companion's exact 30 `(document, selector)` selections in packet order. `FixtureFactory.load()` materializes 30 immutable `FixtureRecord` handles (E201 wrapper / registry addition / correction body / schema example); every accessor returns a deep copy only.
  - E201 wrappers are preserved complete (`kind/id/version/schema_ref/body/body_sha256/available_after/retention_until/realm/digest_rule`); `realm` must be `synthetic_contract_fixture`, `digest_rule` `whole_body`, and `body_sha256` recomputes under the declared `fixture-python-json-ascii/1` codec via FUND02's sole `fixture_python_json_ascii_sha256`.
  - `registry_additions` verify `ref.digest` against the declared codec/digest_subject; `correction_registry` entries verify `artifact.digest` under FUND02's `logical-artifact/1` profile (`verify_logical_artifact`) — added at review (ADR-023, amends ADR-022 §2).
  - Bound bodies validate through DATA00F0's sole `f0_validator()` (`json_instance` view): 16 bound / 14 unbound readings in ADR-022 (`DependencyManifest` → D202 def; `/schema_examples/25` → D201 `CommitGroupReceipt` via the `$ref` port; unbound kinds `EffectAllocationManifest`, `Coverage`, `ValidationReceipt`, `ResolutionView`, `Schema`, `AssertionVersion` have no registered def — none invented).
- **Resolver** (`resolver.py`): resolves refs inside selected bodies under the E201 `reference_resolution` order — injected accepted C202 registry (structural protocol; SEM00F in tests, never imported by the package) → D201 `registry_additions` → `correction_registry` → native `validated_record` rows → D202 scenario registry additions → E201 records by `whole_body` hash. Complete-identity lookup only; `ref-digest`/`ref-conflict`/`ref-form`/`ref-ambiguous`/`unresolved` refusals; deep copies returned. 236 resolved / 38 recorded problems — all genuine fixture content.
- **A3 contribution** (`a3.py`): `a3_binding(corpus, resolver)` verifies the complete `/records/150` wrapper and its exact whole-body digest `5d66c8be…`, maps exactly the four approved consumed fields (`/body/generation_id`, `/body/release_candidate`, `/body/knowledge_vector`, `/body/component_receipts`), and resolves every reference reachable from them. `/body/scope_vector` stays preserved historical documentary material — never a current input. The missing historical `ContentManifest` `fixture-content/1` body (`765b0b2f…`) remains unavailable and is never fabricated. `release_candidate` is canonically identical to `/records/149` (A3→A4 continuity). Metadata (`state_after_validate`, `required_components_complete`) never substitutes for actual ref/receipt/vector validation. Not an authorization, eligibility or handler-success claim.

## Acceptance criteria → evidence

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| 1 exact schema/body/ref/hash fixture production; complete 30-record corpus; order/types/nulls; source hashes + deep equality | fixture | fixture-verified | met | test_companion.py (decoded packet oracle: 30 selections in order, every embedded body deep-equal), test_factory.py (30 records; declared digests recomputed == for all 30; wrapper fields preserved; immutable handles) |
| 2 schema shape vs DATA00F0; unavailable inputs block; no fabrication or runtime effects | fixture | fixture-verified | met | test_factory.py (16 bound bodies validate under their bound URIs via `f0_validator()`; unbound kinds named, none invented; `require_clean()` refuses while D-DATA00F1-1 stands; corpus reports the 2 pinned `schema-validation` problems) |
| 3 reject changed body/digest, wrong schema/version/ref, missing record, reordered oracle, substituted scope | fixture | fixture-verified | met | test_adverse.py + test_resolver.py (mutated body/digest/schema/ref, missing and reordered records, oracle order, scope substitution, cross-layer `ref-conflict`/`ref-ambiguous`) |
| 4 fixture-scope:1 vs corrected A2/B2; no `fixture-content` invention; complete A3 binding; entire wrapper + whole-body hash; historical ops unavailable; every current consumed ref resolves | fixture | fixture-verified | met | test_a3.py + test_adverse.py (exactly the four consumed fields; `scope_vector` rejected as current input; `fixture-content/1` → `unresolved`; wrong wrapper digest / altered binding / wrong receipt / changed authority / A3→A4 break all reject; metadata cannot substitute) |
| 5 tests, reread, self-review/gap repair, CI/PR/evidence, protected build-memory append; separate source/human/public gates | engineered | engineered | met at closeout | runs/DATA00F1.md, this body, ADR-022/023, DEFERRALS rows, BUILD_INDEX row, AGENTS note, context profile |

## Verification

- `make lint`: clean (ruff check + format + mypy strict, 69 source files).
- `make test`: **1373 passed** in 178.7s on PostgreSQL 18 (Docker/PostGIS) at head `462f04b`, nothing skipped — 74 DATA00F1 tests.
- `check-build-memory.sh .` and `--range 1583006..HEAD`: **0 violations** (419 protected lines judged).
- Independent fresh-context review (devin-cli Explore subagent):
  - Round 1: CHANGES REQUIRED — 3 major (unverified correction digests — confirmed mechanically; second digest implementation; AGENTS.md documented a nonexistent API), 4 minor, 5 nit. All fixed in `462f04b`.
  - Recheck: **APPROVE**, no new defects; 2 residual nits (run-ledger count reconciliation — fixed; data00j0 type/helper imports — noted in AGENTS note).
- Mechanical gates the reviewer could not run were re-verified by the coordinator (ticket-scope pytest 74, lint, full suite 1373, both validators, digest recomputation).

## Deferrals

- Opened `D-DATA00F1-1` (D): canonical defect — `registry_additions/0`+`/1` bodies name `AcceptedAssertionEnvelope` but fail that schema (`acceptance_group_id`, `record_digest` required). Bodies preserved verbatim; owner operator/REC.2.
- Opened `D-DATA00F1-2` (D): canonical packet defect — `closure.json`/companion pin stale source hashes vs committed bytes; all 30 bodies match committed bytes, factory pins committed bytes.
- Closed: none. `D-DATA00J0-2` stays OPEN (today is 2026-11-17; the flip needs a later-dated boundary, F-005).
- `D-SEM00F-1/2`, `D-DATA00J0-1` unaffected.

## Deviations

- The authoring worker's context compacted once mid-run; it recorded the event and resumed (`context-profiles/DATA00F1.json`, peak ~232k/262k on the post-fix resume). Coordinator mitigation: independent fresh-context review plus coordinator re-verification of every mechanical gate.
- The ticket's "Scope" prose duplicates DATA00F0's; normative contract is the ticket's own sections + packet (recorded in the run ledger).
- Schema-binding readings in ADR-022 (16 bound / 14 unbound; `DependencyManifest` → D202; `/schema_examples/25` → D201 `CommitGroupReceipt`); correction-digest reading corrected by ADR-023.
- `data00f1` imports `SchemaRegistry`/`resolve_pointer`/`SchemaEntry` from `data00j0` as type/pointer helpers only — not a second registry (noted in the AGENTS.md consumer note).

## Context

Peak measured ~232k/262k tokens across the worker's sessions (post-fix resume); profile at `docs/build/planning/v09/context-profiles/DATA00F1.json`.
