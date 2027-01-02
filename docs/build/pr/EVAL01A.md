PR-Identity: EVAL01A

# EVAL01A — Frozen frames, independent labels and exact rubric/policy authoring

Implements docs/tickets/142_EVAL01A__frozen-frames-independent-labels-and-exact-rubric-policy-authoring.md
(chain row 142), including the 2026-12-28T22:22:37Z dispatch note. Decision: ADR-225.

Requirement:

- **REQ-QUALITY-0001**: PARTIAL (repair round 1, ADR-226). This ticket delivers only the authoring and
  labeling legs: frozen frames, independent labels and exact policies, fixture-verified at the library and
  direct-HTTP layers. The readout, decision and reuse-recheck legs are D-EVAL01A-5 (EVAL02A/02C/03). The
  durable store is D-EVAL01A-1, actual appointments and evidence access D-EVAL01A-2, the mounted panel and
  staging D-EVAL01A-3, the human, keyboard, assistive and admitted-source legs D-EVAL01A-4.

Acceptance layers:

- AC1 engineered (direct HTTP; no panel: 6 bytes of bundle left, F-054 → D-EVAL01A-3).
- AC2 fixture-verified (library and mounted HTTP oracles; 19/19 removal mutants killed).
- AC3 met-engineered(D-EVAL01A-3); AC4 met-engineered(D-EVAL01A-4).

No budget, threshold, label, appointment or truth value is configured by default: a null gating threshold
keeps a metric policy a draft and refuses every freeze citing it; nobody is appointed until the appointment
owner (H103) answers. Synthetic fixture success supplies no source, runtime, human or production evidence.
No runtime grant ships (F-018).

## What changes

- `engine/evaluation_design/` (layer `evaluation_design -> codec`): closed E201 decoders, authored kinds
  with `expected_previous` compare-and-set, metric policies, server-derived split refs and contamination,
  rubrics, the freeze protocol over every opportunity with disjoint dependence groups, labels and
  independent adjudication, behind the `ReviewerAuthorities` and `EvidenceAccess` seams.
- `engine/workbench/evaluation_design/` (owner, projection), `views/evaluation_design.py`,
  `routes.EVALUATION_DESIGN_ROUTES`, runtime wiring (`Runtime.evaluation_design` is `None`: typed 503).
- Architecture tables (dependency rules, module map, architecture.md); AGENTS.md note.

## Evidence

- `make lint` exit 0; offline new suites 110 passed; neighbours (workbench, architecture, harness) exit 0.
- Fail-before on 2803da91: collection error (module absent). No PostgreSQL test added or run.
- CI: pending (coordinator records at push).

## Deferrals

Opened D-EVAL01A-1, -2, -3, -4; note on D-OPS03-3. None closed.

## Repair round 1 (eval01a-fix1 from b534473c; ADR-226)

Fixes the review's 4 majors and 8 minors and the audit's 2 high, 8 medium and 3 low findings:

- the freezer is independent of each input it freezes (`author_can_lock`), pinned per input;
- the frozen corpus (opportunity refs, denominator, exclusion reasons, partitions, strata) is served over
  HTTP as `StatusDocument` members of the workload reads, and labels and adjudication run over HTTP alone;
- the decoders use `fullmatch` and accept integral numbers, as the one validator does;
- exclusions, an empty stratum, unknown dependence, the promotion predicate at freeze and manifest
  evidence are checked;
- label sets are keyed by the complete claim identity, labels are protected, and only appointed independent
  bases count;
- a reused command ID is refused, and a NUL is 400 `nul_character`.

Opened D-EVAL01A-5 (REQ-QUALITY-0001's readout, decision and reuse legs) and D-EVAL01A-6 (operator readings),
with notes on D-SEM01B-8, D-EVAL01A-3 and D-EVAL01A-4.

Evidence: make lint 0; offline evaluation_design + workbench + architecture 1981 passed; fail-before on b534473c
52 failed (pins of existing guards pass there and are killed by their mutants); removal mutants 72/72 killed, 4 equivalent
(ADR-226 §10). No PostgreSQL test. CI: pending (coordinator records at push).

## Repair round 2 (eval01a-fix2 from 8283e783; ADR-227)

Fixes the focused re-review's 2 majors and 3 minors:

- the labelers and the adjudicator stay separate in both orders: a principal who adjudicated any form of a claim,
  or read one of its labels as adjudicator (recorded by `EvaluationDesigns.read_label`), is refused a label of it;
  a labeler is still refused its adjudication; pinned in the library and over HTTP;
- every cross-tenant corpus read is 404 (a `filter_ref` naming no frame of the caller's tenant included);
- tests for the corpus label refs, non-counting disagreements, the page byte bound, excluded-opportunity evidence
  and `progress.completed` (re-review Q07, Q09, Q10, Q12, Q20, Q21, Q29);
- labels are indexed by opportunity, so a read no longer scans every label of the tenant.

REQ-QUALITY-0001 stays PARTIAL (D-EVAL01A-5). Notes on D-EVAL01A-1 (the durable store's read bound), D-EVAL01A-5 and
D-EVAL01A-6 (dated status; readings (e) and (h)).

Evidence: make lint 0; offline evaluation_design + workbench + architecture 2001 passed; fail-before on 8283e783
12 failed (pins of existing guards pass there and are killed by their mutants); mutants 18/18 killed (the re-reviewer's
12 and one removal per fix). No PostgreSQL test. CI: pending (coordinator records at push).

## Repair round 3 (eval01a-fix3 from 0c649e2f; ADR-228)

Fixes the second focused re-review's 2 minors:

- no verdict is recoverable from a served ref: the corpus and workload reads name a label's ref and evidence
  omissions only to its labeler (re-review probe H4 pinned over HTTP), and their shape is the same before and after
  labeling closes;
- the adjudication precondition hands a label's head only through `read_label`, which records the read; anyone the
  read rules refuse gets the safe absent 404 with no head or ETag;
- tests kill the surviving mutants S5 (the index after supersession), S7 (a read bars one opportunity's claim) and
  S9 (`labels_in` covers every opportunity).

ADR-228 corrects ADR-227 §2 and §3. REQ-QUALITY-0001 stays PARTIAL (D-EVAL01A-5). Notes on D-EVAL01A-6 (reading (e):
the case and two readings, label-set discovery outside the corpus and the per-opportunity bar), D-EVAL01A-3 and
D-EVAL01A-1.

Evidence: make lint 0; offline evaluation_design + workbench + architecture 2014 passed; fail-before on 0c649e2f
7 failed (the MINOR-2 pins pass there and are killed by S5/S7/S9); mutants 14/14 killed (the re-reviewer's 10 and
one removal per fix). No PostgreSQL test. CI: pending (coordinator records at push).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
