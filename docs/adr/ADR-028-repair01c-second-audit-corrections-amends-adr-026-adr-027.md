# ADR-028: REPAIR01C second-audit corrections (amends ADR-026, ADR-027)

- **Status:** Accepted
- **Date:** 2026-11-18
- **Ticket:** REPAIR01C
- **Requirement ids:** none owned (DATA00F0 owns none either)
- **Spec:** ticket 113b deliverables 1, 2, 4 and 6; ADR-019 §2 (plain-JSON instances); ADR-026 §1; ADR-027 §1–2 and §4; operator decision B32 ("Memoize $ref in-ticket (Recommended)")

## Context

A second independent audit of REPAIR01C at `ce8082ba` returned PASS-WITH-FIXES: 0 blocker,
2 major, 3 minor, 2 nit (auditor model and effort unverified). Every finding was reproduced at
`ce8082ba` before it was fixed:

1. (major) `evaluate_case` accepted a `dict` subclass row. The digest
   (`fixture_python_json_ascii_sha256`, whose `json.dumps` calls `items()` on a subclass) and the
   member-order pin read the row through `items()`, while the validated body came from
   `row["instance"]`. The caller-supplied `parsed.exact` was never checked against the committed
   bytes, so a forgery that also rewrote the exact parse passed (`AdapterReport.passed` was
   `True`) for a valid case with a changed string and an invalid case with an extra member.
2. (major) Validation under the recursive C202 `IRExpression` schema was exponential in the
   depth of an invalid chain: each `oneOf` alternative that holds `input` re-evaluated the same
   input node. At `ce8082ba`: 4 levels 0.24 s, 5 levels 2.4 s, 6 levels 19.8 s, 7, 8 and 128
   levels did not finish in 60 s. Valid chains were linear.
3. (minor) A shared-container row hung `run_c202_adapter`: the row was hashed before the body
   was refused (a 40-level `n = [n, n]` row never finished).
4. (minor) Undocumented exceptions: `validate(10**5000, …)` raised `ValueError` (the engine's
   message repr hits the 4300-digit limit); a 5000-digit int replacing a committed member's
   value raised `ValueError` in the adapter (DATA00J0's `value_problems` repr);
   `json_instance(JsonNumber(False, "1", -10**30))` raised `CodecError`; a non-string member
   name whose `__repr__` raises made `instance_problems` itself raise.
5. (minor, routed) FUND04's validator accepts lone-surrogate values that `f0_validator` refuses.
6. (nit) Records: the AGENTS.md DATA00F0 clause, ADR-026 and ADR-027 overstate or omit the above.
7. (nit) Mutation survivors V9 (`type(node) is int` → `isinstance`) and M4 (`member_pointers`
   without its list depth guard).

## Decision

1. **The adapter reads only exact-typed trees, and checks the caller's exact parse.**
   - `evaluate_case` runs `instance_problems` on the whole row first. A row that is not a plain
     JSON value (a subclass, a shared or cyclic container, a lone surrogate, over-deep nesting,
     an over-long int) is one `body` problem, `row is not a plain JSON value: …`, and nothing
     else is read from it: no digest, order pin, value comparison or validation. Members are then
     read with `dict.__contains__`/`dict.__getitem__`, and the exact row's metadata with
     `dict.items`. A case group must be exactly a `list` (`type(listed) is list`).
   - An artifact record's `body()` is checked the same way: `record is not a plain JSON value`.
   - The caller's exact parse row must be a plain FUND02 value (`json_instance` succeeds: exact
     types, a tree) and the committed original: its plain view hashes to the pinned original row
     digest (`C202_ASSIGNMENTS`, never the caller's assignment) and holds the pinned member order
     (`C202_MEMBER_ORDER`). Otherwise a `record` problem names it. The pins were derived from the
     committed bytes, so this checks `parsed.exact` against them without the adapter reading or
     parsing `C202-contracts.json` (still no second loader; `test_consumers` still holds).
2. **Memoized `$ref` (B32).** The one validator (`validator.py`) registers its own `$ref`
   keyword. During one `validate_entry` call a `ContextVar` holds a fresh memo; each `$ref`
   evaluation is keyed by (id of the instance node, id of the resolved target, the resolver's
   base URI, the URIs of its dynamic scope), and a hit is used only if the stored node and target
   are the very objects (the memo holds both, so no id is reused within the call). A miss runs
   jsonschema's own `_validate_reference` and stores pristine copies of the returned top-level
   errors; every hit yields fresh copies (own path deques, no parent) that the engine may then
   prepend to as usual. The `context` lists below a top-level error are shared, because the
   engine never changes an error once it has been wrapped. No registered body uses `$dynamicRef`
   (checked over the design JSON), so it is not memoized; the key carries the dynamic scope so
   a future body that uses it stays exact.

   *Soundness.* The result of a `$ref` is a function of the instance value, the target schema
   and the resolver state (base URI, dynamic scope; the resource registry is fixed per
   validator). Within one call the instance does not change, and since ADR-027 every validated
   instance is a tree of exact types, so each container node is one value at one location;
   location enters the result only through the paths the callers prepend afterwards. Equal
   scalar objects at several locations are equal values. So a cached result is exactly what
   re-evaluation would produce.

   *Issue trees.* The issue tree of an invalid deep chain is itself exponential in its depth
   (5 levels 162,860 issues, 6 levels 1,140,067; every alternative path has a distinct
   `schema_path`), so memoizing the engine alone cannot make the result small. A
   `ValidationIssue`'s `alternatives` are therefore converted from the engine's errors on first
   access, each with absolute paths computed from its parent issue's (identical to jsonschema's
   parent-chain `absolute_path` for a tree of errors, which is what the unmemoized engine
   produces). `ValidationIssue` stays immutable and compares, hashes and reprs by value exactly as
   the frozen dataclass did; it is now a hand-written slotted class (no `dataclasses.fields` or
   `replace`; no caller used them). `ValidationIssue.from_error` keeps its signature.
   `walk()`, `instance_paths()`, equality and `repr` still expand the whole tree when asked.

   *Exactness.* No result changes. The differential (`_same`) compares, for each instance, the
   memoized result with `SchemaValidator._unmemoized_result` (tests only: the memo off and the
   pre-memo eager, parent-chain conversion): validity and every issue, nested alternatives
   included, field for field and in order. Corpus: the 83 C202 bodies and 24 sampled mutants of
   each (2,075 instances); every one of the 180 registered entries against 17 generic instances
   (each `oneOf` of references, D201 `LogicalRef` among them, meets one node under several
   targets); FUND04's World corpus and up to 40 sampled mutants per record (354 instances); recursive IRExpression
   shapes (`case`, `compose_key`, wrong `op`, extra member); valid chains of 1–6, 32 and 128
   levels; invalid chains of 1–5 levels in the suite and 6 levels once (1,140,067 issues, equal;
   unmemoized 20.8 s, 4 GB). No work bound was added.

   *Timing (validate only, invalid / valid chain).* `ce8082ba`: 1: 0.0005/0.0001 s; 4:
   0.235/0.002 s; 5: 2.37/0.013 s; 6: 19.8/0.11 s; 7, 8, 128: >60 s / ≤0.016 s. Now: 1–8 levels
   ≤0.002 s; 128 levels 0.037/0.015 s.
3. **Bounded numbers and foreign objects in the walk.**
   - A plain `int` with more digits than `sys.get_int_max_str_digits()` (4300 by default) is
     refused, measured by `bit_length` and one comparison with `10**limit`, never `str()`. The
     contract named 4000 digits; the interpreter's limit is used instead because the stdlib
     parser refuses longer tokens itself, so no `json.loads` instance is newly refused (a
     4000–4300-digit int still validates), and it is exactly the bound at which the engine's
     `repr` raises. The bound is exact at the boundary (tested at 4300 and 4301 digits).
   - `json_instance` refuses a `JsonNumber` whose exponent is outside ±`MAX_NUMERIC_TOKEN`
     (`exponent … is out of range`): no exact int within the limit or float exists there, and
     `cjson.parse` output there already ended in `InstanceError`. A `CodecError` from
     `as_decimal` is mapped to `InstanceError` (unreachable inside the bound; defence in depth).
     An integral value beyond the interpreter's limit is refused in the conversion too.
   - Only exact `JsonNumber`s are accepted by `json_instance` (a subclass is not plain).
   - A non-string member name is named by `type(key).__name__`, never its `repr`.
4. **FUND04 differential, qualified (routed to REPAIR01A).** The new non-JSON mutants (lone
   surrogate value, appended lone surrogate, lone-surrogate member name, trailing line feed,
   `1.0`, `-0.0`, `2**70`, NaN, the float of an integer; 1,487 instances) show: FUND04 is never
   more permissive on JSON-valid instances of the named corpus; it accepts these non-JSON values:
   lone surrogates in a string value (117 lone-surrogate and 117 appended-lone-surrogate mutants,
   all in `F1UseEvaluation`/its nested records). It accepted none of the other mutants that
   `f0_validator` refuses. FUND04 is not changed here.

## Corrections to earlier records

- ADR-026 §1 "The walk terminates on any input": it terminates on any input whose members it can
  enumerate; at `ce8082ba` a member name whose `repr` raised made it raise. It now names the
  key's type only. "`json_instance` … raises only `InstanceError`": at `ce8082ba` it also raised
  `CodecError` (an exponent below about −10**18). It now raises only `InstanceError`.
- ADR-019 §2 / ADR-026 §1 "plain-JSON instances only" now also excludes over-long ints and
  `JsonNumber` subclasses.
- ADR-027 §1 said a refused instance never reaches the engine or the conversion; it did not say
  that the adapter hashed a row before refusing it. The row is now checked first (finding 3).
- ADR-027 §2 "exact types only" did not cover the adapter's row or the caller's exact parse; it
  now does.
- ADR-027 §4's differential qualification now also names the non-JSON values FUND04 accepts.

## Consequences

- **Changed existing tests (flagged).** Each keeps its intent (the forgery is still reported
  with its original problem); the new `record` problem or the earlier refusal is added:
  - `test_adapter.py::test_an_unencodable_body_is_reported_not_raised`: a NaN row is now refused
    whole before hashing, so the one `body` problem names the NaN (`row is not a plain JSON
    value: /instance/nan: nan is not a JSON number`) instead of an unencodable digest plus a
    non-plain body.
  - `test_adapter.py::test_a_forged_body_with_a_recomputed_assignment_digest_does_not_pass`: the
    forged exact parse is now a per-case `record` problem too, so "every per-case check is
    satisfied" holds for every other case, and the problem list gains
    `("record", "/schema_instance_checks/5", EXACT_PROBLEM)`.
  - `test_e1_repairs.py::test_a_member_reordered_body_is_reported`,
    `::test_a_member_reordered_row_is_reported` and
    `::test_a_nested_member_reorder_of_an_artifact_is_reported`: each consistent forgery rewrote
    the exact parse, which is now reported first (`record`, `EXACT_PROBLEM`), before the
    unchanged order problem.
  No fixture, expected value, pinned digest, `C202_ASSIGNMENTS`, row digest or
  `C202_MEMBER_ORDER` changed. No consumer outside DATA00F0's tests exists or changed.
- No result changes for an instance produced by `cjson.parse` (through `json_instance`) or
  `json.loads`: the differential shows the memo exact, and the new refusals reach only
  non-parser values (subclasses, shared containers, ints beyond the parser's own limit).
- The 83 C202 outcomes, the registry, the member-order pins and the adapter's pass condition are
  unchanged. Structural only, as before.
- A caller that walks the whole issue tree of a deep invalid recursive instance still pays for
  its exponential size; `valid`, the top-level issues and any path read through `alternatives`
  are cheap.

## Alternatives considered

- **Memoize the engine and keep eager issues.** The eager tree of an 8-level invalid chain has
  about 56 million issues; it cannot be built in seconds, so finding 2(b) would still fail.
- **Make `ValidationIssue` paths relative so subtrees are shared.** Changes every
  `schema_path`/`instance_path` value callers see; rejected (results must not change).
- **A work bound that truncates alternatives.** Changes results on large trees; the lazy
  conversion makes it unnecessary, so none was added.
- **Derive the exact parse inside the adapter** (DATA00J0's `load_document` over the committed
  bytes). Reads the fixture file from the package, which `test_consumers` and ADR-016 forbid;
  the pins already encode the committed bytes.
- **Refuse ints above 4000 digits** (the contract's figure). Would newly refuse 4001–4300-digit
  ints that stdlib `json` parses; the interpreter's limit refuses exactly what would crash.

## Revisit trigger

- `jsonschema` or `referencing` is upgraded (the memo calls `_validate_reference`, reads the
  resolver's `_base_uri`, and relies on errors not being changed once wrapped): re-run the
  differential.
- A registered body uses `$dynamicRef`/`$dynamicAnchor`, or the engine starts mutating wrapped
  errors.
- A validated instance may legitimately share containers (the memo's soundness needs trees).
- REPAIR01A repairs FUND04's surrogate handling: update `FUND04_ONLY_ACCEPTS` and the claim.
