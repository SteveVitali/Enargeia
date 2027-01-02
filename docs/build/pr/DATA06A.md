PR-Identity: DATA06A

# DATA06A: sealed segments, a second and verified copy of accepted records

A new library, `engine.canonical_segments`: what one scope accepted in one range of commits, in six immutable Parquet files with an exact key index and an exact reverse index, sealed as a whole in one transaction and read at one cut.

Requirements: none of its own; consumer of REQ-P2-RES-0015.

**No test of this PR had run when it was written**, offline or with a database, and none of its mutants. Hosted CI is their first run.

**The accepted rows stay the one authority.** Nothing in production imports the library, no object store is connected, and it has no route, job kind, migration or grant.

**New locked dependency: PyArrow 27.0.0** (Apache-2.0, needs nothing else). 62.7 MB to download on Linux for each CI part, 130 MB installed on macOS. One module uses it, and it is loaded by the first file only.

## What to review

- `engine/canonical_segments/layouts.py`, `content.py`, `files.py`: columns and field IDs, what a digest covers, what a file is refused for (ADR-332, ADR-333).
- `accepted.py`: one tenant, one exact retention policy, whole groups (ADR-334).
- `staging.py`, `validation.py`, `sealing.py`: the recorded plan, the proof, the seal (ADR-335, ADR-336).
- `sets.py`, `lookup.py`: what makes a scope's sets unavailable; absence by an exact sorted index (ADR-338).
- `current.py`: what is asked now, and the order of locks.
- ADR-337 (the store's port and orphans), ADR-339 (the answers to earlier reviews).

## Points worth a second look

- **Members are added at a commit that was accepted before.** TX-A is unchanged but for three reserved artifact kinds.
- **The reverse index has the parent's scope after its key**, not before, as 08 §6 words it: a scope that nobody stated is the child's own.
- **A set is not everything that a scope has accepted** (`UNHELD`, D-DATA06A-1).
- **The sealing code is the validator.** `validation_receipt_id` names its own record.
- **The store is read inside the sealing transaction**, which holds the scope's segment lock then, and the locks that accepting writers need only at its end.
- **A reader does not judge the use of a record.** Its caller does.
- **A lookup opens the key index of every set that covers the cut**; above 200,000 keys a scope can get no further set (D-DATA06A-3).
- **Nothing is deleted**: files of given-up attempts hold accepted records until DATA06B disposes of them (D-DATA06A-5).

## Acceptance layers

AC1 engineered: met. AC2 fixture-verified: met-engineered(D-DATA06A-6). AC3 fixture-verified: met-engineered(D-DATA06A-7). AC4 staging: met-engineered(D-DATA06A-4, D-DATA06A-6). AC5: met.

## Evidence

- `make lint` whole: exit 0.
- Every statement and insert was read against the DDL with its CHECKs and foreign keys.
- Not run: the offline and database suites that `docs/build/runs/DATA06A.md` lists, and all 97 offline and 20 `pg` removal mutants in `docs/build/reports/DATA06A-proof/mutants.py`.
- Validator (CI-pinned) against fbd0dccc: 0 violations in tree mode and in range mode.
- Tests added: about 10 s offline and 40 to 70 s with a database, estimated.

## Deferrals

Opened D-DATA06A-1 to -7. Notes on D-DATA03B-1, -2 and -9, D-DATA03A-2, D-DATA02A-3 and -4, D-OPS03-3, D-DATA00F1-4 and D-RES04A-1. None closed.

## Repair round 1 (ADR-340)

An independent review and an audit, both by reading, found one major defect and thirteen or fourteen smaller ones each. All were confirmed; each is fixed, owed by name or answered in ADR-340. Where this section and the text above differ, this one holds.

- **The caller's uses name every resource and field policy of the records**, at the plan, before each file and at the seal; otherwise nothing is stored. The rule moved down from the release owner to `engine/canonical_commits/use_parts.py`.
- **A plan proves the whole set before a byte is stored**, and one commit is never too large only because of the bounds on a range.
- **Only other octets count as a fault of the store**; a plan that was never sealed can be set aside by a recorded decision.
- **Each store call has a time limit**, and the caller is asked again before each file. One `put` is the window that is left.
- **Another tenant is told the same with and without a set**; one unavailable object closes its set.
- **The keys before a set come from the accepted rows**, so an erased or damaged older file stops no later seal.
- **Found beside this ticket, and not changed**: TX-A accepts content whose resources the participant's `store` use does not name (D-DATA06A-8).

Opened D-DATA06A-8 to -10. For the operator: D-DATA06A-2 (4), the module, and (8), the digest profile. Mutants now: 139 offline and 36 `pg`, 0 without their guard. `make lint` whole: exit 0. No test and no mutant had run when this was written.

## Repair round 2 (ADR-341)

The re-review found the major defect closed, and four small ones from the repair. **A plan now holds no lock but that of the scope's sets while it works**, and asks again before it is recorded, as the seal does. Who plans, stages and seals in steps can say that other octets were found. No more plans are recorded than can be listed. To be exact about round 1: a plan proves what the rows show; that the stored files are those, and that their indexes lead to the records, is proved by the seal. Mutants now: 139 offline and 40 `pg`, 0 without their guard. `make lint` whole: exit 0. No test of this round had run when this was written.

## Hosted CI (replaces what the evidence above calls not run)

- **Hosted CI 53263037126 passed on 6741355d (repair rounds 1 and 2): 19,103 passed and 3 skipped in Python and PostgreSQL, checker 356, Chromium 213, validator clean in both modes.**
- Before it: 53257271965 on f77729bd, the first run ever, failed on one test (a docstring named the format of the codec; 19,006 passed in Python and PostgreSQL, Chromium 213); 53261323883 on c48995ae was replaced before it ended and had shown one failure (the list of names that the segments may take from semantic acceptance); 53262720097 on 2b508c59 was replaced by its correction.
- Not run anywhere, because the host refuses local runs for lack of memory: the 139 offline and 40 `pg` removal mutants, and the probes of the reviewer and the auditor.
- CI on the closing head is a condition of leaving draft.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
