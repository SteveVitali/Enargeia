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

## Second audit and corrections (2026-11-18T11:05:00Z)

A second independent audit of PR #22 at `9e6e7d0b` returned **PASS-WITH-FIXES**: 0 blockers, 2 major, 3 minor and 3 nits, plus a mutation-survivor list (finding 9) and an optional hardening (finding 10). The auditor's model and effort are unverified. A fresh-context repair worker applied the fixes (harness devin-cli/claude-opus-5-5/subagent; model and effort unverified). The decisions are recorded in ADR-033, which amends ADR-031 and ADR-032; neither is edited.

### Dispositions

All new tests are in `tests/engine/data/data00f1/test_second_audit.py` (32 cases). "Fail-before" means the test was run on a copy at `9e6e7d0b` (`PYTHONPATH=<copy>`, `engine.__file__` inside the copy).

| # | finding | disposition | tests | fail-before |
|---|---|---|---|---|
| 1 | MAJOR: a forged corpus or record passed, and A3 prepared from it | fixed. `passed` is derived and sealed (ADR-033 §1; the seal was chosen, because a fully derived form would have to re-run the whole build). It requires the `build_corpus` seal with every field the same object (the seal is set only for module-pinned sources), `f0_validated is True`, no problem, records exactly the `CORPUS` spec objects in order, and each record with no problem and a body that re-hashes to its node pin. A3 re-reads the committed records/150 node, requires the record to be its spec and typed-equal to it, requires the node to hash to the pin, and uses that node. A3 resolves with its own `ReferenceResolver` over the committed bytes; from the corpus it takes only the C202 locator, whose every answer is verified | `test_a_constructed_corpus_never_passes` (the empty corpus and an exact copy), `test_a_replaced_record_never_passes` (the auditor's forged wrapper), `test_replaced_problems_never_pass`, `test_a_foreign_resolver_never_passes`, `test_each_derived_condition_is_decisive_on_a_resealed_corpus`, `test_a_bypassed_source_pin_is_never_sealed`, `test_a3_rereads_the_committed_wrapper`, `test_a3_checks_the_pinned_node_hash`, `test_a3_never_uses_the_corpus_resolver` | all fail. The first four, the bypass test and the A3 re-read test fail behaviourally (passed True, or no refusal). The resolver test fails because the corpus resolver was used. The resealed and node-hash tests fail structurally (`_seal_content`/`_pinned_documents` do not exist) |
| 2 | MAJOR: a read-varying `corpus=` sequence | fixed. `corpus=` is kept, because the adverse tests need it and no contract consumer uses it. `tuple(corpus)` is taken once; entries must be exactly `CorpusSpec` (`FixtureFactoryRefusal`); the snapshot is compared by identity with `CORPUS` before materializing | `test_a_read_varying_corpus_sequence_never_passes`, `test_corpus_specs_must_be_exactly_corpus_specs` | both fail (29 records passed; a non-spec entry crashed with `AttributeError`) |
| 3 | minor: the inventory skipped records the corpus lacks | fixed. `missing in corpus <loc>` is reported for each pinned record the corpus lacks, and `corpus records are not exactly the pinned CORPUS` when the specs are not the `CORPUS` objects in order | `test_inventory_reports_a_record_the_corpus_lacks` | fails (returned `[]`) |
| 4 | minor: unverified plain bodies; the bytes-subclass forgery | fixed. `sources.load` requires exactly `bytes` (`source-type`). The index keeps both views of every body (registry additions, correction rows, E201 records), and a body whose views differ resolves as CONFLICT; the same holds for the committed C202 node | `test_a_bytes_subclass_source_is_refused`, `test_an_indexed_body_whose_views_differ_is_a_conflict[correction, addition, e201-record]`, `test_a_c202_body_whose_views_differ_is_a_conflict` | all fail (the correction and C202 forgeries resolved; the other two were conflicts for another reason) |
| 5 | minor: undocumented raw exceptions | fixed. `source-missing`; `source-type` for a non-mapping or a `str`; `binding_bytes="x"` is `binding-altered`; a raising or recordless C202 registry is a reported CONFLICT; `resolve(None)` is UNRESOLVED; `inventory_problems` reports non-lists, non-object entries and non-corpora; `prepare_a3_inputs(None)` is `corpus`; the historical lookup refuses a corpus that did not pass | `test_missing_and_mistyped_sources_are_source_errors`, `test_mistyped_binding_bytes_are_binding_altered`, `test_a3_refuses_what_is_not_a_corpus`, `test_a_misbehaving_registry_is_a_reported_conflict[raises, no-record]`, `test_non_references_and_non_lists_are_reported` | all fail with the raw `KeyError`/`TypeError`/`AttributeError`/`RuntimeError` |
| 6 | nit: key order was relaxed across all of records/153 | fixed. `KEY_ORDER_RELAXED` maps records/153 to exactly `{"/body"}`, and `typed_problems(unordered=)` relaxes only those pointers | `test_key_order_is_relaxed_only_at_records_153_body` | fails (a top-level reorder was not reported) |
| 7 | nit: the Schema rows' historical note | the note for /10, /13, /16 and /19 now reads "registry Schema row …; no JSON-Schema is declared for it" | `test_the_schema_registry_rows_are_described_as_such` | fails |
| 8 | nit: DEFERRALS rule 5; the 54/56 count | dated notes: D-DATA00F1-1's coordinator leg is owner: build coordinator; trigger: SEM02A (134), the first chain ticket after DATA00F1 that consumes the SEM00F/DATA00F0 reference interfaces, ahead of REC.2. D-DATA00F1-2 is trigger: DATA02C (136). D-DATA00F1-6 is trigger: REC.2 (229), because no chain ticket is known to consume the five records. Count correction below | records only | — |
| 9 | first-pass mutation survivors | killed by tests | `test_only_whole_body_records_are_indexed`, `test_body_artifact_is_skipped_only_for_an_e201_wrapper`, `test_array_indices_have_no_leading_zero`, `test_each_candidate_equality_is_decisive[0, 1, 2]` | pass at both (they pin existing behaviour; the mutation pass shows each is decisive) |
| 10 | optional: receipt i against body i; the redundant `len` | applied. Receipt i must resolve to a committed body whose own `/artifact` is receipt i; the `len` check is dropped. The set-based location comparison stays, as the coordinator accepted (the binding's selectors are in index order, and the order is enforced by the ordered candidate equality; ADR-033 §10) | `test_each_receipt_resolves_to_its_own_body` | fails (structurally: no own resolver to inject) |

**Count correction (run ledger, first pass):** the AC table row "mutation 54/54" is the second pass. The final first-run count was **56/56** killed, 0 equivalents (third pass), as stated in the Verification section.

**Changed existing tests** (intent kept; ADR-033 Consequences):
- `test_a3::test_a_body_under_the_missing_identity_would_be_refused_not_used` now injects the holding resolver through `a3._own_resolver`;
- `test_a3::test_a_wrapper_record_passing_corpus_checks_is_still_digest_checked`: the forged records are now refused as `corpus` (unsealed), and as `wrapper` (not the committed node) with `passed` forced. They were refused as `wrapper-digest` before, a check they no longer reach;
- `test_a3::test_a_missing_current_body_fails_preparation`: the replaced resolver is refused as `corpus`, and the withholding resolver is injected through `a3._own_resolver` to reach `current-closure`.

No honest-path result changed: 30 records; 193 occurrences, of which 165 resolve and 28 are pinned; an A3 closure of 71 (C202 51 / correction_registry 11 / registry_additions 9). No fixture, pin, canonical byte, packet, companion, A3 binding or oracle entry changed. No code changed outside `engine/data/data00f1`, its tests, AGENTS.md's DATA00F1 paragraph and the records.

### Mutation pass

Run on a copy (`PYTHONPATH=<copy>`; `engine.__file__` resolved inside the copy). **47 mutants over the new checks and the four first-pass survivors: 46 killed and 1 equivalent.** The equivalent mutant is M42, which drops the "receipt i is not in the closure" problem. Every receipt occurrence is a closure start entry, and `closure` emits a resolution for every start entry. A 48th mutant was removed together with its code: the record-hash check in A3 was redundant with the committed-node hash, because typed-equal values have one fixture-codec hash, and the first pass showed each of the two covering the other.

Killed:
- the seal; each derived condition (problems, spec identity, record problems, re-hash, length, tuple type); the seal content (qualification, `_plain` under an in-place reorder that keeps the hash); always sealing a bypassed build;
- reading `corpus` twice; the spec type and identity checks; the sources mapping and missing-document checks;
- the inventory's missing-in-corpus, spec-compare and input guards; relaxing order everywhere;
- the `bytes` type guard; `resolve(None)`; the view checks at index time, at resolve time and for C202; the raising and recordless registries;
- A3: the committed wrapper, the spec identity, the committed hash, the typed compare, its own resolver (closure and historical), the historical passed check, the corpus type, the lookup wrap, the per-receipt artifact check, the receipt multiset and the allowed paths;
- the first-pass survivors: the `digest_rule` filter, the `/body/artifact` skip, the leading-zero guard and the first-equality-only loop;
- the Schema-row note.

### Verification

- DATA00F1 suite: 123 passed (91 before, 32 new). On the `9e6e7d0b` copy, the new file gives 26 failed and 6 passed (the finding 9 tests).
- `make test` in the checkout (PostgreSQL via Docker): **1721 passed**, no skips.
- `make lint` and the build-memory validators: see the PR body and the final report.

### DEFERRALS

- Dated notes on D-DATA00F1-1, D-DATA00F1-2 and D-DATA00F1-6 (rule 5: one trigger each). No new row. All rows stay OPEN.

## Recheck and corrections (2026-11-18T11:43:15Z)

A recheck of PR #22 at `c1dc2eb0` returned **PASS-WITH-FIXES**. All 10 findings of the second audit (ADR-033) are closed. The recheck raised 2 minor findings and 3 nits. The reviewer's model and effort are unverified. A fresh-context repair worker applied the fixes (harness devin-cli/claude-opus-5-5/subagent; model and effort unverified). The decisions are recorded in ADR-034, which amends ADR-033; ADR-031, ADR-032 and ADR-033 are not edited.

### Dispositions

All new tests are in `tests/engine/data/data00f1/test_recheck.py` (6 cases). "Fail-before" means the test was run on a copy at `c1dc2eb0` (`PYTHONPATH=<copy>`, `engine.__file__` inside the copy).

| # | finding | disposition | tests | fail-before |
|---|---|---|---|---|
| 1 | minor: `ReferenceResolver.resolve` read its input more than once, so a read-varying `Mapping` could pair a forged key with a genuine body | fixed (ADR-034 §1). `resolve` takes one `dict(value)` snapshot. The form, the parsed reference and the reported key all come from it. A parsed reference is keyed on its parsed identity, which is exactly the identity that is looked up and verified; an unparsed one is keyed on the snapshot as written. `_parse` takes the snapshot. `type(value) is dict` was not chosen, because the snapshot closes the forgery without narrowing the accepted input | `test_recheck.py::test_a_read_varying_reference_is_read_once` (the forgery returns exactly the honest answer for the genuine identity; the reverse forgery is UNRESOLVED under the forged identity) | fails. At `c1dc2eb0` the forgery resolves as `resolved`, with key `('Forged', 'forged', '9', '000…0')` and the genuine body's location `C202-contracts.json#/x_review_journey/artifacts/53/instance` |
| 2 | minor (test gap): dropping `corpus.resolver`, `record.schema_result` or `record.references` from `_seal_content` survived | tests added (no code change). Each field is rewritten in place with `object.__setattr__` to an equal value that is another object, without re-sealing; `passed` must be False and A3 must refuse the corpus as `corpus` | `test_an_in_place_rewrite_of_a_sealed_field_never_passes[corpus.resolver, record.schema_result, record.references]` | pass at both (they pin existing behaviour); each kills its mutant (below) |
| 3 | nit: relaxing member order in A3's committed-node comparison survived | test added (no code change). With `passed` forced, a records/150 record with its members reordered (same values, same node hash) is refused as `wrapper: … not the committed node`, at the top level and inside `/body` | `test_a3_refuses_a_member_reordered_wrapper[wrapper, wrapper-body]` | pass at both; each kills its mutant |
| 4 | nit: AGENTS.md said A3 never uses `corpus.resolver` | corrected. The DATA00F1 paragraph now says that of `corpus.resolver`, A3 takes only the C202 locator (`corpus.resolver.c202_locator`), whose every answer is verified (ADR-033 §3, ADR-034) | records only | — |
| 5 | nit: D-DATA00F1-1 did not say why ADMIN01B (116) is not the trigger | dated note appended (append only). ADMIN01B lists SEM00F, DATA00J0, DATA00F0 and DATA00F1 as dependencies, but it reuses only `f0_registry()`/`f0_validator()` and uses no reference interface. The trigger stays SEM02A (134) | records only | — |

No existing test changed. No honest-path result changed: 30 records; 193 occurrences, of which 165 resolve and 28 are pinned; an A3 closure of 71 (C202 51 / correction_registry 11 / registry_additions 9). No fixture, pin, canonical byte, packet, companion, A3 binding or oracle entry changed. No code changed outside `engine/data/data00f1/resolution.py`, the new test file, AGENTS.md's DATA00F1 paragraph and the records.

### Mutation pass

Run on a copy of the corrected tree (`PYTHONPATH=<copy>`; `engine.__file__` resolved inside the copy, `/tmp/d1-mut/engine/__init__.py`). **7 mutants: 7 killed, 0 equivalent.** Each mutant survives the 123 pre-existing DATA00F1 tests and is killed by the named new test:

| mutant | killed by |
|---|---|
| M1: the reported key read from `value.get(...)` again (the pre-fix code) | `test_a_read_varying_reference_is_read_once` |
| M2: `corpus.resolver` dropped from `_seal_content` | `test_an_in_place_rewrite_of_a_sealed_field_never_passes[corpus.resolver]` |
| M3: `record.schema_result` dropped | `…[record.schema_result]` |
| M4: `record.references` dropped | `…[record.references]` |
| M5: A3's comparison relaxed to value equality (member order ignored everywhere) | `test_a3_refuses_a_member_reordered_wrapper[wrapper]` and `[wrapper-body]` |
| M6: order relaxed at the top level only (`unordered={""}`) | `…[wrapper]` |
| M7: order relaxed at `/body` only (`unordered={"/body"}`) | `…[wrapper-body]` |

### Verification

- DATA00F1 suite: 129 passed (123 before, 6 new). On the `c1dc2eb0` copy, the new file gives 1 failed and 5 passed (the finding 2 and 3 tests pin existing behaviour).
- `make test` in the checkout (PostgreSQL via Docker): **1727 passed**, no skips.
- `make lint` in a clean worktree with its own `UV_PROJECT_ENVIRONMENT`: ruff check passed, 156 files formatted, mypy found no issues in 69 source files.
- `check-build-memory.sh .` and `check-build-memory.sh . --range 784ead9f..HEAD`: 0 violations (run on the records commit; see the final report).

### DEFERRALS

- Dated note on D-DATA00F1-1 (ADMIN01B is not the trigger). No new row. All rows stay OPEN.
