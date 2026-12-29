PR-Identity: EVAL01B

# EVAL01B — Prospective study protocol and statistical design authoring

This PR implements docs/tickets/143_EVAL01B__prospective-study-protocol-and-statistical-design-authoring.md
(chain row 143), including the 2026-12-29T03:09:24Z dispatch note. The decision is ADR-230. It targets
`stevenvitali/enargeia-v09-eval01a` while #87 is open.

## Requirements

None. This ticket is a contributor only, so no requirement ID is stamped.

## Acceptance layers

- **AC1 engineered** at direct HTTP. No panel is mounted: the bundle has about 6 bytes left (F-054), so
  the panel is D-EVAL01B-1.
- **AC2 fixture-verified.** The two-study, four-role fixture, the relational negative cases and the
  schema counterexamples pass. 10/10 removal mutants are killed.
- **AC3** is met-engineered(D-EVAL01B-1). **AC4** is met-engineered(D-EVAL01B-2).

Nothing is configured by default: no budget, threshold, seed, count, label or appointment. A null cap,
count, end, seed or resample count keeps the protocol a draft, and so does an exposed or unknown-exposure
untouched row. The run's protocol check then refuses it (409). Synthetic fixture success supplies no
source, runtime, human or production evidence. No runtime grant ships (F-018).

## What changes

- `engine/evaluation_design/` gets three modules and keeps its layer:
  - `study_documents`: the closed `StudyProtocolV1` decoder, with exact numbers and asserted date-times.
  - `study_methods`: the SP-AUTHOR body rules. These cover designs, weights (exactly 1/pi), roles,
    protected groups, estimators, intervals and alphas, Bonferroni allocations, looks and stopping,
    exact-binomial power recomputed exactly, and freeze order. It also holds `protocol_blockers`.
  - `study_frame`: the join with the exact frozen frame. Rows, partitions and groups must match the
    split; strata, rubric and exclusion rules must match the frame.
- Registry changes:
  - `_author_protocol` runs behind SP-AUTHOR. A refusal is 422 at its body pointer, and an unknown frame
    is 404.
  - Cited evidence must be readable by its author: an inaccessible item is 422, an unknown answer 503.
  - The consumer checks are `runnable_protocol` (404 or 409) and `study_protocol`.
- The workbench owner installs the kind on the generic authoring create and read. The read names the
  blockers and each evidence item the reader cannot read; it never drops one.
- Tests by behaviour in the library and over HTTP. ADR-230, the AGENTS.md note and the architecture.md
  note.

## Evidence

- `make lint` exits 0.
- The new suites pass offline: 127 tests. The neighbours (evaluation design, architecture, security)
  pass too.
- Fail-before on 7d7a620b: a collection error, because the kind is absent.
- Removal mutants: 10/10 killed.
- No PostgreSQL test was added or run.
- CI: pending (the coordinator records it at push).

## Deferrals

- Opened: D-EVAL01B-1 (the mounted panel and staging), D-EVAL01B-2 (the human legs), D-EVAL01B-3 (the
  operator's readings) and D-EVAL01B-4 (the SP-RUN, SP-LOCK, SP-READ and SP-CLAIM consumers).
- Notes on D-EVAL01A-1, -2, -3 and -5, D-SEM03A-5, D-SEM01B-8 and D-OPS03-3.
- None closed.

## Known limit

The fixture's exact decimals (0.1, 0.05, 0.95) cannot cross the shared transport (D-SEM03A-5). They are
recorded through the library. The HTTP tests use binary-exact numbers, and a library-recorded 0.1 reads
as the shared 503, never as a different float.

## Repair round 1 (ADR-231)

This round fixes the audit's 6 MEDIUM and 5 LOW findings and the review's 7 minors.

- **Reliance.** The signature is now `runnable_protocol(realm, ref, *, tenant_id, now)`. A superseded
  version is 409 `protocol_superseded` and an expired one is 409 `protocol_expired`; the blockers come
  after both.
- **Rows.** The rows are the frozen frame's included opportunities only. An excluded opportunity is refused
  as a row of any role, so the n = 3 attack is closed, and a frame with an excluded, unassigned opportunity
  can be joined. A frame with an unstratified included opportunity is refused by name. A protocol cannot be
  frozen before its frame.
- **Inference.**
  - A `descriptive_only` scope refuses every inferential element with one code.
  - Exact-binomial intervals are one-sided, with the power region's tail.
  - No fixed-n final look comes before the power `n`.
  - A grouped bootstrap resamples only groups that every row carries.
  - Declared precision is exact; the target is judged on the recomputed power.
  - The exact-power work is bounded per body (2^17 bits) before anything else runs.
- **Evidence and time.**
  - Every reference location of the schema is classified (`REF_FIELDS`), and the joint-inclusion manifest
    is cited evidence.
  - A null sample seed is a draft blocker, and so is a missing joint-inclusion manifest under clustered
    inference.
  - Cutoffs are checked. Instants are exact at full precision, and a decimal the codec cannot keep is
    refused.
- **Evidence for this round.** `make lint` exits 0. The offline evaluation design and architecture suites
  pass. Fail-before on da166e88: 40 regressions fail. Mutants: the review's 25/25 and the audit's 14/15 are
  killed (`family_sum` is equivalent), plus 29/29 new-check removals. No PostgreSQL test was added.
- **Records.** Notes on D-EVAL01B-3 (readings (f)–(o) and the exact tolerance of reading (d)), D-EVAL01B-4
  (what EVAL02A passes as `now`), D-EVAL01A-1 and D-SEM03A-5. Nothing was opened or closed. The run ledger's
  AC1 is corrected to met-engineered(D-EVAL01B-1) by a dated note (append-only).

## Repair round 2 (ADR-232)

This round fixes the focused re-review's four minors.

- **Decimal scale bound.** The decoder refuses a decimal whose last digit is finer than 10^-1074 or whose
  first is above 10^308 (422 `number_exponent_out_of_range`), before any fraction is built. That range is
  every finite binary64, so every value the packet's ranges need is kept. `1E-10000000`, `1E+10000000` and
  `1E-999999999` are refused within 0.1 s for a rate and for `pi`; the first took 8.6 s before. ADR-232
  corrects ADR-231 §6's "judged first".
- **`tail`.** It names the one-sided bound reported (prose 11 §3: "upper bound is 1−alpha^(1/n)"). An
  error-rate upper bound over a lower rejection region is `tail: upper`, and a useful-yield lower bound over
  an upper region is `tail: lower`. This reverses round 1's pairing; the test fixture's interval is now
  `lower`.
- **Reading (f).** It names the guard_order sentence it departs from. Listing assigned excluded opportunities
  filtered out of every estimand was weighed and not adopted (ADR-232 §3). The n = 3 attack stays refused.
- **Pins.** An excluded unstratified opportunity keeps the frame joinable. Expiry and supersession come before
  any blocker. The work bound names the plan that crosses it.
- **Evidence.** `make lint` exits 0. The offline evaluation design, workbench and architecture suites pass
  (771). Fail-before on 57617184: 27 regressions fail. Mutants: the re-reviewer's 11/12 are killed (D is an
  over-strict nit) and 4/4 removals are killed. No PostgreSQL test was added.
- **Records.** Notes on D-EVAL01B-3 ((n) and (f) restated, (p) the scale bound) and D-SEM03A-5. Nothing was
  opened or closed.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
