PR-Identity: DATA02A

# DATA02A — single canonical transaction, effect and frontier kernel (ARCH-C03)

Implements docs/tickets/128_DATA02A__single-canonical-transaction-effect-and-frontier-kernel.md
(chain row 128), including the 2026-12-23T21:10:10Z dispatch note. Decisions: ADR-162 (the kernel),
ADR-163 (the ARCH-C03 owner, routes and panel).

Requirements (contributor only; no sole requirement ownership):

- **Original slice DATA02** — contributor: TX-A, operation effects, commit groups and frontiers; the full
  A-stateful composed acceptance is DATA08's.
- **REQ-P2-ARCH-0001** — consumer only (owner DATA03B)
- **REQ-P2-RES-0001** — consumer only (owner RES01B)
- **REQ-P2-RES-0005** — consumer only (owner RES03)
- **REQ-P2-RES-0010** — consumer only (owner RES04C)

Acceptance layers: AC1 engineered; AC2 fixture-verified (D202 R36's supersession record schema-only,
D-DATA02A-7); AC3 staging-verified layer as the mounted fixture run only (direct HTTP and keyboard
headless Chromium against a real PostgreSQL store with fixture providers; D-DATA02A-9); AC4
fixture-verified (staging leg D-DATA02A-9); AC5 engineered. Synthetic fixture success supplies no actual
J01, independent truth, cost, public or commercial claim.

## What changes

- `engine/canonical_commits/` (layer `canonical_commits -> execution, schemas, control, codec`), the
  sole TX-A writer of the installed `engine_p2` commit tables: the D201 `CanonicalChangeProposal` v2
  decoder (one validator, the codec's `canonical-change/2` fingerprint, exact participant set, all before
  any lock); the one subtype-validator dispatch port (exact `validator_version`, one current revision;
  none installed: never executed); `accept_change`/`commit_change` (sorted scope locks, the kernel's
  `require_effect_authority` per participant, current-use gate seam, effect identity before any
  shortcut, exact references, expected heads, the validator's allocation checked by the transaction; one
  transaction writes commits, effect, outboxes, receipt, group, members, accepted manifest, change sets,
  frontiers, heads and outcome; SERIALIZABLE whole retry; a lost COMMIT is outcome unknown); cumulative
  frontiers and `validate_vector` (future dependency and torn group inconsistent, missing frontier
  unavailable); tenant snapshots.
- `engine/workbench/commits/`: `e201_canonical_commit` (installed only with a subtype validator) and
  `arch_c03_1`-`4` on the shared protocol (purpose `canonical commits`; typed 503 in the shipped
  runtime); routes, view, runtime and shell wiring.
- `frontend/src/operations/commits-panel.tsx`: the ARCH-C03 panel as a configuration of the shared
  record view, in the operations module (shell 153,071 of 153,600 compressed bytes).
- Tests: `tests/engine/canonical_commits/` (102), `tests/engine/workbench/commits/` (16),
  `frontend/tests/browser/canonical-commits.spec.ts` (4); support `tests/support/canonical_commits.py`,
  `tests/support/commit_routes.py`; browser server ops `connect_commits`, `lose_commits_answer`,
  `stale_commit_head`.
- Architecture: dependency-rules layer table, module map, Django-free list, architecture.md.

No pinned SQL, fixture, digest or schema object is edited or added; no grant, role or policy (F-018).

## Verification

`make lint` exit 0; Linux mypy 0 issues (343 files); 1020 passed across the new suites, workbench
inventory/commands, architecture, the review checker and the server union; workbench offline 1089
passed; frontend unit 244; Playwright canonical-commits 4, layout-accessibility + common-inspection 22;
22/22 own mutants killed; build-memory tree check exit 0; history check of this branch's range exit 0
(the merge-base range reports 6 pre-existing ancestor violations). Details: docs/build/runs/DATA02A.md.

## Deferrals

Opened D-DATA02A-1 (cross-scope participants: the kernel admits no cross-scope child; operator decision),
-2 (the current-use gate over the sole evaluator), -3 (the D201 schema revision row's writer), -4
(runtime grants, F-018), -5 (dedicated ARCH-C03 views, bundle), -6 (KnowledgeVectorValidation records and
the group-membership digest subject), -7 (canonical replan supersession record), -8 (durable command
identity and principal-attributed history), -9 (staging and composed layers). Notes: D-DATA00F1-1,
D-DATA00F1-2, D-FUND06-4, D-AMEND01-2, D-OPS02-1, D-ADMIN01B-1, D-ADMIN01B-3, D-OPS03-10 (status
unchanged).

## Repair round 1 (ADR-164)

Fixes the audit's F1-F12, the review's MINOR-1..4, NIT-1/-4/-5 and mutant gaps, and the CI failure
(`test_disabled_kernel.py` now names `engine/canonical_commits/acceptance.py` as the third kernel
bridge by file). ADR-164 amends ADR-162/163 by reference.

- **Read scopes (F1, F2, F6):** the input vector names exactly the owning and read scopes (decode-time
  `input_vector_scope`); an inconsistent vector names only cuts in those scopes (a requirement elsewhere
  is the pointer `/effect/read_scope_ids`), at `/input/effect/input_vector/<i>/sequence`; each read
  binding is judged per read scope at that scope's epoch; every reference (and partition) resolves only
  in the readable scopes (`artifacts.resolve(..., scopes=)`), and dependencies only in the effect's scopes.
- **Atomicity (F3):** `accept_change` runs under one savepoint after re-decoding and dispatch, so any
  refusal leaves the caller's transaction unchanged; a held derived identity is `identifier_conflict`.
- **The transaction's own reads (F4, F5, F7):** the stored allocation is read in its closed shape, inline
  or partitioned (every partition resolved and checked; object-held: `allocation_unavailable`); the
  validator gets its own decoding and deep copies, its result must be exact immutable values, and the
  fingerprint is recomputed; a proposal not equal to the decoding of its own body is refused.
- **Low items:** escaped member identities (F8), the group check after the gates and per tenant (F9),
  `current_use_failed` for a failing gate (F10), `nul_character` 400 (F11), `commit_refused` for a COMMIT
  the database definitely refused (NIT-1), an HTTP shipped-runtime 503 test (NIT-4).
- **Recorded, not changed:** D-DATA02A-10 (participant job bound to its change; operator, with
  D-DATA02A-1) and D-DATA02A-11 (commit-order paging). D-FUND06-4 gets the single trigger DATA02C (136).
- **Tests:** `tests/engine/canonical_commits/` 161 (new: test_read_scope_boundaries_pg.py,
  test_allocation_manifests_pg.py, test_refusal_isolation_pg.py), `tests/engine/workbench/commits/` 26.
  Two landed assertions of the faulty behaviour were corrected (run ledger, Repair round 1).

Verification (round 1): `make lint` exit 0; Linux mypy 0 issues (344 files); 804 passed across
`tests/engine/canonical_commits`, `tests/engine/workbench/commits`, `tests/engine/execution` and
`tests/architecture`; frontend unit 244; Playwright `canonical-commits.spec.ts` + `layout-accessibility.spec.ts`
17 passed; transfer 1,462 + 149,653 + 1,955 = 153,070 of 153,600 (no frontend source changed); mutants:
the review's 25 (24 killed, R07 equivalent) and 29 of the round's own (all killed). Interface changes for
subtype owners are listed in ADR-164 Consequences. No pinned SQL, fixture, digest, schema object, grant,
role or policy changed.

## Repair round 2 (ADR-165)

Fixes the round-1 re-review's MINOR-A/B/C and NIT-1..3 and the kernel gaps DATA02B's review found
(MAJOR F1/K1, F5/K2, F4/K3). ADR-165 amends ADR-162/163/164 by reference.

- **The subtype writes phase (K1):** `commit_change(..., then=)` and `accept_change(..., then=)` take a
  `then(conn, acceptance)` callable that runs inside the kernel's savepoint after every kernel write (or
  after a replay, `acceptance.replayed`), is re-run on every SERIALIZABLE retry, rolls everything back
  with anything it raises, and shares the one COMMIT classification (`CommitOutcomeUnknown` /
  `commit_refused`); its result is the call's result. DATA02B deletes its copied retry loop.
- **Reserved operations (K2):** `SubtypeValidators.with_validator(validator, exclusive={...})`; a second
  validator declaring a reserved operation is refused at installation.
- **The owned prefix (MINOR-A):** an owning scope whose previous prefix requires a scope the change neither
  owns nor reads is `inconsistent_knowledge_vector` (pointer `/effect/read_scope_ids` only), checked
  before the validator; prefix and parent frontiers are read there.
- **Copies and order (MINOR-B, NIT-1, NIT-2):** the use gate judges deep copies; the stored allocation is
  read before the validator; a denied read scope never reveals its policy epoch.
- **Smaller items (NIT-3, K3):** operational COMMIT errors pinned unknown (M30); only the kernel's own
  writes are `identifier_conflict`; one spelling of the member identities (`MemberIdentities`);
  `seal_artifact`/`store_artifact` public with required producer provenance.
- **Tests:** `tests/engine/canonical_commits/` 191 (new `test_subtype_writes_pg.py`: a fixture subtype
  whose rows reference the commit row with a non-deferrable foreign key; a raising, a refusing, a unique
  violation, a real serialization failure, retry exhaustion, a lost COMMIT and a definite COMMIT
  refusal), `tests/engine/workbench/commits/` 26. No landed assertion changed; the `committed_world`
  fixture moved into the package conftest.

Verification (round 2): see docs/build/runs/DATA02A.md (Repair round 2). No pinned SQL, fixture, digest,
schema object, grant, role, policy or frontend source changed.

## Coordinator verification

- **Coordinator mutants.** Each ran on a `git archive` copy, with `engine.__file__` checked inside
  the copy:
  - **First run:** none of mine. The review ran 25 and the audit ran probes; the round-1 worker
    re-ran the review's set.
  - **Round 2 (ab5a140f):** 5/5 killed: the hook run outside the savepoint, the reservation
    refusal, the prefix unread-scope refusal, the gate's deep copy, and the reservation
    constructor check.
- **Independent review: READY WITH MINORS.** A late refusal left writes behind; the allocation was
  unchecked when stored out of line; a cross-tenant group-ID oracle; read bindings unchecked; 10
  real mutant survivors.
- **Adversarial audit:** F1 high: input-vector cuts outside the declared scopes skipped every
  check, merged into the receipt and leaked high-water marks through refusals. It was latent
  until a subtype is installed and reachable through the mounted routes in the tests. Medium:
  F2–F6 (the read-binding epoch, partial writes, the allocation shape, a validator rewriting its
  inputs, references from any scope); low: F7–F12.
- **CI on the first run:** 51453009953 on 2909fe1b failed one test: the kernel module was not a
  named bridge in `test_disabled_kernel.py`.
- **Repair round 1 (ADR-164)** fixed these. **Focused re-review: READY WITH MINORS.** MINOR-A: an
  unreadable cut still reached the receipt through the owning scope's history. MINOR-B: the use
  gate got live bindings. MINOR-C: partition tests were missing. It also recommended a hook,
  because DATA02B (the first subtype owner) had copied `commit_change`'s retry loop.
- **Repair round 2 (ADR-165)** added the `commit_change(..., then=)` hook, an exclusive operation
  reservation and a public artifact store with provenance, and fixed round 1's minors.
  **Focused re-review: READY WITH MINORS.** MINOR-1: the hook can escape the savepoint with raw
  transaction-control SQL (D-DATA02A-12). MINOR-2: a cross-scope liveness coupling (on
  D-DATA02A-1, for you).
- **CI:**
  - 51473904599 on 261d249c: success.
  - 51494689234 on 5a2e8c87: success (Python 7821 + 3 skipped, review checker 356, Chromium 159).
- **Rule slips:** a guessed DEFERRALS heading time corrected before the commit (first run); a few
  PostgreSQL runs started without a fresh disk check (round 1); a slow mutant runner stopped by PID
  (round 2).
- **Ready for the operator.** Decisions for you, before DATA02F/DATA08: D-DATA02A-1 (cross-scope
  participant jobs), D-DATA02A-10 (binding a participant job to its planned effect) and the
  MINOR-2 liveness reading. Also held: D-DATA02A-2..9, -11 and -12; F-018/D-OPS02-1; F-051.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
