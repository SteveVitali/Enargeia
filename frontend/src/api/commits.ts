// The wire of the operations module's commit groups (ARCH-C03). Each document
// is the producer's closed D201 CommitGroupReceipt or LineageEdge; the server
// validates it, so the panel shows every member as it is and parses only the
// E201 envelopes (the acquisition reads' guards).

/** The one collection and its parts ("" is the receipt itself). */
export const COMMIT_FAMILIES = {
  commits: ["", "dependencies"],
} as const;

/** The command route by operation (a collection command). */
export const COMMIT_COMMANDS: Record<string, string> = {
  e201_canonical_commit: "commits",
};
