// The words of one work item's separate columns. Each column states only what
// its own evidence says: an unknown active time, wait or cash stays unknown on
// its own and never turns into zero or into another column's value.
import type { WorkInspection } from "../workbench-client.ts";

const seconds = (from: string, to: string) =>
  Math.max(0, Math.round((Date.parse(to) - Date.parse(from)) / 1000));

/** An elapsed time in words, at most two units. */
export function elapsed(total: number): string {
  const days = Math.floor(total / 86400);
  const hours = Math.floor((total % 86400) / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  if (days) return `${days} d ${hours} h`;
  if (hours) return `${hours} h ${minutes} min`;
  if (minutes) return `${minutes} min ${total % 60} s`;
  return `${total} s`;
}

/** The age since the original detection, both on the server's clock. */
export const age = (item: WorkInspection) =>
  elapsed(seconds(item.work.first_detected_at, item.origin_checked_at)) +
  ` since ${item.work.first_detected_at}`;

export const owner = ({ work }: WorkInspection) =>
  work.owner_id ??
  `unowned: ${work.owner_missing_reason ?? "no reason recorded"}`;

export function activeTime({ work_entries: entries }: WorkInspection): string {
  if (!entries.length) return "unknown: no activity is recorded";
  const known = entries.filter((e) => e.active_seconds !== null);
  const total = known.reduce((sum, e) => sum + e.active_seconds!, 0);
  const missing = entries.filter((e) => e.active_seconds === null);
  const recorded = known.length
    ? `${total} s in ${known.length} of ${entries.length} entries`
    : `0 of ${entries.length} entries have a known time`;
  return missing.length
    ? `${recorded}; unknown in ${missing.length} (${missing
        .map((e) => e.missing_reason ?? "no reason recorded")
        .join("; ")})`
    : recorded;
}

export function waiting({ wait_outcome: wait }: WorkInspection): string {
  if (!wait.wait_intervals.length)
    return wait.outcome === "unknown"
      ? "unknown: no wait is recorded"
      : `no interval recorded; outcome ${wait.outcome}`;
  const closed = wait.wait_intervals.filter((i) => i.end !== null);
  const total = closed.reduce((sum, i) => sum + seconds(i.start, i.end!), 0);
  const open = wait.wait_intervals.length - closed.length;
  return (
    (closed.length ? `${elapsed(total)} in ended waits` : "no ended wait") +
    (open ? `; ${open} still open, its length unknown` : "") +
    `; outcome ${wait.outcome}`
  );
}

/** Cash by its original currency; the page says whether entries are linked. */
export function cash(
  { cash_entries: entries }: WorkInspection,
  omitted: readonly string[],
): string {
  if (!entries.length)
    return omitted.includes("cash_entries_unlinked")
      ? "unavailable: no cash entry can be linked to this work"
      : "no cash entry recorded";
  const known = new Map<string, number>();
  let missing = 0;
  for (const entry of entries)
    if (entry.amount_minor === null) missing++;
    else {
      // An estimate is never added to a payment, nor one currency to another.
      const name = `${entry.status} ${entry.direction} ${entry.currency}`;
      known.set(name, (known.get(name) ?? 0) + entry.amount_minor);
    }
  return [
    ...[...known].map(([name, amount]) => `${name} ${amount} minor units`),
    ...(missing ? [`unknown amount in ${missing}`] : []),
  ].join("; ");
}

export const nextReadout = ({ work }: WorkInspection) =>
  work.next_readout_at ?? "none scheduled";

export function closeControl(item: WorkInspection): string {
  const owed = item.unresolved_required_effects.length;
  const why = owed
    ? `${owed} unresolved required effects`
    : "no required effect is unresolved; its origin, a child or another effect prevents it";
  return (
    (item.close_allowed
      ? "closing is allowed"
      : `closing is not allowed (${why})`) +
    "; it never closes the original effect"
  );
}
