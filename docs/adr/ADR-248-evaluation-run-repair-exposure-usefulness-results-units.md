# ADR-248: Evaluation run repair round 1: recorded outcome exposure, usefulness from truth, no unadopted pass or fail, independent units

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** EVAL02A (147), repair round 1, branch `eval02a-fix1`
- **Requirement ids:** REQ-NORM-0003, REQ-P2-ELE-0006, REQ-P2-ONT-0007, REQ-P2-RES-0014 (parts, as
  ADR-246)
- **Spec:** the EVAL02A packet: prose 11 §3 (K is "confirmed useful", U_use unresolved; the
  threshold policy is "explicitly proposed and unadopted"; "exact binomial requires actual
  independent-unit evidence", no invented effective N), `x-study-enforcement` SP-RUN ("protocol
  frozen before run/outcome exposure", "unexposed untouched eligibility") and SP-READ, EVAL-C07
  ("current reader cannot reuse withdrawn labels/artifacts through a completed-result shortcut"),
  global_rules.independence, fixtures Study A/B, AUTO01 and EVAL01
- **Extends:** ADR-246 (§4 admission, §5 truth, §6 binding, §7 metrics), ADR-247 (§3 settlement,
  §5 cutoffs), ADR-230/231 (EVAL01B's exposed-row blocker)

## Context

The independent review of PR #92 (CHANGES REQUIRED: 3 MAJOR, 5 MINOR) and the adversarial audit
(1 HIGH, 4 MEDIUM, 5 LOW) found that a served run never recorded the outcomes it exposed (a
second protocol gave a second final look), that usefulness was the evaluated arm's own word, that
the C202 binding applied an invented zero-error pass/fail rule, that the exact binomial counted
rows as independent units, and several smaller gaps (revoked arms served as available through the
alias reads, adjudications ignoring the cutoff and appointment, a labeler or adjudicator admitted
as evaluator, unsettled unstaged jobs, an untyped 500 on a kernel outage, mutable reads).

## Decision

1. **Outcome exposure has one writer, the evaluation design owner.**
   `EvaluationDesigns.record_outcome_exposure(realm, frame_ref, opportunity_ids, *, tenant_id,
   exposed_by, at)` records the first exposure of each included frozen opportunity (append-only;
   `outcome_exposure(...)` reads it; `OutcomeExposure(at, exposed_by)`). `EvaluationRuns.settle`
   calls it once a run's results are served, for every included opportunity the run observed
   (protocol-bound or not: the outcomes were shown). `runnable_protocol` treats an
   untouched-representative row whose opportunity has a recorded exposure as EVAL01B's exposed-row
   blocker (409 `protocol_blocked:untouched_exposed`, pointer `/opportunities/<i>/exposure`),
   whenever the protocol was frozen: one frozen final look is one look. Reading: this is stricter
   than "frozen after the first readout" (a protocol frozen earlier but run later is refused too).
   A new keyword `exposed_before=` lets SP-READ count only exposures recorded before the run's
   admission, so a run's own exposure never invalidates its readout. The run owner also refuses
   409 `untouched_outcomes_pending` while another admitted run over the same frame is pending,
   and a withheld run (it served nothing) no longer blocks its protocol.
2. **Independent units.** The exact-binomial bound uses n = distinct dependence groups. When the
   estimand's rows outnumber its groups, the rows are not independent Bernoulli units: the metric
   is `invalid_sampling_design` with no bound (no per-group outcome is invented). Equal weights of
   a Hajek ratio cancel exactly, so the run reads them as unweighted, as authoring accepts them
   (`binomial_weights_unequal` refuses only unequal ones); Horvitz-Thompson stays invalid.
3. **Usefulness and results.** A row is confirmed useful (K) only when the label owner's resolved
   truth is `supported` on an independent basis (counting independent labels or their
   adjudication); an incorrect output is never useful; unknown truth, and a `synthetic_expected`
   or `model_proxy` answer, are unresolved (U_use; `useful_is_one` then `unknown_truth`,
   inconclusive). `Observation.useful` (the producer's claim) is never read. Reading: correctness
   under independent truth is the only usefulness evidence any owner records today; a separate
   usefulness verdict awaits a label owner that records one (D-EVAL02A-7). The C202
   `EvaluationBinding.result` is `inconclusive` for every truth basis and count: `pass` and `fail`
   exist only under an adopted threshold policy and none is adopted (Study A's fixture binding is
   `inconclusive`; `model_proxy` never passes). The charter's baseline arm also names AUTO01's
   `candidate_only_no_empirical_pass` in its `limits` (the binding's `result` enum has no such
   value).
4. **Adjudication in `resolved_truth`.** An `approve` adjudication decides truth only when it was
   recorded by the protocol's `label_cutoff` and its adjudicator is still appointed now (as a
   counting label's labeler must be; unknown appointment 503 `adjudicator_authority_unknown`).
   The signature is unchanged.
5. **Evaluator independence.** Besides the charter's and the protocol's authors, a labeler or an
   adjudicator of any label of the frame's opportunities, and an author of any arm, is refused 403
   `evaluator_not_independent`. `ArmBinding` gains the required `author_ids` (the arm owner's
   word); an unknown arm identity refuses admission 503 `arm_identity_unknown:<arm>`.
6. **Reads and settlement.** `EvaluationRuns.current_reliance(realm, tenant, run, outcome, now)`
   re-judges any served result (protocol, artifact currency, truth); `sem_c07_2`, `e201_eval_5`,
   `e201_eval_4`, `sem_c07_1` and `c201_ui18_1` all use it: an invalidated result is served with
   lifecycle `invalidated`, availability `partial` and the reasons named (lists name
   `invalidated:<evaluation id>`). `settle_pending` settles every admitted run, so a job that ended
   before staging is withheld (`kernel_<state>`). A kernel seam that raises is 503
   `kernel_unavailable`. Every public read and act returns deep copies.
7. **Reasons.** An inconclusive metric always names a reason: no units at all is
   `insufficient_independent_groups`; an estimand or interval the frozen design cannot compute as
   planned (an unsupported coding, an unadopted bootstrap) is `invalid_sampling_design`, the
   omission naming which. Reading routed in D-EVAL02A-7.
8. **Accounting is routed, not served.** The buckets, released and useful-yield intervals, row
   reasons and cost references stay in process: their E201 home is a `MetricReadout` cited from
   the binding's `metric_readout_refs`, which no EVAL02A owner produces (D-EVAL02A-9).

## Consequences

- Tests: `tests/engine/evaluation_runs/test_outcome_exposure.py`, `test_usefulness_and_results.py`,
  `test_independent_units_and_reasons.py`, `test_evaluator_independence.py`,
  `test_read_copies_and_kernel_outage.py`, `tests/engine/evaluation_design/
  test_resolved_truth_adjudication.py` and `tests/engine/workbench/evaluation_runs/
  test_current_reliance_routes.py` pin the review's and audit's probes.
- No existing assertion changed.
- Owed: D-EVAL02A-9 (accounting readouts); the readings join D-EVAL02A-7.

## Alternatives considered

- Collapsing a dependence group to one unit with an invented group outcome: rejected (an invented
  effective N).
- `fail` on an incorrect row: rejected, it is a threshold the packet leaves unadopted.
- Recording exposure at admission: rejected, a run that never served anything would block forever.

## Revisit trigger

An adopted threshold policy, a label owner that records usefulness verdicts, an adopted bootstrap
procedure, or a MetricReadout producer.
