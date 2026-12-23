// The shared views of an owner's E201 resources, for every mounted owner panel:
// a current read (`useRead`) and its refusal (`ReadNotice`), a history table, a
// partial-page notice, and the one way a panel sends a command: read the
// precondition and fix the exact command (`prepare`), then review and send it
// (`CommandReview`); its outcome is the command client's pending command.
import { useEffect, useState, useSyncExternalStore } from "react";
import type { CommandContext } from "../wire.generated.ts";
import {
  FingerprintError,
  type CommandClient,
  type CommandJson,
  type HistoryEntry,
  type Page,
  type PreparedCommand,
  type Refusal,
} from "../workbench-client.ts";
import { StateNotice } from "../workbench-inspection.ts";
import { CommandIdentity, type CommandScope } from "./command-panel.tsx";
import { RefusalNotice } from "./receipt.tsx";

export type Read<T> =
  | { readonly kind: "loading" }
  | { readonly kind: "current"; readonly value: T }
  | Refusal;

const LOADING = { kind: "loading" } as const;

export function useRead<T>(
  client: CommandClient,
  path: string | null,
  accepts: (v: unknown) => v is T,
  generation: number,
): Read<T> | null {
  // An answer belongs to the path it was read from: until another path's own
  // answer arrives, that path is loading, never shown with this one's record.
  const [answer, setAnswer] = useState<{ path: string; read: Read<T> }>();
  useEffect(() => {
    if (path === null) {
      setAnswer(undefined);
      return;
    }
    let live = true;
    setAnswer({ path, read: LOADING });
    void client.inspect(path, accepts).then((read) => {
      if (live) setAnswer({ path, read });
    });
    return () => {
      live = false;
    };
  }, [client, path, accepts, generation]);
  if (path === null) return null;
  return answer?.path === path ? answer.read : LOADING;
}

export function ReadNotice<T>({ read }: { read: Read<T> }) {
  if (read.kind === "loading")
    return <StateNotice state={{ kind: "loading" }} />;
  if (read.kind === "current") return null;
  return <RefusalNotice refusal={read} />;
}

export function History({ read }: { read: Read<Page<HistoryEntry>> | null }) {
  if (!read) return null;
  if (read.kind !== "current") return <ReadNotice read={read} />;
  if (!read.value.items.length)
    return <StateNotice state={{ kind: "empty", frame: "this history" }} />;
  const partial = <PageNotice page={read.value} />;
  return (
    <>
      {partial}
      <table>
        <caption>History</caption>
        <thead>
          <tr>
            <th scope="col">Sequence</th>
            <th scope="col">At</th>
            <th scope="col">Actor</th>
            <th scope="col">Action</th>
            <th scope="col">Receipt or evidence</th>
          </tr>
        </thead>
        <tbody>
          {read.value.items.map((h) => (
            <tr key={h.sequence}>
              <td>{h.sequence}</td>
              <td>
                <time dateTime={h.at}>{h.at}</time>
              </td>
              <td>{h.actor_display}</td>
              <td>{h.action}</td>
              <td>{h.operation_id}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

/** A page that is not complete in its frame says what it omits. */
export function PageNotice<T>({ page }: { page: Page<T> }) {
  if (page.completeness === "complete_in_frame" && !page.next_cursor)
    return null;
  return (
    <StateNotice
      state={{
        kind: "partial",
        shown: page.items.length,
        denominator: null,
        omission:
          page.omission_codes.join(", ").replaceAll("_", " ") || "more items",
        next: page.next_cursor
          ? "more items follow; narrow the view"
          : "read the current state again",
      }}
    />
  );
}

/** Read the precondition and fix one command (key, If-Match, exact body). */
export async function prepare(
  client: CommandClient,
  scope: CommandScope,
  purpose: string,
  operation: string,
  path: string,
  identifier: string | null,
  input: CommandJson,
  reason: string,
  budgetRoot: string,
  // The exact authority records the command cites (an act's use review), as the operator gave
  // them; the server resolves and judges each one.
  authority: CommandContext["guard"]["authority_refs"] = [],
): Promise<PreparedCommand | Refusal> {
  const target = {
    operation_id: operation,
    path_parameters:
      identifier === null ? [] : [{ name: "id", value: identifier }],
    realm: scope.realm as "synthetic" | "evaluation" | "production",
    tenant_id: scope.tenant,
    purpose,
  };
  const answer = await client.precondition(target);
  if (answer.kind !== "current") return answer;
  const p = answer.precondition;
  const context: CommandContext = {
    reason,
    guard: {
      expected_policy_epoch: p.policy_epoch,
      expected_control_generation: p.control_generation,
      scope: {
        tenant_id: scope.tenant,
        realm: target.realm,
        purpose,
        source_refs: [],
        module_refs: [],
      },
      budget_root_id: budgetRoot,
      authority_refs: authority,
    },
    evidence_refs: [],
  };
  return client.prepare(operation, path, p, context, input);
}

/** Review then send one prepared command; its outcome is the client's pending command. */
export function CommandReview({
  client,
  label,
  disabled,
  check,
  build,
  onSent,
}: {
  client: CommandClient;
  label: string;
  /** Neither a review nor the sending of one already prepared is permitted now. */
  disabled: boolean;
  /** Whether the draft is complete; the form shows its own error summary. */
  check?: () => boolean;
  build: () => Promise<PreparedCommand | Refusal>;
  onSent: () => void;
}) {
  const [shown, setShown] = useState<PreparedCommand | Refusal | "preparing">();
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
  const busy = pending?.step === "sending" || pending?.step === "unknown";
  const review = async () => {
    if (check && !check()) {
      setShown(undefined);
      return;
    }
    const authority = client.authority;
    setShown("preparing");
    let prepared: PreparedCommand | Refusal;
    try {
      prepared = await build();
    } catch (error) {
      if (!(error instanceof FingerprintError)) throw error;
      prepared = { kind: "transport", status: 400, code: "unsendable_value" };
    }
    // A command prepared under an earlier authority is discarded.
    if (client.authority === authority) setShown(prepared);
  };
  const send = async (command: PreparedCommand) => {
    setShown(undefined);
    await client.send(command);
    onSent();
  };
  return (
    <div className="command-review">
      <button
        type="button"
        disabled={disabled || busy}
        onClick={() => void review()}
      >
        {label}
      </button>
      {shown === "preparing" && <StateNotice state={{ kind: "loading" }} />}
      {shown && shown !== "preparing" && "kind" in shown && (
        <RefusalNotice refusal={shown} />
      )}
      {shown && shown !== "preparing" && !("kind" in shown) && (
        <section aria-label="Review the command">
          <h4>Review the command</h4>
          <CommandIdentity command={shown} />
          <button
            type="button"
            disabled={disabled || busy}
            onClick={() => void send(shown)}
          >
            Send exactly this command
          </button>
        </section>
      )}
    </div>
  );
}
