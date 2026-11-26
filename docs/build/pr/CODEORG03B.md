PR-Identity: CODEORG03B

## Summary

CODEORG03B (115g, B45) regroups the codec's review-round test files by behaviour. A reader now finds
each codec invariant's test next to its name. Every original assertion is kept: 0 collected tests are
lost, and an inventory maps each assertion to its new test. It also closes the sole-owner guard gaps
of D-CODEORG03A-3 where an exact signature exists, and records the rest with a reason. No production
code changes. Decisions: ADR-077.

## What changed

- **Behaviour-named codec tests.** `test_e1_repairs.py`, `test_recheck.py`, `test_review_corrections.py`
  and `test_second_audit.py` are dissolved into these files:
  - `test_fixture_identity_subject.py`: the C202 logical subject, whole-body subjects, envelope members, non-object `artifact`;
  - `test_canonical_json_bounds.py`: the numeric-token and nesting bounds, huge exponents, the `as_decimal` range;
  - `test_adversarial_inputs.py`: encode refuses or round-trips; subclasses, mappings, mutated numbers;
  - `test_fixture_codec_bounds.py`: the fixture codec's non-string keys and depth;
  - `test_codec_guard_shapes.py`: one table of 42 evading shapes, one of 14 allowed consumers, one of 5 now-reviewed sources;
  - `test_digest_allowlist.py`: the reviewed allowlist, its pinned sites, added-site failures, the hashing-entry selection.

  The C201 id-length guard joins `test_refs.py` and the native-handle type guard joins
  `test_producer_codecs.py`. The file renames:

  | old | new |
  |---|---|
  | `test_storage_seam_pg.py` | `test_digests_at_storage_boundary_pg.py` (byte-identical, FOUNDATION-TESTS-13) |
  | `test_cjson.py` | `test_canonical_json.py` |
  | `test_profiles.py` | `test_digests.py` |
  | `test_values.py` | `test_literals.py` |
  | `test_producers.py` | `test_producer_codecs.py` |

  The last four follow conventions rule 21: each file takes its module's name. Docstrings state the
  invariant first, IDs come last, and the fail-before scaffolding is gone (FOUNDATION-TESTS-02,
  FOUNDATION-SRC-34).
- **One table, parametrized once** (FOUNDATION-TESTS-02/-17). `EVADING_SHAPES` merges the three
  shape tables (39 shapes, ids and sources identical) and adds 3 fold shapes. The case loops in the
  round files, `test_canonical_json.py` and `test_digests.py` become `pytest.param(..., id=...)`
  cases.
- **Tautology replaced** (FOUNDATION-TESTS-16). The hashing entries chosen by the AST reading must
  equal the entries whose reviewed sites include a `hashlib` site. A drifting selection fails,
  while the old comparison passed under the same defect.
- **AST checks in place of greps** (FOUNDATION-TESTS-21):
  - the "no `RecursionError` is mapped" check;
  - the codec "opens no file" check, which now also covers `read_bytes`/`read_text`/`write_*` and has its own control;
  - the allowlist import precondition;
  - the second-site insertion into `policy_digest`;
  - the tombstone comment is deleted.
- **Consumer checks moved** (FOUNDATION-TESTS-08): the SEM00F journey assertion goes to
  `tests/engine/semantics/sem00f/test_journey.py`, and the document-depth check to
  `tests/engine/data/data00j0/test_document_nesting.py`.
- **Guard** (`tests/support/codec_guard.py`, D-CODEORG03A-3):
  - `StringFolder` folds constant expressions exactly: integer arithmetic, `ord`/`int`,
    `str * int`, constant indexes and slices, pure `str` methods (also through `getattr`),
    `bytes([...])` and `.join(map(chr, ...))`.
  - `_parses_json` finds any reference to a JSON parser, through every import form, a star
    import, `json.decoder`, `getattr`, bound names and `importlib`/`__import__`/`sys.modules`, for
    `json` and for the codec.
  - Folding is bounded: a per-node cache keeps it linear, and the text it builds is capped.
  - 28 seeded controls and a bound test are in `tests/architecture/test_codec_sole_owner.py`.
  - Not detectable, so WONTFIX with reason: a token grammar from run-time input, a hash in one
    module for a parse in another, typed-comparison copies.
- **Docs**: ADR-077 and the regenerated index; architecture.md (status, current layout row, change
  exercise); an AGENTS.md dated note; DEFERRALS (the D-CODEORG03A-3 verification note, locator notes).
  The evidence is in `docs/build/reports/CODEORG03B-proof/`.

## Design decisions

ADR-077:

- The guard-shape tests stay in `tests/engine/codec/`, the ticket's scope. The tree scans stay in
  `tests/architecture/`.
- The folds are explicit AST folds with size caps, not `eval`.
- One fail-before assertion is not carried over: `select is not None`. It checked across test
  modules that a helper existed. The helper is now in the same module, and the comment and string
  cases assert the property it stood for.
- D-CODEORG03A-3 is verified, not flipped, because a same-day flip is refused (F-005).

## Verification

- `make lint` exit 0 (inventory, map, live PASS).
- `make test` exit 0: 2829 pytest passed including PostgreSQL 18 (no skips); review self-test 356;
  node 108 pass / 0 fail; Chromium 31 passed. Baseline at 0b611959: 2707 / 356 / 108 / 31, all green.
- `check_review.py landed --ticket CODEORG03B --rev HEAD` → PASS; at the base → FAIL (9 problems).
- Collected ids 2707 → 2829: 0 lost, 279 mapped, 33 new controls (`docs/build/reports/CODEORG03B-proof/test-id-map.json`).
- Assertion inventory: all 426 old conditions mapped (143 in the round files), 398 verbatim and 28 with
  a reason; executed asserts and `pytest.raises` per mapped group not below the old count minus 12
  declared identical repeats (`assertion-inventory.json`, `assertion-counts.json`).
- Scratch-copy controls, with the copy first on `sys.path` and `engine.__file__` recorded: 31/31 as
  expected (`controls.json`).
  - 25 guard-branch removals each fail their seeded control.
  - Removing the fold cache makes the bound test time out.
  - The replacement for the tautology fails on a drifting selection. The old test passed the same
    defect.
  - The AST checks fail on seeded code and pass on a comment or a string.
- Each new test file passes when run alone.
- The original checkout imports its own `engine/__init__.py`.
- Independent fresh-context review: no major issue; every minor and nit fixed (ADR-077 §7).
- CI: pending (the coordinator reads the pushed head).

## Acceptance criteria → evidence

| AC | required | achieved | status | evidence |
|---|---|---|---|---|
| AC1 no round-named codec file; behaviour files; landed | engineered | engineered | met | `landed` PASS at HEAD, FAIL at base; `tests/engine/codec/` listing |
| AC2 every assertion present; tautology fails on a seeded defect | engineered | engineered | met | `assertion-inventory.json`, `assertion-counts.json`; `controls.json` tautology control (+ old test passes the defect) |
| AC3 full suites, no lost test | fixture-verified | fixture-verified | met | `make test` exit 0; `test-id-map.json` 0 lost |
| AC4 phase gate | engineered | engineered | met; CI pending | lint/test green, 29 controls, ADR-077, architecture.md, AGENTS.md note, run ledger, BUILD_INDEX, LEDGER; CI at push by coordinator |

## Requirement ids

B45; CODEORG03B AC1–AC4. No canonical REQ id changes owner. Findings landed (codec parts): FOUNDATION-SRC-34,
FOUNDATION-TESTS-02, -08, -13, -16, -17, -21.

Spec: docs/tickets/115g_CODEORG03B__codec-tests-by-behaviour.md

🤖 Generated with [Claude Code](https://claude.com/claude-code)
