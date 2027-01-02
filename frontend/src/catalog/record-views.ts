// The record views the shell does not carry: an asset of its own
// (`record-views.js`), loaded by `LoadedRecordPanel` when a module that has one
// is open. Plain configuration over the client's route tables; `sideEffects` in
// `package.json` keeps the rest of the client out of it. The key is the module
// and the name of the purpose the view runs under.
import type { RecordConfig } from "./record-panel.tsx";
import { ACQUISITION_RECORDS } from "./acquisition-records.ts";
import { EXTRACTION_RECORDS } from "./extraction-records.ts";
import { NATIVE_ACCEPTANCE_RECORDS } from "./native-acceptance-records.ts";
import { SEMANTIC_INTAKE_RECORDS } from "./semantic-intake-records.ts";
import {
  NORMALIZATION_PREVIEW,
  SEMANTIC_EXECUTION,
} from "../knowledge/normalization-records.ts";
import { ACCEPTED_CONTENT } from "../knowledge/content-records.ts";
import { CANDIDATE_RUNS } from "../knowledge/candidate-run-records.ts";
import { ARTIFACT_LINEAGE } from "../knowledge/lineage-records.ts";
import { ASSERTION_RECONCILIATION } from "../knowledge/reconciliation-records.ts";
import { RELATION_PLANS } from "../knowledge/relation-plan-records.ts";
import { REPAIRS } from "../knowledge/repair-records.ts";
import { SOURCE_RECORDS } from "../knowledge/source-records.ts";
import { BARRIER_IMPACT } from "../operations/barrier-impact-records.ts";
import { COMMITS } from "../operations/commit-records.ts";
import { INDEXES } from "../operations/index-records.ts";
import { GENERATIONS, RELEASES } from "../operations/release-records.ts";

const VIEWS: Readonly<Record<string, RecordConfig>> = {
  "catalog/acquisition": ACQUISITION_RECORDS,
  "catalog/extraction": EXTRACTION_RECORDS,
  "catalog/nativeAcceptance": NATIVE_ACCEPTANCE_RECORDS,
  "meaning/semanticIntake": SEMANTIC_INTAKE_RECORDS,
  "meaning/normalization": SEMANTIC_EXECUTION,
  "knowledge/normalization": NORMALIZATION_PREVIEW,
  "knowledge/reconciliation": ASSERTION_RECONCILIATION,
  "knowledge/lineage": ARTIFACT_LINEAGE,
  "knowledge/relations": RELATION_PLANS,
  "knowledge/candidates": CANDIDATE_RUNS,
  "knowledge/repairs": REPAIRS,
  "knowledge/content": ACCEPTED_CONTENT,
  "knowledge/nativeHandles": SOURCE_RECORDS,
  "operations/operations": BARRIER_IMPACT,
  "operations/commits": COMMITS,
  "operations/indexes": INDEXES,
  "operations/releases": GENERATIONS,
  "knowledge/releases": RELEASES,
};
export default VIEWS;
