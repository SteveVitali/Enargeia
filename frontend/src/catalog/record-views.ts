// The record views the shell does not carry: an asset of its own
// (`record-views.js`), loaded by `LoadedRecordPanel` when a module that has one
// is open. Plain configuration, so it imports nothing at run time. The key is
// the module and the name of the purpose the view runs under.
import type { RecordConfig } from "./record-panel.tsx";
import { SEMANTIC_INTAKE_RECORDS } from "./semantic-intake-records.ts";
import {
  NORMALIZATION_PREVIEW,
  SEMANTIC_EXECUTION,
} from "../knowledge/normalization-records.ts";

const VIEWS: Readonly<Record<string, RecordConfig>> = {
  "meaning/semanticIntake": SEMANTIC_INTAKE_RECORDS,
  "meaning/normalization": SEMANTIC_EXECUTION,
  "knowledge/normalization": NORMALIZATION_PREVIEW,
};
export default VIEWS;
