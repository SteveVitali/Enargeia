// The wire of the catalog module's documents, pages, segments, extraction runs
// and source locators (C201-UI12). Each document is the producer's closed C201
// body; the server decodes and validates it, so the panel shows every member as
// it is and parses only the E201 envelopes (the acquisition reads' guards).

/** The two collections and their parts ("" is the record itself). */
export const EXTRACTION_FAMILIES = {
  documents: ["", "pages", "segments", "extractions"],
  locators: ["resolve"],
} as const;

/** The command routes by operation (both are collection commands). */
export const EXTRACTION_COMMANDS: Record<string, string> = {
  c201_ui12_5: "extraction-plans",
  c201_ui12_6: "extraction-reviews",
};
