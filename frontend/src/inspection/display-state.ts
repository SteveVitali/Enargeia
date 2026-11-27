// The common display states of an inspected resource, each built only from an
// authoritative observation or an actual typed refusal (E201 §7). A state
// never asserts a resolution its observation does not carry: an unknown effect
// stays unknown, a refused read names its safe reason and owner, and an empty
// frame is distinct from no safe answer.
import type { ReadStatus } from "../workbench-client.ts";

/** A safe prerequisite: what is missing and which service owns it. */
export type Prerequisite = { readonly reason: string; readonly owner: string };

export type DisplayState =
  | { readonly kind: "loading" }
  | { readonly kind: "empty"; readonly frame: string }
  | { readonly kind: "no_safe_answer"; readonly reason: string }
  | { readonly kind: "unknown"; readonly missing: string }
  | {
      readonly kind: "stale";
      readonly observedAt: number;
      readonly base: string;
    }
  | {
      readonly kind: "partial";
      readonly shown: number;
      readonly denominator: number | null;
      readonly omission: string;
      readonly next: string;
    }
  | {
      readonly kind: "conflict";
      readonly base: string;
      readonly intervening: string;
    }
  | ({ readonly kind: "blocked" } & Prerequisite)
  | {
      readonly kind: "outcome_unknown";
      readonly effect: string;
      readonly reconcile: string;
    }
  | {
      readonly kind: "completed";
      readonly effect: string;
      readonly remaining: readonly string[];
    }
  | { readonly kind: "current" };

export type DisplayKind = DisplayState["kind"];

/** The visible, text-only label of each state; colour is never the only cue. */
export const stateLabels: Readonly<Record<DisplayKind, string>> = {
  loading: "Loading",
  empty: "No records",
  no_safe_answer: "No safe answer",
  unknown: "Unknown",
  stale: "Stale",
  partial: "Partial",
  conflict: "Conflict",
  blocked: "Blocked",
  outcome_unknown: "Outcome unknown",
  completed: "Completed",
  current: "Current",
};

// The owner named for each refusal is the service whose absence the typed
// refusal reports, in capability words (conventions rule 31).
const CONTROL: Prerequisite = {
  reason: "Current authority could not be verified.",
  owner: "the current-control service",
};

/**
 * The display state of a registration read status (the shell's mapping of an
 * actual typed refusal, `refusalStatus`). Every refusal removes the previously
 * shown records; none is reported as an empty frame.
 */
export function readDisplay(status: ReadStatus): DisplayState {
  switch (status) {
    case "checking":
      return { kind: "loading" };
    case "current":
      return { kind: "current" };
    case "unavailable":
      return { kind: "blocked", ...CONTROL };
    case "dependency":
      return {
        kind: "blocked",
        reason: "A required registration service is unavailable.",
        owner: "the registration service",
      };
    case "restricted":
      return {
        kind: "blocked",
        reason: "Your current grant does not permit this read.",
        owner: "your access administrator",
      };
    case "browser":
      return {
        kind: "blocked",
        reason: "This browser does not send the required request metadata.",
        owner: "your browser settings",
      };
    case "signedOut":
    case "closed":
    case "sessionCheck":
      return {
        kind: "blocked",
        reason: "No current session is established for this page.",
        owner: "sign-in",
      };
    case "absent":
      return {
        kind: "no_safe_answer",
        reason: "The registration is inaccessible or absent.",
      };
    case "unreadable":
    case "unverified":
      return {
        kind: "unknown",
        missing: "A verifiable registration response.",
      };
    case "unknown":
      return {
        kind: "unknown",
        missing: "A response from the workbench (connection lost).",
      };
  }
}

/**
 * The sentence of a state, for every state but `stale` and `conflict`, whose
 * notices carry a time or version element. An unknown outcome is never
 * reported as a failure or retried; a completion lists its remaining duties.
 */
export function stateText(
  state: Exclude<DisplayState, { kind: "stale" | "conflict" }>,
): string {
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
    case "partial":
      return `Showing ${state.shown} of ${
        state.denominator ?? "an undisclosed total"
      }. Omitted: ${state.omission} Next: ${state.next}`;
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

/** Observations older than this, with no fresher read, are shown as stale. */
export const STALE_AFTER_MS = 90_000;

/**
 * The state of a held observation at `now`: current until `staleAfter` has
 * passed since it was observed, then stale with its observation time and base.
 */
export function observationState(
  observedAt: number,
  base: string,
  now: number,
  staleAfter = STALE_AFTER_MS,
): DisplayState {
  return now - observedAt > staleAfter
    ? { kind: "stale", observedAt, base }
    : { kind: "current" };
}

/** An observation age in words, never rounded down to "now" past 1 second. */
export function ageText(observedAt: number, now: number): string {
  const seconds = Math.max(0, Math.floor((now - observedAt) / 1000));
  if (seconds < 1) return "observed just now";
  if (seconds < 120) return `observed ${seconds} s ago`;
  return `observed ${Math.floor(seconds / 60)} min ago`;
}
