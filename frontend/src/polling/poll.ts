// The poll loop: cadence, Retry-After and visibility scheduling over the
// workbench reads a source binds to each poll request.
import { copyFailure, ReadError, superseded } from "../api/errors.ts";
import {
  invocations,
  type Invocation,
  type Ownership,
  type PollRequest,
  type ReadDelivery,
} from "./pool.ts";
import type { RetrySchedule } from "./schedule.ts";
import {
  subscribeVisibility,
  type Refresh,
  type Visibility,
} from "./visibility.ts";

export interface Observation {
  state: string;
  terminal: boolean;
  retryAfter: number;
}
export function pollDelay(
  hidden: boolean,
  unchangedMs: number,
  retryAfter: number,
): number {
  return Math.max(
    hidden ? 30000 : unchangedMs >= 60000 ? 10000 : 2000,
    retryAfter,
  );
}

/** Pass the request to each contributing client read. Standalone producers
 * receive a freshness flag. The producer owns T, including class instances.
 * Return fresh mutable state for each observer, or share a read-only value.
 * observe receives that value directly after poll takes its scheduling snapshot. */
export function poll<T extends Observation, Page extends object = object>(
  read:
    | ((request: PollRequest) => Promise<T>)
    | {
        source: (request: PollRequest) => Promise<Page>;
        project: (page: Page) => T | Promise<T>;
      }
    | { standalone: (fresh: boolean) => Promise<T> },
  observe: (value: T, observedAt: number) => void,
  unavailable: (failure: unknown) => void,
  visibility: Visibility,
  now = Date.now,
): () => void {
  let active = true;
  let invocation: Invocation | undefined;
  let previous = "",
    since = now(),
    lastRead = since,
    projectionDeadline = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let cadenceDeadline: number | undefined;
  let presenting = false;
  let projectionScopes: { timing: RetrySchedule; generation: number }[] = [];
  let visibleDuringDelivery: Refresh | undefined;
  const standalone = typeof read !== "function" && "standalone" in read;

  const retireInvocation = () => {
    invocation?.lifetime.abort();
    for (const owner of invocation?.owners ?? []) {
      if (--owner.observers === 0) owner.release?.();
    }
    invocation?.owners.clear();
    if (invocation) {
      invocation.refreshed = undefined;
    }
    invocation = undefined;
  };
  const stop = () => {
    active = false;
    retireInvocation();
    visibleDuringDelivery = freshAtDeadline = undefined;
    projectionScopes = [];
    cadenceDeadline = undefined;
    clearTimeout(timer);
    unsubscribe();
  };
  const schedule = (cadence: number) => {
    clearTimeout(timer);
    cadenceDeadline = cadence;
    const deadline = Math.max(cadence, currentDeadline());
    const remaining = Math.max(0, deadline - now());
    timer = setTimeout(
      () => {
        if (now() < Math.max(cadence, currentDeadline())) schedule(cadence);
        else refresh();
      },
      Math.min(remaining, 2147483647),
    );
  };

  function ownership(
    run: Invocation,
    reporting?: ReadDelivery,
  ): ReturnType<Ownership> | "unbound" {
    if (standalone) return "current";
    if (!run.owners.size) return "unbound";
    let state = reporting?.owner() ?? "current";
    if (state === "closed") return state;
    for (const delivery of run.owners) {
      // Only the error that caused a retirement can report on that generation.
      // Success still requires every contributing read to be current.
      if (
        reporting &&
        delivery !== reporting &&
        delivery.client === reporting.client &&
        delivery.superseded !== "refresh" &&
        delivery.version === reporting.retiredVersion
      )
        continue;
      const owner = delivery.owner();
      if (owner === "closed") return owner;
      if (owner === "replaced") state = owner;
    }
    return state;
  }

  function currentDeadline(batch = freshAtDeadline) {
    let remaining = 0;
    for (const owner of invocation?.owners ?? [])
      if (owner.resource && !(batch && owner.joinable?.(batch)))
        remaining = Math.max(remaining, owner.timing.remaining(owner.resource));
    return Math.max(
      remaining ? now() + remaining : 0,
      projectionScopes.every(
        ({ timing, generation }) => timing.generation === generation,
      )
        ? projectionDeadline
        : 0,
    );
  }

  function visibilityChanged(batch: Refresh) {
    if (!active) return;
    if (presenting) {
      if (!visibility.hidden) visibleDuringDelivery = batch;
      return;
    }
    const deadline = currentDeadline(batch);
    if (visibility.hidden) {
      // A source still waiting to send its GET already has a wake-up.
      // Replacing it with a hidden cadence tick would drop its fresh intent.
      if (!invocation?.waiting || cadenceDeadline !== undefined)
        schedule(lastRead + 30000);
    } else if (now() >= deadline) refresh(batch);
    else {
      // The eventual timer read must retain the fresh-visibility intent.
      freshAtDeadline = batch;
      schedule(0);
    }
  }

  let freshAtDeadline: Refresh | undefined;
  function refresh(batch = freshAtDeadline) {
    if (!active) return;
    clearTimeout(timer);
    cadenceDeadline = undefined;
    projectionDeadline = 0;
    projectionScopes = [];
    retireInvocation();
    const run: Invocation = {
      owners: new Set(),
      waiting: 0,
      refreshed: batch,
      lifetime: new AbortController(),
      reschedule: () =>
        queueMicrotask(() => {
          if (active && invocation === run && cadenceDeadline !== undefined)
            schedule(cadenceDeadline);
        }),
    };
    invocation = run;
    const current = () => active && invocation === run;
    const request = Object.freeze({ fresh: batch !== undefined });
    freshAtDeadline = undefined;
    invocations.set(request, run);

    const present = (
      terminal: boolean,
      after: number,
      callback: () => void,
      reporting?: ReadDelivery,
    ) => {
      // Capture the producer's scheduling decision before entering application code.
      const contributors = reporting ? [reporting] : [...run.owners];
      // Forwarding a wire interval does not start it over at presentation.
      // A producer can also request a distinct delay for its own projection.
      if (
        after > 0 &&
        !contributors.some((owner) => owner.retryAfter === after)
      ) {
        projectionDeadline = lastRead + after;
        projectionScopes = contributors.map(({ timing }) => ({
          timing,
          generation: timing.generation,
        }));
      }
      presenting = true;
      visibleDuringDelivery = undefined;
      try {
        callback();
      } finally {
        presenting = false;
        if (current()) {
          const state = ownership(run, reporting);
          if (
            state === "unbound" ||
            state === "closed" ||
            (state === "current" && terminal)
          )
            stop();
          else {
            if (state === "replaced") {
              previous = "";
              since = lastRead;
            }
            if (visibleDuringDelivery && !visibility.hidden)
              visibilityChanged(visibleDuringDelivery);
            else if (freshAtDeadline && !visibility.hidden) schedule(0);
            else
              schedule(
                lastRead + pollDelay(visibility.hidden, lastRead - since, 0),
              );
          }
        }
      }
    };
    const failed = (
      failure: unknown,
      replacedStatus = 409,
      reporting?: ReadDelivery,
    ) => {
      if (!current()) return;
      let error = failure;
      if (
        ownership(run, reporting) === "current" &&
        (failure instanceof ReadError || reporting?.failure)
      ) {
        try {
          error = copyFailure(
            reporting?.failure ? reporting.failure.snapshot : failure,
          );
        } catch (snapshotError) {
          error = snapshotError;
        }
      }
      const observedAt = now();
      if (!current()) return;
      const state = ownership(run, reporting);
      if (state === "unbound")
        error = new ReadError(
          502,
          "Poll source did not bind a workbench read.",
        );
      else if (state !== "current")
        error = new ReadError(
          state === "closed" ? 401 : replacedStatus,
          "Session or realm changed.",
        );
      lastRead = observedAt;
      present(
        error instanceof ReadError &&
          [401, 403, 404, 503].includes(error.status),
        error instanceof ReadError ? error.retryAfter : 0,
        () => unavailable(error),
        reporting,
      );
    };
    const diagnostic = () => {
      for (const owner of run.owners) {
        const refused =
          owner.currentRefusal() ?? (owner.diagnostic ? owner : undefined);
        if (refused) return refused;
      }
      return undefined;
    };
    const rejected = (error: unknown) => {
      if (!current()) return;
      // A scope-losing response and all reads retired by it share one bounded
      // decode. Its rejection identifies a cancelled pending body.
      const reporting = diagnostic();
      if (reporting?.diagnostic) {
        void reporting.diagnostic.then(
          (cause) => failed(cause, 409, reporting),
          (cause) => failed(cause, 401, reporting),
        );
      } else {
        const origin = [...run.owners].find(
          (owner) => owner.failure && Object.is(owner.failure.reason, error),
        );
        failed(error, 409, origin);
      }
    };
    let result: Promise<T>;
    try {
      if (typeof read === "function") result = read(request);
      else if ("standalone" in read) result = read.standalone(request.fresh);
      else
        result = read.source(request).then((page) => {
          if (!current() || ownership(run) !== "current" || diagnostic())
            throw superseded();
          return read.project(page);
        });
    } catch (error) {
      result = Promise.reject(error);
    }
    void result.then((value) => {
      if (!current()) return;
      if (diagnostic() || ownership(run) !== "current") {
        rejected(undefined);
        return;
      }
      // Projection properties may themselves be accessors. Take a scheduling
      // snapshot, then check ownership at the actual presentation boundary.
      let state: string, terminal: boolean, retryAfter: number;
      try {
        ({ state, terminal, retryAfter } = value);
      } catch (error) {
        rejected(error);
        return;
      }
      const observedAt = now();
      if (!current()) return;
      if (ownership(run) !== "current" || diagnostic()) {
        rejected(undefined);
        return;
      }
      lastRead = observedAt;
      if (state !== previous) {
        previous = state;
        since = observedAt;
      }
      present(terminal, retryAfter, () => observe(value, observedAt));
    }, rejected);
  }
  const unsubscribe = subscribeVisibility(visibility, visibilityChanged);
  refresh();
  return stop;
}
