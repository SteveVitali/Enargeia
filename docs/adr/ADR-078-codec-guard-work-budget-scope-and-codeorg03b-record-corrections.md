# ADR-078 — Codec guard: a work budget that fails closed, its exact scope, and CODEORG03B record corrections

- **Date:** 2026-11-26
- **Status:** Accepted
- **Ticket:** CODEORG03B (115g), B45; repair round after the independent review of PR #41 at bc0b7648
- **Deferral:** D-CODEORG03A-3 (dated scope note)
- **Requirement ids:** B45; CODEORG03B AC1–AC4 (no canonical REQ id changes owner)
- **Spec:** docs/tickets/115g_CODEORG03B__codec-tests-by-behaviour.md
- **Amends:** ADR-077 §1, §5 and §7, and the Consequences paragraph on the assertion count.
  ADR-077 is pushed and stays as written.
- **Harness:** claude-code/claude-opus-5-5/subagent

## Context

The independent review of CODEORG03B found no major issue (AC1–AC4 met). It did find five
things to fix or record:

- **Folding cost.** `StringFolder._fold_method` went through the whole `itertools.product` of
  candidate arguments and only kept the first 64 results at the end. Take
  `E = A.replace(A, A, A)` with `A` bound 64 times: no combination succeeds, because the third
  argument is a string, so all 16.7 M combinations were tried. That took 14.4 s. A 20-step
  `.replace` chain took 34 s. Both scans then reported nothing.
- **Scope.** Several constant-only evasions were still not found. The D-CODEORG03A-3 note said the
  gaps were "closed where an exact signature exists", which claimed more than the guard does.
- **Record errors.** Three statements about the ticket's own records were missing or wrong (§3–§5).

## Decision

1. **The folds have a work budget and fail closed.**
   - All the folding for one module is charged to one budget, `_FOLD_BUDGET` = 200,000 units. A
     unit is one of these:
     - one candidate combination tried;
     - 1 KiB of text a method scans;
     - 64 KiB of text a concatenation copies.
   - Every fold, every integer fold, every binding and every uncached recursion is charged:
     `_sequences`, `_dicts`, `_is_bytes`, `_fold_formatted` and `DigestScan._mapping_sorts`.
   - When the budget runs out, `FoldBudgetExceeded` is raised. `codec_violations` and
     `sole_owner_violations` catch it and return `[FOLD_BUDGET_HIT]`. A module the guard cannot
     finish therefore fails the guard and is never passed. Callers that use `DigestScan` directly
     get the exception, which also fails closed.
   - The expensive loops are now lazy:
     - `_fold_method`, `_product` and the slice fold stop at the 64th result. They return the
       same results as trimming the full product.
     - A two-argument `replace` is sized before it is built (`_replaced_length`). Text it would
       grow past `_MAX_FOLDED_TEXT` is not built at all.
   - On the engine tree, the module that costs most uses under a tenth of the budget
     (fund03/identity.py, 14,628 units). Both scans over all 73 engine modules take about 0.8 s,
     as before.
   - Controls in `tests/architecture/test_codec_sole_owner.py`:
     - `test_a_fold_beyond_its_work_budget_fails_closed_and_fast` runs the two adversarial
       shapes. Each must report `FOLD_BUDGET_HIT` from both scans within 1 s; each takes about
       0.2 s.
     - `test_a_wide_fold_with_results_stays_fast_and_exact` covers the lazy method fold and the
       sizing of `replace`.
     - `test_a_fold_too_deep_to_evaluate_fails_closed` checks that a 3000-term constant `+`
       chain still raises `RecursionError` from both scans and is never passed.
   - Each control fails on a scratch copy when its mechanism is removed
     (`docs/build/reports/CODEORG03B-proof/repair-controls.json`). Without the budget, the shape
     passes silently after 18.9 s. Without the `replace` sizing, the scan takes 7.9 s.
2. **The cheap, exact folds are added. The guard is a review aid bounded to exact signatures.**
   - Three folds are added, each with seeded controls and exactness consumers:
     - an augmented assignment (`E = "~"; E += "1"`) binds the name to its earlier value
       combined with the new one, in walk order, and still binds the right side as before;
     - `| & ^ << >> **` inside `chr`/`str`, where a shift or exponent above 64 or below 0 is not
       folded;
     - an item of a constant tuple, list or dict, also through a name bound to one
       (`("~", "x")[0]`, `{"a": "~"}["a"]`, `{0: "~"}[0]`). Keys match by exact type, so
       `{"0": …}[0]` is not a match.
   - There are 12 seeded shapes and 6 exactness consumers. Thirteen removal controls each fail
     their seeded shape or exactness consumer.
   - These classes stay undetected. The list is exact, not "everything else":
     - a pure `str` method called through the class, such as `str.__add__("~", "1")`;
     - a method whose argument is an integer or a keyword, such as `"~".ljust(2, "1")`,
       `center`, `zfill` or `replace(..., count)`, because folded arguments are strings;
     - a class or instance attribute (`K.T + "1"`) or a module attribute of another module;
     - the return value of a function (`t() + "1"`);
     - a constant regex unescape, such as `re.sub(r"~([01])", …)`, and a char-by-char unescape
       that compares `"~"` and then `"1"` and never spells `~0`/`~1` as one value;
     - a JSON parser reached through the module's namespace: `vars(json)["loads"]`,
       `json.__dict__["loads"]`, `operator.attrgetter("loads")(json)`, or a module stored as a
       dict value (`{"j": json}["j"].loads`);
     - D-CODEORG03A-3's earlier list: a token grammar built from run-time input, a hash in one
       module for a parse in another, and typed-comparison copies.
   - **Compensating control.** Independent review of every change outside the codec, plus the
     behavioural tests. These are the per-consumer differential pointer tests with the frozen
     oracle in `tests/engine/codec/test_json_pointer.py`, and the pinned-loader tests in
     `tests/engine/codec/test_pinned.py`. They test the codec's one implementation against its
     consumers. Conventions rule 14 names the owners.
   - A dated note on D-CODEORG03A-3 corrects the overclaim. The guard docstrings now say the
     guard is bounded to these shapes.
3. **Conservation was read per executed group.**
   - In `assertion-inventory.json`, the count of distinct asserted conditions in the source falls
     from 426 to 423. Deliverable 2 requires one `EVADING_SHAPES` table parametrized once. The
     three old tables (`EVADING_SHAPES`, `REVIEW_EVADING_SHAPES`, `SECOND_AUDIT_SHAPES`) each had
     a `codec_violations(<table>[shape], …)` assert, and those three became one assert over the
     merged table. A source-level count therefore has to fall by exactly those three, even though
     no case is lost.
   - The ticket's "does not drop" was read where it can be measured: per executed group in
     `assertion-counts.json`. That is 414 groups. Each group's new run executes at least its old
     asserts and `pytest.raises`, minus 12 declared identical repeats. In total, asserts went
     from 1712 to 1714 and raises from 1629 to 1629. Each of the 39 shape cases still runs its
     assert once.
4. **ADR-077 §1 file name corrected.** "The C201 id-length and native-handle type guards join
   `test_refs.py` and `test_producers.py`" should name `test_producer_codecs.py`. The same ticket
   renamed `test_producers.py` to that name, and that is where the guard landed.
5. **The no-`RecursionError` check is narrower than the grep it replaced.**
   - The old check failed if the text `RecursionError` appeared anywhere in
     `canonical_json.py`, comments and docstrings included. The AST check
     (`test_canonical_json_bounds.py::test_the_codec_maps_no_recursion_error`) looks only at a
     name, an attribute, or a string constant that is not a docstring. A comment or docstring
     that names `RecursionError` now passes. ADR-077 §5 says so.
   - The narrowing is accepted. The invariant is about code: the codec declares its depth bound
     and does not catch the interpreter's `RecursionError`. A comment or docstring cannot catch an
     exception, and the old grep made it impossible to document the bound in the module.
   - Neither check finds a `RecursionError` caught through a broader handler (`RuntimeError`,
     `Exception`) or a name spelled from parts. Those are covered by the behavioural tests that
     no `RecursionError` escapes and that the bound is refused with `reject_nesting_depth`. The
     control for comments is in `controls.json`.
6. **Nits.**
   - `test_the_audit_token_is_refused_on_encode_not_emitted_unparseable` is now
     `test_a_bound_token_whose_canonical_form_is_longer_is_refused_on_encode`, with the same
     body.
   - `test_literals.py` imports `literals` and no longer `literals as values`, so it is no longer
     a byte-identical rename of `test_values.py`.
   - Neither change alters an assertion.

## Consequences

- An adversarial constant expression costs the guard at most the budget, about 0.2 s, and then
  fails the guard. It can no longer stall CI or pass by timing out.
- A future engine module that legitimately needs more than the budget fails the scan with a
  clear message. The fix is to simplify the expression or to raise the budget in a reviewed
  change.
- The guard's documented scope matches what it detects. The uncovered classes are listed once
  (§2) and depend on review and the behavioural tests.
- Collected ids go from 2829 to 2846, with none lost. The 17 new ids are 12 seeded shapes, 2
  budget cases, 2 fast cases and 1 depth test. One id is renamed (§6). The repair run ledger and
  `collect-repair.txt` list them.

## Alternatives considered

- **Cap each node's product at a fixed count and truncate silently.** Rejected, because a
  silent truncation passes a module the guard did not finish. The budget fails closed instead.
- **A wall-clock timeout.** Rejected. Under load it is not deterministic, and it needs signals or
  threads in a test helper. Counting work units is deterministic.
- **Fold `str.<method>(…)`, integer arguments, class attributes and `vars(json)`.** Each one is
  feasible, but every new resolution widens the folder, and any non-constant program still
  escapes it. Review and the behavioural tests are the control.

## Revisit trigger

- An engine module reaches half the budget.
- A guard evasion is found in landed code, not in a seeded test.
- A second runtime implements the pointer or the pinned loader.
