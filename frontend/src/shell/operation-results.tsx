import type { Registration } from "../workbench-client.ts";
import type { Status } from "./status.ts";

export type Operation = Registration["items"][number]["operations"][number];

// The permitted operations matching the search, or why there are none.
export function OperationResults({
  found,
  items,
  status,
}: {
  found: Operation[];
  items: Registration["items"];
  status: Status;
}) {
  return (
    <>
      {found.length ? (
        <ul className="operations">
          {found.map((op) => (
            <li key={op.operation_id}>
              <code>{op.operation_id}</code> · Unavailable · {op.handler_owner}
            </li>
          ))}
        </ul>
      ) : (
        <p>
          {items.length
            ? "No matching permitted operations."
            : status === "current"
              ? "No operations are available in this registration."
              : "Operation search requires current access."}
        </p>
      )}
    </>
  );
}
