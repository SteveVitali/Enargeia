# DATA00F1 — Exact shared immutable data fixture factory

Implements `docs/tickets/114_DATA00F1__exact-shared-immutable-data-fixture-factory.md` (chain row 114, with its 2026-11-18 B27 seam note). Stacked on `stevenvitali/enargeia-v09-repair01c` (PR #21 → #20 → main). Requirement ids: none owned. mergePolicy OPERATOR: do not merge.

## Summary

`engine.data.data00f1` materializes the 30 records the DATA00F1 companion selects (12 E201 `/records` wrappers, 11 D201 `/correction_registry` entries, 6 D201 `/registry_additions` rows, 1 D202 schema example) from the SHA-256-pinned committed sources and checks each one through the landed sole owners only: exact body (per-record pin, both parsed views), its own identity through FUND02, its declared schema through `f0_validator`, and every reference over the declared registries (the C202 registry through the caller's SEM00F handles and the repaired `verify_fixture_identity`). It also supplies the approved A3 fixed binding of records/150: the entire wrapper verified against the whole-body digest before mapping, the four fixed current fields, and their complete transitive current closure; the historical `scope_vector` is always unavailable. Static fixture conformance only.

## What changed

- `engine/data/data00f1/` (new): `sources` (four pinned documents, pointer, typed comparison), `corpus` (the 30 specs with node pin, identity rule, schema assignment and basis, owners), `resolution` (declared-order resolver, transitive closure), `factory` (`build_corpus`, `EXPECTED_UNRESOLVED`, `inventory_problems`), `a3` (`prepare_a3_inputs`, `resolve_historical_scope_vector`).
- `tests/engine/data/data00f1/` (new, 73 tests).
- Records: ADR-031 and the regenerated index; `AGENTS.md` DATA00F1 paragraph; DEFERRALS D-DATA00F1-1..4; run ledger.
- No change to any fixture, pin, packet, companion, the A3 binding, canonical text, or FUND02/DATA00F0/SEM00F code.

## Design decisions (ADR-031)

- Sources are the committed bytes. The A3 binding names E201 by its O203 effective hash; a test reproduces it (seven documentary import paths, nothing under `/records`).
- Identity per owner rule, FUND02 only. RepairPlan records/174's inner digest matches no registered subject: recorded, not verified (D-DATA00F1-3).
- Schema only where the source declares it (15 records). EffectAllocationManifest (correction_registry/2, /18) is not registered by DATA00F0: never substituted (D-DATA00F1-2). The historical registry addition 1 is shown to fail the current envelope schema.
- **MET-DIFFERENTLY:** a D201/D202 artifact reference whose body is an E201 wrapper body resolves by that body's own `/artifact` identity, verified by the wrapper's whole-body digest and then `verify_logical_artifact`. The E201 records reference each other this way. "Only whole_body" is read as applying to references to the wrapper's own identity. Coordinator to confirm.
- 26 of the 193 reference occurrences have no exact static body. They are pinned with reasons as an exact oracle (D-DATA00F1-1). The A3 current closure resolves 71/71.

## Verification

- `make test` (checkout, PG 18 via Docker): see the evidence table; `make lint` in a clean detached worktree with its own `UV_PROJECT_ENVIRONMENT`: clean.
- Mutation pass on a copy (`PYTHONPATH=<copy>`): every problem-reporting branch; see the run ledger.
- In-ticket independent review: **not run**. This Devin CLI worker cannot spawn a nested subagent (F-027). It followed the on-disk review discipline: it re-read the changed files and argued each judgment from the disk. The coordinator owes the fresh-context review.

## Acceptance criteria → evidence

| AC | required → achieved | status | evidence (tests/engine/data/data00f1/) |
|---|---|---|---|
| AC1 exact 30-record production; order/types/nulls; hashes; deep equality | engineered → fixture-verified | met | test_corpus::test_the_corpus_is_exactly_the_decoded_companion, ::test_bodies_preserve_source_order_types_and_nulls, ::test_each_record_identity_is_its_declared_digest |
| AC2 schema through DATA00F0 | engineered → fixture-verified | met-engineered(D-DATA00F1-2) | test_corpus::test_declared_schemas_validate_through_f0, ::test_the_schema_bases_are_the_sources_declarations |
| AC2 no fabrication; unavailable inputs block | engineered → fixture-verified | met | test_adverse::test_a_changed_source_byte_refuses_the_build, ::test_a_missing_fixture_record_is_reported_not_fabricated |
| AC3 rejection set | engineered → engineered | met | test_adverse (changed body/digest, wrong schema/digest/ref, conflict, missing record, reordered/typed inventory, substituted location/realm/rule/codec, forged C202 body, caller validator) |
| AC4 historical vs corrected; A3 binding; historical unavailable; current closure | engineered → fixture-verified | met | test_a3 (all) |
| corpus-wide resolve-all | engineered → fixture-verified | met-engineered(D-DATA00F1-1, D-DATA00F1-3) | test_corpus::test_every_reference_is_resolved_or_pinned, test_adverse::test_the_pinned_unresolved_set_is_an_exact_oracle |
| B27 seam | engineered → fixture-verified | met | test_corpus::test_c202_references_verify_under_the_logical_subject_only, ::test_c202_records_of_the_seam_files_verify_under_the_logical_subject_not_the_whole, test_adverse::test_c202_identities_go_only_through_fund02 |
| A3 validator/composed negatives | DATA03B/DATA08/PROOF04 | deferred (D-DATA00F1-4) | — |

Full evidence report: `docs/build/runs/DATA00F1.md#evidence-report`.
