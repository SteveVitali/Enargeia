PR-Identity: PROOF03A

# PROOF03A — Milestone protocol authoring and role-bound prospective guards

This PR implements docs/tickets/145_PROOF03A__milestone-protocol-authoring-and-role-bound-prospective-guards.md
(chain row 145), including the 2026-12-29T09:52:39Z dispatch note. The decision record is ADR-238.

## Requirements

None. The ticket is "Contributor only; no additional sole requirement ownership", and the packet's
`requirements.json` and `requirements-owner.json` are empty. No ID is stamped as delivered, and no ID is owed by
this ticket.

## Acceptance layers

- **AC1 engineered** at the library and direct HTTP. No panel (F-054), so it is met-engineered(D-PROOF03A-1).
- **AC2 fixture-verified.** All 11 O208 `phase_cases` pass through trusted phase selection and the guard. The
  MP-AUTHOR positives and negatives and the author→read roundtrip pass. 11/11 removal mutants are killed.
- **AC3** is met-engineered(D-PROOF03A-1). **AC4** is met-engineered(D-PROOF03A-2).

Nothing is defaulted:
- a null threshold, a study that is not proposed, or an outside reference without a connected owner keeps a named
  draft;
- every dependent milestone branch is a typed 503 until PROOF03D (role chain) and PROOF03B (complete readiness)
  land;
- ordinary operations keep their own gates.

No runtime grant ships (F-018).

## What changes

- `engine.evaluation_design`:
  - the closed effective O207 + O208 `MilestoneProtocolV1` decoder (`milestone_documents`);
  - the role table and MP-AUTHOR body rules (`milestone_rules`);
  - registry authoring under its O207 ref, with a whole-body engine-cjson digest;
  - the exact resolver, the head pending list and the run's role inputs (`milestone_inputs`);
  - the optional `CitedReferences` seam.
- `engine.workbench.evaluation_design`:
  - the owner installs the kind with `with_kind`, under the trusted `author` phase only;
  - the read names the pending items, the later duties and each next operation, as an `unsupported` action with
    its catalog owner;
  - `MilestonePhases`, the BR-PROOF guard (`RoleChain` and `CompleteReadiness` seams).
- `engine.workbench.commands.proof_phases`: the one BR-PROOF phase table, now public.
- ADR-238; D-PROOF03A-1…5; notes on D-ADMIN01B-4, D-EVAL01A-1/-2, D-EVAL01B-4, D-SEM01B-8, D-SEM03A-5, D-OPS02-1
  and D-OPS03-10; AGENTS and architecture notes.

## Verification

- `make lint` 0.
- Offline new suites 57 passed. Neighbours: workbench 1537, architecture + evaluation design 761, and the final
  combined run (evaluation design, workbench, architecture, use_policy, execution, scheduling) 2908 passed.
- Fail-before: a collection error on the base.
- No PostgreSQL test added or run.
- CI: pending (coordinator records at push).

## Repair round 1 (ADR-239)

This round fixes the review's MAJOR-1 and MINOR-1..6 and the audit's M1–M4 and LOW findings.

- **No demotion.** With no stored protocol association, a run or lock with a milestone task kind or a submitted
  `milestone_role` is 409 `milestone_protocol_required`, and such a read names it.
- **Current state.**
  - Each role's cited study *version* is judged: superseded, expired or draft.
  - A role with no threshold row is `criteria_unadopted`.
  - The pending list and the role inputs are recomputed at every read and run. `CitedReferences` and
    `EvidenceAccess` are asked again: a revoked answer is named or blocking, and an unknown one at a run is 503.
- **Trusted read phase.** `CommandRegistry.read_invocation` mints a GET's BR-PROOF phase. Every `AuthoredReader`
  receives the `ReadInvocation`, and the milestone authoring read goes through the guard.
- **One readiness owner:** the provider's, handed over on `Invocation.complete_readiness`. A superseded or unknown
  protocol is refused before it is asked.
- **One library entry:** the library records a milestone protocol only under `e201_authoring_create`.
- **The whole fixture.** The O208 fixture protocol (21 thresholds, 17 dependencies) is authored through the
  registry.

**AC2, reworded.**
- *The guard's own outcomes:* phase selection and trust, present-input integrity, the typed 503s and the routing.
- *Outcomes from fixture seams:* the descriptive lock's inconclusive state (`FixtureRoleChain`), the rejected
  complete claim (`IncompleteReadiness`) and the two `denied` cases. Those two now run through `admit`, where the
  fixture role chain refuses as the owner's existing guard would.

**Verification.**
- `make lint` exit 0.
- Offline evaluation_design + workbench + architecture: 2316 passed.
- Fail-before on 7c96642b: every new or changed test fails.
- Mutants: 44 of 47 killed. M15 and M25 are equivalent (as in the review), and one ill-formed mutant is
  equivalent.
- No PostgreSQL test was run.
- CI: pending (coordinator records at push).

## Repair round 2 (ADR-240)

- **The expiry instant.** A study whose `expires_at` equals the instant it is judged at is expired: at authoring and
  at a read (`study_expired`) and at a run (`protocol_expired`). New tests pin all three (no behaviour change).
- **The changed assertions.** Repair round 1 changed three existing assertions, not the one ADR-239 §4 names. A
  dated run-ledger note and ADR-240 §2 list all three; each keeps its intent.
- **Readiness read once.** `submit` reads `provider.complete_readiness` once, so the handler gets the very object
  phase selection checked.
- **Scope before state.** A tenantless grant on a bound or claimed record is 403 `platform_scope_required` before
  the guard names a missing association or an unproven complete claim. Ordinary records are unchanged.
- **Kept, with reasons in ADR-240:** `ReadInvocation` stays unsealed (a forged one can neither choose nor demote a
  phase; consumers use `read_invocation`), and the `denied` phase cases stay a disclosed seam outcome.

**Verification.**
- `make lint` exit 0.
- Offline evaluation_design + workbench + architecture: 2321 passed.
- Fail-before on b0e0bdaa: the readiness and scope tests fail; the expiry tests fail with R04 applied.
- Mutants: the re-reviewer's 22 and 3 own, 25 of 25 killed.
- No PostgreSQL test was run.
- CI: pending (coordinator records at push).
