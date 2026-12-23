// What every job, budget, origin, cost and work view shows the same way: exact
// references, the fields of a record, the caller's current permission on it,
// and a record kept on screen while its path is read again.
import { useEffect, useRef, useState, type ReactNode } from "react";
import type {
  CommandClient,
  OriginRef,
  ResourceState,
} from "../workbench-client.ts";
import { STALE_AFTER_MS, StateNotice } from "../workbench-inspection.ts";
import { ReadNotice, useRead, type Read } from "../workbench-commands.ts";
import type { ActionAvailability, Ref } from "../wire.generated.ts";

export const words = (code: string | null) => (code ?? "").replaceAll("_", " ");

/** An exact reference, with its version and digest when it has them. */
export function refWords(ref: Ref | null): string {
  if (!ref) return "none";
  return "version" in ref
    ? `${ref.kind} ${ref.id} version ${ref.version} digest ${ref.digest}`
    : `${ref.kind} ${ref.id} (unversioned)`;
}

export const refList = (refs: readonly Ref[]) =>
  refs.length ? refs.map(refWords).join("; ") : "none";

/** An actual origin by its own kind and identifiers. */
export function originWords(ref: OriginRef): string {
  const { kind, ...parts } = ref;
  return [
    words(kind),
    ...Object.entries(parts).map(([k, v]) => `${words(k)} ${v ?? "none"}`),
  ].join(", ");
}

export type Fact = readonly [name: string, value: ReactNode, field?: string];

/** The fields of one record; a null value must be worded by its owner. */
export function Facts({ rows }: { rows: readonly Fact[] }) {
  return (
    <dl>
      {rows.map(([name, value, field]) => (
        <div key={name}>
          <dt>{name}</dt>
          <dd data-field={field}>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

const actionWords: Record<string, string> = {
  arch_c11_4: "Pause",
  arch_c11_5: "Resume",
  arch_c11_6: "Cancel the cancellation scope",
  arch_c11_7: "Dispatch now (retry)",
  arch_c11_8: "Reconcile the unknown effect",
  arch_c12_5: "Record a budget decision",
  c201_ui10_3: "Propose a rate policy",
  c201_ui10_4: "Act on the circuit",
  c201_ui16_6: "Record a budget revision",
};

export const actionOf = (
  state: ResourceState,
  operation: string,
): ActionAvailability | undefined =>
  state.actions.find((a) => a.operation_id === operation);

/** The caller's actual scoped permission: every action's state and reason. */
export function Actions({ state }: { state: ResourceState }) {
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
          {a.state === "blocked" ? `; safe owner: ${a.owner_role}` : ""}
        </li>
      ))}
    </ul>
  );
}

/** The head, observation and omissions of one read record. */
export function stateFacts(state: ResourceState): Fact[] {
  return [
    ["Head reference", refWords(state.ref), "head"],
    ["Head", state.etag, "etag"],
    ["Lifecycle", state.lifecycle],
    ["Availability", state.availability],
    ["Omitted", state.omissions.map(words).join(", ") || "nothing"],
    [
      "Observed",
      <>
        <time dateTime={state.observed_at}>{state.observed_at}</time> (policy
        epoch {state.policy_epoch})
      </>,
    ],
  ];
}

/** What a read last answered for its path, kept while the path is read again. */
export function useHeld<T>(
  client: CommandClient,
  path: string | null,
  accepts: (v: unknown) => v is T,
  generation: number,
) {
  const read = useRead(client, path, accepts, generation);
  const held = useRef<{ path: string; value: T; at: number }>(undefined);
  if (read?.kind === "current" && path !== null) {
    if (held.current?.value !== read.value)
      held.current = { path, value: read.value, at: Date.now() };
  } else if (read?.kind !== "loading" || held.current?.path !== path)
    held.current = undefined; // a refusal removes the record
  return { read, held: held.current };
}

function useStale(at: number | undefined): boolean {
  const [, tick] = useState(0);
  useEffect(() => {
    if (at === undefined) return;
    const left = at + STALE_AFTER_MS - Date.now();
    const timer = setTimeout(() => tick((n) => n + 1), Math.max(0, left) + 1);
    return () => clearTimeout(timer);
  }, [at]);
  return at !== undefined && Date.now() - at > STALE_AFTER_MS;
}

/**
 * One inspected record. Its heading stays through every read and takes focus
 * when the record is opened; a refused read shows only the refusal. A record
 * being read again, or last read too long ago, is shown as it was with its
 * base, and `children` learns that nothing may be submitted from it (`fresh`).
 */
export function HeldRecord<T>({
  heading,
  read,
  held,
  base,
  onRead,
  children,
}: {
  heading: string;
  read: Read<T> | null;
  held: { readonly value: T; readonly at: number } | undefined;
  base: (value: T) => string;
  onRead: () => void;
  children: (value: T, fresh: boolean) => ReactNode;
}) {
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => title.current?.focus(), []);
  const stale = useStale(held?.at);
  return (
    <section aria-label={heading} className="panel">
      <h3 tabIndex={-1} ref={title}>
        {heading}
      </h3>
      {read && read.kind !== "current" && <ReadNotice read={read} />}
      {held && stale && (
        <>
          <StateNotice
            state={{
              kind: "stale",
              observedAt: held.at,
              base: base(held.value),
            }}
          />
          <button type="button" onClick={onRead}>
            Read the current state
          </button>
        </>
      )}
      {held && children(held.value, read?.kind === "current" && !stale)}
    </section>
  );
}
