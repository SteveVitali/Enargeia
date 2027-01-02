// The operations module's commits and dependencies (ARCH-C03): each accepted
// commit group's receipt (its members, jobs, fences, outboxes, input vector
// and cumulative frontier) by group identifier, its immutable history with the
// outboxes still owed, and the accepted lineage edges. The commit is the closed
// D201 CanonicalChangeProposal sent through the shared protocol; the server
// decides, and it is refused while no change subtype is installed. The
// dedicated proposal, sidecar and partition views are owed.
import type { RecordConfig } from "../catalog/record-panel.tsx";
import { COMMIT_COMMANDS, COMMIT_FAMILIES } from "../workbench-client.ts";

export const COMMITS: RecordConfig = {
  title: "Commits and dependencies",
  intro: "A commit group is accepted whole or not at all.",
  unavailable:
    "Commits are unavailable: the canonical commit owner is not connected.",
  service: "the canonical transaction service",
  families: COMMIT_FAMILIES,
  commands: COMMIT_COMMANDS,
  listed: true,
  template: () => ({}),
};
