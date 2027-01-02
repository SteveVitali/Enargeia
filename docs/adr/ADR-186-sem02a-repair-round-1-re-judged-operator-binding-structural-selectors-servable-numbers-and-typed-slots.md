# ADR-186: SEM02A repair round 1: re-judged operator binding, structural selectors, servable numbers and typed slots

- **Status:** Accepted
- **Date:** 2026-12-24
- **Ticket:** SEM02A (134), repair round 1, branch `sem02a-fix1` from the PR #79 head 55842ad8
- **Inputs:** the independent review of PR #79 at 55842ad8 (CHANGES REQUIRED: MAJOR-1, MAJOR-2, MINOR-1,
  MINOR-2, NIT-1..4), the adversarial audit (F1-F8 and its probes), the repair brief, ADR-185, ADR-183 §9 and
  ADR-184 §3 (exact decimals), the SEM02A DEFERRALS rows and C202 `SemanticRule`, `TransformRule`,
  `IRExpression`, `NativeSubjectBinding`, E201 `ResourceState`.

## Context

The review and the audit found that the invariants ADR-185 claimed did not all hold. A transform's operator
binding was checked for existence only, once, at create: a withdrawn or unreviewed contract or implementation
kept authorizing new transforms, which read `available` (MAJOR-1, F1). The `$source_record` handle was matched as
text in expression reads only: a nested path, a whitespace variant, a `compose_key` transform component or an
extent endpoint fed it to a deriving operator (MAJOR-2, F3). A literal that is exactly a binary float but not its
shortest form (2⁻³⁰ written out) was hashed as one decimal and served as another, so the served document did not
re-hash to its own digest (F2, NIT-1), and `1e4000` became a 4001-digit stored and served literal (F8). The
`cited` slot took any rule or transform (MINOR-1, F4). A lookup node could contradict its codebook (F5), and a
date grammar's precision was judged against its finest format only (F6). The library's input guards failed open
on shared subtrees, cycles and tuples (F7).

## Decision

1. **The operator binding is a citation, judged at create and at every read** (MAJOR-1, F1).
   - A transform's binding holds when its `operator_contract_ref` is a reviewed pinned artifact and at least one
     of the tenant's registry versions that bind exactly that contract for its operator is itself current: its
     contract, implementation and schemas hold now. The implementation is judged through that registry version,
     the record that binds it.
   - At create: no binding registry version is `operator_contract_unregistered` (unchanged, judged first); a
     contract that does not hold is `reference_unresolved`/`reference_not_reviewed` at `/operator_contract_ref`;
     every binding registry version stale is `operator_registration_stale`; unknown authority is 503.
   - A record citing a record of this owner that is stale is refused `cited_stale` at the citing pointer, and
     unknown authority over it is 503: a create refuses what a read would name.
   - At read: the binding's problems are named (`reference_*:/operator_contract_ref`, and
     `cited_stale:<registry id>` for every binding registry version when none is current). `Currentness` gains
     `disabled`: a transform whose binding no longer holds, and a record citing a stale record of this owner, can
     no longer be bound. E201 `ResourceState.availability` has no `disabled`, so such a record reads
     `unavailable` with the reasons in `omissions` (SEM03A's precedent: a disabled program is `unavailable`).
     Other omissions stay `partial`. Withdrawal after recording shows at the next read; re-pinning restores it.
2. **Selectors are parsed structurally** (MAJOR-2, F3). A selector is `[alias ":"] target`, with an alias
   `[A-Za-z][A-Za-z0-9_.-]*` and a target that is exactly `$source_record` or an RFC 6901 JSON pointer of at
   least one token (`~0`/`~1` escapes only). Anything else is `selector_malformed`: a path into the handle
   (`$source_record/...`, `alias:$source_record/...`), any whitespace variant, an empty or relative target, a bad
   escape, two aliases. A pointer holding the text `$source_record` anywhere is refused too (fail-closed: only a
   resolver could tell such a name from the handle). This applies to every selector the packet lets a rule or
   transform read:
   - an expression `read` (malformed refused everywhere; the handle under a deriving operator is
     `source_handle_derived`, as before);
   - a `compose_key` transform's `components[*].selector` (a key derives an identity: the handle is
     `source_handle_derived`);
   - a `valid_extent` rule's `start_selector`/`end_selector` (an endpoint derives a time:
     `source_handle_derived`);
   - an evidence selector's `cell_or_region_selectors` (a cell or region, never the handle:
     `source_handle_not_allowed`).
   `deduplicate_witnesses_by` names witness keys (`permit.occurrence`), not selectors, and is not parsed.
   `parse_selector`, `Selector` and `require_selector` are public; `is_source_handle` answers through the parser.
3. **A number is recorded only as what a read serves, and is bounded** (F2, F8, NIT-1). The served bytes are
   `servable` (an exact decimal as the JSON float equal to it) written by the JSON encoder, which writes a float's
   shortest form. So a non-integer is recorded only when its exact decimal is that shortest form
   (`Decimal(repr(float(d))) == d`), else `number_not_servable`; a decimal no float equals stays
   `number_not_representable`. The served document then re-hashes to its own digest, and re-sending it records
   the same body. This is the "refused at create" leg of the brief, stricter than ADR-183 §9's serve-time rule,
   which stays in `servable` unchanged (SEM03A's 503 `exact_number_unservable` and list withholding untouched).
   A binary float keeps ADR-185 §8's meaning (its own exact value, never `repr`): `0.1` is therefore refused,
   not stored as its 55-digit expansion. Every number of a body has at most `MAX_NUMBER_DIGITS` = 64 digits in
   its exact plain expansion, counted from the exponent and coefficient without expanding
   (`number_too_long`; `1e4000`, `1e64` and the integral `1.5e300` are refused at decode, before the validator).
   64 is a reading for the operator (D-SEM02A-4).
4. **Citation slots are typed** (MINOR-1, F4). No rule body kind and no transform operator of this owner is a
   measure rule or an uncertainty rule, so a multiplicity rule's `measure_rule_ref` and a geometry transform's
   `uncertainty_rule_ref` are `pinned` slots: a record of this owner there is `reference_kind_not_allowed`. The
   untyped `cited` slot is gone, and `_binds` refuses any slot it does not know. The surviving M16 is killed by a
   test of a `case` citing a pinned artifact (reviewed or recorded).
5. **Grammars agree with what they bind** (F5, F6). A `lookup_codebook` node bound to a recorded lookup
   transform states that codebook's own `unknown_behavior` (`grammar_mismatch`). A date grammar's declared
   precision is reached by every format it allows: an `instant` takes only offset formats or local-time formats
   under a documented zone, and a coarser format beside a finer one is `precision_unreachable`.
6. **Library input guards fail closed** (F7). `require_plain` runs before any other walk of a body (in the
   validated decoders and the closed transform decoder): exactly `dict`/`list` containers with `str` member
   names, no container reached twice (`value_shared`) or on its own path (`value_cyclic`), at most the codec's
   128 containers deep (`value_too_deep`), exactly `str`/`int`/`float`/`bool`/`None` leaves plus an exact
   `Decimal` or codec `JsonNumber` (no subclass, tuple, set or bytes: `value_not_plain`), with the text rule (NUL,
   lone surrogate, member names included) and §3's number rule. It is iterative and enters each container once.
   `refuse_text` now applies it. `_repeated` is linear (a set).
7. **Nits.** NIT-2: the `Runtime.installed` SEM-C05 guard is now tested. NIT-3: the redundant schema-version test
   in `resolve` is kept deliberately and says so. NIT-1 is §3. NIT-4 is a process note (run ledger).

### Existing assertions changed (intent kept, flagged to the coordinator)

- `test_identity_and_exact_meaning.py::test_a_literal_is_stored_and_hashed_as_its_exact_decimal`: the
  `binary-float-own-value` case (`0.1` stored as its 55-digit expansion) is removed; the same input is now
  refused `number_not_servable` (new test in the same file). Intent kept: a float is never read as its `repr`.
- `test_rule_bodies.py::test_a_declared_measure_with_its_rule_records`: the measure rule is a pinned artifact
  (was a recorded condition rule); exact resolution is still asserted.
- `test_transform_rules.py::test_an_uncertainty_rule_may_be_a_recorded_rule_of_this_owner` is now
  `test_an_uncertainty_rule_is_never_a_recorded_rule_of_this_owner`: a recorded rule is refused, a pinned one
  records and a newer version does not resolve.

## Consequences

- AC1 and AC2 hold for the binding, the handle and served numbers at the fixture and direct-HTTP layers; no layer
  claim changes (D-SEM02A-1..5 still owed).
- The readings of §§2-5 join D-SEM02A-4 for the operator; the number bound and the "refused at create" choice are
  readings too.
- A literal like `0.1` or `1e-5` can be recorded neither over HTTP (F-056) nor in process: only floats whose
  shortest form is exact (`0.5`, `0.375`, `1e22`).

## Revisit trigger

The operator's answer on the readings (D-SEM02A-4: selector grammar, slot kinds, number bound, per-format
precision), a contract that names a selector grammar or a measure/uncertainty rule kind, a shared response encoder
that writes exact decimals (D-SEM03A-5, F-056), or SEM02B compiling over these records.
