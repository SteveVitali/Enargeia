# ADR-023: REPAIR01B independent-review corrections (amends ADR-022)

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** REPAIR01B
- **Requirement ids:** none owned (FUND02 and DATA00J0 own none either)
- **Spec:** ticket 113a deliverables 2–4 and AC2–AC3; D201 §4.2 (`08_data_platform.md`); ADR-007, ADR-022

## Context

The fresh-context independent review of PR #19 (head `057154c`) returned PASS-WITH-FIXES:
0 blocker, 0 major, 3 minor, 4 nit (reviewer model and effort unverified). ADR-022 is
immutable, so this ADR records the corrections and amends ADR-022 where its text was wrong
or overclaimed. No canonical text, packet, fixture, pinned digest or FUND04 code changed.

## Decision

1. **The AST ownership guard folds more shapes (review item 1, minor).** ADR-022 §4's guard
   returned no violation for six shapes in a module that imports fund02. Now:
   - `%` folds its right side: a tuple, a dict literal with string keys (`%(name)s`), a name
     bound to either, or a single value;
   - `.join` folds a name bound to a list or tuple literal;
   - `.format` folds keyword fields, including fields from a `**{...}` dict literal;
   - a name bound to `json.dumps`/`json.JSONEncoder` counts as dumps (also through chains such
     as `from json import dumps as x; d = x`). Names bound to the json or hashlib modules count
     as those modules;
   - a `**` mapping carrying a true `sort_keys` counts as sorting. That covers a dict literal, a
     `dict(...)` call and a name bound to either. An unevaluable `**` mapping counts as sorting,
     which is conservative; no current engine module passes `**` to dumps;
   - `importlib.import_module("hashlib")` and `__import__("hashlib")` count as importing
     hashlib. That holds under any importlib or import_module alias and for an argument that
     folds to one value, such as `"hash" + "lib"`. The same rule applies to `"json"`.

   Tests: `tests/engine/foundation/fund02/test_review_corrections.py`
   `test_the_guard_flags_the_shapes_the_review_found`, 15 shapes. All 15 return no violation
   under the `057154c` guard. A consumer test (`test_the_folds_do_not_flag_ordinary_consumers`)
   shows that the folds do not flag ordinary code, and the current tree still passes.
2. **FUND04 consumer impact of the codec bounds (review item 2, minor).** FUND04 seals every
   `Evaluation` and `Binding` through `evaluate._canonical` → `cjson.encode`
   (`engine/foundation/fund04/evaluate.py:212`, called from `_seal` and from `sealed`). Since
   ADR-022 §§2–3 that encode can raise `CodecError` on records it used to encode:
   - **Over-long number: reachable.** `PolicySource` is a protocol, and an epoch is any integer
     with `minimum: 0`. `evaluate_use` then raises `CodecError` (`reject_numeric_token_limit`)
     from `_seal` and returns no evaluation. That happens for a snapshot epoch whose canonical
     token exceeds 4096 characters, for example 4097 significant digits. Before REPAIR01B
     (`a729254b`) it returned a sealed evaluation. The in-process `PolicyRegistry` only
     increments its epoch from 0, so it cannot reach this.
   - **Over-deep nesting: not reachable.** Every record FUND04 seals is validated first against
     a closed schema (`additionalProperties: false`, no recursion, typed arrays). The deepest
     value those schemas admit is 4 for `UseEvaluation` and 5 for `PolicyBinding`, far below
     128. The sealing encoder itself refuses depth 129 with `CodecError`
     (`reject_nesting_depth`); at `a729254b` it encoded that value.

   Tests: `tests/engine/foundation/fund04/test_codec_bounds.py`. FUND04 code is unchanged. The
   coordinator routes this impact to REPAIR01A, which repairs FUND04. Whether FUND04 should map
   `CodecError` to a `PolicyGateFailure` or bound the epoch is FUND04's decision, not
   REPAIR01B's.
3. **A non-object `artifact` member is refused (review item 3, nit).** `verify_fixture_identity`
   no longer falls back to the whole-body subject when the ref is a `C202ArtifactRef` and the
   body has an `artifact` member that is not an object (`null`, an array, a string, a number).
   It raises `BindingError` ("/artifact is not an object"). A body without an `artifact` member
   still uses the whole-body subject.
4. **The nesting-bound rationale is serde_json's default (review item 4, nit).** ADR-022 §3 and
   the `cjson.py` comment called 128 "the common cross-runtime default". The supported claim is
   narrower: **128 is serde_json's default recursion limit.** The `cjson.py` comment now says
   so; this ADR corrects ADR-022 §3.
5. **The dumps allowlist is pinned per call site (review item 5, nit).** ADR-022 §4's allowlist
   exempted whole modules. `DUMPS_DIGEST_SITES` in `test_ownership.py` now pins the exact
   counts per enclosing function. A module-level assignment is named by its target.
   - `engine/foundation/amend01/installer.py`: `policy_digest` has 1 hashlib use and 1 sorted
     dumps.
   - `engine/foundation/fund01_2/installer.py`: `MIGRATION_LOCK_KEY` has 1 hashlib use, and
     `InstallationEvidence.to_json` has 1 sorted dumps.

   Any new, moved or removed site in either module fails the guard. That covers a new hashing
   function, a new sorted-dumps function, a module-level hash, a new method or a second site in
   a reviewed function. Changing a site needs a new ADR. Neither module changed.
6. **The encode-side refusal is an implementation limit (review item 6, nit).** D201 §4.2 bounds
   only parsing ("numeric tokens longer than 4096 characters"). It says nothing about encoding
   and states no nesting bound. So ADR-022 §2's encode refusal of canonical tokens over 4096 is
   an implementation limit, like ADR-022 §3's 128 nesting bound, not a canonical rule. DEFERRALS
   **D-REPAIR01B-3** (kind D, REC.2) routes both to the operator as a canonical erratum or
   amendment.
7. **Corrected claim (review item 7, minor).** ADR-022 §4 (lines 47–48) presents its AST check
   as what backs ADR-007 §1's "a test enforces" one codec owner. Its Corrected claims (line 108)
   says that claim is "true only from this ADR's AST guard". Correct reading: **a heuristic AST
   test flags the listed shapes.** It is not a proof
   that no second codec exists. A program can still evade it, for example by building a string
   at run time or reaching dumps through `getattr`.

## Consequences

- The guard flags 15 more shapes. Any new hashing or sorted-dumps site in the two allowlisted
  modules needs a reviewed allowlist change.
- FUND04 callers can now see `CodecError` (a `ValueError`) from `evaluate_use` if a policy
  source reports an epoch whose canonical token exceeds 4096 characters. This needs REPAIR01A's
  attention; it is recorded here, not fixed.
- The bounds remain implementation limits until the operator decides D-REPAIR01B-3.
- The layer stays fixture-verified only (D-FUND02-2 stays OPEN).

## Alternatives considered

- **Change FUND04 to catch `CodecError`:** out of scope here (no FUND04 code change); REPAIR01A
  owns FUND04.
- **Treat an unevaluable `**` mapping as not sorting:** rejected. It would reopen the evasion,
  and no current module uses that shape.
- **Keep the per-module allowlist:** rejected (review item 5). A new digest call site in an
  allowlisted module would pass silently.

## Revisit trigger

The operator's decision on D-REPAIR01B-3 (a canonical encode-side or nesting bound); REPAIR01A's
handling of `CodecError` in FUND04 sealing; a new hashing or sorted-dumps site in either
allowlisted module; a second engine-cjson runtime (D-FUND02-2).
