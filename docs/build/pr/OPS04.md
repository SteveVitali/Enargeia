PR-Identity: OPS04

# OPS04 — Runtime qualification, bounded repair/release and compatibility

Implements docs/tickets/141_OPS04__runtime-qualification-bounded-repair-release-and-compatibility.md (chain row 141), with its
dispatch note and operator decision B71. First run (ops04-work): the B71 policy-registry schema (ADR-219). Continuation 1
(ops04-cont1 from a3cfe6f9): AC1-AC5 and AC-UI (ADR-220, ADR-221).

Requirements stamped:
- **REQ-POL-0010** `met-engineered(D-FUND04-2, D-OPS04-9)`: the durable registry journal (B71) and the release/public-artifact
  controls at the fixture layer; grants and runtime connection deferred.
- **REQ-JOB-0002** `met-engineered(D-OPS04-3, D-OPS04-6)`: the G4 bounded repair ledger and release guard at the fixture layer;
  real signers, appointments and a staged rehearsal deferred.
- **REQ-OPS-0002** `met-engineered(D-OPS04-2, D-OPS04-4, D-OPS04-5, D-OPS04-7, D-OPS04-8)`: the compatibility matrix,
  operational records and ARCH-C17/C18 over direct HTTP; staging, live, human, public and mounted legs deferred.

Only the engineered and fixture layers are reached. Nothing deploys, publishes, grants or contacts a source.

## What changes

- B71 (first run, ADR-219): `engine.database.policy_registry` (setup step 6), the append-only journal with its own row
  security; every `PolicyRegistry` write is one `RegistryFact`; `PolicyRegistry.load`/`refresh()`. Core schemas unchanged.
- `engine.release` (new layer `release -> control, codec`; ADR-220):
  - `compatibility`: the sole matrix over candidates, lock, installed distributions, observed database and roles (verified,
    candidate_only, mismatch, unknown); exact evidence class; PostgreSQL the only canonical plane.
  - `records`, `guard`, `repair`: closed G4 records and digest; `check_release` before and after deploy (digest, time,
    independence, impact, base and artifact swap); the nine-step `RepairLedger` with rollback or forward-repair recovery.
  - `operational`: migration, release, runbook, canary, restore and incident records that keep their class.
  - `licenses`: separate software, data and fixture inventory; public artifacts refused without G7 activation and an exact
    authorization by a non-deployer (none ships).
- `engine.workbench.qualification` (ADR-221): the ARCH-C17/C18 owner (`arch_c17_1..4`, `arch_c18_1..6`) over `with_handler`
  and `serve_owned`; `Runtime.qualification` is `None` in the shipped runtime (typed 503). No panel (F-054).

## Deferrals

- First run: D-OPS03-9 → DONE (fixture layer); D-FUND04-2 PARTIAL note; notes on D-DISC01A-4, D-AMEND01-2, D-OPS02-1.
- Continuation: D-OPS04-1 → DONE (fixture layer). Opened D-OPS04-2…D-OPS04-9 (compatibility staging, release authority,
  operational observations, public release, repair people, diagnostic assembly, mounted panel, runtime connection). Notes only
  (status unchanged) on D-SEC01-1, D-ADMIN02-10, D-FUND06-1, D-OPS02-1 and every row with an OPS04 trigger.

## Changed existing assertions (intent kept; ADR-219)

`test_a_second_registry_never_forks_a_stored_history`, `test_concurrent_writers_take_distinct_commit_points` (first run). The
continuation changed no existing assertion.

## Repair round 1 (ops04-fix1, ADR-222)

Fixes the review's 5 MAJOR and 11 MINOR and the audit's 11 findings: CI tables extended (MAJOR-1); the repair ledger binds the
whole authorized decision by digest, spends ledger-wide, keeps failing results per artifact, orders step times, ties the release
owner and deployer to the decision, checks rollback and records an unplanned recovery; three distinct approval principals; the
journal replays through the live rules, refuses a tenant context and a stale registry refreshes before it serves; secrets judged
by value and redacted, role reach checked, observed evidence classes refused until their owner seam (D-OPS04-11); incidents
resolve only on later evidence; held paths normalized, categories and manifests checked; one ARCH-C17 visibility rule, typed
503s, NUL-free refs. ADR-219's "superuser included" is corrected (D-OPS04-13). New deferrals D-OPS04-10…13; the continuation's
rerouting note is replaced by a dated note (39 rows, pending the operator under F-059). Changed existing assertions are listed in
ADR-222. Mutants 41/41 killed.

No grant ships (F-018). Synthetic fixture success supplies no source, runtime, human or production evidence.

## Repair round 2 (ops04-fix2, ADR-223)

Fixes the focused re-review's 3 MAJOR and 9 MINOR: every policy-registry store call, reads included, runs under the
registry lock and the store's own lock (a reader beside 60 writes no longer breaks them or fails the registry closed);
credentials inside libpq, ADO, JDBC and query strings and the wider secret names are redacted; a failing regression
result binds its artifact digest across proposals and repairs; a matrix cannot claim an unminted evidence class; incident
evidence and transitions use the operational book's injected clock and recording order; data files are recognised by
every suffix and an unknown extension is refused; the journal is read only by a role row security lets read it whole;
replay judges each row by the appointments in force at its epoch (`appointment_history`; journal recording is
D-OPS04-14) and refusals keep their cause; ARCH-C17 capacity is per author; the suite's rebuild check skips only a
failed-closed registry and never refreshes it. Mutants 31/31 killed (RR1-RR12 rerun over the repaired code plus 19
removal mutants). Changed existing assertions are listed in ADR-223. No grant ships (F-018).

## Repair round 3 (ops04-fix3, ADR-224)

Fixes the second re-review's 5 MINOR: secret names are matched by exact token (so `SESSION_TIMEOUT`,
`OAUTH_ISSUER_URL`, `BYPASS_CACHE` and `AUTHOR` verify) and quoted pairs, `--password x`, `-p x` in a password
context, Oracle `user/pass@host` and `*_PW`/`CREDS` names are redacted; a regression names its proposal's test
manifest, every manifest test runs and a failing test ID binds every later artifact of its lineage (renaming or
splitting never satisfies it); an `appointment_history` past the journal head is refused at `load` and later rows
fail closed until a covering reload; S2 and S10 are pinned; an incident step is one critical section. Mutants 25/25
killed. Changed existing assertions are listed in ADR-224. No grant ships (F-018).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
