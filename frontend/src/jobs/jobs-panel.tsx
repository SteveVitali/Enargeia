// The operations module's mounted view of jobs, their original-root budgets,
// capacity, costs and work. Every read and command goes through the one
// command client (same session, CSRF token and transport as the shell) to
// the same HTTP handlers an engineering API client uses; nothing is computed
// here that the server did not answer. A job shows its exact G4 state, its
// current lease and fence, its cancellation generation, every attempt, its
// one logical effect, its original root ledger and its history; each action
// shows the caller's actual scoped permission and the reason it is blocked.
// Cancelling stops the job's whole cancellation scope; reconciliation asks
// the effect owner; retry never makes a job due early. Pause and resume are
// unsupported (no approved G4 transition). A budget is never raised or reset
// here: a decision only restates the approved limits, and the server refuses
// it until a budget owner and a source gate exist.
import { useState, useSyncExternalStore } from "react";
import {
  BUDGET_DIMENSIONS,
  isBudget,
  isBudgetPage,
  isJob,
  isJobHistoryPage,
  isJobPage,
  isUnavailableFrame,
  jobRoutes,
  type BudgetLedger,
  type CommandClient,
  type JobInspection,
  type ResourceState,
} from "../workbench-client.ts";
import { StateNotice } from "../workbench-inspection.ts";
import {
  CommandReview,
  History,
  PageNotice,
  PendingView,
  ReadNotice,
  prepare,
  useRead,
  type CommandScope,
} from "../workbench-commands.ts";

const words = (code: string | null) => (code ?? "").replaceAll("_", " ");

const actionWords: Record<string, string> = {
  arch_c11_4: "Pause",
  arch_c11_5: "Resume",
  arch_c11_6: "Cancel the cancellation scope",
  arch_c11_7: "Dispatch now (retry)",
  arch_c11_8: "Reconcile the unknown effect",
  arch_c12_5: "Record a budget decision",
  c201_ui16_6: "Record a budget revision",
};

/** The caller's actual scoped permission: every action's state and reason. */
function Actions({ state }: { state: ResourceState }) {
  return (
    <ul aria-label="Your current permission">
      {state.actions.map((a) => (
        <li
          key={a.operation_id}
          data-action={a.operation_id}
          data-state={a.state}
        >
          {actionWords[a.operation_id] ?? a.operation_id}: {a.state}
          {a.reason_code ? ` (${words(a.reason_code)})` : ""}
        </li>
      ))}
    </ul>
  );
}

function BudgetTable({ ledger }: { ledger: BudgetLedger }) {
  const limits = ledger.approved_limits;
  return (
    <div className="scroll" role="region" aria-label="Root budget" tabIndex={0}>
      <table>
        <caption>
          Original root {ledger.ledger_id} (root job {ledger.root_job_id}):
          spent and reserved never reset; increases are not available here
        </caption>
        <thead>
          <tr>
            <th scope="col">Dimension</th>
            <th scope="col">Approved</th>
            <th scope="col">Spent</th>
            <th scope="col">Reserved</th>
          </tr>
        </thead>
        <tbody>
          {BUDGET_DIMENSIONS.map((d) => (
            <tr key={d} data-dimension={d}>
              <th scope="row">{words(d)}</th>
              <td>{limits[d]}</td>
              <td data-field="spent">{ledger.spent[d]}</td>
              <td data-field="reserved">{ledger.reserved[d]}</td>
            </tr>
          ))}
          <tr data-dimension="cash_minor_units">
            <th scope="row">cash (minor units)</th>
            <td>
              {limits.cash_minor_units === null
                ? "no paid use authorized"
                : `${limits.cash_minor_units} ${limits.cash_currency ?? ""}`}
            </td>
            <td>{ledger.spent.cash_minor_units ?? "unknown"}</td>
            <td>{ledger.reserved.cash_minor_units ?? "unknown"}</td>
          </tr>
        </tbody>
      </table>
      <p data-field="certainty">
        Effect certainty: {ledger.effect_certainty}
        {ledger.unknown_reservations.length
          ? ` — unresolved reservations kept whole: ${ledger.unknown_reservations.join(", ")}`
          : ""}
      </p>
      <p>Adoption evidence: {limits.adoption_ref}</p>
    </div>
  );
}

function JobCommand({
  client,
  scope,
  purpose,
  job,
  operation,
  verb,
  label,
  explain,
  state,
  onChanged,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  job: JobInspection;
  operation: string;
  verb: string;
  label: string;
  explain: string;
  state: ResourceState;
  onChanged: () => void;
}) {
  const [reason, setReason] = useState("");
  const [root, setRoot] = useState(job.spec.budget_ledger_id);
  const action = state.actions.find((a) => a.operation_id === operation);
  if (action?.state !== "available") return null;
  const id = job.spec.job_id;
  return (
    <fieldset data-command={operation}>
      <legend>{label}</legend>
      <p>{explain}</p>
      <label>
        Reason
        <input value={reason} onChange={(e) => setReason(e.target.value)} />
      </label>
      <label>
        Budget root
        <input value={root} onChange={(e) => setRoot(e.target.value)} />
      </label>
      <CommandReview
        client={client}
        label={"Review: " + label}
        disabled={!reason || !root}
        build={() =>
          prepare(
            client,
            scope,
            purpose,
            operation,
            jobRoutes.command(id, verb),
            id,
            { target_ref: state.ref, checkpoint_ref: null, basis_refs: [] },
            reason,
            root,
          )
        }
        onSent={onChanged}
      />
    </fieldset>
  );
}

function JobDetail({
  client,
  scope,
  purpose,
  id,
  generation,
  onChanged,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  id: string;
  generation: number;
  onChanged: () => void;
}) {
  const read = useRead(client, jobRoutes.job(id), isJob, generation);
  const history = useRead(
    client,
    jobRoutes.history(id),
    isJobHistoryPage,
    generation,
  );
  if (!read) return null;
  if (read.kind !== "current") return <ReadNotice read={read} />;
  const { state, document } = read.value;
  const { spec, lease, operation } = document;
  const effect = document.effects[0];
  const common = { client, scope, purpose, job: document, state, onChanged };
  return (
    <section aria-labelledby="job-heading" className="panel">
      <h3 id="job-heading" tabIndex={-1}>
        Job {spec.job_id}
      </h3>
      <dl>
        <dt>State</dt>
        <dd data-field="state">
          {spec.state} (shown as {operation.state})
        </dd>
        <dt>Kind</dt>
        <dd>{spec.kind}</dd>
        <dt>Attempts</dt>
        <dd data-field="attempts">
          {operation.progress.completed} of {operation.progress.total}
        </dd>
        <dt>Current lease</dt>
        <dd data-field="lease">
          {lease
            ? `${lease.status} at fence ${lease.fence} until ${lease.expires_at} (holder ${lease.holder_id})`
            : "no current claim"}
        </dd>
        <dt>Cancellation scope</dt>
        <dd>
          {spec.cancellation_scope_id}
          {spec.parent_job_id ? ` (child of ${spec.parent_job_id})` : ""}
        </dd>
        <dt>Deadline</dt>
        <dd>
          <time dateTime={spec.deadline_at}>{spec.deadline_at}</time>
        </dd>
        <dt>Effect</dt>
        <dd data-field="effect">
          {effect ? `${effect.effect_key}: ${effect.state}` : "none"}
        </dd>
        <dt>Head</dt>
        <dd data-field="etag">{state.etag}</dd>
        <dt>Observed</dt>
        <dd>
          <time dateTime={state.observed_at}>{state.observed_at}</time> (policy
          epoch {state.policy_epoch})
        </dd>
      </dl>
      {spec.state === "reconciliation_hold" && (
        <StateNotice
          state={{
            kind: "outcome_unknown",
            effect: `effect ${effect?.effect_key ?? spec.effect_key}; its whole reservation is kept`,
            reconcile:
              "reconcile through the effect owner before anything is resubmitted",
          }}
        />
      )}
      <Actions state={state} />
      <JobCommand
        {...common}
        operation="arch_c11_6"
        verb="cancel"
        label="Cancel the cancellation scope"
        explain="Cancels this job and every job sharing its cancellation scope; a running attempt is asked to stop at a safe checkpoint. Committed effects and spend stay."
      />
      <JobCommand
        {...common}
        operation="arch_c11_8"
        verb="reconcile"
        label="Reconcile the unknown effect"
        explain="The effect owner looks up the same effect key once (one request charged to the original root); its finding settles the hold."
      />
      <JobCommand
        {...common}
        operation="arch_c11_7"
        verb="retry"
        label="Dispatch now (retry)"
        explain="Asks the scheduler to dispatch this due job now. Attempts and budget are never reset."
      />
      <BudgetTable ledger={document.budget} />
      <div className="scroll" role="region" aria-label="Attempts" tabIndex={0}>
        <table>
          <caption>
            Attempts (every attempt is charged; none is refunded)
          </caption>
          <thead>
            <tr>
              <th scope="col">Ordinal</th>
              <th scope="col">Fence</th>
              <th scope="col">Effect</th>
              <th scope="col">Failure</th>
              <th scope="col">Started</th>
              <th scope="col">Finished</th>
            </tr>
          </thead>
          <tbody>
            {document.attempts.map((a) => (
              <tr key={a.attempt_id} data-attempt={a.ordinal}>
                <td>{a.ordinal}</td>
                <td>{a.fence}</td>
                <td>{words(a.effect_state)}</td>
                <td>{a.failure_class ? words(a.failure_class) : "none"}</td>
                <td>{a.started_at}</td>
                <td>{a.finished_at ?? "not finished"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <History read={history} />
    </section>
  );
}

function BudgetDetail({
  client,
  scope,
  purpose,
  id,
  generation,
  onChanged,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  id: string;
  generation: number;
  onChanged: () => void;
}) {
  const read = useRead(client, jobRoutes.budget(id), isBudget, generation);
  const history = useRead(
    client,
    jobRoutes.budgetHistory(id),
    isJobHistoryPage,
    generation,
  );
  const [reason, setReason] = useState("");
  const [revision, setRevision] = useState("none");
  if (!read) return null;
  if (read.kind !== "current") return <ReadNotice read={read} />;
  const { state, document } = read.value;
  const limits = document.approved_limits;
  const decision = state.actions.find((a) => a.operation_id === "arch_c12_5");
  return (
    <section aria-labelledby="budget-heading" className="panel">
      <h3 id="budget-heading" tabIndex={-1}>
        Root budget {document.ledger_id}
      </h3>
      <Actions state={state} />
      <BudgetTable ledger={document} />
      {decision && decision.state !== "disabled" && (
        <fieldset data-command="arch_c12_5">
          <legend>Record a budget decision</legend>
          <p>
            A decision restates the approved limits exactly; no increase or
            reset exists. It is recorded only by an appointed budget owner under
            a source gate.
          </p>
          <label>
            Expected decision revision
            <input
              value={revision}
              onChange={(e) => setRevision(e.target.value)}
            />
          </label>
          <label>
            Reason
            <input value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          <CommandReview
            client={client}
            label="Review the budget decision"
            disabled={!reason || !revision}
            build={() =>
              prepare(
                client,
                scope,
                purpose,
                "arch_c12_5",
                jobRoutes.budgetDecisions,
                null,
                {
                  root_ref: state.ref,
                  expected_revision: revision,
                  limits: BUDGET_DIMENSIONS.map((d) => ({
                    dimension: d,
                    new_limit: limits[d],
                    unit: "count",
                    currency: null,
                  })),
                  expires_at: limits.expires_at,
                  review_refs: [],
                  preserve_spent_and_reserved: true,
                },
                reason,
                document.ledger_id,
              )
            }
            onSent={onChanged}
          />
        </fieldset>
      )}
      <History read={history} />
    </section>
  );
}

function Frame({
  client,
  path,
  title,
  generation,
}: {
  client: CommandClient;
  path: string;
  title: string;
  generation: number;
}) {
  const read = useRead(client, path, isUnavailableFrame, generation);
  return (
    <section aria-label={title}>
      <h4>{title}</h4>
      {read && read.kind !== "current" && <ReadNotice read={read} />}
      {read?.kind === "current" && (
        <StateNotice
          state={{
            kind: "unknown",
            missing: words(read.value.omission_codes.join(", ")),
          }}
        />
      )}
    </section>
  );
}

export function JobsPanel({
  client,
  scope,
  purpose,
}: {
  client: CommandClient;
  scope: CommandScope;
  /** The fixed purpose of the job and budget reads; empty while no owner is connected. */
  purpose: string;
}) {
  const [generation, setGeneration] = useState(0);
  const [job, setJob] = useState<string>();
  const [budget, setBudget] = useState<string>();
  // The capacity, cost and work frames are read only when shown (their producers are not
  // connected, so each is an unknown frame).
  const [frames, setFrames] = useState(false);
  const connected = !!scope.realm && !!purpose;
  const refresh = () => setGeneration((g) => g + 1);
  const jobs = useRead(
    client,
    connected ? jobRoutes.jobs : null,
    isJobPage,
    generation,
  );
  const budgets = useRead(
    client,
    connected ? jobRoutes.budgets : null,
    isBudgetPage,
    generation,
  );
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
  if (!connected)
    return (
      <section className="panel" aria-label="Jobs and budgets">
        <h2>Jobs and budgets</h2>
        <StateNotice
          state={{
            kind: "blocked",
            reason:
              "Jobs and budgets are unavailable: the job owner is not connected.",
            owner: "the job and budget owner",
          }}
        />
      </section>
    );
  return (
    <section className="panel command-panel jobs" aria-label="Jobs and budgets">
      <h2>Jobs and budgets</h2>
      <button type="button" onClick={refresh}>
        Read jobs and budgets again
      </button>
      {pending && (
        <section aria-label="Latest job command">
          <h3>Latest command</h3>
          <PendingView client={client} pending={pending} />
        </section>
      )}
      <section aria-labelledby="jobs-heading">
        <h3 id="jobs-heading">Jobs</h3>
        {jobs && jobs.kind !== "current" && <ReadNotice read={jobs} />}
        {jobs?.kind === "current" && <PageNotice page={jobs.value} />}
        {jobs?.kind === "current" &&
          (jobs.value.items.length ? (
            <div
              className="scroll"
              role="region"
              aria-label="Job list"
              tabIndex={0}
            >
              <table>
                <caption>Jobs you can inspect</caption>
                <thead>
                  <tr>
                    <th scope="col">Job</th>
                    <th scope="col">Kind</th>
                    <th scope="col">State</th>
                    <th scope="col">Attempts</th>
                    <th scope="col">Original root</th>
                    <th scope="col">Effect</th>
                  </tr>
                </thead>
                <tbody>
                  {jobs.value.items.map((j) => (
                    <tr key={j.spec.job_id} data-job={j.spec.job_id}>
                      <th scope="row">
                        <button
                          type="button"
                          aria-pressed={job === j.spec.job_id}
                          onClick={() => setJob(j.spec.job_id)}
                        >
                          Inspect job {j.spec.job_id}
                        </button>
                      </th>
                      <td>{j.spec.kind}</td>
                      <td>{j.spec.state}</td>
                      <td>
                        {j.operation.progress.completed} of{" "}
                        {j.operation.progress.total}
                      </td>
                      <td>{j.spec.budget_ledger_id}</td>
                      <td>{j.effects[0]?.state ?? "none"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <StateNotice
              state={{ kind: "empty", frame: "the jobs you can inspect" }}
            />
          ))}
        {job && (
          <JobDetail
            client={client}
            scope={scope}
            purpose={purpose}
            id={job}
            generation={generation}
            onChanged={refresh}
          />
        )}
      </section>
      <section aria-labelledby="budgets-heading">
        <h3 id="budgets-heading">Original-root budgets</h3>
        {budgets && budgets.kind !== "current" && <ReadNotice read={budgets} />}
        {budgets?.kind === "current" && <PageNotice page={budgets.value} />}
        {budgets?.kind === "current" &&
          (budgets.value.items.length ? (
            <ul aria-label="Root budgets">
              {budgets.value.items.map((b) => (
                <li key={b.ledger_id} data-budget={b.ledger_id}>
                  <button
                    type="button"
                    aria-pressed={budget === b.ledger_id}
                    onClick={() => setBudget(b.ledger_id)}
                  >
                    Inspect root budget {b.ledger_id}
                  </button>{" "}
                  {b.effect_certainty}
                </li>
              ))}
            </ul>
          ) : (
            <StateNotice
              state={{
                kind: "empty",
                frame: "the root budgets you can inspect",
              }}
            />
          ))}
        {budget && (
          <BudgetDetail
            client={client}
            scope={scope}
            purpose={purpose}
            id={budget}
            generation={generation}
            onChanged={refresh}
          />
        )}
      </section>
      <section aria-labelledby="capacity-heading">
        <h3 id="capacity-heading">Capacity, costs and work</h3>
        <button
          type="button"
          aria-expanded={frames}
          onClick={() => setFrames((shown) => !shown)}
        >
          {frames ? "Hide" : "Show"} capacity, costs and work
        </button>
        {frames && (
          <>
            <Frame
              client={client}
              path={jobRoutes.capacity}
              title="Stage capacity"
              generation={generation}
            />
            <Frame
              client={client}
              path={jobRoutes.costs}
              title="Cost readouts"
              generation={generation}
            />
            <Frame
              client={client}
              path={jobRoutes.work}
              title="Work items"
              generation={generation}
            />
          </>
        )}
      </section>
    </section>
  );
}
