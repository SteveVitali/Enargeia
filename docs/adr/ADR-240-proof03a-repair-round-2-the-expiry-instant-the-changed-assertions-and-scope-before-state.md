# ADR-240: PROOF03A repair round 2: the expiry instant, the changed assertions, and scope before state

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** PROOF03A (145), repair round 2, branch `proof03a-fix2` from b0e0bdaa
- **Requirement ids:** none (contributor only)
- **Spec:** the PROOF03A packet: O207 MP-RUN, MP-READ and MP-AUTHOR; O208 BR-PROOF `phase_preconditions`
  and `phase_selection`; D-OPS03-10 (a tenantless grant is 403 `platform_scope_required`)
- **Extends:** ADR-239 (§4 is corrected here, §5 sharpened, the guard's refusal order set; the rest stands),
  ADR-238, ADR-104

## Context

The focused re-review of PR #90 at b0e0bdaa (READY WITH MINORS) found two minors and five nits:
- **MINOR-1:** no test pins the expiry instant; mutant R04 (`expires < now`, so the equal instant counts as
  live) survived;
- **MINOR-2 (and N3):** ADR-239 §4 names one changed existing assertion, but there are three;
- **N1:** `ReadInvocation` and `Invocation` are plain dataclasses, not identity-sealed;
- **N2:** `submit` reads `provider.complete_readiness` twice;
- **N4:** the two `denied` phase cases refuse inside `admit`, through the role-chain fixture;
- **N5:** a tenantless grant on an unbound, claimed run is 409 `milestone_protocol_required` before 403
  `platform_scope_required`.

## Decision

1. **The expiry instant (MINOR-1).** No behaviour changes. A study whose `expires_at` equals the instant it is
   judged at is expired, at authoring and at a read (`study_expired`, `_study_states`) and at a run
   (`protocol_expired`, `runnable_protocol`): both say "not after `now`". Two tests pin it:
   - `test_a_study_expiring_exactly_at_the_authoring_instant_is_expired` (equal: `study_expired`, a draft;
     one second later: live, proposed);
   - `test_a_study_expiring_exactly_at_the_read_or_run_instant_is_expired` (one second before: live for the
     read and the run; equal: the read names `study_expired`, the run is 409 `protocol_expired`).

   R04 is killed by both, and the same mutation of `runnable_protocol` by the second.
2. **The changed assertions (MINOR-2, N3), correcting ADR-239 §4.** Repair round 1 changed three existing
   assertions, not one. Each keeps its intent:
   - `test_a_protocol_is_authored_and_read_exactly`: a proposed head's read omissions gain
     `role_chain_unavailable` before `MILESTONE_DUTIES`, because the read now passes through the guard;
   - `test_ordinary_operations_keep_only_their_own_gates`: it now passes a non-milestone task kind and no role.
     Its old inputs (a milestone role with no protocol) were the MAJOR-1 defect, which
     `test_omitting_the_stored_protocol_never_demotes_a_milestone_role` now refuses;
   - the phase tests in `test_milestone_phases.py`: their reads are minted by `CommandRegistry.read_invocation`
     (`_read`), not hand-built, because the guard accepts a `read` only on a `ReadInvocation`. The trusted-phase
     test keeps its five earlier cases and adds two.

   ADR-239 is not edited; the run ledger carries a dated note with the same list.
3. **Readiness is read once (N2, fixed).** `submit` reads `provider.complete_readiness` once. Phase selection
   checks that object, and `Invocation.complete_readiness` carries the same one, so a provider that would answer
   differently on a second read cannot hand the handler another object
   (`test_the_readiness_owner_is_read_once_so_a_swap_cannot_reach_the_handler`). This makes ADR-239 §5's "the
   very object it checked" literal.
4. **Scope before state (N5, fixed).** When the act is milestone-bound or claimed (a stored protocol, a complete
   claim, a stored task kind that selects a role or a submitted role) and its phase is not
   `ordinary_constituent`, `MilestonePhases.admit` refuses a tenantless grant 403 `platform_scope_required`
   before it judges or names any milestone state. A tenantless caller therefore never learns whether a record
   lacks its protocol association (409 `milestone_protocol_required`) or is not a complete claim (409
   `complete_readiness_unproven`). An ordinary record (no association, no role kind, no submitted role) and an
   ordinary constituent are unchanged: their owner's own gates decide
   (`test_a_tenantless_grant_is_refused_before_any_milestone_state_is_named`).
5. **`ReadInvocation` stays unsealed (N1).** Neither `ReadInvocation` nor `Invocation` is identity-sealed. A
   forged one gains nothing the guard trusts:
   - its phase is checked against the operation's fixed BR-PROOF branches (`proof_phases`). Every GET's only
     branch is `read`, and the guard needs `type(invocation) is ReadInvocation` exactly when the phase is
     `read`. So a forged read can neither choose a phase nor demote one: `ReadInvocation(sem_c07_4, "run")` and
     `Invocation(sem_c07_2, "read")` are both 503 `milestone_phase_untrusted`;
   - its principal, tenant and `now` are the caller's own. Only in-process code that already holds the owner can
     build one, and that code can call the library with any principal anyway. The trust boundary is the HTTP
     shared protocol, where only the authenticator mints a `SecurityContext`, not the dataclass.

   Sealing only the read would make the two invocation types differ for no gain, and sealing `Invocation`
   changes ADR-104's shared protocol for every owner. So the rule stays a convention: a consumer passes the
   `ReadInvocation` that `CommandRegistry.read_invocation` minted, and never builds one (dated note on
   D-PROOF03A-3 (a) for EVAL02A and SEM03B).
6. **The `denied` cases stay a seam outcome (N4).** A real operation owner refuses a denied act in its own
   guard, before it calls `admit`. No such owner exists yet (D-PROOF03A-3 (a)), so the fixture role chain
   refuses inside `admit` as that guard would, and the guard passes the refusal through. The run ledger's AC2
   note already discloses this. Each consumer's own run of the eleven `phase_cases` is D-PROOF03A-3's
   acceptance.

## Consequences

- The expiry instant is pinned at authoring, read and run.
- The record of changed assertions is complete.
- The handler's readiness object is the checked one.
- A tenantless grant learns nothing about a claimed record's milestone state.
- `ReadInvocation` trust stays structural.

## Alternatives considered

- *Identity-seal both invocation types:* rejected for now (§5). Reopen it if any consumer builds an invocation
  outside the shared protocol.
- *Leave the refusal order:* rejected, because the fix is two lines and keeps scope before state, as the bound
  path already did.

## Revisit trigger

Reopen this decision when EVAL02A, SEM03B or another consumer calls `MilestonePhases.admit`, or when the
operator answers D-PROOF03A-4.
