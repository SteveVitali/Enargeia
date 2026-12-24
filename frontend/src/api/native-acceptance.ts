// The wire of the catalog module's coverage and native acceptance (C201-UI13).
// Each document is the producer's closed C201 or F2 body (a coverage
// assessment, an acceptance decision, an accepted native batch with its
// members); the server validates it, so the panel shows every member as it is
// and parses only the E201 envelopes (the acquisition reads' guards).

/** The three collections ("" is the record itself). */
export const NATIVE_ACCEPTANCE_FAMILIES = {
  coverage: [""],
  "acceptance-decisions": [""],
  "native-batches": [""],
} as const;

/** The collections with a list and a history read (a native batch has none). */
export const NATIVE_ACCEPTANCE_LISTED = ["coverage", "acceptance-decisions"];

/** The command routes by operation (both are collection commands). */
export const NATIVE_ACCEPTANCE_COMMANDS: Record<string, string> = {
  c201_ui13_7: "acceptance-proposals",
  c201_ui13_8: "rebaseline-plans",
};
