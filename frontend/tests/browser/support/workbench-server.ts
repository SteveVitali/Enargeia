import { spawn } from "node:child_process";
import { once } from "node:events";
import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { createInterface } from "node:readline";

/** The repository root (this file is frontend/tests/browser/support/). */
export const REPOSITORY_ROOT = resolve(import.meta.dirname, "../../../..");

// The Python test server, run as a module from the repository root
// (tests/support/workbench_server.py; tests/engine/workbench/test_workbench_server.py checks it).
const WORKBENCH_SERVER_MODULE = "tests.support.workbench_server";

/**
 * The server's commands, one JSON object per stdin line. The Python `Op` enum
 * in tests/support/workbench_server.py names the same set (checked by
 * tests/engine/workbench/test_workbench_server.py).
 */
/** One staged native intake: its closed proposal request and identifiers. */
type StagedIntake = {
  input: Record<string, unknown>;
  coverage: string;
  decision: string;
  batch: string;
};

export type ServerCommand =
  | { op: "delivery"; mailbox: string; path: "/verify" | "/recover" }
  | { op: "render_ack"; request_id: string }
  | { op: "enable"; mailbox: string; password: string }
  | { op: "disable" }
  | { op: "expire_registration" }
  | { op: "hide_capabilities" }
  | { op: "deny_registration" }
  | { op: "stall_refusal" }
  | { op: "release_refusal" }
  | { op: "peer_closed" }
  | { op: "widen" }
  | { op: "advance_epoch" }
  | { op: "connect_commands"; mailbox: string; password: string }
  | { op: "connect_operations"; mailbox: string; password: string }
  | { op: "prepare_control"; scope: string; action: string; available: boolean }
  | { op: "lose_control_answer" }
  | { op: "fence_deployment" }
  | { op: "reset_only_recovery" }
  | { op: "revoke_control" }
  | { op: "connect_ontology"; mailbox: string; password: string }
  | { op: "lose_ontology_answer" }
  | { op: "revoke_meaning"; permission: string }
  | { op: "advance_meaning_epoch" }
  | { op: "connect_jobs"; mailbox: string; password: string }
  | { op: "revoke_jobs"; permission: string }
  | { op: "connect_job_producers" }
  | { op: "admit_jobs"; count: number }
  | { op: "hold_exhausted_job" }
  | { op: "connect_containment"; mailbox: string; password: string }
  | { op: "revoke_containment"; permission: string }
  | { op: "connect_catalog"; mailbox: string; password: string }
  | { op: "connect_admission"; mailbox: string; password: string }
  | { op: "lose_admission_answer" }
  | { op: "connect_discovery"; mailbox: string; password: string }
  | { op: "run_discovery" }
  | { op: "connect_native_contracts"; mailbox: string; password: string }
  | { op: "observe_capability" }
  | { op: "lose_native_contracts_answer" }
  | { op: "connect_acquisition"; mailbox: string; password: string }
  | { op: "run_acquisition" }
  | { op: "lose_acquisition_answer" }
  | { op: "connect_extraction"; mailbox: string; password: string }
  | { op: "execute_extraction" }
  | { op: "connect_commits"; mailbox: string; password: string }
  | { op: "lose_commits_answer" }
  | { op: "connect_normalization"; mailbox: string; password: string }
  | { op: "lose_normalization_answer" }
  | { op: "judge_normalization_use"; answer: string }
  | { op: "connect_reconciliation"; mailbox: string; password: string }
  | { op: "judge_assertion_use"; assertion: string; answer: string }
  | { op: "connect_lineage"; mailbox: string; password: string; empty: boolean }
  | { op: "lose_lineage_answer" }
  | { op: "contain_scope"; scope: string }
  | { op: "connect_content"; mailbox: string; password: string }
  | { op: "spoil_content"; partition: string; how: string }
  | { op: "connect_relations"; mailbox: string; password: string }
  | { op: "connect_indexes"; mailbox: string; password: string }
  | { op: "end_index_operation"; code: string }
  | { op: "lose_indexes_answer" }
  | { op: "connect_releases"; mailbox: string; password: string }
  | { op: "end_release_operation"; code: string }
  | { op: "lose_releases_answer" }
  | { op: "connect_candidates"; mailbox: string; password: string }
  | { op: "end_candidate_run"; rows: number | null }
  | { op: "connect_repairs"; mailbox: string; password: string }
  | { op: "stale_commit_head" }
  | { op: "connect_native_handles"; mailbox: string; password: string }
  | { op: "connect_native_acceptance"; mailbox: string; password: string }
  | { op: "decide_native_acceptance" }
  | { op: "lose_native_acceptance_answer" }
  | { op: "lose_catalog_answer" }
  | { op: "revoke_catalog"; permission: string }
  | { op: "advance_catalog_epoch" }
  | { op: "add_review_candidate"; id: string };

/** Each command's reply line. */
type Replies = {
  delivery: { code: string | null };
  render_ack: { supported: boolean; html: string };
  enable: { ok: true };
  disable: { ok: true };
  expire_registration: { ok: true };
  hide_capabilities: { ok: true };
  deny_registration: { ok: true };
  stall_refusal: { ok: true };
  release_refusal: { pending: boolean };
  peer_closed: { closed: boolean };
  widen: { ok: true };
  advance_epoch: { ok: true };
  connect_commands: { ok: true };
  connect_operations: { ok: true };
  connect_ontology: { ok: true };
  lose_ontology_answer: { ok: true };
  revoke_meaning: { ok: true };
  advance_meaning_epoch: { ok: true };
  connect_jobs: { ok: true };
  revoke_jobs: { ok: true };
  connect_job_producers: { ok: true };
  admit_jobs: { ok: true };
  hold_exhausted_job: { ok: true };
  connect_containment: { ok: true };
  revoke_containment: { ok: true };
  connect_catalog: { ok: true };
  connect_admission: {
    candidate: string;
    resource: {
      schema_uri: string;
      kind: string;
      id: string;
      version: string;
      digest: string;
    };
    epoch: number;
    principal: string;
  };
  lose_admission_answer: { ok: true };
  connect_discovery: {
    seed_object: string;
    ranking_policy: Record<string, unknown>;
    use: { schema_uri: string; kind: string; id: string };
    cell: {
      kind: string;
      id: string;
      version: string;
      digest: { algorithm: string; hex: string; subject: string };
    };
  };
  run_discovery: { ok: true };
  connect_native_contracts: {
    connector: {
      schema_uri: string;
      kind: string;
      id: string;
      version: string;
      digest: string;
    };
    stream: Record<string, unknown>;
    probe: Record<string, unknown>;
  };
  observe_capability: {
    schema_ref: Record<string, unknown>;
    capability: Record<string, unknown>;
  };
  lose_native_contracts_answer: { ok: true };
  connect_acquisition: { schedule: Record<string, unknown> };
  run_acquisition: { ok: true };
  lose_acquisition_answer: { ok: true };
  connect_extraction: {
    document: string;
    run: string;
    plan: Record<string, unknown>;
    authority: Record<string, unknown>[];
  };
  execute_extraction: { ok: true };
  connect_commits: { proposal: Record<string, unknown>; root: string };
  lose_commits_answer: { ok: true };
  connect_normalization: { input: Record<string, unknown>; root: string };
  lose_normalization_answer: { ok: true };
  judge_normalization_use: { ok: true };
  connect_reconciliation: { question: string };
  judge_assertion_use: { ok: true };
  connect_lineage: { base: string; middle: string; last: string };
  lose_lineage_answer: { ok: true };
  contain_scope: { ok: true };
  connect_content: { ok: true };
  spoil_content: { ok: true };
  connect_relations: Record<
    | "supported"
    | "abstained"
    | "candidate"
    | "contradicted"
    | "unknown"
    | "applied",
    string
  >;
  connect_indexes: { ok: true };
  end_index_operation: { ok: true };
  lose_indexes_answer: { ok: true };
  connect_releases: { ok: true };
  end_release_operation: { ok: true };
  lose_releases_answer: { ok: true };
  connect_candidates: { ok: true };
  end_candidate_run: { ok: true };
  connect_repairs: { principal: string };
  stale_commit_head: { ok: true };
  connect_native_handles: { ok: true; handles: string[] };
  connect_native_acceptance: {
    complete: StagedIntake;
    conflicting: StagedIntake;
    root: string;
  };
  decide_native_acceptance: { decided: number };
  lose_native_acceptance_answer: { ok: true };
  lose_catalog_answer: { ok: true };
  revoke_catalog: { ok: true };
  advance_catalog_epoch: { ok: true };
  add_review_candidate: {
    candidate: Record<string, string>;
    rubric: Record<string, string>;
    readout: Record<string, string>;
    impact: Record<string, string>;
  };
  prepare_control: {
    ref: {
      schema_uri: string;
      kind: string;
      id: string;
      version: string;
      digest: string;
    };
  };
  lose_control_answer: { ok: true };
  fence_deployment: { ok: true };
  reset_only_recovery: { ok: true };
  revoke_control: { ok: true };
};

export type ServerReply<C extends ServerCommand> = Replies[C["op"]];

export type WorkbenchServer = {
  origin: string;
  command<C extends ServerCommand>(command: C): Promise<ServerReply<C>>;
};

/**
 * The project's Python interpreter: uv's project environment
 * (`UV_PROJECT_ENVIRONMENT`, relative to the repository root) or `.venv`.
 */
export function projectPython(env = process.env) {
  const venv = resolve(REPOSITORY_ROOT, env.UV_PROJECT_ENVIRONMENT || ".venv");
  const python = resolve(venv, "bin/python");
  if (!existsSync(python))
    throw Error(`No project interpreter at ${python}; run make setup.`);
  return python;
}

/**
 * Start the workbench test server; `stop` closes its command pipe and waits
 * for it to exit.
 */
export async function startWorkbenchServer() {
  const proc = spawn(projectPython(), ["-u", "-m", WORKBENCH_SERVER_MODULE], {
    cwd: REPOSITORY_ROOT,
    stdio: ["pipe", "pipe", "inherit"],
  });
  const lines = createInterface({ input: proc.stdout })[Symbol.asyncIterator]();
  const read = async (): Promise<unknown> => {
    const next = await lines.next();
    if (next.done) throw Error("Workbench test server closed");
    return JSON.parse(next.value);
  };
  const closed = once(proc, "close");
  const stop = async () => {
    proc.stdin.end();
    await closed;
  };
  try {
    const { origin } = (await read()) as { origin?: string };
    if (!origin) throw Error("Missing test origin");
    const server: WorkbenchServer = {
      origin,
      command: async <C extends ServerCommand>(command: C) => {
        proc.stdin.write(JSON.stringify(command) + "\n");
        return (await read()) as ServerReply<C>;
      },
    };
    return { server, stop };
  } catch (cause) {
    await stop();
    throw cause;
  }
}
