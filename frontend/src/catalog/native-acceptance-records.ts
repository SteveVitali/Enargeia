// The catalog module's coverage and native acceptance (C201-UI13): a run's
// independent coverage verdicts with the decision they support, the immutable
// F2 acceptance decisions, and an accepted native batch with its member
// observations (native preservation only, never meaning). A proposal names the
// staged batch, its store sidecar and parse manifest; its job decides it. The
// dedicated proposal and rebaseline forms are owed.
import {
  NATIVE_ACCEPTANCE_COMMANDS,
  NATIVE_ACCEPTANCE_FAMILIES,
  NATIVE_ACCEPTANCE_LISTED,
} from "../workbench-client.ts";
import type { RecordConfig } from "./record-panel.tsx";

export const NATIVE_ACCEPTANCE_RECORDS: RecordConfig = {
  title: "Coverage and native acceptance",
  intro: "A missing required partition never advances the comparable head.",
  unavailable:
    "Coverage and native acceptance are unavailable: the native acceptance owner is not connected.",
  service: "the native acceptance service",
  families: NATIVE_ACCEPTANCE_FAMILIES,
  commands: NATIVE_ACCEPTANCE_COMMANDS,
  listed: NATIVE_ACCEPTANCE_LISTED,
  template: () => ({}),
};
