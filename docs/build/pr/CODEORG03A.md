PR-Identity: CODEORG03A

## Summary

CODEORG03A (115g, B45) moves the sole canonical codec from `engine/foundation/fund02` to
`engine/codec` with responsibility-named modules. It makes the codec the one owner of the RFC 6901
JSON pointer, the typed comparison of JSON values and pinned-document loading, which existed in
three to four copies. Every consumer keeps its results, exception types and messages; the
differences between the former copies are explicit parameters. No codec, profile, digest, ref or
bound behaviour changes. Decisions: ADR-075; repair round ADR-076.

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

## Repair round (ADR-076)

After the independent review and the second whole-diff audit, neither of which found a major issue:

- **Parse order is now decisive.** The strict-parse-failure test spies on `pinned.json.loads` and
  requires no plain read, also for `b"not json"`. The 5ffdc0c9 test passed with the plain read
  reordered. The new test fails.
- **Exact bytes, or an exact bytearray snapshot.** `require_pinned_bytes` accepts exact `bytes`,
  or an exact `bytearray` copied once with `bytes(data)` before hashing, so consumer behaviour is
  kept. It refuses subclasses of either, `memoryview` and everything else with `TypeError` before
  hashing. The hash and both views read one immutable object. At 5ffdc0c9 a `bytes`
  subclass with its own `decode` produced a forged plain view beside the pinned exact view, and a
  `memoryview` raised from `json.loads`. ADR-076 corrects ADR-075 §2. No current caller changes.
- **Guard.** It now finds the escape spelled with `chr`/`str` of integer literals, the codec's
  dotted path (`engine.codec.parse`) and `json.JSONDecoder`. Typed comparisons and the remaining
  limits are D-CODEORG03A-3, landing in CODEORG03B.
- **Two data00j0 E1-07-005 tests renamed** (assertions unchanged). Probe, test import, AGENTS
  dated note and architecture "Today" rows updated.
- **DEFERRALS:**
  - D-CODEORG03A-1: non-ASCII digit indexes and a bare `ValueError` from malformed indexes;
    coordinator-routed REPAIR01A scope note. `resolve_pointer` is unchanged here.
  - D-CODEORG03A-2: pointer walkers in `fund04/schemas.py` (CODEORG08) and `sem00f/journey.py`
    (CODEORG10A).
- **Controls.** 12 scratch-copy controls, each as expected
  (`reports/CODEORG03A-proof/repair-controls.json`).
- **Gates.** `make lint` 0. `make test` 0: 2706 pytest incl. PostgreSQL 18, no skips (before the bytearray adjustment; the targeted suites were rerun after it); 356
  self-test; 108 node; 31 Chromium. Collected ids 2695 → 2707: 0 lost, 2 renamed, 12 new.
- **Wheel probe.** The committed probe (now `engine.codec`) matches the baseline on all 13 entries
  (`wheel-probe-repair.json`).

## Acceptance criteria → evidence

| AC | layer | status | evidence |
|---|---|---|---|
| AC1 `engine/foundation/fund02/` gone; `engine/codec/` modules; `landed` PASS | engineered | met | tree; `check_review.py landed --ticket CODEORG03A --rev HEAD` PASS; `live`/`inventory`/`map` PASS |
| AC2 one pointer/typed comparison and one pinned loader; consumer results and exception types unchanged; guards pass and fail on seeded copies | engineered | met | `test_json_pointer.py` differentials; `test_codec_sole_owner.py`; `test_dependency_rules.py`; `reports/CODEORG03A-proof/controls.json` (12 seeds/removals/mutations fail, intact passes); repair `repair-controls.json` (order spy, exact bytes, guard extensions) |
| AC3 vectors, digests, D201 oracle byte-identical; wheel probe unchanged | fixture-verified | met | codec suite green; `canonical_json.py`/`literals.py` byte-identical; design digests unchanged; `reports/CODEORG03A-proof/wheel-probe.json` |
| AC4 universal phase gate | engineered | met (CI pending coordinator) | ADR-075, ADR-076 (repair), D-CODEORG03A-1/-2/-3, run ledger, BUILD_INDEX, LEDGER, DEFERRALS note, AGENTS note, architecture.md, test-id map, controls |

Requirement ids: B45; CODEORG03A AC1–AC4. Findings landed: FOUNDATION-SRC-01 (codec),
FOUNDATION-SRC-14, FOUNDATION-SRC-21 (codec), APP-02 (owner), FOUNDATION-TESTS-01 (codec),
APP-TESTS-22.

ci: pending (coordinator records at push)

🤖 Generated with [Claude Code](https://claude.com/claude-code)
