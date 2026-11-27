// The activity drawer: command receipts, job status and budgets. It shows the
// receipt and status operations the current registration lists, each as
// blocked with its owner, and otherwise says that none is available. It
// invents no receipt, job, budget root or completion.
import type { ReadStatus } from "../workbench-client.ts";
import type { Item } from "./capability-inspector.tsx";
import { readDisplay } from "./display-state.ts";
import { ActionMenu } from "./resource.tsx";
import { StateNotice } from "./state-notice.tsx";

/** The design capability that owns durable command status and reconciliation. */
export const COMMAND_STATUS_CAPABILITY = "E201-OPS";

export function ActivityDrawer({
  items,
  status,
}: {
  items: readonly Item[];
  status: ReadStatus;
}) {
  const read = readDisplay(status);
  if (read.kind !== "current")
    return (
      <details className="panel" id="activity">
        <summary>Activity</summary>
        <StateNotice state={read} />
      </details>
    );
  const operations = items
    .filter((item) => item.capability_id === COMMAND_STATUS_CAPABILITY)
    .flatMap((item) => item.operations);
  return (
    <details className="panel" id="activity">
      <summary>Activity</summary>
      <StateNotice
        state={{
          kind: "blocked",
          reason:
            "Command receipts, job status and budgets cannot be read: no handler is connected for them.",
          owner: operations.length
            ? [...new Set(operations.map((op) => op.handler_owner))].join(", ")
            : "the command and job services",
        }}
      />
      {operations.length ? (
        <ActionMenu
          label="Receipt and status operations"
          actions={operations.map((op) => ({
            operation_id: op.operation_id,
            state: op.state,
            reason_code: op.reason_code,
            owner: op.handler_owner,
          }))}
        />
      ) : (
        <p>The current registration lists no receipt or status operation.</p>
      )}
    </details>
  );
}
