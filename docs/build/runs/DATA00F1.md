# Run ledger — DATA00F1 Exact shared immutable data fixture factory

- **Spec:** `docs/tickets/114_DATA00F1__exact-shared-immutable-data-fixture-factory.md` (with its 2026-11-18 B27 seam note; read in full at start and again at 4.1)
- **Base:** `stevenvitali/enargeia-v09-repair01c` @ `784ead9f`
- **Branch:** `stevenvitali/enargeia-v09-data00f1-r2` (fresh run; the earlier `…-data00f1-opus-wip` and `…-data00f1` branches were not read or used)
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** devin-cli/claude-opus-5-5/subagent (model and effort self-reported and unverified, F-025: this worker believes it is a Claude Opus model; its effort setting is not observable from inside the session)
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-18T07:58:57Z (first clock read)
- **Closed:** 2026-11-18T08:57:13Z
- **ci:** pass #22@066941b (check 44270567946) · stack: #21 #20 pass · read at 2026-11-18T08:56:52Z via `ci-boundary.sh --pr 22 --stack` on the pushed code head 066941b (PR #22 → `stevenvitali/enargeia-v09-repair01c`). The closeout commit is re-read after push. Local results are locally-green only.

## Deferrals read

The full `docs/tickets/DEFERRALS.md` was read first (BM-DEFER-01). No OPEN row names DATA00F1 or is unblocked by it:
D-SEM00F-2 (remaining legs SEM04E/SEM05), D-DATA00J0-1 (DATA00J1–J3, PROOF04), D-REPAIR01B-1/2/3 (coordinator/operator, REC.2),
D-FUND02-2 (second runtime) and the FUND/AMEND/SEM00F P rows stay as they are. **Opened:** D-DATA00F1-1, -2, -3, -4. **Closed:** none.

## Requirements

None owned or re-bound (`requirements-owner.json` is empty; manifest index). Deliverables from the ticket, companion and A3 packet:
exact schema/body/ref/hash fixture production of the 30 selected records; preserve source order/types/nulls with source-hash and
deep-equality comparison; schema shape through DATA00F0; no fabricated body or runtime effect; the rejection set; historical
fixture-scope:1 vs corrected A2/B2 fields; the complete A3 fixed binding (whole wrapper + whole-body digest, four current fields,
every current consumed reference resolves, historical body unavailable); B27 seam (C202 identities only through the repaired
`verify_fixture_identity`, `f0_validator`'s `InstanceError` interface).

## Acceptance criteria

- AC1 exact production of the 30-record corpus; order/types/nulls; source hashes and deep equality (engineered + fixture)
- AC2 schema shape through DATA00F0; unavailable inputs block; no fabricated body or runtime effect (engineered + fixture)
- AC3 reject changed body/digest, wrong schema/version/ref, missing record, reordered oracle, substituted scope; current service checks stay their owners' (engineered)
- AC4 historical vs corrected fields; complete A3 fixed binding; historical unavailable; current closure resolves (engineered + fixture)
- AC5 meaningful tests, reread, self-review/gap repair, CI/PR/evidence, protected build-memory append (universal)
- AC-SEAM (B27) C202 identities only through `verify_fixture_identity`; a test over resolved records shows logical-subject-only verification

## Plan

1. `engine/data/data00f1/sources.py`: four pinned documents (committed-byte SHA-256), FUND02 + stdlib views, pointer, typed comparison.
2. `corpus.py`: the 30 specs in companion order with node pin, identity rule, schema assignment + basis, owners/consumers.
3. `resolution.py`: declared-order resolver over C202 (SEM00F handles), D201 additions/corrections, E201 records (+ inner artifacts), transitive closure.
4. `factory.py`: `build_corpus`, per-record checks, pinned unresolved oracle, `inventory_problems`.
5. `a3.py`: pinned binding, wrapper digest first, four fields, candidate equalities, current closure, historical unavailable.
6. Tests per matrix; mutation pass; ADR-031; DEFERRALS; AGENTS paragraph.

## Test matrix

| AC | tests (tests/engine/data/data00f1/) |
|---|---|
| AC1 | test_corpus: pinned sources, passes, equals companion (strict except records/153), every dictionary entry read, order/types/nulls, immutable handles, identity per rule, inner artifacts |
| AC2 | test_corpus: declared schemas valid through f0, schema bases from sources, historical body not current; test_adverse: changed source refuses build, unregistered schema never substituted, missing record reported |
| AC3 | test_adverse: changed body (pin + identity), changed digest, identity alone decisive, wrong schema, schema digest, failing schema, wrong ref, conflict, pinned oracle exact, inventory exact (reorder/missing/extra/repeat/value/type/null/order), substituted location/realm/digest rule/codec, C202 fixture refusal, forged C202 body, FUND02-only spy, caller validator, no kind/id lookup, typed strictness, correction conflict |
| AC4 | test_a3: binding = packet, effective hash; prepared inputs; transitive closure; historical unavailable + why; substitution refused; wrapper digest first; changed wrapper; altered binding (7); pinned bytes; candidate mismatch (6); receipt/proof locations; missing current body; missing field; record with problems; no selector API |
| AC-SEAM | test_corpus: C202 references verify under the logical subject only; seam files (D203/E201/E201-journeys) characterization |
| owners | test_ownership: no SEM00F/DATA00J0/jsonschema import, no json.dumps |

## Progress

- 2026-11-18T07:58:57Z start; mandatory reads (AGENTS, SETUP, authorization, worker-context, full DEFERRALS, manifest sections, LEDGER head, ticket, all six packet inputs incl. the companion decoded in full).
- Preflight: plan profile 83.5k; coordinator re-measure ~102k fixed pool; actual reads this run were within that order (the companion decode ~15k, DEFERRALS ~13k, manifest/LEDGER selections ~20k, landed FUND02/DATA00F0/SEM00F interfaces ~25k). Fit judged sufficient; no overflow stop.
- Baseline: `pytest tests/engine/data tests/engine/semantics` 566 passed at 784ead9f.
- Implemented sources/corpus/resolution/factory/a3; tests; mutation pass; ADR-031; DEFERRALS rows; AGENTS paragraph.
- Code commit 33f970a7; self-review fix (A3 shape errors) in the next commit.
- Independent review: no nested-subagent tool in this Devin CLI worker (F-027); on-disk discipline applied (every changed file re-read from disk); the coordinator owes the fresh-context review.

## Gap table

| item (spec §) | required layer | achieved layer | status | evidence |
|---|---|---|---|---|
| AC1 exact 30-record production, order/types/nulls, hashes, deep equality | engineered | fixture-verified | met | `factory.build_corpus`, `corpus.CORPUS`; test_corpus::test_the_corpus_is_exactly_the_decoded_companion, ::test_bodies_preserve_source_order_types_and_nulls, ::test_each_record_identity_is_its_declared_digest |
| AC2 schema through DATA00F0 | engineered | fixture-verified | met-engineered(D-DATA00F1-2) | 15 records validate through `f0_validator` (test_declared_schemas_validate_through_f0); correction_registry/2,/18 schema unregistered |
| AC2 unavailable inputs block; no fabrication; no runtime effect | engineered | fixture-verified | met | `sources.load` refuses changed/missing bytes; missing record reported (test_a_missing_fixture_record_is_reported_not_fabricated); library only |
| AC3 rejection set | engineered | engineered | met | test_adverse (see matrix); mutation 54/54 |
| AC3 current service checks stay owners' | engineered | engineered | met | `QUALIFICATION`; `A3GenerationInputs.qualification`; D-DATA00F1-4 |
| AC4 historical fixture-scope:1 vs corrected A2/B2 | engineered | fixture-verified | met | wrapper keeps `scope_vector`, never a current field (test_prepared_inputs_…); registry_additions/1 is not a current envelope |
| AC4 A3 fixed binding, wrapper + whole-body digest | engineered | fixture-verified | met | `a3.prepare_a3_inputs`; test_a3 (wrapper digest first, altered binding, pinned bytes) |
| AC4 historical unavailable, no fixture-content body | engineered | fixture-verified | met | test_the_historical_scope_vector_is_unavailable, test_a_body_under_the_missing_identity_would_be_refused_not_used |
| AC4 every current consumed reference resolves | engineered | fixture-verified | met | 71/71 transitive closure (test_the_current_closure_resolves_completely_and_transitively) |
| corpus-wide reference closure (resolve-all rule) | engineered | fixture-verified | met-engineered(D-DATA00F1-1, D-DATA00F1-3) | 167/193 resolve; 26 pinned with reasons |
| AC-SEAM | engineered | fixture-verified | met | test_c202_references_verify_under_the_logical_subject_only, test_c202_records_of_the_seam_files_…, test_c202_identities_go_only_through_fund02 |
| A3 validator-boundary/composed negatives | (DATA03B/DATA08/PROOF04) | — | deferred (D-DATA00F1-4) | not this ticket's layer |
| Out of scope: no source/held/external act; no edit to fixtures, pins, packets, canonical | — | — | met | diff touches only engine/data/data00f1, tests/engine/data/data00f1 and build memory |

## Evidence log

- Corpus: 30 records (12 E201 wrappers, 11 D201 correction_registry, 6 D201 registry_additions, 1 D202 schema example); `problems == ()`, `passed`.
- Identity: 12 whole-body (verify_fixture_identity, VersionRef of the wrapper identity), 6 registry additions (verify_fixture_identity), 12 logical-artifact (verify_logical_artifact); 6 inner artifacts verified; records/174 inner digest recorded (no registered subject).
- Schema: 15 validated through `f0_validator` (all valid); 15 not, each with its reason.
- References: 193 occurrences, 167 resolved (C202, D201 additions/corrections, E201 records, E201 inner artifacts), 26 pinned (3 placeholder, 17 record-digest, 4 form, 2 RepairPlan conflict).
- A3: wrapper digest 5d66c8be… verified; 71/71 current closure; historical → `A3HistoricalUnavailable` (ContentManifest fixture-content/1).
- Seam files: 67/20/59 C202-envelope records verify under the logical subject (E201 state/E201 journeys/D203); 0 under the whole body; 5 E201 C6 successor copies verify under neither.
- Mutation pass (copy at /tmp, PYTHONPATH=<copy>, `engine.__file__` checked inside the copy): 54 mutants over every problem-reporting branch of sources/factory/resolution/a3; first pass 51 killed, 3 survived (scalar type strictness; correction-registry verification in the index; the generation-id check duplicated by the candidate check). Fixed by two tests (typed strictness both ways incl. True vs 1.0; a changed correction body is a reference conflict) and by merging the duplicated generation check into one; second pass 54/54 killed, 0 equivalents. Self-review then found two A3 shape errors that escaped as `KeyError`/`PointerError` (a binding without `current_resolution` members; a candidate equality naming no node); now `A3PreparationError` (`binding-altered`/`candidate`), with tests and two more mutants: third pass 56/56 killed, 0 equivalents.

## Evidence report

1. **PR:** https://github.com/SteveVitali/Enargeia/pull/22 (base `stevenvitali/enargeia-v09-repair01c`; do not merge).
2. **AC table:** the Gap table above (also in `docs/build/pr/DATA00F1.md`). AC1, AC3, AC4 and AC-SEAM are met at the fixture-verified layer. AC2 is met-engineered(D-DATA00F1-2). The corpus-wide resolve-all is met-engineered(D-DATA00F1-1, D-DATA00F1-3). The A3 validator and composed negatives are deferred (D-DATA00F1-4).
3. **Gap analysis:** the 4.1 reread found four gaps, and all were closed:
   - a wrong schema version or digest had no test (added `test_a_schema_document_at_another_digest_is_refused`);
   - the E201 records reference each other by the wrapper body's own D201 artifact, so strict whole-body resolution left the repair and delivery references unresolved (added the verified inner-artifact registry, MET-DIFFERENTLY, ADR-031 §5);
   - a redundant second C202 verification was removed: SEM00F's resolve already requires identity equality;
   - A3 binding shape errors escaped as raw exceptions (now `A3PreparationError`).
4. **Verification:**
   - `make test` in the checkout, with PostgreSQL 18 via Docker: 1671 passed on 066941bb, no skips.
   - `make lint` in a clean detached worktree with its own `UV_PROJECT_ENVIRONMENT`: ruff clean, 153 files formatted, mypy strict with no issues. Afterwards `engine.__file__` in the checkout is `/Users/stevenvitali/Enargeia/engine/__init__.py`.
   - DATA00F1 suite: 73 passed.
   - Mutation pass: 56/56 killed.
   - Build-memory validator: tree mode reports 0 violations, and history mode `--range 784ead9f..HEAD` reports 0 violations.
   - CI: as in the header.
   - Not run: the in-ticket independent review (F-027; the coordinator owes it) and any live or runtime layer (none applies: an offline library).
5. **Deviations:** the E201 inner-artifact resolution (MET-DIFFERENTLY, ADR-031 §5). No existing assertion changed. No fixture, pin, packet, companion, binding or canonical byte changed.
6. **ci:** pass #22@066941b (check 44270567946) · stack: #21 #20 pass.
