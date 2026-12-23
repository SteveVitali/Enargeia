# ADR-131: An unsealable policy epoch is an unavailable policy source

- **Status:** Accepted
- **Date:** 2026-12-21
- **Ticket:** OPS03 (121), branch `ops03-work` from dcfb5fc8
- **Requirement ids:** none new (FUND04's REQ-POL-0001/0003/0004/0009 evaluator behaviour)
- **Closes (verified, flip by the coordinator with `as-of #<PR>`):** DEFERRALS D-REPAIR01A-3
  (finding F-028)
- **Amends:** ADR-108 §9 (which left the refusal unchanged), ADR-023 §2 (the pinned refusal)

## Context

`evaluate_use` and `gate` seal through engine-cjson/1, which refuses a number whose canonical
token exceeds 4096 characters. A policy source reporting such an epoch made both raise
`CodecError` instead of returning the exact F3 `PolicyGateFailure`. OPS03 consumes policy epochs
(barrier installation records the current epoch) and owns D-REPAIR01A-3.

## Decision

`engine.use_policy.sealable_epoch(epoch)` is true only for a non-negative `int` (never `bool`)
the codec encodes. `evaluate_use` and `gate` treat a snapshot whose epoch is not sealable as an
unavailable policy source: `PolicyGateFailure` `policy_service_unavailable`, nothing sealed, no
exception. The boundary is the codec's own: an all-nines epoch of 4090 digits seals, 4091 does not.

One existing test changed with its intent kept (it pins what the evaluator does with an
over-long epoch): `tests/engine/use_policy/test_sealing_limits.py::
test_an_over_long_epoch_makes_sealing_raise_codec_error` is now
`test_an_over_long_epoch_is_an_unavailable_policy_source`; the boundary, the `bool`/negative cases
and the gate are added. Flagged to the coordinator.

## Consequences

No policy source can crash evaluation through its epoch. The in-process registry cannot reach the
bound; a durable or external source now fails closed.

## Alternatives

Bound the epoch inside each source: rejected, because every future source would have to repeat
it; the evaluator is the sole place that seals.

## Revisit trigger

A change to the codec's numeric bound (D-REPAIR01B-3).
