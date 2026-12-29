# ADR-246: Evaluation charters, runs and trusted study readouts

- **Status:** Accepted
- **Date:** 2026-12-29
- **Ticket:** EVAL02A (147), branch `eval02a-work` from 5de0e163
- **Requirement ids:** REQ-NORM-0003, REQ-P2-ELE-0006, REQ-P2-ONT-0007, REQ-P2-RES-0014 (each
  delivered in part at the engineered and fixture layers; the rest is owed, see Consequences)
- **Spec:** the EVAL02A packet: 11 §3 (label states, accounting bounds, exact binomial bounds,
  small groups), E201 `EvaluationCharter`, `EvaluationRunRequest`, `StudyMetricResult`,
  `StudyReadout`, `x-study-enforcement` SP-RUN/SP-READ, the `study_protocol_cases` fixtures,
  C202 `EvaluationBinding`, O207/O208 MP-RUN/MP-READ and BR-PROOF (`sem_c07_4` run, `sem_c07_2`
  read), SEM-C07, E201-EVAL and C201-UI18 operations
- **Extends:** ADR-104 (the shared command protocol), ADR-225 (the evaluation design owner),
  ADR-232 (study protocols), ADR-238/239 (the milestone guard), ADR-183 §9 (exact numbers on the
  shared transport)

## Context

EVAL02A produces evaluation charters, runs and the trusted readouts of a run over the frozen
frames, labels and study protocols EVAL01A/EVAL01B own and the milestone guard PROOF03A owns. It
owns every metric and weighting rule. The packet leaves choices open: how many bindings and
readouts a multi-arm run yields, where truth comes from, which denominator each coding uses, what
an environment that needs a gate does, which evidence class a synthetic run carries, how many
looks a protocol allows, what an unadopted interval procedure yields, and who may evaluate. No
model, provider or paid call may be made; nothing may be defaulted or inferred.

## Decision

1. **Two packages, one owner each.** `engine.evaluation_runs` is a Django-free library with the
   layer `evaluation_runs -> evaluation_design, codec` (in process, no writer, no grant;
   D-EVAL02A-1). `engine.workbench.evaluation_runs` is the sole owner of `sem_c07_1/2/3/4/8/9/10/
   11/12`, `e201_eval_4/5/6` and `c201_ui18_1/3` (`workbench -> evaluation_runs`), installed only
   with `with_handler` under the purpose `evaluation runs`. `sem_c07_6/7` (lock, invalidate) stay
   EVAL02C's, `c201_ui18_2/4` EVAL02B's. The shipped runtime connects nothing: every route is a
   typed 503.
2. **One field reader.** The charter and run decoders read through the evaluation design's own
   closed field reader, now public as `engine.evaluation_design.FIELDS`; no second decoder.
3. **A charter binds exact current inputs.** A charter names an exact frozen frame (404 when
   unresolved, 409 when not frozen), the frame's own split manifest and metric policy, current
   arms and oracle through the `RunArtifacts` seam, and, when it names a study protocol, a
   protocol whose frame, split, candidates and truth basis equal the charter's
   (`protocol_mismatch:<member>`). The baseline is one of the candidates. A revision is a
   compare-and-set on the head; the route reads the head at handling time (as D-SEM03A-8).
4. **SP-RUN at the server's now.** A run is admitted only on the charter's current head, with
   frame, split, arms and oracle equal to the charter's, the charter's study protocol cited
   exactly (`study_protocol_required`, `study_protocol_mismatch`, `study_protocol_not_charter`),
   `runnable_protocol(realm, ref, tenant_id=, now=)` called with the admission time (D-EVAL01B-4),
   the protocol frozen before the run, no outcome exposed before the freeze, and **one run per
   protocol** (the single final look: a second run is `protocol_outcomes_exposed`). MP-RUN runs
   first on the stored charter's milestone binding through `MilestonePhases.admit`. The
   evaluator is neither the charter's author nor the protocol's (403
   `evaluator_not_independent`). The admitted budget root must be the charter's and current
   (`budget_root_not_admitted` 422, absent 422, exhausted 429, unknown 503). The run is
   registered as a kernel job through the `RunJobs` seam before it is recorded; a refusal records
   nothing.
5. **Truth only from the label owner.** A run reads a verdict only through the new
   `EvaluationDesigns.resolved_truth(realm, opportunity_id, claim, tenant_id=, basis=, now=)`:
   only current labels of exactly the charter's truth basis count, each only while its labeler
   holds the appointment it cites (independent and non-independent bases alike); one
   `original_truth_verdict` answer, else the answer an `approve` adjudication of exactly the
   current set chose; otherwise `truth_unlabeled` or `truth_disputed`, which are `unknown_truth`,
   never wrong.
6. **Accounting.** Every included frozen opportunity of every arm is one row in exactly one of
   `correct/incorrect/abstained/unknown_truth/failed/unexecuted`; the buckets sum to the
   opportunity count. A cancelled attempt is `failed`. Released rows are correct, incorrect and
   unknown; `material_error` and `supported_precision` bounds are over released rows, useful
   yield over all assigned rows, with unknowns giving the identification interval
   (`[E/N, (E+U)/N]`); a zero denominator is undefined, never zero.
7. **Metrics and weights.** Each estimand selects its frozen rows by role and sampling design;
   `census_ratio` and `descriptive_only` weight 1, `hajek_ipw_ratio` and
   `horvitz_thompson_total` use the frozen `analysis_weight`. An unknown outcome nulls the
   estimate and gives identification bounds (never a confidence interval). Independent groups are
   distinct `dependence_group_id`s. An exact binomial interval is computed only for unweighted
   rows with no other reason (zero events: `1 - alpha^(1/n)`); a weighted design under it is
   `invalid_sampling_design`. The grouped bootstrap has no adopted procedure: at or above its
   minimum of groups the interval stays null with omission `bootstrap_procedure_unadopted`
   (D-EVAL02A-3). Too few groups is `insufficient_independent_groups`; an inferential estimand no
   power plan names is `missing_power`; a harm stop is `harm_stopped`. Disposition: descriptive
   roles `descriptive`, any reason `inconclusive`, else `eligible_scoped`. Exact values are
   `Decimal`s; a ratio with no exact decimal is the nearest float.
8. **One binding and one readout per arm.** Production writes, per arm, one C202
   `EvaluationBinding` (evidence class `runtime_observed` for `synthetic`/`runtime_fixture`; the
   `admitted_source` and `human_study` environments are refused 503 until their gates;
   `result` is `inconclusive` for an independent truth basis or any unknown, else pass/fail;
   limits say no promotion and never an actual study result) and, for a protocol-bound run, one
   E201 `StudyReadout` (unlocked, `look_id` the protocol's final look). No route authors either.
9. **SP-READ.** `sem_c07_2` serves the binding, the stored readout with its current eligibility
   judged at the read (`runnable_protocol` again, artifacts current, truth re-resolved:
   `invalidated:<reason>`; unknown authority 503), the BR-PROOF read states, and the omission
   `milestone_readout_unavailable` (PROOF03B's field). The stored readout never changes. A
   protocol number no JSON float equals (pi 0.1, alpha 0.05) makes the read the fail-safe 503
   `exact_number_unservable` (D-SEM03A-5), never a different number.
10. **Kernel bridge and job kind.** The `RunJobs` seam and the payload prefix `evaluation-run:`;
    the bridge, its G4 kind (`normalize`, not a kind of its own) and its PostgreSQL proof are
    ADR-247 (the job kind `evaluate` first named here is superseded there).

## Consequences

- Study A and B fixtures reproduce 1/11 and 10/11, null confidence, `inconclusive` with
  `[insufficient_independent_groups, missing_power]`; an exact-binomial variant with its power
  plan is `eligible_scoped` (bound 0.5 at n = 2, alpha 0.25) and still promotes nothing.
- Fourteen removal mutants of the guards, estimation and truth resolution each fail a test.
- Owed: the durable store (D-EVAL02A-1), the kernel bridge and its PostgreSQL proof
  (D-EVAL02A-2), the bootstrap procedure (D-EVAL02A-3), the mounted panel and AC3 staging
  (F-054), the human and admitted-source legs, and per-label feature/temporal cutoff filtering
  at production.

## Alternatives considered

- One binding over all arms: rejected, C202 binds one program per binding.
- Reading verdicts from label bodies directly: rejected, the label owner alone judges currency
  and appointment.
- Computing a bootstrap interval with an invented resample procedure: rejected (never inferred).
- Allowing several looks per protocol: rejected until a sequential procedure is adopted.

## Revisit trigger

A durable evaluation store, an adopted bootstrap or sequential procedure, the shared transport
serving exact decimals, PROOF03B's milestone readout, or an operator reading that changes any
decision above.
