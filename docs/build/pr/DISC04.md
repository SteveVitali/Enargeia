PR-Identity: DISC04

# DISC04 — document extraction and evidence locator resolution (C201-UI12)

Implements docs/tickets/127_DISC04__document-extraction-and-evidence-locator-resolution.md
(chain row 127), including the 2026-11-17 amendment (every parse, render and archive inspection
through SEC01; D-SEC01-2 leg (c)) and the 2026-12-23T19:11:22Z dispatch note. Decision: ADR-158.

Requirements (all legs beyond engineered/fixture stay at their gates):

- **REQ-P2-DISC-0008** — MET-ENGINEERED(D-DISC04-1, D-DISC04-2, D-DISC04-3)
- **REQ-P2-DISC-0009** — MET-ENGINEERED(D-DISC04-3, D-DISC04-5)

Acceptance layers: AC1 fixture-verified; AC2 fixture-verified; AC-UI staging-verified layer as the
mounted fixture run only (direct HTTP and headless Chromium with fixture providers; D-DISC04-2);
AC-AUTH engineered.

## What changes

- `engine/extraction/` (layer `extraction -> acquisition, admission, use_policy, parser_sandbox,
  security, codec`): document observations of retained acquisition evidence read by exact identity
  and re-hashed digest (no fetch, no second evidence store); planned runs that claim no execution;
  executed runs whose extractor report is refused whole when a claim lacks its evidence (R3: no
  invented page, geometry, box or time); page and segment observations; critical fields that
  abstain unless calibrated and validated (EX4: `001O` is never `0010`); locators resolved against
  the exact retained representation (half-open code points after a named normalization, bytes,
  sandboxed JSON pointers, exact affine chains; never stronger than declared); independent
  extraction reviews; the one sandboxed parse of evidence and acquisition's sandboxed page reader.
- `engine/workbench/extraction/`: the seven C201-UI12 operations on the shared protocol (purpose
  `document extraction`; typed 503 in the shipped runtime).
- `engine/parser_sandbox/bootstrap.py`: the child no longer reads or loads the base interpreter's
  `site-packages` and `pwd`/`grp` reach their `ImportError` (SEC01 focused check).
- Frontend: the catalog record view shared by the acquisition and extraction panels; the shared
  `prepare` takes an optional `authority` argument. Shell transfer 152,912 of 153,600 compressed
  bytes.

## Repair round 1 (ADR-159)

The independent review (CHANGES REQUIRED: MAJOR-1, MAJOR-2, MINOR-1..6) and the adversarial audit
(F1 reachable; F2-F12 latent or defence in depth) of 4cbd1d07, and LEDGER F-052, are addressed on
`disc04-fix1`:

- **No extracted text outlives its evidence** (review MAJOR-2, audit F1). Evidence is retained only
  while present, unaltered and not withheld under F6 (a new `ArtifactRetention` seam with
  `ProvenanceAuthority.artifact_withdrawal`'s signature). Segment literals and page labels are
  withheld (`text_unavailable`/`text_withheld`, a projection digest), and every locator is
  `unavailable` once the bytes are gone. The F6 lineage producer is D-DISC04-8.
- **A report is refused whole** (review MAJOR-1, audit F2). Every member is type-checked and
  checked encodable before anything is recorded, and the execution commits in one step or records
  nothing of the report. Every recorded run, page and segment is checked against the pinned C201
  definitions in the tests.
- **The extractor is given the sandbox's result, never the bytes** (audit F3; the D-SEC01-2 leg (c)
  note is corrected): a strict parse, or its renderer's output run in the parser sandbox. An
  unadmitted format never reaches an in-process extractor.
- **A literal equals its located span**, and a critical field is read only inside its planned
  region (audit F4): `001O` is never recorded as `0010`.
- **Cited observations are stored and resolvable**, and page facts of the same bytes hold (audit
  F5, review MINOR-1).
- **Times are judged at recording** (`clock=`; audit F6).
- **Admission is exact and is judged at commit and at review** (audit F10, F11; review MINOR-3):
  the exact extractor version and the exact citation are matched, and a field that was never
  extracted is never `reviewed`.
- **Isolation and inputs:** command keys are per tenant (F9), and no sandboxed parse runs under the
  registry lock (F8, MINOR-5). The bootstrap's `pwd`/`grp` factory route and the case-variant
  `SITE-PACKAGES` are closed, and the r25 extension check has a test (F7, MINOR-4). A NUL or a
  malformed region selector is 400, `max_pages` is range-tested, and a `null` more flag is refused
  (F12, MINOR-6).
- **New rows:** D-DISC04-8 (F6 lineage) and D-DISC04-9 (report size bounds). Notes on
  D-DISC04-1/3/4/5/7, D-SEC01-1/-2, D-DISC03B-8, D-DISC01A-8, D-OPS02-1 and D-AMEND01-2.

## Verification

See docs/build/runs/DISC04.md: `make lint`, Linux mypy, targeted pytest (no PostgreSQL test added),
the review checker self-test, frontend unit, Playwright (document-extraction, refresh-acquisition,
layout-accessibility and the other catalog specs), both build-memory validators, 24 worker mutants
(24 killed). CI: pending.

Repair round 1 (docs/build/runs/DISC04.md "Repair round 1"): `make lint` and Linux mypy (330 files) clean;
1062 passed, 1 skipped across extraction, workbench extraction, parser_sandbox, egress boundary and threat
coverage, acquisition (with its PostgreSQL tests), workbench acquisition and architecture; review checker
356; frontend unit 244; Playwright document-extraction, refresh-acquisition and layout-accessibility 19
(transfer at most 152,937 of 153,600 compressed bytes, budget unchanged); 69 mutants on an archive copy,
68 killed (r14 equivalent), every real survivor of the review's run killed. CI: pending.

## Deferrals

Repair round 1: opened D-DISC04-8 (F6 lineage and retention of extraction) and D-DISC04-9 (report size
bounds); notes on D-DISC04-1/3/4/5/7, D-SEC01-2 (leg (c) note corrected), D-SEC01-1, D-DISC03B-8,
D-DISC01A-8, D-OPS02-1, D-AMEND01-2.

Opened D-DISC04-1..7; notes on D-SEC01-2 (leg (c) met at fixture), D-SEC01-1, D-DISC03B-8 (page
reader met at fixture), D-FUND05-7, D-ADMIN01A2-2/D-DISC03A-6/-7/D-DISC03B-6, D-DISC02-5,
D-DISC01A-5/-8, D-OPS02-1, D-AMEND01-2.

## Coordinator verification

- **Coordinator mutants.** Each ran on a `git archive` copy, with `engine.__file__` checked inside
  the copy:
  - **First run (4cbd1d07):** 8 of 12 killed (range off-by-one, text range in bytes, original-bytes
    re-hash in locators, transform-chain mismatch, coverage subset, availability, missing-page
    observation, unexpected page member). Four survived (F-052: the observe-time re-hash, a
    `needs_review` evaluation admitted, the admission review's tenant check, the run-not-started
    check); round 1 pins them.
  - **Round 1 (3283132c):** 9/9 killed (F6 withdrawal in the retention test, the re-hash,
    availability, the text and byte literal comparisons, region containment, the planned
    extractor, the byte-facts rule, the tenant in the command key). The unmutated control passed
    all 224 tests.
- **Independent review: CHANGES REQUIRED.** MAJOR-1: a malformed extractor report was not refused
  whole, and `execute` was not atomic. MAJOR-2: extracted text was served after its evidence was
  gone. Plus minors; 18 of 32 mutants survived.
- **Adversarial audit:** F1 was reachable through the mounted routes (= MAJOR-2). Latent: F2–F6 (a
  non-atomic execute, the sandbox parse used only as a gate, a literal never matched to its span,
  unrecorded observation evidence, honest runs quarantined under a real clock), plus F7–F12.
- **Repair round 1 (ADR-159)** closed them: one retention test through an F6 seam; a closed
  whole-report check and a one-step commit; the extractor sees only the sandbox's parse or its
  sandboxed renderer's output; a literal equals its located span; stored observations; admission
  re-checked at commit and review; no sandbox spawn under the lock.
- **Focused re-review: READY WITH MINORS.** Its minors are recorded on D-DISC04-3, -4, -8 and -9 and
  D-SEC01-1:
  - the literal check covers only locatable spans, not regions, so ADR-159 §4 is overstated for
    critical fields;
  - withheld text still leaks as segment digests in the run-versions read (mounted fixture only);
  - library reads skip the retention test, so ADR-159 §1 is overstated;
  - the sandbox extension factory loads a refused module under an alias;
  - seven parts of the round are untested.
- **CI:**
  - On aa61e6b6, the merge-forward: tests green (7499 + 3 skipped, 356, Chromium 155). The ledger
    history check against the PR base failed: the merge-forward had put DISC04's entries before
    the base's tail. 5dd6d3f7 reorders them; none was dropped.
  - 51444289680 on 5dd6d3f7: success (Python 7604 + 3 skipped, review checker 356, Chromium 155).
- **Rule slips:** round 1: a mutant child hung and was stopped by PID; a guessed DEFERRALS heading
  time was corrected before the commit.
- **Ready for the operator.** Held for you: D-DISC04-1..9, D-SEC01-1/-2, F-018/D-OPS02-1 (grants)
  and F-051.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
