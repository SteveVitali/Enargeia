// The outcome of the shell's registration read, as one word per typed
// refusal. The shell words each status for its status line; the inspection
// maps each to a display state. Both import it from the client's public API.
import { ReadError } from "./errors.ts";

export type ReadStatus =
  | "checking"
  | "current"
  | "signedOut"
  | "sessionCheck"
  | "browser"
  | "absent"
  | "unreadable"
  | "unverified"
  | "dependency"
  | "restricted"
  | "unavailable"
  | "unknown"
  | "closed";

/** The status of a failed read: its typed refusal, or `unknown` (no answer). */
export function refusalStatus(error: unknown): ReadStatus {
  if (!(error instanceof ReadError)) return "unknown";
  if (error.status === 401) return "signedOut";
  if (error.status === 404)
    return error.problem?.code === "absent" ? "absent" : "unreadable";
  if (error.status === 503) {
    if (error.problem?.code === "current_authority_unknown")
      return "unavailable";
    if (error.problem?.code === "dependency_unavailable") return "dependency";
    return "unverified";
  }
  if (error.status !== 403) return "unverified";
  if (error.transportCode === "fetch_metadata_required") return "browser";
  if (error.transportCode === "csrf_rejected") return "sessionCheck";
  return error.problem?.code === "forbidden" ? "restricted" : "unverified";
}
