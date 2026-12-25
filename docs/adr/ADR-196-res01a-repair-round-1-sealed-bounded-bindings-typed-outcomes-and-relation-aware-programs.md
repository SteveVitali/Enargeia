# ADR-196: RES01A repair round 1: sealed, bounded bindings, typed outcomes and relation-aware programs

- **Status:** Accepted
- **Date:** 2026-12-25
- **Ticket:** RES01A (137), repair round 1, branch `res01a-fix1` from the PR #82 head 5b522689
- **Requirement ids:** unchanged from ADR-195 (consumer-only REQ-P2-RES-0013, REQ-P2-RES-0016)
- **Spec:** the RES01A contract; 09 §4.1, §4.2, §4.4, §4.5 (steps 2, 5, 6, 7); D202 `ExecutionLimits`,
  `ValueResult`, `ConditionParameters`; C202 `MappingEdge`; ADR-185/186/187 (the rule owner's bounds); ADR-195
- **Inputs:** the independent review at 5b522689 (CHANGES REQUIRED: MAJOR-1, MAJOR-2, MINOR-1..6, NITs), the
  adversarial audit (findings 1-14 and its probes, inverted as tests where they fit) and the coordinator's
  surviving mutant k4.

## Context

The review and the audit found that a binding was an unsealed, forgeable token judged once; that binding was
unbounded (a shared condition rule was re-bound once per citation, exponential in the chain), unbudgeted, not
cancellable and could overflow the interpreter stack inside the rule owner's caps; that pure operators let raw
`OverflowError`, `ValueError` and `CodecError` escape; that folded local wall times were returned present; and a
set of smaller deviations (per-expression budget, unbounded output and literal digits, a literal forging a native
state, underflow reported as overflow, codebook, invalid-behaviour, edge-relation, model-check, input-schema,
precision, axis-order, join and de-duplication gaps). ADR-195 stays; this ADR amends the parts named below.

## Decision

1. **Sealed bindings (review MAJOR-2, audit 3).** `BoundExpression` and `Interpreter` are final, slotted, not
   constructible from outside (`BoundExpression()` raises), not copyable, deep-copyable, picklable or
   subclassable. A binding is sealed by identity to the interpreter that bound it (a weak identity map; its
   public face is read-only `expression`, `pointer`, `operators`). `evaluate`/`holds` refuse `invalid`
   `expression_not_bound_here` for anything this interpreter did not issue, and `bound_kind_mismatch` for a
   value binding given to `holds` (or the reverse). Every `evaluate`/`holds` re-judges, exactly as bind does,
   the registry version, every bound transform and its contract, every cited condition rule and every
   expression citation: not current is `stale`, unknown authority `unavailable`. `Interpreter` exposes
   `registry_ref` and `steps`.
2. **Bounded binding (audit 1, 2).** Binding is charged to the run's one step budget node by node and asks for
   cancellation before each. Each distinct condition rule is bound once per bind call and shared (memoized by
   its exact ref), so binding costs the size of the distinct rules, not their citation fan-out. Nesting across
   citations is bounded: a composed depth above `MAX_COMPOSED_DEPTH` = 4 × `MAX_EXPRESSION_DEPTH` = 128 nodes is
   refused `exhausted nesting_depth_exhausted`, and a citation chain longer than the rule owner's
   `MAX_CITATION_DEPTH` (32) is refused `exhausted citation_depth_exhausted`. The deepest admitted composition
   is evaluated within 4 × 128 spare interpreter frames (tested), so a refusal is typed, never a
   `RecursionError`. Evaluation still expands citations; the same run budget stops it.
3. **One budget per run (review MINOR-2, audit 7).** `StepBudget.max_nodes` bounds the whole run of one
   `Interpreter`: every bind, `bind_condition`, `evaluate` and `holds` it makes. `run_program` uses one
   interpreter, so one budget spans its binding and all its observations.
4. **Typed outcomes (review MAJOR-1, audit 5).** Calendar-edge instants and zone lookups are `invalid
   date_out_of_range`. A decimal exponent is bounded by its digit count before any `int()`: beyond the bound a
   positive exponent is `decimal_overflow`; a negative one underflows (§8). A rounded literal of any length
   reports its absolute error as an exact decimal (never an `int`-string conversion). A GeoJSON coordinate
   whose plain form exceeds `MAX_NUMBER_DIGITS` is `invalid coordinate_not_representable`, checked before any
   expansion and again after the pipeline. A property test runs every operator over an adversarial and a seeded
   random corpus and requires a typed `Result` (schema- and semantics-valid) or a `RuntimeRefusal`.
5. **Folds and date precision (audit 4, review NIT).** A wall time in a DST fold abstains
   `dst_fold_requires_offset` at every time precision (`local_datetime` included) unless the text states its
   offset, so no ambiguous local value is produced and none is compared. A gap is `invalid`. A grammar that
   declares `year`, `month` or `day` emits the written calendar date at exactly that precision. Literal
   temporal operands written elsewhere are not fold-checked by `compare` (it has no zone rules); `parse_date`
   never emits one. `_clock_text` formats fields itself (no `strftime`, whose year padding differs by libc).
6. **Number bounds (review MINOR-3, audit 11).** A unit conversion result above `MAX_NUMBER_DIGITS` is
   `decimal_overflow`; a factor, offset or error bound with more than 64 digits is refused at bind
   (`unit_number_unbounded`). Program literals are checked at bind in every branch, taken or not: an `int`
   (bounded before conversion), an exact codec `JsonNumber` (bound by its exact value: the codec's canonical
   number keeps no trailing zero, so `1.10` is 1.1), or a binary float only when its shortest decimal form is
   exact (no float has a written scale to keep); `inexact_literal` and `literal_number_unbounded` otherwise.
   C202 validation of an expression sees a codec number by its shape (`frame.shape_view`, now public).
7. **Native provenance (review MINOR-5, audit 6, 13).** A `ConditionParameters` literal operand of payload kind
   `inherited_native` is refused at decode: a program literal never claims a native value. `native_cell`
   answers only for a present native cell; `is_native_state` is `unknown` over a failed or conflicting operand
   and judges only selector operands. A selector operand is read only from a frame record admitted under its
   exact `input_schema_ref` (`admitted_record(..., schema_ref=)`, a D201 `VersionRef`); otherwise `unknown
   input_schema_not_admitted`.
8. **Underflow rounds (review MINOR-6).** Under an explicit rounding mode an exponent below every scale the
   grammar states rounds (to 0 or one unit, by mode and sign), noting the original literal and the bound
   "absolute error below <unit>"; without a mode it is `decimal_scale_exceeded`, never `decimal_overflow`.
9. **Smaller deviations (audit 8, 9, 10, 12, 14).**
   - Codebook: `preserve_unmapped` keeps an unmapped code only when its input is a genuine native cell, under
     that cell's own selector; a program-derived code abstains `unmapped_code_not_native`.
   - A non-text or wrongly encoded input to `parse_decimal`/`parse_date` follows the node's `invalid_behavior`
     (`abstained`, or `invalid` with `retained_unparsed`).
   - `run_program` honours the edge relation, mirroring SEM01C's emission rules: `no_supported_mapping` and
     `not_representable` abstain `edge_relation_not_emitting` without evaluating; `approximate` and
     `source_broader_than_target` keep only a native value (a derived one abstains
     `broad_edge_value_not_native`) and never state the target; `equivalent` and
     `source_narrower_than_target` may. `ProgramValue` gains `relation`, `target_predicate_ref` and
     `emits_target`. The relation sets are mirrored in `engine.interpreter.vocabulary` (no layer edge to
     `semantic_proposals`) and a test holds them equal to SEM01C's.
   - The deterministic-program check reads every bound closure (expression and cited condition rules,
     transitively), not only the expression text.
   - Geometry consults `CrsDefinition.axis_order`: a declared order that differs from the source CRS's stated
     order is kept with a `warning` diagnostic `axis_order_not_crs_order` (the fixture's EPSG:4326 is `yx`,
     GeoJSON is `xy`).
   - Joins refuse a record repeated on one side (`join_record_repeated`, all cardinalities) and, under
     `one_one`, a subject repeated (`join_subject_repeated`). Witness de-duplication keys by the codec's
     canonical encoding, so member order does not matter.
10. **Coverage (review MINOR-1, k4).** Tests now cover `is_native_state` over a failed and a conflicting operand,
    every rounding mode over ties and negatives in both `parse_decimal` and `units.round_fraction`, and a
    pinned zone table keyed by another zone or tz database version (k4: `unavailable timezone_unavailable`).
11. **`collapse` is the packet's literal reading (review MINOR-4).** It maps every maximal White_Space run to
    one U+0020 and trims nothing (`" a "` stays `" a "`); `trim` is the trimming policy. The packet's
    `whitespace` enum is `preserve`/`trim`/`collapse`, so no trimming option is added to `collapse`. This
    replaces ADR-195 §6's "`collapse` also trims".
12. **Runaway tests are bounded.** A test that reproduces a runaway fault (exponential binding, unbounded
    recursion, huge inputs) runs in a child pytest process under `tests.support.bounded_process.bounded`: the
    parent kills its process group past a resident-set or time bound (and on Linux the child starts under an
    `RLIMIT_AS` limit), so against faulty code it fails in bounded time and memory.

**Existing assertions changed (flagged to the coordinator):**
- `test_binding_and_currentness.py::test_cancellation_and_budget_stop_with_nothing`: binding now spends budget,
  so the thresholds moved (a budget of 11 exhausts, 12 passes, each run on a fresh interpreter that binds
  first; cancellation fires on the tenth ask, after the six binding steps).
  Intent kept: budget and cancellation stop the run with nothing.
- `test_exact_values.py`: the `0.1` literal is refused at bind (was at evaluate); a native number under
  `abstain` is `abstained input_not_text` (was `invalid`). Intent kept: inexact literals and non-text inputs
  never produce a value.
- `test_dates_text_keys.py`: `collapse` of `"\u3000a \t\n b\u2028"` is `" a b "` (was `"a b"`), §11.
- `test_three_valued_conditions.py`: condition-parameter frames are admitted under the selector's
  `input_schema_ref` (§7); expected values unchanged.
- `test_library_boundary.py`: `weakref` added to the allowed standard-library imports.

## Consequences

- RES01B consumes a sealed, per-run-budgeted API; a binding cannot cross interpreters or outlive its authority.
- Binding cost is linear in the distinct rules; evaluation of a wide citation fan-out is still bounded only by
  the budget (by design: the value is the expansion).
- Frames that do not state a schema ref cannot be read by a `ConditionParameters` selector operand.
- Readings added to D-RES01A-2 for ratification: §5 date precision and fold scope, §6 float literals, §9 the
  axis-order diagnostic (kept, not refused) and the broad-edge rule, §11 collapse.

## Alternatives considered

- Sealing by an HMAC token: rejected; identity within one process is the exact claim and cannot be forged or
  replayed, and nothing crosses a process.
- Importing SEM01C's relation sets: rejected; it would add an `interpreter -> semantic_proposals` layer edge.
  The mirror plus an equality test keeps one meaning.
- Refusing all binary floats: viable; kept the ADR-195 reading (exact shortest form only) for ratification.
- Refusing a geometry whose declared axis order differs from the CRS: rejected for now; the transform's
  declaration is an explicit statement and the fixture pairs `xy` GeoJSON with a `yx` CRS.

## Revisit trigger

An operator ruling on D-RES01A-2; SEM02B (D-RES01A-1) or RES01B/DATA08 (D-RES01A-3) needing a binding that
outlives one interpreter or a budget per expression; a rule-owner change to `MAX_CITATION_DEPTH` or
`MAX_EXPRESSION_DEPTH`; a SEM01C change to its relation sets.
