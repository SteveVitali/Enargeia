// The knowledge module's source-record drawer (ARCH-C09): one registered D201
// SourceRecordHandleV2 by identifier, as a native identity record only (never
// an entity or a mapping decision), with its E201 state and the link to its
// registration's commit group. Read only; the dedicated subject, source-link,
// projection and support views are owed.
import type { RecordConfig } from "../catalog/record-panel.tsx";
import { NATIVE_HANDLE_FAMILIES } from "../workbench-client.ts";

export const SOURCE_RECORDS: RecordConfig = {
  title: "Source records",
  intro: "A source record is native identity only, not an entity.",
  unavailable:
    "Source records are unavailable: the native handle owner is not connected.",
  service: "the native handle service",
  families: NATIVE_HANDLE_FAMILIES,
  commands: {},
  listed: false,
  template: () => ({}),
};
