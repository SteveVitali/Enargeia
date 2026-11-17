# Run ledger — DATA00F1 Exact shared immutable data fixture factory

- **Spec:** `docs/tickets/114_DATA00F1__exact-shared-immutable-data-fixture-factory.md` and its packet `docs/build/planning/v09/packets/DATA00F1/` (companion.json decoded in full, every one of its 210 dictionary entries used; owning-sections.md; schema.sql (empty); requirements-owner.json (no roots); A3-approved-clarification.md and A3-fixture-consumption-binding.json read in full; closure.json/budget.json as provenance)
- **Base:** `stevenvitali/enargeia-v09-data00f0` @ `1583006` (main; PR #14 merged by the operator). The unverified prior Opus WIP branch `stevenvitali/enargeia-v09-data00f1-opus-wip` (F-026) was never read or used.
- **Branch:** `stevenvitali/enargeia-v09-data00f1` @ starting `f9a7bfcd497e140f6ce09d8a3108fe14f2a24f8a`
- **Config:** implement-spec full preset (all rigor phases on), autonomous=true, committed build memory (`docs/build`)
- **Harness:** devin-cli/swe-2-high (foreground subagent)
- **Skills:** agent-skills at `/Users/stevenvitali/agent-skills` (commit `e981ec5`)
- **Started:** 2026-11-17T~17:00Z (first clock read 2026-11-17T18:33:17Z during investigation)
- **Closed:** 2026-11-17T19:00Z
- **ci:** pending — recorded by the coordinator after push (the worker stops at PR creation).

## Deferrals read

The full `docs/tickets/DEFERRALS.md` was read first (BM-DEFER-01). Rows this ticket unblocks: none fully. **D-DATA00J0-2** stays OPEN — its flip requires a boundary dated after 2026-11-17 (F-005); this run is still dated 2026-11-17.

**Opened (append-only):**
- **D-DATA00F1-1** (D): canonical fixture defect — `D201-fixtures.json /registry_additions/1` (and sibling `/0`) is an `AssertionVersion` ref whose body names `contract_type: AcceptedAssertionEnvelope` but fails its named D201 schema (`acceptance_group_id` and `record_digest` required). Recorded as two `schema-validation` problems; `require_clean()` refuses; the bytes were not touched.
- **D-DATA00F1-2** (D): canonical packet defect — `closure.json`/companion pin stale file hashes (`E201-backend-fixture-state.json` `1fed11a3…` vs committed `863bd74c…`; `D202-fixtures.json` `97f273ef…` vs committed `203b05c6…`) while all 30 companion-embedded bodies equal the committed entries. The factory pins the committed bytes.

**Closed (flipped):** none.

## Requirements

None owned (requirements-owner.json has no roots; schema.sql is empty). The owned duty comes from the ticket and the companion: exact static schema/body/ref/hash fixture production for the 30-record synthetic corpus, with the approved A3 fixed binding.

## Acceptance criteria → evidence

1. **Exact 30-record corpus, order and selectors** — `F1_SELECTIONS` is the decoded companion order; `tests/engine/data/data00f1/test_companion.py` proves the table, order, owners/consumers and canonical equality of every entry against the companion bodies; `test_factory.py` proves count, entry kinds and `record()` lookup.
2. **Deep equality and digests vs packet/source** — companion-body canonical equality for all 30; source SHA-256 pinned per document and refused on any byte change (`source-digest`/`source-missing`); declared digests recomputed under the fixtures' declared `fixture-python-json-ascii/1` scheme (all records and registry additions verify; correction `artifact.digest` is an identity claim, declared-only — ADR-022 §2).
3. **Schema, version and reference resolution** — 16 bound entries validate through DATA00F0's composed validator (exact URI + version + digest pin); 14 unbound artifact kinds carry no schema claim; binding table pinned in `test_factory.py`. `FixtureResolver` implements the E201 `reference_resolution` order over all five layers; `test_resolver.py` pins 236 resolved / 38 recorded reference facts and every refusal class.
4. **Immutable/mutation-resistant handles** — frozen dataclasses, deep copies out of `entry()`/`body()`/`identity()`/`document()`; `test_handles_are_mutation_resistant`, `test_corpus_handles_are_immutable`.
5. **Rejections** — changed body (`body-digest`), wrong declared digest, wrong schema ref (`schema-validation`), unknown schema (`schema-unbound`), missing record (`missing-record`), missing/changed source bytes (`source-missing`/`source-digest`), wrong ref/digest/version (`ref-digest`/`unresolved`/`ref-conflict`/`ref-form`), reordered/duplicate oracle and substituted scope (`test_adverse.py`).
6. **A3** — `a3.py` consumes exactly the four approved fields; verifies the complete wrapper + `whole_body` digest; `scope_vector` preserved verbatim but excluded; metadata fields never consulted; `scope_vector`'s stale manifest digest refuses as a current ref; release candidate is canonically identical to `/records/149` (A3→A4 continuity); tampered candidate/fields fail (`test_a3.py`).
7. **No invented bodies / no runtime** — resolver raises on absent bodies; nothing executes; `realm` is `synthetic_contract_fixture`; static pass is never eligibility (`test_static_success_is_not_a_semantic_or_runtime_claim`).

## Plan → what was built

- `engine/data/data00f1/sources.py`: the three pinned `FixtureDocument`s.
- `selections.py`: the 30 `(document, selector, owner, consumers)` selections in companion order.
- `problems.py`: `Problem` + `FixtureError` (collected, never dropped).
- `factory.py`: `FixtureRecord`/`FixtureCorpus`/`FixtureFactory`/`f1_fixture` — pinned load (FUND02 parse + stdlib digest view), entry-kind dispatch, digest verification, DATA00F0 schema binding, `require_clean`, `resolver()`.
- `resolver.py`: `FixtureResolver` complete-identity resolution across the five ordered layers; `ResolvedRef`/`ResolutionReport`/`RefError`.
- `a3.py`: the approved A3 fixed binding (`A3_FIELDS`, `a3_binding`, `A3Binding`).

## Recorded readings and defects

See ADR-022: entry-kind dispatch by selector; `fixture-python-json-ascii/1` digest scheme (stdlib-parse view used only for digest verification and validator input; corpus values stay FUND02); def-name binding picks the sole validating candidate (D202 `DependencyManifest` over the failing C202 def; D201 `CommitGroupReceipt` for the D202-ported schema example); unbound kinds; correction `artifact.digest` declared-only; and the two canonical defects (D-DATA00F1-1, D-DATA00F1-2).

## Self-review

- Mechanical pass: lint clean (ruff + format + mypy strict); mutation sanity: the tampered-document tests in `test_factory.py`/`test_adverse.py` kill the digest/schema checks directly.
- Fresh ticket reread performed after implementation; gap repair added the companion-root assertion test, deep-copy `document()` accessor and `source-missing` problem.
- Known limitation (by design, recorded): the 38 resolver problems are fixture content (dangling artifact references and D201F-form refs the accepted registry refuses), pinned as facts; A3's four-field closure resolves completely.

## Verify

- `make lint`: clean (ruff check + format check + mypy strict, 69 source files).
- `make test`: **1365 passed** in ~171s on PostgreSQL 18 (Docker/PostGIS) at the pre-review head `075d77e` — 1299 prior + 66→67 new DATA00F1 tests; **1373 passed** at `462f04b` after the review fixes (74 DATA00F1 tests), re-verified by the coordinator.
- `check-build-memory.sh .` and `--range 1583006..HEAD`: run at closeout (recorded below).
- Context: peak ~186k/262k observed during the run (see context-profiles/DATA00F1.json).

## Files

- `engine/data/data00f1/{__init__,sources,selections,problems,factory,resolver,a3}.py`
- `tests/engine/data/data00f1/{conftest,test_companion,test_factory,test_resolver,test_a3,test_adverse}.py`
- `docs/adr/ADR-022-data00f1-*.md`, `docs/adr/README.md` (regenerated)
- `docs/build/runs/DATA00F1.md`, `docs/build/planning/v09/context-profiles/DATA00F1.json`
- `docs/build/BUILD_INDEX.md` (row 114), `docs/tickets/DEFERRALS.md` (D-DATA00F1-1, D-DATA00F1-2), `AGENTS.md` (consumer note)
- Coordinator-owned (untouched): `docs/build/pr/DATA00F1.md`, LEDGER close entry, CI-boundary artifact.

## Independent-review findings → fixes (2026-11-17, second pass)

The independent review of PR #16 @ `075d77e` returned CHANGES REQUIRED (2 major,
5 minor, nits). All findings verified mechanically before fixing; see ADR-023
(ADR-022 §2 carries a dated amendment note, append-only).

| # | finding | fix |
|---|---|---|
| 1 major | correction `artifact.digest` is derivable under FUND02 `logical-artifact/1` — ADR-022 §2 checked the wrong subjects (verified: all 25 corrections satisfy `verify_logical_artifact`) | `_correction_digest` verifies every correction through `verify_logical_artifact`/`VersionRef`; mutation of body or digest → `body-digest`. New tests pin both mutations |
| 2 major | `_fixture_sha256` reimplemented `fixture_python_json_ascii_sha256` (second digest, weaker — no `allow_nan=False`) | removed; `engine.foundation.fund02.producers` is the only digest source |
| 3 major | AGENTS.md note documented a nonexistent API | note rewritten against `__init__.py` exports (`FixtureFactory.load` keyword-only, `corpus.record`, `body_digest`/`computed_body_digest`, `factory.resolver(accepted=…)`, mandatory `a3_binding(corpus, resolver)`) |
| 4 minor | resolver dropped cross-layer conflicts (first-hit win) | `_versioned` collects all layer hits: matched+beside-mismatch → `ref-conflict`; equal digest + differing bodies → `ref-ambiguous`; identical claims resolve at the earliest layer. Docstring corrected; new refusal tests added |
| 5 minor | `a3_binding` made the closure check optional | `resolver` is now a required parameter; consumed-field resolution always runs |
| 6 minor | scenario resolution keyed on id only | a `{kind, id}` ref must agree with every kind the id is claimed under in the versioned layers (`ref-conflict` otherwise) |
| 7 minor | missing historical `fixture-content/1` body not pinned as a negative | `test_the_missing_historical_body_is_never_fabricated` asserts `unresolved` |
| nits | `_schema_name`/`_declared_digest` guards; `_entry_kind` restricted to the four known collections (`unknown` + `selector` problem); `resolve_pointer` failures collected as `Problem`s with a placeholder record; schema bindings pinned by full URI | all applied |

After the fixes: `uv run pytest tests/engine/data/data00f1 -q` → 74 passed;
ruff/format/mypy clean; full `make test` at `462f04b` → **1373 passed**;
`check-build-memory.sh` → 0 violations. The corpus still surfaces exactly the two pinned `schema-validation`
problems (D-DATA00F1-1); pinned resolver expectations (236 resolved / 38 problems)
are unchanged.
