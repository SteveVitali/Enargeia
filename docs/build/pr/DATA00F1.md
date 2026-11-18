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

## Review and corrections (2026-11-18T09:45:07Z)

The independent review of PR #22 at `3ee0cb2e` returned **PASS-WITH-FIXES**: 0 blockers, 2 major, 6 minor and 4 nits. The reviewer's model and effort are unverified. A fresh-context repair worker applied the fixes in commit `1921f22b` (harness devin-cli/claude-opus-5-5/subagent; model and effort unverified). The decisions are recorded in ADR-032, which amends ADR-031; ADR-031 is not edited. Operator decision **B33**, verbatim: "Follow the text (Recommended)".

### Dispositions

All new tests are in `tests/engine/data/data00f1/test_review.py`. "Fail-before" means the test was run on a copy at `3ee0cb2e`.

| # | finding | disposition | tests | fail-before |
|---|---|---|---|---|
| 1 | MAJOR: the C202 registry was trusted from the caller | fixed. `_from_c202` requires a `C202ArtifactRef` identity equal to the reference (kind, id, version, digest; `schema_version` for an ArtifactRef; the digest hex for a C201 Ref), FUND02 verification (unchanged), a C202 registry-body pointer whose committed identity is that identity, and a body typed-equal, with member order, to the committed node. The bytes come through `f0_validator().registry.document(uri=C202_SCHEMA_ID)`, SHA-256-checked and parsed by FUND02, and the resolved body is the committed node. `prepare_a3_inputs` refuses unless `corpus.passed`. Every genuine SEM00F record equals the committed bytes, so there is no stop | `test_a_registry_answering_with_another_record_never_passes[every-ref, artifact-refs]`, `test_a_genuine_record_at_another_location_is_a_conflict`, `test_a_reordered_record_body_is_a_conflict`, `test_an_identical_body_under_another_committed_identity_is_a_conflict` (the scenario registry has 63 rows and 60 distinct bodies), `test_a_record_at_a_non_registry_location_is_a_conflict` ×3, `test_a_registry_ignoring_schema_version_is_refused`, `test_a_registry_identity_of_another_type_is_refused`, `test_genuine_sem00f_records_are_the_committed_bytes` | each fails at `3ee0cb2e`. The swapped and moved registries gave `passed True`. The every-ref swap was already not passed, but showed 0 C202 ArtifactRef conflicts. The last test is an oracle and passes at both |
| 2 | MAJOR (B33): the E201 inner-artifact resolution path | removed: the registry, its index entries, its `_verify` branch and `_Body.wrapper`. `REGISTRY_ORDER` now has 4 entries. The pinned oracle has 28 entries (4 changed; see below). A3 is unaffected | `test_e201_fixture_state_refs_resolve_only_against_whole_body_hashes`, `test_the_a3_closure_uses_no_e201_inner_artifact` (71: C202 51 / correction_registry 11 / registry_additions 9) | the first fails; the second is a proof and passes at both |
| 3 | minor: A3 inputs could be prepared from a corpus that did not pass | fixed by finding 1's refusal, placed after the per-record `wrapper` check | `test_a3_inputs_come_only_from_a_passed_corpus` | fails |
| 4, 9 | minor/nit: the wording of D-DATA00F1-1 | dated note: count 28; the 4 program-1/activation-1 references verify in C202 and only their VersionRef form is refused (SEM00F's form policy, with the coordinator as unblocker); the 48 native `{kind,id}` references are out of scope by design | records only | — |
| 5 | minor: DEFERRALS rule 5 on D-DATA00F1-3 | dated note in `unblocked by`: `owner: operator; trigger: REC.2` | records only | — |
| 6 | minor: mutant M1 at `resolution.py:334` survived | moot: the code is removed (finding 2) | — | — |
| 7 | minor: registry-addition locations named the row | the location is now `…/registry_additions/<i>/body` | `test_every_reported_location_dereferences_in_the_committed_bytes` | fails |
| 8 | minor: seam records that verify under neither subject | new row D-DATA00F1-6 | records only | — |
| 10 | nit: `CorpusRecord._plain` was mutable | the record, the A3 inputs and the resolver index hold frozen values (`sources.freeze`/`thaw`) | `test_no_mutable_state_is_reachable_from_the_handles` | fails |
| 11 | nit: floats | refused on purpose and documented (ADR-032 §5). No behaviour change | `test_floats_are_refused_as_non_exact_numbers` | passes at both (it pins the behaviour) |
| 12 | nit: compare receipt locations in order | **not applied (stop condition: it would change an A3 result).** The wrapper's receipts resolve to correction_registry 13, 15, 16, 14, while the binding's `receipt_body_selectors` list 13, 14, 15, 16, so an in-order check refuses the genuine binding. Order stays checked by the candidate equality, and the location check stays an exact multiset | `test_receipt_locations_are_a_set_in_the_binding` | passes at both (evidence). **Coordinator/operator to rule** |

**Pinned-oracle change, forced by B33** (`EXPECTED_UNRESOLVED`, 26 → 28; every other entry is unchanged), in `E201-backend-fixture-state.json`:
- `#/records/216/body/delivery_ref`: resolved → UNRESOLVED;
- `#/records/178/body/last_transition_ref`: resolved → UNRESOLVED;
- `#/records/177/body/plan_ref`: CONFLICT → UNRESOLVED;
- `#/records/178/body/plan_ref`: CONFLICT → UNRESOLVED.

The corpus now has 193 occurrences: 165 resolved, 28 pinned.

**Changed existing tests:**
- `test_adverse::test_a_wrong_reference_is_reported` and `::test_the_pinned_unresolved_set_is_an_exact_oracle` now use records/150 `component_receipts/0`, because records/178 `last_transition_ref` is now pinned;
- `test_corpus::test_every_reference_is_resolved_or_pinned` drops the removed registry;
- `test_adverse::test_equal_digest_bodies_that_differ_are_a_conflict` now builds a duplicate reordered D201 registry addition, because a C202 answer is now always the committed node.

No fixture, pin, canonical byte, packet, companion or A3 binding changed. No code changed outside `engine/data/data00f1`.

### Mutation pass

Run on a copy (`PYTHONPATH=<copy>`; `engine.__file__` resolved inside the copy). **23 mutants over the new checks: 22 killed and 1 equivalent.** The equivalent mutant is M9: it returns `freeze(record.body())` instead of the committed node, and the preceding typed-equality check makes the two the same value. Killed:
- identity, schema_version, C201 hex and identity type;
- the committed-identity problem and the committed-identity compare;
- the body differ check and the pointer shape;
- the registry-addition location;
- the freeze of the index, the record, the A3 wrapper and the A3 fields;
- the thaw on resolve and on the record;
- the `corpus.passed` refusal;
- float as a number;
- dropping one oracle entry, and the plan_ref status;
- freeze of lists and of dicts;
- removing the C202 FUND02 verification.

### Verification

- DATA00F1 suite: 91 passed (73 before, 18 new). On the `3ee0cb2e` copy, the new file gives 14 failed and 4 passed (the oracle, proof, float and receipt-evidence tests).
- `make test` in the checkout (PostgreSQL 18 via Docker): **1689 passed** at `1921f22b`, no skips.
- `make lint` in a clean detached worktree with its own `UV_PROJECT_ENVIRONMENT`: ruff clean, 154 files formatted, mypy strict with no issues in 69 files. Afterwards `engine.__file__` in the checkout is `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- Build-memory validator, tree mode and `--range 784ead9f..HEAD`: see the PR body and the final report.

### DEFERRALS

- Dated notes on D-DATA00F1-1 (findings 4 and 9) and D-DATA00F1-3 (finding 5).
- New rows:
  - D-DATA00F1-5 (kind D; owner: operator; trigger: REC.2): the inner-identity question, a REC.2 candidate erratum;
  - D-DATA00F1-6 (kind D; owner: operator with the coordinator; trigger: REC.2 or the first consuming ticket): the five seam records.
- All rows stay OPEN.
