// Read pooling: shared reads per physical resource, the delivery each read
// reports through, and the poll invocations that observe those deliveries.
import type { ReadError } from "../api/errors.ts";
import { RetrySchedule } from "./schedule.ts";
import type { Refresh } from "./visibility.ts";

export type Ownership = () => "current" | "replaced" | "closed";
export type ReadDelivery = {
  // The client that created the delivery, compared by identity only.
  client: object;
  owner: Ownership;
  currentRefusal: () => ReadDelivery | undefined;
  timing: RetrySchedule;
  resource?: string;
  joinable?: (batch: Refresh) => boolean;
  version: number;
  observers: number;
  release?: () => void;
  retryAfter?: number;
  retiredVersion?: number;
  failure?: { reason: unknown; snapshot: unknown };
  superseded?: "ordinary" | "refresh";
  diagnostic?: Promise<ReadError>;
};
export type SharedRead<T> = {
  promise: Promise<T>;
  delivery: ReadDelivery;
  startedAfter: number;
  pollEligibleAt: number;
  visible: boolean;
  retire: () => void;
};

// Keep a visible read shareable through asynchronous source composition. A
// later physical read invalidates it via the normal per-resource ownership check.
export class ReadPool<T> extends Map<string, SharedRead<T>> {
  readonly timing = new RetrySchedule();
  private readonly observed = new Map<string, SharedRead<T>>();
  override clear() {
    super.clear();
    this.observed.clear();
  }

  available(resource: string, refresh?: Refresh) {
    const read = this.get(resource) ?? (refresh && this.observed.get(resource));
    if (
      read &&
      (!refresh || read.startedAfter >= refresh) &&
      read.delivery.owner() === "current"
    )
      return read;
    return undefined;
  }

  canJoinDuringBackoff(resource: string, refresh?: Refresh): boolean {
    // A direct GET may start early. After its original deadline, peers can
    // share this delivery even when the response sets a new wait for another GET.
    const read = this.available(resource, refresh);
    return !!read && Date.now() >= read.pollEligibleAt;
  }

  override set(resource: string, read: SharedRead<T>): this {
    super.set(resource, read);
    this.timing.dispatchEvent(new Event("change"));
    return this;
  }

  hold(resource: string, read: SharedRead<T>) {
    this.observed.set(resource, read);
    read.delivery.release = () => {
      if (this.observed.get(resource) === read) this.observed.delete(resource);
    };
    this.timing.dispatchEvent(new Event("change"));
  }
}

// The request follows the caller through awaits, including before starting a GET.
// Only the client binds a request. Projected values and thrown values carry no authority.
export interface PollRequest {
  readonly fresh: boolean;
}
export type Invocation = {
  owners: Set<ReadDelivery>;
  waiting: number;
  lifetime: AbortController;
  refreshed?: Refresh;
  reschedule: () => void;
};
export const invocations = new WeakMap<PollRequest, Invocation>();
