PR-Identity: SEM04E

# SEM04E: one current semantic eligibility check, and the assertion handler over it

Adds `engine.semantic_eligibility`: one check that decides, inside the caller's transaction, whether a
C202 activation may be made or relied on now. It reads the whole chain behind the activation from each
record's owner and refuses at the first link that is wrong, changed or unknown. It adds no operation,
record, token or grant, and nothing constructs it in the shipped runtime.

**Repair round 1 (ADR-267) is written but untested.** The host's test pause was in force, so nothing below
under "Evidence" covers the current code. Do not merge before the owed runs pass.

## What to review

- `check.py`: the judgement, in a fixed order. `require_activatable`, `require_current` and `confirm` are
  the same judgement, asked again each time.
- `owners.py`: the landed registries, read by exact reference and judged again by their own rules.
- `ports.py`: the owners nobody has built yet. `UNCONNECTED` answers unknown, so everything is refused.
- `assertions.py`: the `assertion_effects` content handler. It now compares each assertion's own scope with the
  one its activation was approved for.
- ADR-267: scope, promoter, lock order and order in time, and the rows of ADR-265 §7 that were wrong.
- ADR-266: what an owner must state, and what an evaluation covers after ADR-261.
- ADR-265: the lock order, the decisions this ticket had to make, and a table of every member of every
  body the check reads.

## Points worth a second look

- **The check now takes the scope rows it owns `FOR UPDATE`,** in the kernel's order. With shared locks, two
  callers that checked and then accepted could deadlock. Callers of one scope therefore take turns.
- **An approved scope that names no source admits no assertion whose evidence names one.** The pinned journey
  names none. This reading is for the operator (D-SEM04E-5).
- **Some members are judged by nobody yet,** `polarity` and one epoch for several scopes among them
  (D-SEM04E-6).
- **The kernel returns a completed effect's receipt without asking the handler.** DATA02D must call this
  check itself on completed and recovered paths (D-SEM04E-3). A PostgreSQL test pins both halves.
- **The transaction isolates only the control rows.** The registries are in process. `confirm` judges
  everything again before the first write, but a change after it is not seen (D-SEM04E-2).
- **An approval that leaves a required claim open does not activate**, although its owner lets the program
  be compiled and measured. This and the other readings are for the operator (D-SEM04E-5).
- **A revised charter stops new activations and ends none already made.** A new reason in the evaluation
  owner refuses every activation until it is classified here (ADR-266 §3).
- **Nothing is eligible today.** No threshold policy is adopted, so every landed evaluation is
  `inconclusive` and is refused.

## Acceptance layers

- AC1 and AC3 fixture-verified: met. AC2 fixture-verified: met for this ticket's part; DATA02D's calls are
  D-SEM04E-3. AC-AUTH engineered: met.
- Staging, source, human and gate legs: met-engineered(D-SEM04E-5).
- Contributor only: no sole requirement is stamped.

## Evidence

Repair round 1: **no test, lint, PostgreSQL, fail-before or mutant run yet.** The files compile and import. The
run ledger lists what is owed. The results below are for the code before it (1ddbe284):

- Own suite and architecture tests, offline: 696 passed. Twelve neighbouring suites, offline: all passed.
- **PostgreSQL was not run on the final code**, because the host had too little free disk. The 11 tests
  passed on the commit before two small package edits. CI must confirm them.
- Fail-before: 48 of the 341 own tests fail on the package as it was before the verification run.
- Mutants: 302 of 303 killed on the final code. The survivor is equivalent (see the run ledger).
- `make lint` exit 0; validator clean against 2d422767. EVAL02B round 2 (ADR-262) has since been merged here.
- ci: pending (the coordinator records it at push).

## Deferrals

Opened D-SEM04E-1..5 and, in repair round 1, D-SEM04E-6. Notes on D-SEM00F-2, D-DATA02C-2, D-DATA02C-5, D-DATA00J0-1, D-DATA00J2-1,
D-SEM03B-7, D-EVAL02B-3, D-SEM02B-1, D-EVAL02A-1 and, from the verification run, D-SEM04E-1, D-SEM04E-2
and D-SEM04E-5. None closed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
