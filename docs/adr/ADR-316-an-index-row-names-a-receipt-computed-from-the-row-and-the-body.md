# ADR-316: An index row names a receipt that is computed from the row and the body

- **Status:** Accepted
- **Date:** 2027-01-01
- **Ticket:** DATA03A
- **Requirement ids:** none of its own; contributor
- **Spec:** canonical v0.9.1 §10.2, §11.1, §11.3; 08 §4, §4.3; D201 storage SQL (`assertion_index`, `source_link_index`, `identifier_value`, `temporal_extent`); ADR-285 §5, ADR-286 §6

## Decision

### 1. What the index holds of each kind

`engine/semantic_acceptance/projection.py` alone decides it, for the act, for every reading and for a rebuild. The projection version is now `assertion-index/2`.

| value | held | otherwise |
|---|---|---|
| object, text, boolean, concept, decimal | as before, in `assertion_index` | `native_only` with a reason |
| source link (native `EntityLinkValue` to a source record, under a `source_link` predicate) | one row of `source_link_index` with the registered type of the target, which the predicate's range must admit | every other target is refused, `source_link_target_unsupported`. It is never made an entity (08 §4.3: "unsupported target representation rejects the effect rather than creating a fake entity") |
| identifier literal | one row of `identifier_value` with issuer, namespace, program, epoch and literal | no issuer or no namespace, or longer than the btree takes (2,000 octets together): `native_only` |
| temporal literal that states neither end | one row of `temporal_extent` with its states, bounds and reason | an end that is stated: `native_only` (D-RES01B-4: no rule reads the literal) |
| valid extent | as a temporal literal | the value is not held either: a value is never held without the time it is said for |
| geometry | nothing | `native_only`: no registered rule turns the stated coordinates and precision into the index's `SRID 4326` geometry |
| native values (quantity, code, missing cell) | nothing | `native_only` or `unavailable` with the cell's own state |

`assertion_index` has no column for a link and its CHECK calls no row without a value `lossless`. So the row of a held link says `native_only`, with the reason "held in source_link_index", and coverage counts it as held.

An end can be stated while its state is `unknown`. D201 `x-semantic-rules/5` forbids it ("unknown/unbounded never given a value"), the schema does not, and the landed eligibility check (`_bridged`) does not refuse it. Until now such an extent was held without the end. It is `native_only` now.

### 2. The receipt

§10.2: "Projection receipts state which operators preserve full body meaning". §11.3: a receipt means "faithful evaluation for its declared operators and metadata, not lossless scalar representation of all native meaning". No contract gives one a schema, so this defines it: a sealed `ProjectionReceipt` over the projection version, the body's semantic digest, the value kind, the status, the state, the reason, every column and row that is held, the valid extent and the operators.

It is **computed and never stored**. The row names it: `projection-receipt:assertion-index/2:<digest>`. Each reading makes it again from the row and the exact body, and compares. So a value that was changed beside an unchanged receipt is found, and one that was changed with its receipt is too, because the row is also compared with the body. A stored copy would prove nothing more and would be a third place to disagree.

Operators: `missing` for every row; `valid_time` where the extent is held; equality for text, boolean, concept and identifier; order and extremes for a decimal; `traverse` for an object and a link; `sum_declared_quantity` only with a declared quantity scope. Nothing else. The names are the D201 query AST's.

### 3. Rows with the placeholder

`unissued:assertion-index/1` is written by nobody any more. A row of `assertion-index/1` is still read, and compared with its body by the rules of that version. It covers nothing: it counts as not projected, until a rebuild writes it again from the exact body. Its accepted version is not touched.

### 4. The oracle `native-payload-loss`

The fixture replaces a quantity, a code or a missing state by a guessed scalar beside an unchanged receipt, and expects "body digest/receipt compatibility rejection; no complete index coverage".

| what was changed | result | layer |
|---|---|---|
| a guessed scalar beside the receipt | the row is not the body's: reading refuses, coverage says `not_projected` | behaviour |
| a guessed state of a missing value | the same | behaviour |
| a guess with a receipt of its own | the same: the row is compared with the body | behaviour |
| the faithful row of the same body | `native_only` or `unavailable`: no value operator is covered | behaviour |
| an enum code | the contract's shape of a code is checked where the body is accepted; here it is one more native value | schema only |

### 5. Landed expectations that changed

`test_rows.py`, `test_rows_pg.py`, `test_reading.py` and `test_acceptance_pg.py` of `tests/engine/semantic_acceptance/`: identifiers and unknown temporal literals are `lossless` and no longer `native_only`; the version is `/2`; the receipt is a digest and no placeholder. No pinned fixture, digest or SQL changed.

## Consequences

- A change of any projection rule needs a new version, or old rows would name another receipt.
- A row of `/1` whose valid extent states an end under `unknown` is now refused when it is read. Nothing outside tests has such a row.

## Alternatives considered

- **Store each receipt as an artifact.** One artifact per assertion and version, to repeat what the row says.
- **An operator list without a digest.** It would not show that a value was changed.
- **Hold a link's target as an object.** Refused by 08 §4.3.

## Revisit trigger

A registered rule that reads a stated end (D-RES01B-4) or that normalizes a geometry; a contract for the receipt.
