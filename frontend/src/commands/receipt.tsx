// Presentation of command outcomes: the durable receipt, the closed lookup
// result, typed refusals and the stale/conflict choices. Each shows only what
// the server returned; a requested pause or cancel stays a request until the
// owner reports the observed state, and an unknown outcome stays unknown.
import type {
  LookupResult,
  Operation,
  Problem,
  Ref,
} from "../wire.generated.ts";
import type { Refusal } from "../workbench-client.ts";
import { ProgressLedger, StateNotice } from "../workbench-inspection.ts";

const REQUESTED: Partial<Record<Operation["state"], string>> = {
  pause_requested:
    "Pause is requested; the owner has not yet reported a safe checkpoint.",
  cancel_requested:
    "Cancel is requested; the owner has not yet stopped. Committed effects stay committed.",
};

function refText(ref: Ref | null): string {
  if (!ref) return "none";
  return "version" in ref
    ? `${ref.kind} ${ref.id} v${ref.version}`
    : `${ref.kind} ${ref.id}`;
}

/** The receipt: presentation state versus the producer's own state. */
export function ReceiptPanel({ operation }: { operation: Operation }) {
  return (
    <section className="panel" aria-label="Command receipt">
      <h3>Receipt {operation.operation_id}</h3>
      <dl>
        <dt>State</dt>
        <dd>{operation.state}</dd>
        <dt>Producer state</dt>
        <dd>{operation.producer_state}</dd>
        <dt>Command</dt>
        <dd>{operation.command_id}</dd>
        <dt>Target</dt>
        <dd>{refText(operation.target_ref)}</dd>
        <dt>Job</dt>
        <dd>
          {operation.job_id ?? "No job: the job service is not connected."}
        </dd>
        <dt>Budget root</dt>
        <dd>{operation.budget_root_id}</dd>
        <dt>Audit receipt</dt>
        <dd>{refText(operation.audit_ref)}</dd>
        <dt>Results</dt>
        <dd>
          {operation.result_refs.length
            ? operation.result_refs.map(refText).join("; ")
            : "none"}
        </dd>
      </dl>
      {REQUESTED[operation.state] && <p>{REQUESTED[operation.state]}</p>}
      <ProgressLedger
        label="Progress"
        progress={{
          completed: operation.progress.completed,
          total: operation.progress.total,
          unit: operation.progress.unit,
        }}
      />
      <p>
        Accepted by the server is durable admission only; follow each result to
        its own read for current access.
      </p>
    </section>
  );
}

const LOOKUP_TEXT: Record<LookupResult["state"], string> = {
  found: "The original command was found.",
  authoritative_absent:
    "No admitted command and no unsettled effect exist for this key. Only the exact original command may be resent, while this result is valid.",
  unknown: "The outcome is unknown. Do not send a new command.",
  expired:
    "The retained identity has expired. Its owner must reconcile the effect; it is not a retry license.",
  denied: "Current authority does not permit reading this command's outcome.",
  conflict:
    "This key belongs to a different command. Resolve the conflict; do not reuse the key.",
};

const NEXT_TEXT: Record<string, string> = {
  wait_and_repeat_lookup: "Wait, then look up the outcome again.",
  owner_reconciliation_required: "The owning service must reconcile it.",
  obtain_current_authority: "Obtain current authority, then look up again.",
  resolve_key_conflict: "Resolve the key conflict.",
};

/** One closed lookup result, worded per state with its next action. */
export function LookupResultView({ result }: { result: LookupResult }) {
  return (
    <section className="panel" aria-label="Outcome lookup">
      <h3>Lookup: {result.state.replaceAll("_", " ")}</h3>
      <p>{LOOKUP_TEXT[result.state]}</p>
      <p>
        Checked at <time dateTime={result.checked_at}>{result.checked_at}</time>
        .
      </p>
      {"next_action" in result && <p>{NEXT_TEXT[result.next_action]}</p>}
      {result.state === "authoritative_absent" && (
        <p>
          Valid until{" "}
          <time dateTime={result.absence.valid_until}>
            {result.absence.valid_until}
          </time>
          ; retained since {result.absence.retention_covers_since}.
        </p>
      )}
      {result.state === "found" && (
        <>
          <p>Result visibility: {result.result_visibility}.</p>
          <ReceiptPanel operation={result.operation} />
        </>
      )}
    </section>
  );
}

const OWNER: Record<string, string> = {
  current_authority_unknown: "the current-control service",
  dependency_unavailable: "the service that owns this operation",
  budget_exhausted: "the budget-root owner",
};

/** A typed refusal: the Problem's own safe detail, or the transport's. */
export function RefusalNotice({ refusal }: { refusal: Refusal }) {
  if (refusal.kind === "transport")
    return (
      <StateNotice
        state={{
          kind: "no_safe_answer",
          reason:
            refusal.status === 401
              ? "Session ended. Sign in again."
              : refusal.status === 0
                ? "The command service could not be reached; try again."
                : "The request was refused before it reached the command service; reload this page.",
        }}
      />
    );
  const problem: Problem = refusal.problem;
  if (problem.status === 503 || problem.status === 429)
    return (
      <StateNotice
        state={{
          kind: "blocked",
          reason: problem.detail,
          owner: OWNER[problem.code] ?? "the command service",
        }}
      />
    );
  return (
    <div role="alert" className="panel">
      <p>
        {problem.detail} ({problem.status} {problem.code})
      </p>
      {problem.field_errors.length > 0 && (
        <ul>
          {problem.field_errors.map((error) => (
            <li key={error.pointer + error.code}>
              <code>{error.pointer}</code>: {error.code}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
