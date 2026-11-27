// The shell's status line: one message per read outcome (`ReadStatus`, the
// client's mapping of the refusal a poll reports).
import type { ReadStatus } from "../workbench-client.ts";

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
} as const satisfies Record<ReadStatus, string>;
