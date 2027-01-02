// The candidate run view: RES-C02 in the knowledge module. A run says which pairs
// of entities are worth judging, and for every pass and partition what was
// searched and what was not. It matches nothing. Each row of the account is a
// member of its own here, and a number that nobody can know is called unknown.
import type { RecordConfig } from "../catalog/record-panel.tsx";

type Body = Readonly<Record<string, unknown>>;

// The closed task, blank: only its caller can say what is to be searched.
const TASK = {
  contract_type: "ResolutionTask",
  task_id: "",
  effect_key: "",
  base_snapshot: [],
  relation: null,
  eligible_population_manifest: null,
  valid_scope: {
    shape: "state_interval",
    lower: null,
    upper: null,
    lower_state: "unbounded",
    upper_state: "unbounded",
    bounds: "[)",
    uncertainty_reason: null,
  },
  policy_ref: null,
  feature_program_ref: null,
  blocking_policy_ref: null,
  limits: null,
  root_budget_id: "",
};

export const CANDIDATE_RUNS: RecordConfig = {
  title: "Resolution candidates",
  intro:
    "Pairs of entities that share a declared key and are worth judging. A candidate is no match, and a pair that is not here may still be one entity. Each pass and partition says what it searched, what had no key, and how many pairs it left out. A search that is not complete never says that there is nothing to find. To continue one that stopped, send the same task again.",
  unavailable:
    "Resolution candidates are unavailable: the candidate owner is not connected.",
  service: "the resolution candidates",
  families: { "resolution-candidates": [""] },
  commands: { res_c02_5: "resolution-candidates/runs" },
  listed: true,
  idMember: "run_id",
  filter: "Find by the identifier of a run or a task, or by an outcome",
  shown: ({ document }) => {
    const { passes, ...rest } = document;
    const rows = (Array.isArray(passes) ? passes : []) as readonly Body[];
    const account = rows.map(({ pass_id, partition_id, ...row }) => [
      `pass ${String(pass_id)}, partition ${String(partition_id)}`,
      { ...row, unsearched_pair_count: row.unsearched_pair_count ?? "unknown" },
    ]);
    return {
      document: {
        ...rest,
        ...(Object.fromEntries(account) as Record<string, unknown>),
      },
      opens: [],
    };
  },
  template: () => TASK,
};
