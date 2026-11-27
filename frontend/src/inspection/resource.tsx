// Resource presentation primitives: the header (identity, version, status,
// observation time), evidence axes, the permission-aware action menu and the
// field-level version difference. Every value is shown as observed; an
// unrecorded value stays "Not recorded", never a default.
import { useId, type Ref as ReactRef } from "react";
import { fieldChanges } from "./bounds.ts";
import { ageText } from "./display-state.ts";

export type ResourceHeaderProps = {
  kind: string;
  id: string;
  version: string;
  /** The status in words, one axis only (e.g. "Designed; no handler connected"). */
  status: string;
  /** Epoch milliseconds of the observation shown, if any. */
  observedAt?: number;
  /** The authority the observation was read under (e.g. its policy epoch). */
  authority?: string;
  /** What the observation does not carry, stated rather than implied. */
  omissions?: string;
  now: number;
  headingRef?: ReactRef<HTMLHeadingElement>;
};

/** The resource header; its heading takes focus when a resource is opened. */
export function ResourceHeader(props: ResourceHeaderProps) {
  const { kind, id, version, status, observedAt, now, headingRef } = props;
  const { authority, omissions } = props;
  return (
    <header className="resource-header">
      <h3 tabIndex={-1} ref={headingRef}>
        {kind} <code>{id}</code>
      </h3>
      <dl>
        <dt>Version</dt>
        <dd>
          <code>{version}</code>
        </dd>
        <dt>Status</dt>
        <dd>{status}</dd>
        <dt>Observed</dt>
        <dd>
          {observedAt === undefined ? (
            "Not observed in this session"
          ) : (
            <>
              <time dateTime={new Date(observedAt).toISOString()}>
                {new Date(observedAt).toLocaleTimeString()}
              </time>{" "}
              ({ageText(observedAt, now)})
            </>
          )}
        </dd>
        {authority && (
          <>
            <dt>Authority</dt>
            <dd>{authority}</dd>
          </>
        )}
        {omissions && (
          <>
            <dt>Not in this observation</dt>
            <dd>{omissions}</dd>
          </>
        )}
      </dl>
    </header>
  );
}

export type EvidenceAxis = {
  readonly label: string;
  readonly value: boolean | null;
};

export const evidenceWords = (value: boolean | null) =>
  value === null ? "Not recorded" : value ? "Yes" : "No";

/** Evidence axes as a native table: one axis per row, in words. */
export function EvidenceSummary({
  caption,
  axes,
}: {
  caption: string;
  axes: readonly EvidenceAxis[];
}) {
  return (
    <table className="evidence">
      <caption>{caption}</caption>
      <thead>
        <tr>
          <th scope="col">Evidence</th>
          <th scope="col">Recorded</th>
        </tr>
      </thead>
      <tbody>
        {axes.map((axis) => (
          <tr key={axis.label}>
            <th scope="row">{axis.label}</th>
            <td>
              <span
                className={
                  "badge " +
                  (axis.value === null
                    ? "unrecorded"
                    : axis.value
                      ? "yes"
                      : "no")
                }
              >
                {evidenceWords(axis.value)}
              </span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export type InspectableAction = {
  readonly operation_id: string;
  readonly state: "available" | "disabled" | "blocked" | "unsupported";
  readonly reason_code: string | null;
  readonly owner: string;
};

// A Map, not an object: a code such as "__proto__" or "constructor" is an
// unknown code, never an inherited property.
const reasons: ReadonlyMap<string, string> = new Map([
  ["handler_unavailable", "no handler is connected for this operation"],
]);

/** A refusal or availability reason in words; an unknown code is quoted. */
export const reasonText = (code: string | null) =>
  code === null ? "no reason given" : (reasons.get(code) ?? `reason ${code}`);

/**
 * The operations a grant lists. Only an available operation with an
 * `onInvoke` handler becomes a control; every other one states its safe
 * prerequisite and owner instead of offering an action.
 */
export function ActionMenu({
  label,
  actions,
  onInvoke,
  disabledReason,
}: {
  label: string;
  actions: readonly InspectableAction[];
  onInvoke?: (operationId: string) => void;
  /** Set while the observation is not current (e.g. stale): no action runs. */
  disabledReason?: string;
}) {
  const why = useId();
  if (!actions.length)
    return <p>No operation is permitted for this resource.</p>;
  return (
    <ul className="actions" aria-label={label}>
      {actions.map((a) => (
        <li key={a.operation_id}>
          {a.state === "available" && onInvoke ? (
            <>
              <button
                disabled={disabledReason !== undefined}
                aria-describedby={
                  disabledReason !== undefined
                    ? why + a.operation_id
                    : undefined
                }
                onClick={() => onInvoke(a.operation_id)}
              >
                Run <code>{a.operation_id}</code>
              </button>
              {disabledReason !== undefined && (
                <span id={why + a.operation_id}> {disabledReason}</span>
              )}
            </>
          ) : (
            <>
              <code>{a.operation_id}</code> · Unavailable ({a.state}):{" "}
              {reasonText(a.reason_code)}. Owner: {a.owner}.
            </>
          )}
        </li>
      ))}
    </ul>
  );
}

/** The changed fields between two labelled observed versions. */
export function VersionDiff({
  before,
  after,
}: {
  before: { label: string; values: Readonly<Record<string, string>> };
  after: { label: string; values: Readonly<Record<string, string>> };
}) {
  const changes = fieldChanges(before.values, after.values);
  if (!changes.length)
    return (
      <p>
        No differences between {before.label} and {after.label}.
      </p>
    );
  return (
    <div
      className="scroll"
      role="region"
      aria-label="Changed fields"
      tabIndex={0}
    >
      <table>
        <caption>
          Changes from {before.label} to {after.label}
        </caption>
        <thead>
          <tr>
            <th scope="col">Field</th>
            <th scope="col">Change</th>
            <th scope="col">Before</th>
            <th scope="col">After</th>
          </tr>
        </thead>
        <tbody>
          {changes.map((c) => (
            <tr key={c.field}>
              <th scope="row">
                <code>{c.field}</code>
              </th>
              <td>{c.change}</td>
              <td>{c.before ?? "—"}</td>
              <td>{c.after ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
