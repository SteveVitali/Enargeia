PR-Identity: DATA00J1

# DATA00J1: the D203 semantic bodies as a checked fixture

Adds `engine.synthetic.semantic_artifacts`. `build_semantic_artifacts(contracts)` selects the 59 semantic bodies and the
22 imports of the pinned D203 execution journey, checks them, and returns a sealed result. DATA00J3 will execute the
journey from it. This PR adds no production path, operation, record or grant.

## What to review

- `findings.py`: what the committed journey contradicts. This matters most, because DATA00J3 meets it next.
- `checks.py`: the nineteen relations between the bodies.
- `owners.py` and `answers.py`: how five existing owners are asked for their static rules without a store.
- `imports.py`: the caller's review journey only locates a body; the committed C202 bytes decide.
- `execution_journey/`: the general parts of the landed native factory, moved. Its public names are unchanged.
- ADR-275 (the shared package), ADR-276 (each member with its check, where expected values come from), ADR-277 (repair
  round 1: the full conflict list, what truly holds each member, the private seal) and ADR-278 (repair round 2, records only:
  the design text on both sides of the conflicts).

## Points worth a second look

- **The committed journey contradicts its owners or itself in 22 places**, all pinned and none accepted. Two faults
  explain most of them: a list made for one join where the program has three, and a value copied from the C202 journey.
  `semantic_eligibility` refuses the committed activation, so DATA00J3 cannot activate it until the operator decides.
  The DEFERRALS note of 2026-12-31T04:19:20Z on D-DATA00J1-3 is the one to read: 12 groups, each with the fact, the design on both
  sides, the choices and what each changes.
- **Group 12 is a question, not a pin.** The footprint's `BIN` is in two key namespaces, one for each of two joins. As I read
  the execution kernel, it can be given only one for a cell, and then refuses one of the joins.
- **Two groups are in the C202 journey too:** the ontology cited under the wrong kind and a join on an unreviewed profile.
  The design supports the owner's rule in the first and correcting the journey in the second.
- **25 names have no body here.** They are pinned, not invented. The native factory holds four of them; 16 are the places
  the descriptors give.
- **A right correction passes.** The tests repair every conflict these bodies allow, alone and together, and nothing objects.
- **18 members rest on the file's hash alone (one of them only in part, ADR-278), 5 on a pin of the same text, 45 on a
  value typed into a check, 113 on agreement among the bodies.** ADR-277 §4 and `member_coverage.py` say which.
- **An owner's first refusal does not hide the next**, and no refusal leaves the factory as an exception.
- **The recorded evaluation is judged by relations only.** The evaluation owners offer no static rule for one.

## Acceptance layers

- AC1 and AC2 fixture-verified: met.
- AC3: met-engineered(D-DATA00J1-1). The act is DATA00J3's, then PROOF04's.
- AC4: closeout records here; CI at push.
- No requirement is owned or stamped.

## Evidence

Offline through the shared runner (`-m "not pg"`), on 0f1ba691. This ticket has no PostgreSQL test.

- `tests/engine/synthetic` whole and `tests/architecture`: 1,828 passed.
- `tests/engine/schemas`, `codec`, `semantic_programs` and 13 more files that scan or list `engine/`: 1,161 passed.
- 222 removal mutants, the reviewer's 16 among them: all killed. 16 survived the first pass and now have tests.
- Fail-before on 7af82192: 21 of 23 probed behaviours fail there, none here.
- Every member changed one at a time (1,435 changes over 297 members): 32 members have a value nothing notices.
  `ORACLE_ONLY` lists them.
- ruff, mypy and the review checker pass. The PostgreSQL, frontend and full suites run in hosted CI only.
- Hosted CI on the first head, 7af82192 (run 52841927630): 1 failed, 15,730 passed, 3 skipped. A constant had a name the
  egress guard refuses; it is renamed, and the guard is unchanged.
- The focused re-review of round 1 ran its own probes and 18 mutants and found no fault in the code or tests; it asked for
  changes in the records only. Round 2 changes files under `docs/` only, so no test ran again.
- ci: pass 52893939442 on bda85bae, the final code: Python 15,816 passed and 3 skipped, checker 356, Chromium 165, validator clean
  in both modes. Only records changed after it; the PR leaves draft once CI has passed on the head with the ready records.

## Deferrals

Opened D-DATA00J1-1 (the act), D-DATA00J1-2 (confirm the readings) and D-DATA00J1-3 (the journey's conflicts). Closed none. Repair round 1 opened
none. Round 2 opened none and restated D-DATA00J1-3 in 12 groups.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
