// The wire of the catalog module's refresh schedules (C201-UI08), acquisition
// runs (C201-UI09) and evidence (C201-UI11). Each document is the producer's
// closed E201, F2 or C201 body; the server decodes and validates it, so the
// panel shows every member as it is and parses only the E201 envelopes.
import {
  isHistoryEntry,
  isInspected,
  isObject,
  isPage,
  type HistoryEntry,
  type Inspected,
  type Page,
} from "./resources.ts";

export type AcquisitionDocument = Record<string, unknown>;
export const isAcquisitionPage = isPage(isObject);
export const isAcquisitionInspection = isInspected(isObject);
export const isAcquisitionHistory = isPage(isHistoryEntry);
export type AcquisitionPage = Page<AcquisitionDocument>;
export type AcquisitionInspection = Inspected<AcquisitionDocument>;
export type AcquisitionHistory = Page<HistoryEntry>;

/** The three collections and, for each, its item sub-reads. */
export const ACQUISITION_FAMILIES = {
  "refresh-schedules": [],
  runs: ["plan", "partitions", "attempts", "checkpoints"],
  evidence: ["availability"],
} as const;
export type AcquisitionFamily = keyof typeof ACQUISITION_FAMILIES;

/** The command routes by operation (``{id}`` is the selected item). */
export const ACQUISITION_COMMANDS: Record<string, string> = {
  c201_ui08_4: "refresh-schedules",
  c201_ui08_5: "refresh-schedules/{id}/revisions",
  c201_ui08_6: "refresh-schedules/{id}/pause",
  c201_ui08_7: "refresh-schedules/{id}/resume",
  c201_ui08_8: "refresh-schedules/{id}/run-now",
  c201_ui09_8: "runs/{id}/cancel",
  c201_ui09_9: "runs/{id}/resume",
  c201_ui09_10: "runs/{id}/retry",
  c201_ui11_5: "replay-plans",
  c201_ui11_6: "retention-actions",
};
