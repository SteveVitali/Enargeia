PR-Identity: DATA02D

# DATA02D: accept semantic proposals, with the exact envelope of each assertion

Adds `engine.semantic_acceptance`: the one act that accepts semantic proposals through the canonical transaction of DATA02A.
It judges the activation first on every path, compares the stored activation with it, writes the accepted assertion rows,
and returns each D201 `AcceptedAssertionEnvelope` read back from those rows. It is a library: no operation, route, worker, grant
or migration, and nothing in the shipped runtime constructs it.

**The act has worked on PostgreSQL.** In hosted CI on repair round 1, 104 of the 107 database cases passed, every case of the act itself
among them. The other three stopped in the test's own call and are corrected here. An earlier run had stopped all of them in setup.

**Repair round 1 (ADR-286)** answers the review and the audit. A permit counts only inside its own window, and for the retention policy
that its decisions name. A stored group is read whole or refused. Four database tests that could not pass are corrected, and the
guards of the rows, reads and the act now have offline tests.

**Repair round 2 (ADR-287)** answers the re-review's minors. A read also compares the stored content with its digest and with its allocation,
and a first step that swallowed a database error is refused. Values that the index holds are now read back in tests.

## What to review

- `engine/semantic_acceptance/act.py`: the order of the check, the kernel's acceptance, the rows and the confirmation.
- `engine/canonical_commits/acceptance.py`: `commit_change(first=)`, the one change to the transaction kernel.
- `engine/semantic_acceptance/activation_row.py`: body, reference, sidecar and head, member by member.
- `engine/semantic_acceptance/accepted_rows.py` and `projection.py`: what is stored, and what the index says it cannot hold.
- `engine/semantic_acceptance/envelopes.py`: every member from a stored row; both digests computed again.
- `engine/semantic_acceptance/use_gate.py`: when an earlier permit still counts.
- ADR-285, ADR-286 and ADR-287: tables of every member. Where they differ, the latest is right.
- `engine/semantic_acceptance/accepted_content.py`: when a stored group is whole.

## Points worth a second look

- **The stager names each accepted assertion, once and at random** (08 §4), and the act takes the name from its caller. A name in use is
  refused, also when another tenant holds it, because the table's key has no tenant. Settle that before a tenant can call the act
  (D-DATA02D-1).
- **Nobody produces the exact version of a retention policy today**, so a store use stays unknown in production (D-DATA02D-5).
- **Content with a fraction cannot be staged**, so a point with decimal coordinates cannot be accepted yet. A landed owner refuses it
  (D-DATA02D-7).
- **After a lost answer, a refusal of the same request does not say whether the first sending was accepted.** Its detail says so.
  `read_accepted` settles it when it finds the group; `None` proves nothing while the first COMMIT may still run.
- **A receipt is refused once its activation is no longer eligible**, although the change stands. D-SEM04E-3 asks for this.
- **Corrections and retractions are refused**, because nobody yet closes the assertion they replace (D-DATA02D-3).
- **The gate needs the original request.** An F1 binding does not state all its facts, and no production owner records it for
  a semantic writer (D-DATA02D-5).
- **An activation's class and the subject of its fingerprint are not checked.** No text states them (D-DATA02D-2).
- **`ContentHandler`'s two members are read-only in its protocol now.** Typing only.
- **The test harness can copy a database** (`PgCluster.database(copy_of=)`), so tests that commit share one installation.

## Acceptance layers

- AC1 engineered: implemented; its database cases passed in hosted CI on round 1. AC2 fixture-verified: the two bound uses are judged offline by
  the real gate; the cases inside the transaction passed in hosted CI on round 1. AC3: the ticket owns no operation.
- AC4 staging: met-engineered(D-DATA02D-6), only once CI passes the PostgreSQL files. AC5: met.
- Contributor only: no requirement is stamped. No composed pass is claimed: the two-scope trace is DATA02F's.

## Evidence

- `make lint` passed whole on this code (exit 0).
- Offline: this ticket's suite with canonical commits, canonical content, semantic eligibility and `tests/architecture`: 1283 passed.
  After round 1, normalization, native handles and the review checker: 1291 passed.
- Removal mutants without a database: 109 run, all killed.
- **PostgreSQL:** hosted CI 52946893670 on repair round 1: 104 of 107 cases passed, 3 failed in the test's own call (one argument given
  twice), corrected since. Round 2 changed engine code and added one case, so CI on this head decides. The 18 removal mutants that need
  PostgreSQL have not run: every guarded try was refused for memory (exit 75).
- ci: pending (coordinator records at push)

## Deferrals

Opened D-DATA02D-1 to -10. Closed none. D-SEM04E-3, D-SEM04E-4 and D-DATA02A-2 are PARTIAL. D-DATA02C-5 is OPEN again.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
