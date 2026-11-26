PR-Identity: CODEORG03A

## Summary

CODEORG03A (115g, B45) moves the sole canonical codec from `engine/foundation/fund02` to
`engine/codec` with responsibility-named modules. It makes the codec the one owner of the RFC 6901
JSON pointer, the typed comparison of JSON values and pinned-document loading, which existed in
three to four copies. Every consumer keeps its results, exception types and messages; the
differences between the former copies are explicit parameters. No codec, profile, digest, ref or
bound behaviour changes. Decisions: ADR-075.

## What changed

- **Package** `engine/codec/` (`git mv`, one object per seal/sentinel/singleton/class):
  `canonical_json` (was `cjson`, byte-identical), `digests` (was `profiles`), `refs`, `literals`
  (was `values`, byte-identical), `producer_codecs` (was `producers`), `conformance` (owner of the
  D201 contracts pin, `load_source` removed), new `pinned.py`, `json_pointer.py` (was
  `engine/data/data00j0/pointer.py`, merged). `__init__.py` publishes symbols only (`__all__`,
  no submodule re-export): one import path per symbol (FOUNDATION-SRC-21).
- **Pinned loader** (FOUNDATION-SRC-14): `load_pinned_json`, `load_pinned_views` (exact + stdlib
  views), `require_pinned_bytes`, `sha256_problems`; `PinnedSourceError(ValueError)` keeps the
  former message; strict-parse failures stay `CodecError`.
- **One pointer and typed comparison** (APP-02, APP-TESTS-22): `resolve_pointer(..., error=)`,
  `escape`/`unescape`, `value_problems(..., key_order=, sort=)`, `typed_problems(..., unordered=)`.
- **Consumers**: data00j0 (sources, registry, shape), data00f0 (adapter, validator,
  member_order), data00f1 (sources, factory, resolution, a3), sem00f (source, journey, registry),
  admin01a1 (catalog, account_contract, accounts), fund04 (evaluate, schemas) import from
  `engine.codec`. The local pointer/comparison/loader copies are gone. data00f1 and SEM00F keep their
  `PointerError` subclasses through `error=`. The inline token unescapes (catalog, journey,
  registry, validator) use `unescape`.
- **Tests**: `tests/engine/foundation/fund02/` → `tests/engine/codec/`, unchanged except imports and
  the edits ADR-075 §9 lists. New `tests/engine/codec/test_json_pointer.py`: a frozen oracle of
  the former copies verbatim at de745922, per-consumer differentials (equal result, exception type
  and message) and behaviour tests.
- **Guards**: `tests/support/codec_guard.sole_owner_violations` plus tests in
  `tests/architecture/test_codec_sole_owner.py`. They refuse a second RFC 6901 token grammar or a
  hash-and-parse pinned loader under `engine/`, with seeded copies and former owners with a copy
  appended. Dependency-rules table: `engine.codec` → codec. The 30 eliminated known internal
  imports and the `engine/foundation/fund02` ticket-name row are removed; nothing is widened.
- **Docs**: architecture.md (status, package table, current layout, checked guards),
  conventions.md rule 14 marked checked, `engine/__init__.py` overview, AGENTS.md dated note,
  DEFERRALS locator note (D-FUND02-1/-2, D-REPAIR01B-3; no status change), ADR-075 + index.

## Design decisions (ADR-075)

1. Two comparison contracts in one module, not one function with a dialect switch: they kept
   different messages and semantics. `value_problems` checks that an exact view agrees with the
   plain view. `typed_problems` compares two values strictly, each side exact or plain.
2. Consumer exception classes stay what their callers catch (subclass + `error=`); data00j0's class
   *is* the codec's, because its module moved.
3. One recorded message change: the former SEM00F copy printed an out-of-range non-ASCII-digit
   index as its integer value; all consumers now print the token as written. No former test case
   changes.
4. data00j0's decisive "digest" control now patches the codec seam `pinned.sha256_problems`.
5. `D201_CONTRACTS_PATH`/`_SHA256` and the constants consumers already used are in the public API.

## Verification

- Before (de745922): `make lint` 0; `make test`: 2650 pytest (PG18) passed, 356 review self-test, 108 node, 30/31 Chromium (one load flake in `same browser account lifecycle`, passes standalone; frontend untouched).
- After (ee23bd9a): `make lint` 0 (incl. `check_review.py inventory`/`map`/`live` PASS); `make test` 0: 2695 pytest incl. PostgreSQL 18 (no skips), 356 self-test, 108 node, 31 Chromium; `make test-pg-teardown` 0.
- `check_review.py landed --ticket CODEORG03A --rev HEAD` PASS (FAIL with 337 problems at de745922).
- Collected ids: 2650 → 2695, 0 lost, 323 renamed, 45 new (`docs/build/reports/CODEORG03A-proof/test-id-map.json`).
- Scratch-copy controls: 5 seeds, 2 guard removals, 4 mutations and 1 patch-target bypass each fail their intended test; intact copy passes 109 (`controls.json`).
- Wheel outside the checkout (`python -I`): all baseline probe results equal; new codec probes work; old path gone (`wheel-probe.json`).
- Editable import identity from the original checkout: `/Users/stevenvitali/Enargeia/engine/__init__.py`.
- Fresh-context review: no major issue; minors fixed (direct pinned-loader tests, ADR/AGENTS wording, guard limits).

## Acceptance criteria → evidence

| AC | layer | status | evidence |
|---|---|---|---|
| AC1 `engine/foundation/fund02/` gone; `engine/codec/` modules; `landed` PASS | engineered | met | tree; `check_review.py landed --ticket CODEORG03A --rev HEAD` PASS; `live`/`inventory`/`map` PASS |
| AC2 one pointer/typed comparison and one pinned loader; consumer results and exception types unchanged; guards pass and fail on seeded copies | engineered | met | `test_json_pointer.py` differentials; `test_codec_sole_owner.py`; `test_dependency_rules.py`; `reports/CODEORG03A-proof/controls.json` (12 seeds/removals/mutations fail, intact passes) |
| AC3 vectors, digests, D201 oracle byte-identical; wheel probe unchanged | fixture-verified | met | codec suite green; `canonical_json.py`/`literals.py` byte-identical; design digests unchanged; `reports/CODEORG03A-proof/wheel-probe.json` |
| AC4 universal phase gate | engineered | met (CI pending coordinator) | ADR-075, run ledger, BUILD_INDEX, LEDGER, DEFERRALS note, AGENTS note, architecture.md, test-id map, controls |

Requirement ids: B45; CODEORG03A AC1–AC4. Findings landed: FOUNDATION-SRC-01 (codec),
FOUNDATION-SRC-14, FOUNDATION-SRC-21 (codec), APP-02 (owner), FOUNDATION-TESTS-01 (codec),
APP-TESTS-22.

ci: pending (coordinator records at push)

🤖 Generated with [Claude Code](https://claude.com/claude-code)
