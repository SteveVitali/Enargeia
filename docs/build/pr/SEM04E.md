PR-Identity: SEM04E

# SEM04E: one current semantic eligibility check, and the assertion handler over it

Adds `engine.semantic_eligibility`: one check that decides, inside the caller's transaction, whether a
C202 activation may be made or relied on now. It reads the whole chain behind the activation from each
record's owner and refuses at the first link that is wrong, changed or unknown. It adds no operation,
record, token or grant, and nothing constructs it in the shipped runtime.

Repair round 1 (ADR-267) closes the independent review and the audit of 08b62a04. Repair round 2 (ADR-268) closes
the re-review of 5a21c3d6. It also changes `engine/evaluation_runs` and the policy record store. Repair round 3
(ADR-269) closes the second re-review, of 7a5eee68.

## What to review

- `check.py`: the judgement, in a fixed order. `require_activatable`, `require_current` and `confirm` are
  the same judgement, asked again each time.
- `owners.py`: the landed registries, read by exact reference and judged again by their own rules.
- `ports.py`: the owners nobody has built yet. `UNCONNECTED` answers unknown, so everything is refused.
- `assertions.py`: the `assertion_effects` content handler. It now compares each assertion's own scope with the
  one its activation was approved for.
- ADR-269: an ended job is never admitted again; what the bound on a policy write covers.
- ADR-268: which locks may be held while a scope row is awaited, and how each guarantee of a run's admission holds.
- `engine/evaluation_runs/registry.py`: `admit_run`, `stage` and `settle` ask the kernel outside the registry's lock.
- `engine/use_policy/durable_records.py`: a policy write waits at most 5 s for each lock.
- ADR-267: scope, promoter, lock order and order in time, and the rows of ADR-265 §7 that were wrong.
- ADR-266: what an owner must state, and what an evaluation covers after ADR-261.
- ADR-265: the lock order, the decisions this ticket had to make, and a table of every member of every
  body the check reads.

## Points worth a second look

- **The check now takes the scope rows it owns `FOR UPDATE`,** in the kernel's order. With shared locks, two
  callers that checked and then accepted could deadlock. Callers of one scope therefore take turns.
- **The check could wait for ever for an evaluation run's admission or heartbeat, or for a policy write.** Each held
  its lock while it waited for a scope row that the check held. PostgreSQL cannot see that circle (ADR-268 §1).
- **A refused admission may leave a kernel job.** It is named and runs no step. Once that job has ended, the same
  command is refused `run_job_ended`.
- **A hold or revocation can be refused behind a long check.** It is then not in force, and nothing repeats it
  (ADR-269 §2).
- **An approved scope that names no source admits no assertion whose evidence names one.** The pinned journey's
  approval names none and its evidence names four, so an honest answer refuses it. This reading is for the
  operator (D-SEM04E-5).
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

**Repair round 2: not complete.** `make lint` exit 0. Offline suites passed: evaluation_runs with
semantic_eligibility 882, workbench evaluation_runs 67, method_comparison 383, canonical_commits 91, use_policy 428,
architecture 355. Guarded PostgreSQL: 27 passed, the two-caller tests with the evaluation kernel's scope included.
Fail-before for evaluation_runs: 17 failed, 13 of them wrong behaviour. **No result yet:** the policy store's
PostgreSQL files (the guard stopped the run on host swap, before the test of the 5 s bound), the rest of fail-before,
and the 29 mutants. The results below are round 1's, on 5a21c3d6.

**Repair round 3:** `make lint` exit 0. Offline, all passed: evaluation_runs 404, semantic_eligibility 508, workbench evaluation_runs 68, semantic_tasks 222, use_policy 428, architecture 355.
PostgreSQL in hosted CI on 4372178a (final engine code): all passed, the test of the 5 s bound included, except one new
test whose expectation was wrong (`dead_letter` for `quarantined`); it is corrected, with no engine change. The rest of
fail-before and the remaining mutants of all rounds are updated here in the PR when they finish.

- `make lint` exit 0. Own suite and architecture tests, offline: 845 passed. Neighbouring suites named in the run
  ledger: all passed.
- PostgreSQL, guarded: 17 passed. Two callers that check and then accept both finish; on the package before this
  round the same test deadlocks.
- Fail-before: 134 of the 490 own offline tests fail on the package before this round.
- Mutants: not complete: 13 of 76 ran, all killed. The coordinator runs the other 63; result: pending.
- Round 1 changed this package, its tests and records only. EVAL02B round 2 (ADR-262) is merged here.
- ci: pending (the coordinator records it at push).

## Deferrals

Opened: D-SEM04E-1 to -5 by the ticket, D-SEM04E-6 by repair round 1, D-SEM04E-7 and D-EVAL02A-10 by repair
round 2. Round 3 opened none. Notes on D-SEM00F-2, D-DATA02C-2, D-DATA02C-5, D-DATA00J0-1, D-DATA00J2-1,
D-SEM03B-7, D-EVAL02B-3, D-SEM02B-1, D-EVAL02A-1, D-EVAL02A-8 and, from later rounds, D-SEM04E-1 to
D-SEM04E-7. None closed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
