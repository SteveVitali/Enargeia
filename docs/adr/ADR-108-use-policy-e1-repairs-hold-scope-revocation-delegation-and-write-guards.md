# ADR-108: Use-policy E1 repairs: hold scope, entitlement revocation, delegation and write guards (amends ADR-009..012)

- **Status:** Accepted
- **Date:** 2026-11-28
- **Ticket:** REPAIR01A (117a)
- **Requirement ids:** none owned; contributes to REQ-POL-0001, REQ-POL-0003, REQ-POL-0004 and REQ-POL-0009 (owner FUND04) at the engineered and fixture layers
- **Amends:** ADR-009 §3, §4 and §7; ADR-010 §7; ADR-012 §2. Those ADRs are otherwise unchanged and stay as written.
- **Spec:** docs/tickets/117a_REPAIR01A__fund04-hold-entitlement-delegation-repairs-and-decisive-check-tests.md; F1 §4 (line 84) and §5 (lines 101-110), F6 §2 (packet `docs/build/planning/v09/packets/FUND04/prose.md`); LEDGER GATE DECISIONS B10, B25, B29, B30, B31; E1 findings E1-01-* (branch `stevenvitali/enargeia-v09-eval-e1`, commit `090d283`); LEDGER findings F-028 and F-030

## Context

The E1 evaluation found that the landed use-policy authority (`engine/use_policy`, formerly
`engine/foundation/fund04`) did less than its contract, ADRs and run ledger claimed. Its majors: a
hold bound one resource version, so recording a new version routed around it (E1-01-001); an
entitlement could not be revoked once upstream narrowed or retired, and an unrevoked one revived on
re-admission (E1-01-002, E1-01-r2-001); a collector could receive a decision-recording delegation
and widen admission (E1-01-r2-009); the evaluator's entitlement clauses had no deciding test
(E1-01-r2-002). Its minors: self-review, an entitlement outliving a mandatory dimension, exception
resolution by any decision, backdated transitions, and decisive-check coverage (E1-01-003/-004/
-005, E1-01-r2-003..-008). Every finding reproduced on this run's base `345fe94f`
(docs/build/runs/REPAIR01A.md, Step 0).

## Decision

### The seven corrected readings

All seven are the use-policy authority's **provisional** readings under operator decision B10.
They are not canonical text, and they join DEFERRALS D-FUND04-6 for reassessment (REC.2, or before
the first HUMAN-H102 real-source act, whichever is first).

1. **Hold scope covers every version of a named resource id (O2, B29).** `SourceHold.blocks`
   matches a resource version whose id is the id of any version the hold names, recorded before or
   after the hold, for the hold's acts (empty: every act). `SourceHold.resources` keeps the exact
   versions named. A source recorded under another resource id is not followed (D-REPAIR01A-2,
   DISC01A). This corrects ADR-009 §4 "a protected hold cannot be released by policy authority",
   which held per version only: a new version escaped it.
2. **Entitlement revocation is final, and a non-revoked entitlement revives when upstream again
   supports it (O1, B29).** `PolicyRegistry.revoke_entitlement(ref, version, *, actor, now)`,
   mirroring `revoke_delegation`: only an appointed `accountable_operator` (never delegated); only
   the current version; a new version superseding it with `revoked=True` and every other field
   equal; no `entitlement_excess` run, because a revocation only narrows, so it always records.
   `record_entitlement` refuses `revoked=True` (`HistoryError` naming `revoke_entitlement`) and any
   version of an id that was ever revoked: a re-grant is a new id held to the upstream bound. An
   entitlement the operator did not revoke stays necessary, never sufficient (F1 line 84, ADR-009
   §7), so it permits again once upstream supports the request.
3. **No decision-recording delegation to a collector (O4, B30) or to an unappointed actor (O5,
   B30).** `record_delegation` refuses a role in `DECISION_RECORDING_ROLES` to a delegate holding
   the `collector` appointment or holding no appointment. As defence in depth, `record_decision`
   refuses a delegated write by an actor holding the `collector` appointment (a delegation already
   in state, as a durable store could load one, D-FUND04-2). `discovery_agent` keeps F1's delegated
   assessor authority ("a source assessor agent acting within delegated ordinary research
   authority"); `_no_self_admission` still stops it admitting its own proposal. Narrowing roles
   (`policy_evaluator`) may still be delegated to a collector or an unappointed actor. This
   corrects ADR-012 §2's list: "internal-channel decisions within the delegation's acts and
   purposes, on resources the delegate did not propose" now also needs a delegate that holds an
   appointment and is not a collector.
4. **No self-review.** `record_decision` refuses a decision whose known `reviewer` equals its
   `assessor` or the recording actor.
5. **Entitlements are bounded by the mandatory dimensions' validity.** In `entitlement_excess`, a
   decision supports an entitlement tuple only if every mandatory dimension `_supported` consults
   (the act's dimensions, not derived, not personal, plus the purpose class's) has `valid_until()`
   at or after the entitlement's `valid_until`, as the decision itself already had to. Residual,
   kept as the contract words it ("every mandatory dimension `_supported` consults"): a personal
   dimension (for example `contact_personal`) does not bound the entitlement, because whether a
   request shares a personal field is known only per request; the evaluator still bounds each
   evaluation by it (`tests/engine/use_policy/test_gate.py::test_validity_is_the_earliest_contributor`
   relies on that). Whether entitlements should also be bounded by personal dimensions joins the
   D-FUND04-6 reassessment with reading 5.
6. **Exception resolution needs a covering decision later in registry order, and a first version
   must be pending.** `record_exception` refuses a first version that is not `open`/`narrowed`. A
   version naming `resolution_decision_ref` must name a recorded, current (not superseded and
   not expired at the recording clock), `effective` decision committed at a later registry epoch than the exception's first version
   (not merely a later timestamp; the registry now keeps each decision's and each exception's
   commit epoch), whose scope covers the exception's: every resource version, the same act and
   the same purpose. Requiring a current effective decision follows the independent reviews (a
   retired, and then an expired, covering decision resolved an exception otherwise). This amends ADR-010 §7 (closure
   "only through resolved/rejected/expired" with any recorded decision). Unchanged, as ADR-010 §7
   reads: a `rejected` or `expired` version names no decision, and an exception matches the exact
   resource versions of its scope (it does not follow a new version as a hold now does;
   DEFERRALS D-REPAIR01A-4 puts that to the operator).
7. **The exact transition clock (O3, B29).** `record_transition` requires `t.at == now`, the
   recording clock the caller (later the mount) supplies; the first-transition floor stays. This
   amends ADR-010 §7, which refused only future and pre-resource times.

### Other decisions

8. **F-030: the policy-record validator refuses lone surrogates.** `record_schemas.validate` walks
   the whole value first and refuses a string or member name holding a surrogate code point
   (U+D800-U+DFFF), which no JSON text encodes, with its existing `SchemaError`
   ("... lone surrogate (not JSON text)"). Its documented difference from `engine.schemas` is now
   only `format: date-time`. The REPAIR01C differential
   (`tests/engine/schemas/test_policy_validator_differential.py`) is updated to expect agreement:
   `POLICY_VALIDATOR_ONLY_ACCEPTS` is `{}` (it was 117 lone + 117 appended surrogates). Full
   consolidation into one validator is not done: the closed validator asserts `date-time` and
   checks keyword closure over the F1/F3/F6 extraction, which the shared registry does not hold
   (ADR-009 §1 keeps a named second validator).
9. **F-028 re-checked, unchanged.** On this base `evaluate_use` still raises `CodecError`
   (`reject_numeric_token_limit`) only for a policy source reporting an epoch over 4096 significant
   digits; the in-process registry counts from 0 and cannot reach it, and nothing here touches
   sealing (`tests/engine/use_policy/test_sealing_limits.py` passes unchanged). No mapping to
   `PolicyGateFailure` is added; the first durable policy source (OPS03, D-FUND04-2) owns it if its
   epochs can grow that large.
10. **Test files are named by behaviour, not by audit round.** The contract's
    `test_e1_holds_entitlements.py` / `test_e1_decisive_checks.py` would break conventions rule 21
    (no review round in a test file name). The tests are
    `tests/engine/use_policy/test_hold_scope.py`, `test_entitlement_authority.py`,
    `test_registry_write_guards.py`, `test_evaluation_decisive_checks.py` and
    `test_record_schema_json_text.py` (MET-DIFFERENTLY; same content).

### Existing tests changed (flagged to the coordinator; intent kept)

- `tests/engine/use_policy/test_evaluation.py::test_dimension_expiry_bounds_validity`: reading 5
  refuses the 30-day entitlement it recorded beside a 3-day mandatory dimension. It now decides and
  requests on `internal_research`, which needs no entitlement; the dimension still bounds validity
  to T0+3d and still denies `dimension_expired` at T0+4d.
- `tests/engine/use_policy/test_gate.py::test_validity_is_the_earliest_contributor`: same cause
  (20-day entitlement, 10-day `attribution_branding_currentness`). The 10-day dimension is now
  `contact_personal`, bound through a shared optional personal field (`OWNER_NAME`), which the
  entitlement bound does not consult; the decision (60 d), entitlement (20 d) and dimension (10 d)
  still contribute and the earliest (10 d) still wins at the gate.
- `tests/engine/use_policy/test_evaluation.py` `_delegation`: reading 3 (O5) refuses delegating
  `source_assessor` to the unappointed request actor `svc-api`. The request-delegation tests now
  delegate `researcher` from `researcher`; the evaluator's delegation check never reads the role,
  so the validity and act assertions are unchanged.
- `tests/engine/schemas/test_policy_validator_differential.py`: `POLICY_VALIDATOR_ONLY_ACCEPTS`
  becomes `{}` (decision 8), as the contract's F-030 note directs.

The conftest `World` helper already recorded every transition at the clock it passes, so reading 7
changed no helper. The three existing tests delegating `source_assessor` to `agent` stay green
unchanged (O4 default). No consumer outside the use-policy tests imports a behaviour this ADR
removes.

## Consequences

- No new record version can escape a hold; an operator can always revoke an entitlement, and a
  revoked one never permits again; no collector or unappointed actor records a decision through a
  delegation.
- Every decisive evaluator and registry check named by E1 has a test that fails when the check is
  removed (mutation record in docs/build/runs/REPAIR01A.md).
- Callers must record transitions at the recording clock and revoke entitlements through
  `revoke_entitlement`. OPS01 binds actors to authenticated principals (D-FUND04-4) and adds the
  release-context recheck to `gate` (D-REPAIR01A-1).
- The use-policy authority stays a disabled library: `CONTROL_UNAVAILABLE` still makes every
  evaluation a `PolicyGateFailure`; results are fixture-verified only (D-FUND04-1 stays OPEN).

## Alternatives considered

- **O1 alternative, permanent lapse once any tuple loses upstream support:** needs a derived lapse
  record, which ADR-009 §4 ("expiry never ... creates a record") does not allow. Rejected by B29.
- **O2 alternative, the named version and later ones only:** leaves an earlier recorded version
  usable under a protected hold. Rejected by B29.
- **O3 alternative, a declared bounded clock skew:** no skew owner exists yet (D-FUND06-2 is the
  kernel's). Rejected by B29.
- **O4 alternative, also bar `discovery_agent`:** a further narrowing of F1's text only the operator
  should choose. Rejected by B30.
- **F-030, keep accepting lone surrogates:** leaves the documented validator divergence on a value
  no JSON text can carry. Rejected.

## Revisit trigger

The operator's reassessment under D-FUND04-6; DISC01A's catalog identity (D-REPAIR01A-2); OPS01's
mount (D-REPAIR01A-1, D-FUND04-4); a durable policy registry (D-FUND04-2), which must keep commit
order for exception resolution and may load pre-rule delegations.
