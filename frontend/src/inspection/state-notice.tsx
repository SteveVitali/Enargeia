// Text presentations of display states, progress and remaining duties. None
// of them is a live region: the shell's status line announces read
// transitions once, so a re-render here never repeats an announcement.
import { stateLabels, type DisplayState } from "./display-state.ts";

function Clock({ at }: { at: number }) {
  return (
    <time dateTime={new Date(at).toISOString()}>
      {new Date(at).toLocaleTimeString()}
    </time>
  );
}

function detail(state: DisplayState) {
  switch (state.kind) {
    case "loading":
      return "Reading the current registration…";
    case "current":
      return "Shown from the current observation.";
    case "empty":
      return `No records in ${state.frame}.`;
    case "no_safe_answer":
      return `${state.reason} Nothing can be shown safely.`;
    case "unknown":
      return `Missing evidence: ${state.missing} Nothing is shown in its place.`;
    case "stale":
      return (
        <>
          Last observed at <Clock at={state.observedAt} /> on base{" "}
          <code>{state.base}</code>. Actions that depend on current state are
          disabled until the next current read.
        </>
      );
    case "partial":
      return `Showing ${state.shown} of ${
        state.denominator ?? "an undisclosed total"
      }. Omitted: ${state.omission} Next: ${state.next}`;
    case "conflict":
      return (
        <>
          The base changed from <code>{state.base}</code> to{" "}
          <code>{state.intervening}</code> while you were editing. Your draft is
          kept; review it against the current version before applying.
        </>
      );
    case "blocked":
      return `${state.reason} Safe prerequisite owner: ${state.owner}.`;
    case "outcome_unknown":
      return `Effect: ${state.effect}. Its outcome is unknown; it is not reported as failed and is not retried. Reconcile: ${state.reconcile}`;
    case "completed":
      return `Effect: ${state.effect}. Remaining duties: ${
        state.remaining.length ? state.remaining.join("; ") : "none recorded"
      }.`;
  }
}

/** One display state as a labelled, colour-independent notice. */
export function StateNotice({ state }: { state: DisplayState }) {
  return (
    <div
      className={"state state-" + state.kind}
      aria-busy={state.kind === "loading" || undefined}
      data-state={state.kind}
    >
      <strong>{stateLabels[state.kind]}:</strong> {detail(state)}
    </div>
  );
}

export type Progress = {
  readonly completed: number;
  /** `null` when the total is unknown or not disclosed; never guessed. */
  readonly total: number | null;
  readonly unit: string;
};

/** Progress against a known total, or a count against an unknown one. */
export function ProgressLedger({
  label,
  progress,
}: {
  label: string;
  progress: Progress;
}) {
  const { completed, total, unit } = progress;
  return (
    <p className="ledger">
      <strong>{label}:</strong>{" "}
      {total === null
        ? `${completed} ${unit}; the total is not disclosed.`
        : `${completed} of ${total} ${unit}.`}
      {total !== null && total > 0 && (
        <progress value={completed} max={total} aria-label={label} />
      )}
    </p>
  );
}

export type Duty = {
  readonly duty: string;
  readonly owner: string;
  readonly state: string;
};

/** Outstanding obligations with their owner; an empty list says so. */
export function ObligationPanel({
  heading,
  duties,
}: {
  heading: string;
  duties: readonly Duty[];
}) {
  return (
    <section className="obligations" aria-label={heading}>
      <h4>{heading}</h4>
      {duties.length ? (
        <ul>
          {duties.map((d) => (
            <li key={d.duty + d.owner}>
              {d.duty} — {d.state}. Owner: {d.owner}.
            </li>
          ))}
        </ul>
      ) : (
        <p>No outstanding duty is recorded in this observation.</p>
      )}
    </section>
  );
}
