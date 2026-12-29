# ADR-224: OPS04 repair round 3: secret tokens, lineage-bound failing tests, head-bounded appointment history and one-section incident advance

- **Status:** Proposed
- **Date:** 2026-12-29
- **Ticket:** OPS04 (141), repair branch `ops04-fix3` from d934b9e8 (PR #86)
- **Requirement ids:** REQ-POL-0010, REQ-JOB-0002, REQ-OPS-0002 (layers unchanged: fixture/engineered only)
- **Spec:** ticket 141 AC1-AC2, AC4; G4 `/repair_steps`; G5 §6; B71; ADR-219 to ADR-223; the second focused
  re-review of d934b9e8 (READY WITH MINORS: 5 MINOR, survivors S2 and S10)

## Context

The second re-review found secret detection still a substring deny-list (JSON-quoted pairs, option forms, Oracle
connect strings and `*_PW`/`CREDS` names passed, while `SESSION_TIMEOUT`, `OAUTH_ISSUER_URL`, `BYPASS_CACHE` and
`AUTHOR` were refused), that on a new artifact a failing test could be renamed or left out, that an
`appointment_history` entry could cover epochs past the journal head and so judge rows other processes wrote later,
two unpinned behaviours (S2, S10) and an `OperationalBook.advance` that read its clock and its evidence in separate
critical sections. ADR-219 to ADR-223 are pushed and immutable; this ADR records the corrections.

## Decision

1. **Secret names by exact token** (`engine.release.compatibility`; replaces ADR-223 §2's name rule). A name or pair
   key is split into tokens (`name_tokens`: at every non-ASCII-alphanumeric character, at case boundaries and between
   letters and digits, lower-cased) and is secret-like when a token is in the exact list `SECRET_TOKENS` (whole-token
   match only, never a substring). Values add: quoted pair keys (`{"password": "x"}`, `{'pwd':'x'}`); long options
   with a value (`--password x`; `--password=x` is a pair) as `flag`; `-p x`/`-px` only where the entry's name or a
   word of the value has a `PASSWORD_CONTEXT` token (`mysql -p x` caught, `psql -p 5432` not); Oracle
   `user/password@host` as `oracle_credential` (an image `name@sha256:` digest is not one); HTTP `Bearer`/`Basic`
   credentials as `key_shape`. The module docstring states the rules exactly; every example of both re-reviews is a
   row of one table (`test_configuration_secrets.py`), positives and negatives together.
2. **Failing tests bind their lineage by ID** (`engine.release.repair`). A regression names its proposal's test
   manifest (`manifest=`, the test IDs; `regression_manifest_digest`, SHA-256 of the codec bytes of the sorted IDs,
   must be the proposal's `test_manifest_digest`): every manifest test runs (`test_not_run`) and nothing outside it
   counts (`test_outside_manifest`); `test_manifest_required`, `test_manifest_invalid`, `test_manifest_mismatch`. A
   failing test ID binds every later regression of the same lineage, whatever the artifact: the repair it failed in
   and every proposal of the ledger with the same `base_release_digest`, plus (as before) every proposal of the
   artifact it failed on. It must be in the manifest and run (`failing_result_dropped`), so a renamed or split test
   never satisfies it. **Correction to ADR-223 §3:** "A pass needs a different artifact digest" is incomplete; a pass
   needs that same test ID, in the proposal's manifest, run passing against another artifact digest, and the ID stays
   binding on every later artifact of the lineage. The lineage key and the manifest digest's preimage are readings
   (G4 names `test_manifest_digest` but not its preimage), routed in D-OPS04-12 (f).
3. **Appointment history bounded by its head** (`engine.use_policy`). `load` reads the journal head before replay and
   refuses (`ValueError`) a history whose last epoch lies beyond it. The history covers exactly the epochs up to that
   head; a row past it (another process's later write) is never judged by it: `refresh` refuses it with
   `ReplayRefused(..., reason "appointment_history_not_covering")`, so `snapshot` is `None` and `require_fresh` raises
   `StaleRegistry`, until a new `load` gives a history covering it. Without a history every row is judged by the
   current appointments, as before.
4. **Pinned behaviours.** Tests kill S2 (the first covering history entry judges a row, not the last) and S10 (a lost
   commit outcome is the exact cause `unavailable_cause` reports and `StaleRegistry` chains).
5. **One critical section for an incident step** (`engine.release.operational`). `advance` takes the state check, the
   clock reading, the canary and review lookup and the transition under one lock, so a resolution is never stamped
   before evidence it relies on (the `incident_changed` re-check is gone: nothing can change in between).

Changed existing assertions (intent kept): `OAUTH_CLIENT` (a client ID) and the bare name `SESSION` are no longer
secret names (`OAUTH_CLIENT_SECRET` is added as the positive); regressions in the release tests name their manifest
(the support's `step` defaults to `MANIFEST`, and the two-test cases propose `TESTS2` and pass `MANIFEST2`); the
fixtures' `TESTS` is now `regression_manifest_digest(("t1",))` instead of an arbitrary digest.

## Consequences

Ordinary bounds and endpoints with `session`, `bypass`, `author` or `oauth` in their names verify. A secret under a
name the token list does not hold (say `DB_SECRETZ`) and not caught by value passes: the rule is still a deny-list,
now exact and stated. A repair can no longer drop a failing test by renaming it, splitting it or opening a new repair
of the same base. A registry loaded with a history no longer follows other processes' writes until it is loaded again.

## Alternatives considered

An allowlist of non-secret configuration keys (rejected again: no owner of that list exists, and an exact token rule
removes the reported false refusals). Lineage by `task_id` (rejected: nullable). Judging rows past the history's head
by the current appointments (rejected: the round-3 brief requires failing closed, and the history says nothing there).

## Revisit trigger

An owner for a configuration-key allowlist, an operator reading of D-OPS04-12 (f), or an appointment fact kind in the
journal (D-OPS04-14).
