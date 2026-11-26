# ADR-077 — Codec tests by behaviour; the sole-owner guard folds constants and resolves parser references

- **Date:** 2026-11-26
- **Status:** Accepted
- **Ticket:** CODEORG03B (115g), B45; lands FOUNDATION-SRC-34 and FOUNDATION-TESTS-02/-08/-13/-16/-17/-21
  (codec parts) and D-CODEORG03A-3
- **Requirement ids:** B45; CODEORG03B AC1–AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115g_CODEORG03B__codec-tests-by-behaviour.md
- **Amends:** ADR-076 §3 (its list of guard limits), ADR-024's "known heuristic limits" note on
  `codec_violations`. Both are pushed and stay as written.
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

Four codec test files were named after the review rounds that wrote them (`test_e1_repairs.py`,
`test_review_corrections.py`, `test_second_audit.py`, `test_recheck.py`). A reader could not tell
which file owned an invariant. One table of guard-evasion shapes was parametrized three times.
`test_recheck.py` imported `test_review_corrections.py`, a test module. Its check of the hashing
entries compared a selection with the same selection (FOUNDATION-TESTS-16). Two checks grepped
source text (FOUNDATION-TESTS-21). Several tests looped over cases instead of parametrizing
(FOUNDATION-TESTS-17). Two tests checked consumers of higher layers (FOUNDATION-TESTS-08).

D-CODEORG03A-3 sends the sole-owner guard's remaining gaps here: typed-comparison copies, token
grammars built from values computed at run time, and a hash and a parse split across modules.

## Decision

1. **Files named by behaviour.** The four round files are gone. Their tests now live in:
   - `test_fixture_identity_subject.py`: the C202 logical subject, whole-body subjects, envelope members;
   - `test_canonical_json_bounds.py`: the numeric-token and nesting bounds, huge exponents, the `as_decimal` range;
   - `test_adversarial_inputs.py`: encode refuses or round-trips; caller subclasses and mappings;
   - `test_fixture_codec_bounds.py`: the fixture codec's non-string keys and depth;
   - `test_codec_guard_shapes.py`: one table of evading shapes and one of allowed consumers;
   - `test_digest_allowlist.py`: the reviewed allowlist and its sites.

   The C201 id-length and native-handle type guards join `test_refs.py` and `test_producers.py`.
   `test_storage_seam_pg.py` becomes `test_digests_at_storage_boundary_pg.py`, byte-identical.
   The module-named files take their module's name (conventions rule 21): `test_cjson.py` →
   `test_canonical_json.py`, `test_profiles.py` → `test_digests.py`, `test_values.py` →
   `test_literals.py`, `test_producers.py` → `test_producer_codecs.py`.
   Section headers, docstrings and test names state the invariant. ADR and finding IDs stay as
   trailing provenance. The fail-before scaffolding ("imports are limited to names that exist at
   `cba7c3f1`") is removed.
2. **Consumer checks move to their areas.** The SEM00F journey assertion goes to
   `tests/engine/semantics/sem00f/test_journey.py`. The document-depth check goes to
   `tests/engine/data/data00j0/test_document_nesting.py`. It reads the D202, J0 and C202 document
   tables, which are not codec objects.
3. **One table, one parametrization.** The 39 evading shapes of the three tables are one
   `pytest.param` list. Ids equal the old keys and the source strings are identical (checked
   against the base files). The 14 allowed consumers and the 5 "now reviewed" sources are one
   table each. The case loops in `test_cjson.py`, `test_profiles.py`, the altered-field test and
   the token, exponent and nesting tests are parametrized with ids.
4. **The tautology is replaced.** The hashing entries selected by the AST reading must equal the
   entries whose reviewed sites include a `hashlib` site. That second list comes from the
   independent reviewed table. A selection that drifts fails, while the old comparison passed
   under the same defect (`controls.json`).
5. **AST checks in place of source greps.**
   - The "no `RecursionError` is mapped" check reads the codec module's AST: no name, attribute
     or non-docstring string. A comment no longer counts.
   - The codec "opens no file" check reads names and attributes: `open`, `read_bytes`,
     `read_text`, `write_bytes` and `write_text`. It has its own control.
   - The allowlist precondition reads module-level imports.
   - The second-site test finds `policy_digest` in the AST and inserts the extra hash there.
6. **The one assertion not carried over.** `assert select is not None` checked, with `getattr`
   across test modules, that a helper existed in another test module. That was scaffolding for
   the run at `cba7c3f1`. The helper is now defined in the same module, so a missing helper is an
   error at collection. What it stood for, a selection by AST and not by text, is asserted by the
   comment and string cases.
7. **Guard, D-CODEORG03A-3.** Where a constant expression spells the value, the guard now finds
   it.
   - `StringFolder` folds these constant expressions exactly:
     - integer arithmetic (`+ - * // %`, unary sign), `ord` of one character and `int` of decimal
       text, inside `chr`/`str`;
     - `str * int`;
     - constant indexes and slices;
     - the pure `str` methods (`lower`, `replace`, `strip`, …), called directly or through
       `getattr(text, "<method>")`, and `__add__`;
     - `str` of text (never of bytes, whose `str` is the `b'...'` repr), `bytes`/`bytearray` of an
       integer list, and `.join(map(chr, [...]))` over each list a name can be bound to, one at a
       time (a list known only at run time is unknown).

     `encode`/`decode` fold only with no argument or a plain codec (`ascii`, `utf-8`,
     `latin-1`) on ASCII text, and a method with keyword arguments is not folded. The fold is
     shared with `codec_violations`, which only gets stricter. Three new shapes show the narrowed
     limits there.
   - The work is bounded. Each fold is cached per node and set of names being resolved, so a
     chain of names that each double the previous one folds in linear time. Integers are capped
     at 2**63. Repeated or method-produced text is capped at 4096 characters, and a
     concatenation at 1 MiB, above which it is `_UNKNOWN`.
     `test_the_folder_stays_linear_and_bounded` checks both bounds.
   - `_parses_json` now finds any reference to a JSON parser, not only a call. That covers
     `read = json.loads`, `map(json.loads, …)` and `partial(json.loads)`. It finds it under every
     import form and a star import, and through `json.decoder`, `getattr(module, "loads")` and
     names bound to a module. It also follows `importlib.import_module`, `__import__` and
     `sys.modules`, as `DigestScan` resolves them, for `json` and for the codec.
   - Both scans still pass on every engine module. Each new fold and resolution has a seeded
     control in `tests/architecture/test_codec_sole_owner.py`: 28 seeded shapes, 3 more allowed
     consumers and the bound test. Each fails when its branch is removed in a scratch copy
     (`controls.json`, 25 guard removals; removing the cache makes the bound test time out).

   What stays undetected is recorded with the reason in D-CODEORG03A-3. The row is verified and
   flips to DONE at the next boundary, because check-history refuses a same-day flip (F-005):
   - a token grammar built from run-time input: no syntactic signature exists;
   - a hash in one module for a parse in another: a per-module scan cannot see it, and a
     cross-module signature would flag every module that hashes and every module that parses;
   - typed-comparison copies. Any signature broad enough to find a copy also finds the reviewed
     comparisons that differ on purpose. Examples are data00f0's `_same_tree`, which never calls
     caller code, and the instance conversions. A renamed copy that avoids `zip` and key lists
     escapes it anyway.

   Review, conventions rule 14 and the frozen-oracle differentials of `test_json_pointer.py` cover
   these three.

## Consequences

- A reader finds each codec invariant's test by its name; adding a guard shape is one table row.
- Collected ids 2707 → 2829. No id is lost: 279 old ids map to new ids, 189 of them under the
  same test name in a new or renamed file (`test-id-map.json`), and 33 ids are new controls.
- The source-level inventory maps all 426 old conditions, 143 of them in the four round files:
  398 verbatim, 28 with a reason (`assertion-inventory.json`).
- Per mapped group, the tests run at least as many asserts and `pytest.raises` as before, apart
  from 12 identical repeats (`assertion-counts.json`).
- The guard reports more shapes; the real tree is unchanged under both scans.
- Later move tickets (CODEORG04 renames the allowlist paths, CODEORG09/10A move the consumer
  tests) update the literal paths in `test_digest_allowlist.py` and the moved consumer tests.

## Alternatives considered

- **Put the guard-shape tests in `tests/architecture/`.** Rejected because the module map and the
  migration plan scope this ticket to codec tests, and the shapes test the codec's sole-owner
  contract. The tree scans and the pointer/loader controls stay in `tests/architecture/`.
- **A bounded `eval` of constant expressions.** Shorter, but it runs scanned code. Rejected for
  explicit folds over the AST with size caps.
- **Keep `select is not None` as `assert callable(...)`.** That would be a vacuous assertion.
  Rejected; §6 records the removal.
- **Flip D-CODEORG03A-3 to WONTFIX as a whole.** Rejected because the constant and module-access
  evasions have exact signatures.

## Revisit trigger

- A guard evasion is found that uses constants only, or a module or name resolution that the
  scans do not follow.
- A second runtime implements the pointer.
- A typed comparison acquires a syntactic signature that separates copies from the reviewed
  comparisons.
- CODEORG12B's general test-import scan finds a codec test importing another test module.
