PR-Identity: DATA00J1

# DATA00J1: the D203 semantic bodies as a checked fixture

Adds `engine.synthetic.semantic_artifacts`. `build_semantic_artifacts(contracts)` selects the 59 semantic bodies and the
22 imports of the pinned D203 execution journey, checks them, and returns a sealed result. DATA00J3 will execute the
journey from it. This PR adds no production path, operation, record or grant.

## What to review

- `findings.py`: what the committed journey contradicts. This matters most, because DATA00J3 meets it next.
- `checks.py`: the eighteen relations between the bodies.
- `owners.py` and `answers.py`: how five existing owners are asked for their static rules without a store.
- `imports.py`: the caller's review journey only locates a body; the committed C202 bytes decide.
- `execution_journey/`: the general parts of the landed native factory, moved. Its public names are unchanged.
- ADR-275 (the shared package) and ADR-276 (each member with its check, where expected values come from, the conflicts).

## Points worth a second look

- **The journey breaks its owners' rules in 17 places**, all pinned and none accepted. The promotion names two of the
  four reviews its program needs. The activation carries the effect key and fingerprint of another program's activation.
  Three source profiles have no review. The mapping cites its ontology under the wrong kind. The manifest misnames or
  leaves out dependencies. `semantic_eligibility` refuses the committed activation, so DATA00J3 cannot activate it
  until the operator decides (D-DATA00J1-3).
- **Twelve references or names have no body here.** They are pinned, not invented. Four of them are held by the native
  factory, and a test compares them.
- **17 members rest on the file's hash alone**, because no other body or owner says what they must be. ADR-276 lists them.
- **An owner's first refusal does not hide the next.** The manifest leg repairs one member in a private copy and asks again.
- **The recorded evaluation is judged by relations only.** The evaluation owners offer no static rule for one.

## Acceptance layers

- AC1 and AC2 fixture-verified: met, except that most removal mutants have not run.
- AC3: met-engineered(D-DATA00J1-1). The act is DATA00J3's, then PROOF04's.
- AC4: closeout records here; CI at push.
- No requirement is owned or stamped.

## Evidence

All through the shared runner, offline (`-m "not pg"`). This ticket has no PostgreSQL test.

- Own suite with `review_journey/test_closure.py` (the ADR-016 guard): 757 passed, on eb22c64b.
- `tests/engine/schemas`, `codec` and `semantic_programs`: 978 passed, 3 deselected, on 3c648577 plus the manifest check
  that eb22c64b holds. `tests/architecture`: 355 passed, same state.
- `tests/engine/synthetic` whole: 1380 passed and 1 failed, on that same state. The failure was the ADR-016 guard; it
  passes on eb22c64b. **The whole suite has not run again since.**
- `make lint`: exit 0 on eb22c64b, frontend and review checker included. After fd69c6b8 the Python half and
  `check_review.py` inventory, map and live were run again: pass.
- Every member of all 59 bodies changed one at a time (a one-off probe, 1147 changes): none is silent. Before the last
  fix, 36 were.
- **Removal mutants: 11 of 67 conditions of `checks.py` removed, 11 killed. The other 56, the 26 table entries and 84
  edits of the other modules have not run**: the runner refused for swap, then the host's tests were paused.
- Fail-before: not run yet.
- ci: pending (the coordinator records it at push).

- ci: pending (the coordinator records it at push).

## Deferrals

Opened D-DATA00J1-1 (the act), D-DATA00J1-2 (confirm the readings) and D-DATA00J1-3 (the journey's conflicts). Closed none.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
