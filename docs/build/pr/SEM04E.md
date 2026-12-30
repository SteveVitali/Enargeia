PR-Identity: SEM04E

# SEM04E: one current semantic eligibility check, and the assertion handler over it

Adds `engine.semantic_eligibility`: one check that decides, inside the caller's transaction, whether a
C202 activation may be made or relied on now. It reads the whole chain behind the activation from each
record's owner and refuses at the first link that is wrong, changed or unknown. It adds no operation,
record, token or grant, and nothing constructs it in the shipped runtime.

## What to review

- `check.py`: the judgement, in a fixed order. `require_activatable`, `require_current` and `confirm` are
  the same judgement, asked again each time.
- `owners.py`: the landed registries, read by exact reference and judged again by their own rules.
- `ports.py`: the owners nobody has built yet. `UNCONNECTED` answers unknown, so everything is refused.
- `assertions.py`: the `assertion_effects` content handler.
- ADR-265: the lock order, the decisions this ticket had to make, and a table of every member of every
  body the check reads.

## Points worth a second look

- **The kernel returns a completed effect's receipt without asking the handler.** DATA02D must call this
  check itself on completed and recovered paths (D-SEM04E-3). A PostgreSQL test pins both halves.
- **The transaction isolates only the control rows.** The registries are in process. `confirm` judges
  everything again before the first write, but a change after it is not seen (D-SEM04E-2).
- **An approval that leaves a required claim open does not activate**, although its owner lets the program
  be compiled and measured. This and seven other readings are for the operator (D-SEM04E-5).
- **Nothing is eligible today.** No threshold policy is adopted, so every landed evaluation is
  `inconclusive` and is refused.

## Acceptance layers

Provisional until the evidence below is complete.

- AC1 and AC3 fixture-verified: met. AC2 fixture-verified: met for this ticket's part; DATA02D's calls are
  D-SEM04E-3. AC-AUTH engineered: met.
- Staging, source, human and gate legs: met-engineered(D-SEM04E-5).
- Contributor only: no sole requirement is stamped.

## Evidence

Verification on the final head is incomplete: the host was paused for disk space. The run ledger lists
what ran on which commit and what is still to run. This section is completed before the PR opens.

- Fail-before: the base has no such package, so it shows absence only.
- ci: pending (the coordinator records it at push).

## Deferrals

Opened D-SEM04E-1..5. Notes on D-SEM00F-2, D-DATA02C-2, D-DATA02C-5, D-DATA00J0-1, D-DATA00J2-1,
D-SEM03B-7, D-EVAL02B-3, D-SEM02B-1 and D-EVAL02A-1. None closed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
