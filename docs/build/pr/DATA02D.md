PR-Identity: DATA02D

# DATA02D: accept semantic proposals, with the exact envelope of each assertion

Adds `engine.semantic_acceptance`: the one act that accepts semantic proposals through the canonical transaction of DATA02A.
It judges the activation first on every path, compares the stored activation with it, writes the accepted assertion rows,
and returns each D201 `AcceptedAssertionEnvelope` read back from those rows. It is a library: no operation, route, worker, grant
or migration, and nothing in the shipped runtime constructs it.

**The PostgreSQL tests of this PR had not run when it was written.** The host refused every try for memory. Hosted CI is their
first run, and most of the act is database work.

## What to review

- `engine/semantic_acceptance/act.py`: the order of the check, the kernel's acceptance, the rows and the confirmation.
- `engine/canonical_commits/acceptance.py`: `commit_change(first=)`, the one change to the transaction kernel.
- `engine/semantic_acceptance/activation_row.py`: body, reference, sidecar and head, member by member.
- `engine/semantic_acceptance/accepted_rows.py` and `projection.py`: what is stored, and what the index says it cannot hold.
- `engine/semantic_acceptance/envelopes.py`: every member from a stored row; both digests computed again.
- `engine/semantic_acceptance/use_gate.py`: when an earlier permit still counts.
- ADR-285: tables of every member, and an answer to each review lesson.

## Points worth a second look

- **The caller names each accepted assertion.** No design text states a rule (D-DATA02D-1). A name in use is refused, also when another
  tenant holds it, because the table's key has no tenant.
- **A receipt is refused once its activation is no longer eligible**, although the change stands. D-SEM04E-3 asks for this.
- **Corrections and retractions are refused**, because nobody yet closes the assertion they replace (D-DATA02D-3).
- **The gate needs the original request.** An F1 binding does not state all its facts, and no production owner records it for
  a semantic writer (D-DATA02D-5).
- **An activation's class and the subject of its fingerprint are not checked.** No text states them (D-DATA02D-2).
- **`ContentHandler`'s two members are read-only in its protocol now.** Typing only.
- **The test harness can copy a database** (`PgCluster.database(copy_of=)`), so tests that commit share one installation.

## Acceptance layers

- AC1 engineered: implemented, its database part unproven until CI. AC2 fixture-verified: the two bound uses are judged offline by
  the real gate; the cases inside the transaction wait for CI. AC3: the ticket owns no operation.
- AC4 staging: met-engineered(D-DATA02D-6), only once CI passes the PostgreSQL files. AC5: met.
- Contributor only: no requirement is stamped. No composed pass is claimed: the two-scope trace is DATA02F's.

## Evidence

- `make lint` passed whole. Offline on the final engine code: 869 passed, 1 skipped (Linux only); neighbouring suites 1639 passed.
- 26 removal mutants without a database, all killed.
- **PostgreSQL: not run** (exit 75 at every try). 80 cases of this ticket and its 35 mutants wait for hosted CI and a guarded
  run. The changed `commit_change` has not run on PostgreSQL either.
- ci: pending (coordinator records at push)

## Deferrals

Opened D-DATA02D-1 to -6. Closed none. D-SEM04E-3, D-SEM04E-4, D-DATA02A-2 and D-DATA02C-5 are PARTIAL.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
