// The catalog module's mounted refresh schedules (C201-UI08), acquisition runs
// (C201-UI09) and evidence (C201-UI11). Refresh is separate from discovery: a
// schedule names one qualified stream. Each read shows the producer's whole
// document and its state (lag, missed and coalesced slots, partitions,
// coverage, unknown outcomes); every command is a closed E201 body sent through
// the shared protocol, and the server decides.
import { Fragment, useState, useSyncExternalStore } from "react";
import {
  ACQUISITION_COMMANDS,
  ACQUISITION_FAMILIES,
  isAcquisitionHistory,
  isAcquisitionInspection,
  isAcquisitionPage,
  type AcquisitionFamily,
  type CommandClient,
  type CommandJson,
} from "../workbench-client.ts";
import { StateNotice } from "../workbench-inspection.ts";
import {
  CommandReview,
  History,
  PendingView,
  PageNotice,
  ReadNotice,
  prepare,
  useRead,
  type CommandScope,
} from "../workbench-commands.ts";

const BASE = "/v1/engine/";

function parsed(text: string): CommandJson | null {
  try {
    const value: unknown = JSON.parse(text);
    return value !== null && typeof value === "object" && !Array.isArray(value)
      ? (value as CommandJson)
      : null;
  } catch {
    return null;
  }
}

function Members({ value }: { value: Record<string, unknown> }) {
  return (
    <dl>
      {Object.entries(value).map(([name, member]) => (
        <Fragment key={name}>
          <dt>{name}</dt>
          <dd>
            <code>{JSON.stringify(member)}</code>
          </dd>
        </Fragment>
      ))}
    </dl>
  );
}

export function AcquisitionPanel({
  client,
  scope,
  purpose,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
}) {
  const [family, setFamily] = useState<AcquisitionFamily>("refresh-schedules");
  const [selected, setSelected] = useState("");
  const [sub, setSub] = useState("");
  const [generation, setGeneration] = useState(0);
  const [operation, setOperation] = useState("c201_ui08_4");
  const [input, setInput] = useState("");
  const [reason, setReason] = useState("");
  const [root, setRoot] = useState("");
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
  const on = Boolean(scope.realm && purpose);
  // An operator-entered identifier is one path segment, never a path of its own.
  const id = encodeURIComponent(selected);
  const item = on && selected ? `${BASE}${family}/${id}` : null;
  const list = useRead(
    client,
    on ? BASE + family : null,
    isAcquisitionPage,
    generation,
  );
  const detail = useRead(
    client,
    item && (sub ? `${item}/${sub}` : item),
    isAcquisitionInspection,
    generation,
  );
  const history = useRead(
    client,
    item && `${item}/history`,
    isAcquisitionHistory,
    generation,
  );
  if (!on)
    return (
      <section className="panel" aria-label="Refresh and acquisition">
        <h2>Refresh and acquisition</h2>
        <StateNotice
          state={{
            kind: "blocked",
            reason:
              "Refresh and acquisition are unavailable: the acquisition owner is not connected.",
            owner: "the source acquisition service",
          }}
        />
      </section>
    );
  const current = detail?.kind === "current" ? detail.value : null;
  const route = ACQUISITION_COMMANDS[operation] ?? "";
  const body = parsed(input);
  const fill = (op: string) => {
    setOperation(op);
    const ref = current?.state.ref;
    setInput(
      JSON.stringify(
        op === "c201_ui08_5"
          ? { ...current?.document, expected_previous: ref }
          : ACQUISITION_COMMANDS[op]?.includes("{id}")
            ? { target_ref: ref, checkpoint_ref: null, basis_refs: [] }
            : {},
      ),
    );
  };
  return (
    <section
      className="panel command-panel"
      aria-label="Refresh and acquisition"
    >
      <h2>Refresh and acquisition</h2>
      <p>Refresh schedules are separate from discovery campaigns.</p>
      {pending && <PendingView client={client} pending={pending} />}
      <label>
        Collection
        <select
          value={family}
          onChange={(e) => {
            setFamily(e.target.value as AcquisitionFamily);
            setSelected("");
            setSub("");
          }}
        >
          {Object.keys(ACQUISITION_FAMILIES).map((f) => (
            <option key={f}>{f}</option>
          ))}
        </select>
      </label>
      {list && list.kind !== "current" && <ReadNotice read={list} />}
      {list?.kind === "current" && (
        <>
          <PageNotice page={list.value} />
          {!list.value.items.length && (
            <StateNotice state={{ kind: "empty", frame: "this collection" }} />
          )}
          <ul>
            {list.value.items.map((d, i) => (
              <li key={i}>
                {typeof d.id === "string" ? (
                  <button
                    type="button"
                    onClick={() => setSelected(d.id as string)}
                  >
                    {d.id}
                  </button>
                ) : (
                  <Members value={d} />
                )}
              </li>
            ))}
          </ul>
        </>
      )}
      <label>
        Identifier
        <input
          value={selected}
          onChange={(e) => setSelected(e.target.value.trim())}
        />
      </label>
      {selected && (
        <label>
          Part
          <select value={sub} onChange={(e) => setSub(e.target.value)}>
            <option value="">record</option>
            {ACQUISITION_FAMILIES[family].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
      )}
      {detail && detail.kind !== "current" && <ReadNotice read={detail} />}
      {current && (
        <section aria-label="Selected record">
          <h3>
            {current.state.lifecycle} ({current.state.availability})
          </h3>
          {current.state.omissions.length > 0 && (
            <ul aria-label="Omissions">
              {current.state.omissions.map((o) => (
                <li key={o}>{o.replaceAll("_", " ")}</li>
              ))}
            </ul>
          )}
          <Members value={current.document} />
          {current.state.actions.map((a) => (
            <button
              key={a.operation_id}
              type="button"
              disabled={a.state !== "available"}
              onClick={() => fill(a.operation_id)}
            >
              {a.operation_id}
              {a.reason_code && ` (${a.reason_code.replaceAll("_", " ")})`}
            </button>
          ))}
        </section>
      )}
      <History read={history} />
      <fieldset>
        <legend>Command</legend>
        <label>
          Operation
          <select value={operation} onChange={(e) => fill(e.target.value)}>
            {Object.keys(ACQUISITION_COMMANDS).map((op) => (
              <option key={op}>{op}</option>
            ))}
          </select>
        </label>
        <label>
          Input (closed E201 document)
          <textarea value={input} onChange={(e) => setInput(e.target.value)} />
        </label>
        <label>
          Reason
          <input value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
        <label>
          Budget root
          <input value={root} onChange={(e) => setRoot(e.target.value)} />
        </label>
        <CommandReview
          client={client}
          label="Review the command"
          disabled={
            !body || !reason || !root || (route.includes("{id}") && !selected)
          }
          build={() =>
            prepare(
              client,
              scope,
              purpose,
              operation,
              BASE + route.replace("{id}", id),
              route.includes("{id}") ? selected : null,
              body ?? {},
              reason,
              root,
            )
          }
          onSent={() => setGeneration((g) => g + 1)}
        />
      </fieldset>
    </section>
  );
}
