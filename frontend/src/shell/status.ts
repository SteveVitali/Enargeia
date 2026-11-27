// The shell's status line: one message per read outcome, chosen from the
// refusal a poll reports.
import { ReadError } from "../workbench-client.ts";

export const statusMessages = {
  checking: "Checking current access…",
  current: "Current registration checked.",
  signedOut: "Session ended. Sign in again.",
  sessionCheck:
    "Reload this page to check your session. Sign in again if prompted.",
  browser:
    "Use a browser that sends Fetch Metadata and allows same-origin referrer information for this site. Then reload the workbench.",
  absent: "Registration is inaccessible or absent.",
  unreadable: "The registration response could not be verified.",
  unverified:
    "Current registration is unknown. The response could not be verified.",
  dependency: "A required registration service is unavailable.",
  restricted: "Current access is restricted.",
  unavailable:
    "Current authority could not be verified: the current-control service is not connected.",
  unknown: "Connection lost. Current registration is unknown.",
  closed: "Sign in again to check current access.",
} as const;

export type Status = keyof typeof statusMessages;

export function refusalStatus(error: unknown): Status {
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
