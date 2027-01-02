// The normalization views: RES-C01 in the knowledge module and SEM-C05 in the
// meaning module. Each document is the producer's closed D202 NormalizeResult,
// shown whole: a set of proposals, never accepted. A command is the closed D202
// NormalizeRequest the operator enters; the server decides.
import type { RecordConfig } from "../catalog/record-panel.tsx";

const records = (
  title: string,
  intro: string,
  commands: RecordConfig["commands"],
): RecordConfig => ({
  title,
  intro: `${intro} The list covers the latest 1,000 runs that were kept.`,
  unavailable:
    "Normalization is unavailable: the normalization owner is not connected.",
  service: "the normalization service",
  families: { normalizations: [""] },
  commands,
  listed: true,
  idMember: "run_id",
  filter: "Find a run or one exact result (run identifier or result digest)",
  template: () => ({}),
});

export const NORMALIZATION_PREVIEW = records(
  "Normalization preview",
  "A result is a set of proposals. A preview runs a request and keeps its result; it accepts nothing and does not use up the request's effect.",
  { res_c01_5: "normalizations/preview" },
);

export const SEMANTIC_EXECUTION = records(
  "Semantic execution",
  "An execution runs a request's effect once. Its result is a set of proposals; it accepts nothing.",
  { e201_semantic_execute: "semantic/executions" },
);
