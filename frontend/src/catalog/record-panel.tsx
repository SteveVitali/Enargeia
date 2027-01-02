// The catalog module's record view over one owner's closed E201 reads and
// commands: a collection (listed with its history when the owner lists it), a
// record found by identifier, and its parts (each a record or a bounded page).
// Each read shows the producer's whole document and its state (omissions,
// actions); every command is a closed E201 body sent through the shared
// protocol, and the server decides. The refresh, acquisition, extraction and
// native acceptance panels are configurations of it. It is an asset of its own
// (`record-panel.js`), loaded with the first configuration that is open.
import type {
  AcquisitionInspection,
  AcquisitionPage,
  CommandClient,
  CommandJson,
} from "../workbench-client.ts";
import type { CommandContext } from "../wire.generated.ts";
import type { CommandScope } from "../workbench-commands.ts";
import {
  CommandReview,
  Fragment,
  History,
  PageNotice,
  PendingView,
  ReadNotice,
  StateNotice,
  isAcquisitionHistory,
  isAcquisitionInspection,
  isAcquisitionPage,
  prepare,
  useRead,
  useState,
  useSyncExternalStore,
} from "../shell/shared.ts";
import { omission } from "./omission.ts";

const BASE = "/v1/engine/";

type RecordPlace = {
  readonly family: string;
  readonly part: string;
  readonly id: string;
};

export type RecordConfig = {
  readonly title: string;
  readonly intro: string;
  // What the blocked state says while the owner is not connected, and who owns it.
  readonly unavailable: string;
  readonly service: string;
  // Each collection's parts; "" is the record itself.
  readonly families: Readonly<Record<string, readonly string[]>>;
  // The command routes by operation ("{id}" is the selected record).
  readonly commands: Readonly<Record<string, string>>;
  // Whether each collection has a list and a history read (or which ones do).
  readonly listed: boolean | readonly string[];
  // The member that identifies a listed document ("id" unless it has another).
  readonly idMember?: string;
  // What the list's one filter names, when the view offers it. What it finds is
  // shown whole: it may be a record its identifier alone does not lead to.
  readonly filter?: string;
  // Where a document that has no identifier of its own is opened from: the
  // collection, the part and the identifier it names. The record found there is
  // then one of the first collection, under the identifier its state gives. A
  // document listed by its own name opens there too. What its page says beside its
  // items, which it numbers from 1, may name it where the document does not.
  readonly leads?: (
    document: Readonly<Record<string, unknown>>,
    codes?: readonly string[],
    number?: number,
  ) => RecordPlace | null;
  // How a found record is shown when its document is not shown as it is, and what
  // it opens: a page that follows (of the same record), or another record.
  readonly shown?: (record: AcquisitionInspection) => {
    readonly document: Record<string, unknown>;
    readonly opens: readonly (Partial<RecordPlace> & {
      readonly part: string;
      readonly label: string;
    })[];
  };
  // The input a command starts from, given the selected record and what the
  // collection lists.
  readonly template: (
    operation: string,
    current: AcquisitionInspection | null,
    listed: AcquisitionPage["items"],
  ) => unknown;
};

function cited(text: string): unknown[] | null {
  try {
    const value: unknown = JSON.parse(text || "[]");
    return Array.isArray(value) ? value : null;
  } catch {
    return null;
  }
}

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

function Omissions({ codes }: { codes: readonly string[] }) {
  return codes.length > 0 ? (
    <ul aria-label="Omissions">
      {codes.map((o) => (
        <li key={o}>{omission(o)}</li>
      ))}
    </ul>
  ) : null;
}

// A page that says it is not whole is never called empty, whatever it holds.
const isEmpty = (page: AcquisitionPage) =>
  !page.items.length && page.completeness === "complete_in_frame";
const isPart = (v: unknown): v is AcquisitionInspection | AcquisitionPage =>
  isAcquisitionInspection(v) || isAcquisitionPage(v);

export function RecordPanel({
  client,
  scope,
  purpose,
  config,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  config: RecordConfig;
}) {
  const names = Object.keys(config.families);
  const operations = Object.keys(config.commands);
  const [family, setFamily] = useState(names[0] ?? "");
  const [selected, setSelected] = useState("");
  const [sub, setSub] = useState(config.families[family]?.[0] ?? "");
  const [filter, setFilter] = useState("");
  const [generation, setGeneration] = useState(0);
  const [operation, setOperation] = useState(operations[0] ?? "");
  const [input, setInput] = useState("");
  const [reason, setReason] = useState("");
  const [root, setRoot] = useState("");
  const [authority, setAuthority] = useState("");
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
  const on = Boolean(scope.realm && purpose);
  // An operator-entered identifier is one path segment, never a path of its own.
  const id = encodeURIComponent(selected);
  const item = on && selected ? `${BASE}${family}/${id}` : null;
  const listed =
    config.listed === true ||
    (config.listed !== false && config.listed.includes(family));
  const list = useRead(
    client,
    on && listed
      ? BASE + family + (filter && `?filter_ref=${encodeURIComponent(filter)}`)
      : null,
    isAcquisitionPage,
    generation,
  );
  const detail = useRead(
    client,
    item && (sub ? `${item}/${sub}` : item),
    isPart,
    generation,
  );
  const history = useRead(
    client,
    // A collection whose history is a part of its own shows it there.
    item && listed && !config.families[family]?.includes("history")
      ? `${item}/history`
      : null,
    isAcquisitionHistory,
    generation,
  );
  if (!on)
    return (
      <section className="panel" aria-label={config.title}>
        <h2>{config.title}</h2>
        <StateNotice
          state={{
            kind: "blocked",
            reason: config.unavailable,
            owner: config.service,
          }}
        />
      </section>
    );
  const value = detail?.kind === "current" ? detail.value : null;
  const current = value && "state" in value ? value : null;
  const route = config.commands[operation] ?? "";
  const body = parsed(input);
  const refs = cited(authority);
  const shown = current && config.shown?.(current);
  const open = (to: RecordPlace) => {
    setFamily(to.family);
    setSub(to.part);
    setSelected(to.id);
  };
  // The identifier the record's own reads take: its state links to them.
  const itself = current?.state.links[0]?.resource_id ?? selected;
  // The place of a page is not a part of its own, and it is one record's.
  const part = sub.split(/.cursor=/)[0] ?? "";
  const choose = (to: string) => {
    setSub(part);
    setSelected(to);
  };
  const fill = (op: string) => {
    setOperation(op);
    const items = list?.kind === "current" ? list.value.items : [];
    setInput(JSON.stringify(config.template(op, current, items)));
  };
  return (
    <section className="panel command-panel" aria-label={config.title}>
      <h2>{config.title}</h2>
      <p>{config.intro}</p>
      {pending && <PendingView client={client} pending={pending} />}
      <label>
        Collection
        <select
          value={family}
          onChange={(e) => {
            setFamily(e.target.value);
            setSelected("");
            setSub(config.families[e.target.value]?.[0] ?? "");
          }}
        >
          {names.map((f) => (
            <option key={f}>{f}</option>
          ))}
        </select>
      </label>
      {config.filter && listed && (
        // The list is asked for when the operator submits, not at each key.
        <form
          onSubmit={(e) => {
            e.preventDefault();
            const { find } = Object.fromEntries(new FormData(e.currentTarget));
            setFilter(String(find).trim());
            setGeneration((g) => g + 1);
          }}
        >
          <label>
            {config.filter}
            <input name="find" />
          </label>
          <button type="submit">Find</button>
          {filter && (
            <p>
              The list shows only what was found for <code>{filter}</code>.
            </p>
          )}
        </form>
      )}
      {list && list.kind !== "current" && <ReadNotice read={list} />}
      {list?.kind === "current" && (
        <>
          <PageNotice page={list.value} />
          {isEmpty(list.value) && (
            <StateNotice state={{ kind: "empty", frame: "this collection" }} />
          )}
          <ul>
            {list.value.items.map((d, i) => {
              const named = d[config.idMember ?? "id"];
              const lead = config.leads?.(d, list.value.omission_codes, i + 1);
              return (
                <li key={i}>
                  {typeof named === "string" && !filter ? (
                    <button
                      type="button"
                      onClick={() => (lead ? open(lead) : choose(named))}
                    >
                      {named}
                    </button>
                  ) : (
                    <Members value={d} />
                  )}
                  {lead && (filter || lead.id !== named) && (
                    <button type="button" onClick={() => open(lead)}>
                      Open by {lead.id}
                    </button>
                  )}
                </li>
              );
            })}
          </ul>
        </>
      )}
      <label>
        Identifier
        <input
          value={selected}
          onChange={(e) => choose(e.target.value.trim())}
        />
      </label>
      {selected && (
        <label>
          Part
          <select value={part} onChange={(e) => setSub(e.target.value)}>
            {[...new Set([...(config.families[family] ?? []), part])].map(
              (s) => (
                <option key={s} value={s}>
                  {s || "record"}
                </option>
              ),
            )}
          </select>
        </label>
      )}
      {sub !== part && (
        <button type="button" onClick={() => setSub(part)}>
          Show from the start
        </button>
      )}
      {detail && detail.kind !== "current" && <ReadNotice read={detail} />}
      {value && "items" in value && (
        <section aria-label="Listed records">
          <PageNotice page={value} />
          {value.completeness === "complete_in_frame" && !value.next_cursor && (
            // The notice is for a partial page: a whole one says here what it leaves out.
            <Omissions codes={value.omission_codes} />
          )}
          {isEmpty(value) && (
            <StateNotice state={{ kind: "empty", frame: "this part" }} />
          )}
          {value.items.map((d, i) => (
            <Members key={i} value={d} />
          ))}
        </section>
      )}
      {current && (
        <section aria-label="Selected record">
          <h3>
            {current.state.lifecycle} ({current.state.availability})
          </h3>
          <Omissions codes={current.state.omissions} />
          <Members value={shown?.document ?? current.document} />
          {shown?.opens.map((to) => (
            <button
              key={to.label}
              type="button"
              onClick={() => open({ family, id: selected, ...to })}
            >
              {to.label}
            </button>
          ))}
          {config.leads && itself !== selected && (
            <button
              type="button"
              onClick={() =>
                open({ family: names[0] ?? "", part: "", id: itself })
              }
            >
              Open {itself} with its history
            </button>
          )}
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
      {operations.length > 0 && (
        <fieldset>
          <legend>Command</legend>
          <label>
            Operation
            <select value={operation} onChange={(e) => fill(e.target.value)}>
              {operations.map((op) => (
                <option key={op}>{op}</option>
              ))}
            </select>
          </label>
          <label>
            Input (closed E201 document)
            <textarea
              value={input}
              onChange={(e) => setInput(e.target.value)}
            />
          </label>
          <label>
            Reason
            <input value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          <label>
            Budget root
            <input value={root} onChange={(e) => setRoot(e.target.value)} />
          </label>
          <label>
            Authority references (E201 Ref array, optional)
            <input
              value={authority}
              onChange={(e) => setAuthority(e.target.value)}
            />
          </label>
          <CommandReview
            client={client}
            label="Review the command"
            disabled={
              !body ||
              !refs ||
              !reason ||
              !root ||
              (route.includes("{id}") && !selected)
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
                refs as CommandContext["guard"]["authority_refs"],
              )
            }
            onSent={() => setGeneration((g) => g + 1)}
          />
        </fieldset>
      )}
    </section>
  );
}
