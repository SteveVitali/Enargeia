// One job: its exact G4 state and specification, current lease and fence,
// failure or pending duty, dependencies, permitted commands, original root,
// attempts, the effects of its cancellation scope and its history. Pause and
// resume have no approved transition; their commands show the server's refusal.
import {
  isAttemptPage,
  isJob,
  isJobPage,
  jobRoutes,
  type Attempt,
  type CommandClient,
  type JobInspection,
} from "../workbench-client.ts";
import { StateNotice, type Column } from "../workbench-inspection.ts";
import type { Operation } from "../wire.generated.ts";
import { CommandForm, type CommandSession } from "./command-form.tsx";
import { attemptResult } from "./budget-words.ts";
import {
  Actions,
  Facts,
  HeldRecord,
  actionOf,
  refList,
  refWords,
  stateFacts,
  useHeld,
  words,
} from "./facts.tsx";
import {
  BudgetTable,
  Dependencies,
  HistoryList,
  LimitFacts,
} from "./records.tsx";
import { RecordList } from "./record-list.tsx";

const COMMANDS = [
  {
    operation: "arch_c11_6",
    verb: "cancel",
    label: "Cancel the cancellation scope",
    explain:
      "Cancels this job and every job sharing its cancellation scope; a running attempt is asked to stop at a safe checkpoint. Committed effects and spend stay.",
  },
  {
    operation: "arch_c11_8",
    verb: "reconcile",
    label: "Reconcile the unknown effect",
    explain:
      "The effect owner looks up the same effect key once (one request charged to the original root); its finding settles the hold.",
  },
  {
    operation: "arch_c11_7",
    verb: "retry",
    label: "Dispatch now (retry)",
    explain:
      "Asks the scheduler to dispatch this due job now. Attempts and budget are never reset.",
  },
  {
    operation: "arch_c11_4",
    verb: "pause",
    label: "Pause",
    explain: "No approved transition pauses a job.",
  },
  {
    operation: "arch_c11_5",
    verb: "resume",
    label: "Resume",
    explain: "No approved transition resumes a job.",
  },
] as const;

const OWNERS: Record<string, string> = {
  budget_exhausted: "the original root's budget owner",
  dependency_unavailable: "the owner of the failed dependency",
  forbidden: "the access and policy owner",
};

/** A stopped, held or undispatchable job's pending duty, as the server states it. */
function JobFailure({
  operation,
  held,
  effect,
}: {
  operation: Operation;
  /** Held for reconciliation: its effect is unknown whatever else is owed. */
  held: boolean;
  effect: string;
}) {
  const failure = operation.failure;
  if (!failure) return null;
  const next = failure.next_operation_ids.join(", ") || "none";
  return (
    <div data-field="failure">
      {held ? (
        <StateNotice
          state={{
            kind: "outcome_unknown",
            effect,
            reconcile:
              "reconcile through the effect owner before anything is resubmitted",
          }}
        />
      ) : (
        <StateNotice
          state={{
            kind: "blocked",
            reason: failure.detail,
            owner: OWNERS[failure.code] ?? "the job owner",
          }}
        />
      )}
      <p>
        {failure.detail} ({failure.status} {failure.code}; next operations:{" "}
        {next})
      </p>
    </div>
  );
}

/** The attempts table; a result is shown only when the job's operation lists
 * it (a held attempt's report is a stopped holder's word, B57). */
const attemptColumns = (
  confirmed: ReadonlySet<string>,
): readonly Column<Attempt>[] => [
  { key: "ordinal", header: "Ordinal", cell: (a) => a.ordinal },
  { key: "attempt", header: "Attempt", cell: (a) => a.attempt_id },
  { key: "job", header: "Job", cell: (a) => a.job_id },
  { key: "fence", header: "Fence", cell: (a) => a.fence },
  {
    key: "effect",
    header: "Effect",
    cell: (a) => `${words(a.effect_state)} (${a.effect_key})`,
  },
  {
    key: "failure",
    header: "Failure",
    cell: (a) => (a.failure_class ? words(a.failure_class) : "none"),
  },
  { key: "started", header: "Started", cell: (a) => a.started_at },
  {
    key: "finished",
    header: "Finished",
    cell: (a) => a.finished_at ?? "not finished",
  },
  {
    key: "result",
    header: "Result",
    cell: (a) => attemptResult(a, confirmed),
  },
  {
    key: "reservation",
    header: "Reservation",
    cell: (a) => a.budget_reservation_ref,
  },
  { key: "request", header: "Request digest", cell: (a) => a.request_digest },
  {
    key: "clock",
    header: "Clock basis",
    cell: (a) => words(a.observed_clock_basis),
  },
];

const effectColumns: readonly Column<JobInspection>[] = [
  { key: "job", header: "Job", cell: (j) => j.spec.job_id },
  { key: "state", header: "Job state", cell: (j) => j.spec.state },
  {
    key: "effect",
    header: "Effect",
    cell: (j) =>
      j.effects.map((e) => `${e.effect_key}: ${e.state}`).join("; ") || "none",
  },
  {
    key: "fingerprint",
    header: "Request fingerprint",
    cell: (j) => j.effects.map((e) => e.fingerprint).join("; ") || "none",
  },
  {
    key: "receipts",
    header: "Receipts",
    cell: (j) => j.effects.map((e) => refList(e.receipt_refs)).join("; "),
  },
];

function Specification({ document }: { document: JobInspection }) {
  const { spec, operation } = document;
  return (
    <>
      <Facts
        rows={[
          ["Scope", spec.scope_id],
          ["Tenant", spec.tenant_id ?? "none"],
          ["Effect key", spec.effect_key],
          ["Payload", spec.payload_ref],
          ["Payload digest", spec.payload_digest, "payload-digest"],
          ["Contracts", spec.contract_refs.join("; ")],
          ["Authority", spec.authority_ref],
          ["Original root", spec.budget_ledger_id, "root"],
          ["Lease key", spec.lease_key],
          ["Created", spec.created_at],
          ["Not before", spec.not_before],
          [
            "Deadline",
            <time dateTime={spec.deadline_at}>{spec.deadline_at}</time>,
          ],
          [
            "Job dependencies",
            spec.dependencies.length
              ? spec.dependencies
                  .map(
                    (d) =>
                      `${d.job_id} ${words(d.predicate)} (${d.required ? "required" : "optional"}, expected result ${d.expected_result_digest ?? "not pinned"})`,
                  )
                  .join("; ")
              : "none",
            "dependencies",
          ],
          ["Results", refList(operation.result_refs)],
          ["Audit", refWords(operation.audit_ref)],
          ["Status read", operation.status_url],
        ]}
      />
      <h4>Limits of this job</h4>
      <LimitFacts limits={spec.limits} />
    </>
  );
}

export function JobDetail({
  session,
  id,
  generation,
  onRead,
  onJob,
  onBudget,
}: {
  session: CommandSession;
  id: string;
  generation: number;
  onRead: () => void;
  onJob: (id: string) => void;
  onBudget: (id: string) => void;
}) {
  const client: CommandClient = session.client;
  const { read, held } = useHeld(client, jobRoutes.job(id), isJob, generation);
  const of = "job " + id;
  return (
    <HeldRecord
      heading={"Job " + id}
      read={read}
      held={held}
      base={({ state }) => refWords(state.ref)}
      onRead={onRead}
    >
      {({ state, document }, fresh) => {
        const { spec, lease, operation, effects } = document;
        const effect = effects[0];
        return (
          <>
            <Facts
              rows={[
                [
                  "State",
                  `${spec.state} (shown as ${operation.state})`,
                  "state",
                ],
                ["Kind", spec.kind],
                [
                  "Attempts",
                  `${operation.progress.completed} of ${operation.progress.total}`,
                  "attempts",
                ],
                [
                  "Current lease",
                  lease
                    ? `${lease.status} at fence ${lease.fence} until ${lease.expires_at} (job ${lease.job_id}, key ${lease.lease_key}, holder ${lease.holder_id}, claimed ${lease.claimed_at}, cancellation generation ${lease.cancel_generation})`
                    : "no current claim",
                  "lease",
                ],
                [
                  "Cancellation scope",
                  spec.cancellation_scope_id +
                    (spec.parent_job_id
                      ? ` (child of ${spec.parent_job_id})`
                      : ""),
                ],
                [
                  "Effect",
                  effect ? `${effect.effect_key}: ${effect.state}` : "none",
                  "effect",
                ],
                ...stateFacts(state),
              ]}
            />
            <JobFailure
              operation={operation}
              held={spec.state === "reconciliation_hold"}
              effect={`effect ${effect?.effect_key ?? spec.effect_key}; its whole reservation is kept`}
            />
            <Dependencies
              links={state.links}
              onJob={onJob}
              onBudget={onBudget}
            />
            <Actions state={state} />
            {COMMANDS.map(({ operation, verb, label, explain }) => (
              <CommandForm
                key={operation}
                session={session}
                operation={operation}
                path={jobRoutes.command(id, verb)}
                identifier={id}
                label={label}
                reviewLabel={"Review: " + label}
                explain={explain}
                action={actionOf(state, operation)}
                base={state.ref}
                root={spec.budget_ledger_id}
                fresh={fresh}
                input={() => ({
                  target_ref: state.ref,
                  checkpoint_ref: null,
                  basis_refs: [],
                })}
              />
            ))}
            <Specification document={document} />
            <BudgetTable ledger={document.budget} />
            <RecordList
              client={client}
              path={jobRoutes.attempts(id)}
              accepts={isAttemptPage}
              generation={generation}
              title={"Attempts of " + of}
              frame={"the attempts of " + of + " (every attempt is charged)"}
              columns={() =>
                attemptColumns(
                  new Set(operation.result_refs.map((ref) => ref.id)),
                )
              }
              rowKey={(a) => a.attempt_id}
            />
            <RecordList
              client={client}
              path={jobRoutes.effects(id)}
              accepts={isJobPage}
              generation={generation}
              title={"Effects of the cancellation scope of " + of}
              frame={"the cancellation scope of " + of}
              columns={() => effectColumns}
              rowKey={(j) => j.spec.job_id}
            />
            <HistoryList
              client={client}
              path={jobRoutes.history(id)}
              of={of}
              generation={generation}
            />
          </>
        );
      }}
    </HeldRecord>
  );
}
