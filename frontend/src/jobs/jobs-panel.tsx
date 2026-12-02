// The operations module's mounted view of jobs, their original-root budgets,
// origins and stage capacity, costs and work. Every read and command goes
// through the one command client (same session, CSRF token and transport as
// the shell) to the same HTTP handlers an engineering API client uses; nothing
// is computed here that the server did not answer. A job shows its exact G4
// state, its current lease and fence, its cancellation generation, every
// attempt, its one logical effect, its original root ledger and its history;
// each action shows the caller's actual scoped permission and the reason it is
// blocked. Cancelling stops the job's whole cancellation scope; reconciliation
// asks the effect owner; retry never makes a job due early. Pause, resume and
// the circuit action have no approved transition: their commands show the
// server's refusal. A budget is never raised or reset here: a decision only
// restates the approved limits, and is recorded only for an appointed budget
// owner under a current source gate and the reviews it requires.
import { useRef, useState, useSyncExternalStore } from "react";
import {
  isJobPage,
  jobRoutes,
  type CommandClient,
  type JobInspection,
} from "../workbench-client.ts";
import { StateNotice, type Column } from "../workbench-inspection.ts";
import { PendingView, type CommandScope } from "../workbench-commands.ts";
import { BudgetSection } from "./budget-detail.tsx";
import { CostSection } from "./cost-readouts.tsx";
import { JobDetail } from "./job-detail.tsx";
import { OriginSection } from "./origins.tsx";
import { RecordList } from "./record-list.tsx";
import { WorkSection } from "./work-items.tsx";

const jobColumns: readonly Column<JobInspection>[] = [
  { key: "job", header: "Job", cell: (j) => j.spec.job_id },
  { key: "kind", header: "Kind", cell: (j) => j.spec.kind },
  { key: "state", header: "State", cell: (j) => j.spec.state },
  {
    key: "attempts",
    header: "Attempts",
    cell: (j) =>
      `${j.operation.progress.completed} of ${j.operation.progress.total}`,
  },
  {
    key: "root",
    header: "Original root",
    cell: (j) => j.spec.budget_ledger_id,
  },
  {
    key: "effect",
    header: "Effect",
    cell: (j) => j.effects[0]?.state ?? "none",
  },
];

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
  const [root, setRoot] = useState<string>();
  // The capacity, root, cost and work reads are made only when shown.
  const [frames, setFrames] = useState(false);
  const latest = useRef<HTMLHeadingElement>(null);
  const refresh = () => setGeneration((g) => g + 1);
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
  if (!scope.realm || !purpose)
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
  const session = {
    client,
    scope,
    purpose,
    onSent: () => {
      refresh();
      // The control that sent the command is gone: without another place for
      // the keyboard, its outcome is the place.
      if (document.activeElement === document.body) latest.current?.focus();
    },
  };
  const views = {
    session,
    generation,
    onRead: refresh,
    onJob: setJob,
    onBudget: setBudget,
  };
  return (
    <section className="panel command-panel jobs" aria-label="Jobs and budgets">
      <h2>Jobs and budgets</h2>
      <button type="button" onClick={refresh}>
        Read jobs and budgets again
      </button>
      {pending && (
        <section aria-label="Latest job command">
          <h3 tabIndex={-1} ref={latest}>
            Latest command
          </h3>
          <PendingView client={client} pending={pending} />
        </section>
      )}
      <section aria-labelledby="jobs-heading">
        <h3 id="jobs-heading">Jobs</h3>
        <RecordList
          client={client}
          path={jobRoutes.jobs}
          accepts={isJobPage}
          generation={generation}
          title="Jobs you can inspect"
          frame="the jobs you can inspect"
          columns={() => jobColumns}
          rowKey={(j) => j.spec.job_id}
          actionText="Inspect job"
          selected={job}
          onSelect={setJob}
          filterLabel="original root of jobs"
          openLabel="job by ID"
        />
        {job && <JobDetail key={job} id={job} {...views} />}
      </section>
      <section aria-labelledby="budgets-heading">
        <h3 id="budgets-heading">Original-root budgets</h3>
        <BudgetSection
          family="budgets"
          selected={budget}
          onSelect={setBudget}
          {...views}
        />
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
            <OriginSection {...views} />
            <BudgetSection
              family="roots"
              selected={root}
              onSelect={setRoot}
              {...views}
            />
            <CostSection
              client={client}
              generation={generation}
              onRead={refresh}
            />
            <WorkSection {...views} />
          </>
        )}
      </section>
    </section>
  );
}
