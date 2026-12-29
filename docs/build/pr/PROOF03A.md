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
