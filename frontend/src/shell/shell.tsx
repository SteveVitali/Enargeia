import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type ComponentType,
} from "react";
import {
  poll,
  refusalStatus,
  type ReadStatus,
  type CommandClient,
  type Registration,
  type WorkbenchClient,
} from "../workbench-client.ts";
import {
  ActivityDrawer,
  CapabilityInspector,
  StateNotice,
  type Observed,
} from "../workbench-inspection.ts";
import {
  AuthoringPanel,
  AdmissionPanel,
  DiscoveryPanel,
  NativeContractsPanel,
  CatalogPanel,
  ContainmentPanel,
  InventoryPanel,
  JobsPanel,
  OntologyPanel,
  ReviewDecisionPanel,
  OperationsPanel,
  RecoveryPanel,
  LoadedRecordPanel,
  type CommandScope,
} from "../workbench-commands.ts";
import { CommandPalette } from "./command-palette.tsx";
import type { WorkbenchModule } from "./modules.ts";
import { OperationResults } from "./operation-results.tsx";
import { statusMessages } from "./status.ts";

type PanelProps = {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  view: string;
};
const records = (title: string) =>
  function Records(props: PanelProps) {
    return <LoadedRecordPanel {...props} title={title} />;
  };
// Each module's command panels in the order they are shown. The name is the
// panel's key and that of the served purpose it runs under (`data-<name>-purpose`;
// a panel without one is given an empty purpose).
const PANELS: readonly (readonly [
  module: string,
  name: string,
  panel: ComponentType<PanelProps>,
])[] = [
  ["meaning", "authoring", AuthoringPanel],
  ["meaning", "meaning", OntologyPanel],
  ["catalog", "catalog", CatalogPanel],
  ["catalog", "admission", AdmissionPanel],
  ["catalog", "discovery", DiscoveryPanel],
  ["catalog", "nativeContracts", NativeContractsPanel],
  ["catalog", "acquisition", records("Refresh and acquisition")],
  ["catalog", "extraction", records("Documents and extraction")],
  ["catalog", "nativeAcceptance", records("Coverage and native acceptance")],
  ["meaning", "semanticIntake", records("Semantic packets")],
  ["meaning", "review", ReviewDecisionPanel],
  ["meaning", "normalization", records("Semantic execution")],
  ["operations", "inventory", InventoryPanel],
  ["operations", "operations", OperationsPanel],
  ["operations", "operations", records("Barrier impact")],
  ["operations", "jobs", JobsPanel],
  ["operations", "containment", ContainmentPanel],
  ["knowledge", "nativeHandles", records("Source records")],
  ["knowledge", "normalization", records("Normalization preview")],
  ["knowledge", "reconciliation", records("Assertion reconciliation")],
  ["knowledge", "lineage", records("Artifact lineage")],
  ["knowledge", "relations", records("Relation plans")],
  ["knowledge", "candidates", records("Resolution candidates")],
  ["knowledge", "repairs", records("Repairs")],
  ["knowledge", "content", records("Accepted content")],
  ["knowledge", "releases", records("Releases")],
  ["operations", "commits", records("Commits and dependencies")],
  ["operations", "indexes", records("Indexes")],
  ["operations", "releases", records("Generations")],
  ["operations", "recovery", RecoveryPanel],
];

// The workbench shell: polls the registration while mounted, shows the
// permitted operations, the read status and the capability inspection, and
// closes the client on exit. Every authority change, failed read and page
// exit drops the observations and remounts the inspection (`generation`),
// which discards its selection and draft. A failed read is an authority
// change, not an ordinary conflict: the client drops its policy epoch and
// signals one on every failed registration read, a lost connection included
// (ADR-103 §5). Only a changed observation under the same authority is an
// ordinary conflict, and the draft survives it.
export function Shell({
  root,
  client,
  modules,
}: {
  root: HTMLElement;
  client: WorkbenchClient;
  /** The served module list; `null` when it was missing or malformed. */
  modules: readonly WorkbenchModule[] | null;
}) {
  const [items, setItems] = useState<Registration["items"]>([]);
  const [seen, setSeen] = useState<{ current?: Observed; previous?: Observed }>(
    {},
  );
  // The inspection's key and whether its replacement takes focus, set together.
  const [mount, setMount] = useState({ generation: 0, refocus: false });
  const [status, setStatus] = useState<ReadStatus>("checking");
  const [search, setSearch] = useState("");
  const [observed, setObserved] = useState<number>();
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    let live = true;
    const forget = () => {
      // Focus inside the discarded panel moves to its replacement's heading.
      const refocus = !!document.activeElement?.closest("#inspection");
      setSeen({});
      setMount(({ generation }) => ({ generation: generation + 1, refocus }));
    };
    const unsubscribe = client.onAuthorityChange(() => {
      forget();
      setItems([]);
      setSearch("");
      setObserved(undefined);
      setStatus("checking");
    });
    const stop = poll(
      {
        source: (request) => client.registration(request),
        project: (page) => ({
          page,
          state: page.policy_epoch,
          terminal: false,
          retryAfter: client.observation("registration")?.retryAfter ?? 0,
        }),
      },
      ({ page }, at) => {
        if (live) {
          setItems(page.items);
          setObserved(at);
          setStatus("current");
          // An observation that changes nothing keeps its revision and the
          // earlier version; a changed one becomes the next revision.
          setSeen(({ current, previous }) => {
            const next = { items: page.items, epoch: page.policy_epoch, at };
            return current &&
              current.epoch === next.epoch &&
              JSON.stringify(current.items) === JSON.stringify(next.items)
              ? { current: { ...next, revision: current.revision }, previous }
              : {
                  current: { ...next, revision: (current?.revision ?? 0) + 1 },
                  previous: current,
                };
          });
        }
      },
      (error) => {
        if (live) {
          forget();
          setItems([]);
          setSearch("");
          setObserved(undefined);
          setStatus(refusalStatus(error));
        }
      },
      document,
    );
    const clear = () => {
      live = false;
      unsubscribe();
      stop();
      client.dispose();
      forget();
      setItems([]);
      setObserved(undefined);
      setSearch("");
      setStatus("closed");
    };
    if (
      document.referrer &&
      new URL(document.referrer).origin === location.origin
    )
      document.querySelector<HTMLElement>("h1")?.focus();
    const key = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        dialog.current?.showModal();
      }
    };
    const restore = (e: PageTransitionEvent) => {
      if (e.persisted) location.reload();
    };
    window.addEventListener("pagehide", clear);
    window.addEventListener("pageshow", restore);
    document.addEventListener("keydown", key);
    return () => {
      clear();
      window.removeEventListener("pagehide", clear);
      window.removeEventListener("pageshow", restore);
      document.removeEventListener("keydown", key);
    };
  }, [client]);
  const distinct = new Map(
    items.flatMap((row) => row.operations).map((op) => [op.operation_id, op]),
  );
  const found = [...distinct.values()].filter((op) =>
    op.operation_id.toLowerCase().includes(search.toLowerCase()),
  );
  const module = modules?.find(([key]) => key === root.dataset.module);
  // The command panels share this client's session; an authority change
  // remounts them (`generation`), discarding the draft and any preview. A
  // sent command whose outcome is unresolved is the command client's pending
  // command, not the panel's: the remounted panel shows it again under the
  // same session, and a session change discards it (ADR-105 §2).
  const commanding = ["meaning", "operations", "catalog", "knowledge"].includes(
    root.dataset.module ?? "",
  );
  const commands = useMemo(
    () => (commanding ? client.commands() : null),
    [client, commanding],
  );
  const commandScope = {
    tenant: root.dataset.tenant ?? "",
    realm: root.dataset.commandRealm ?? "",
  };
  const modulePath = module ? "/workbench/" + module[0] : "/workbench";
  const results = (
    <OperationResults found={found} items={items} status={status} />
  );
  return (
    <>
      <p role="status" className="banner">
        {statusMessages[status]}
      </p>
      {observed && (
        <p>
          Last observed{" "}
          <time dateTime={new Date(observed).toISOString()}>
            {new Date(observed).toLocaleTimeString()}
          </time>
        </p>
      )}
      <div className="layout">
        <nav aria-label="Workbench modules">
          {status === "sessionCheck" && (
            <a href={modulePath}>Reload this page</a>
          )}
          {(status === "signedOut" || status === "closed") && (
            <a href={"/signin?next=" + encodeURIComponent(location.pathname)}>
              Sign in again
            </a>
          )}
          {modules === null && (
            <StateNotice
              state={{
                kind: "unknown",
                missing:
                  "The workbench module list this page serves could not be read; reload this page.",
              }}
            />
          )}
          {modules?.map(([key, label]) => (
            <a
              key={key}
              href={"/workbench/" + key}
              aria-current={root.dataset.module === key ? "page" : undefined}
            >
              {label}
            </a>
          ))}
          <a href="/workbench/reauth">Confirm your password</a>
        </nav>
        <section>
          <label>
            Realm
            <select defaultValue={root.dataset.realm}>
              <option>{root.dataset.realm}</option>
            </select>
          </label>
          <div className="panel">
            <h2>Scoped operations</h2>
            <label>
              Search permitted operations
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </label>
            {results}
            <button ref={trigger} onClick={() => dialog.current?.showModal()}>
              Open command palette
            </button>
          </div>
          {root.dataset.module === "access" && (
            <section className="panel" aria-label="Account settings">
              <h2>Account settings</h2>
              <nav aria-label="Account controls">
                <a href="/workbench/reauth">Confirm your password</a>
                <a href="/workbench/logout">Sign out of this session</a>
              </nav>
            </section>
          )}
          <CapabilityInspector
            key={mount.generation}
            current={seen.current}
            previous={seen.previous}
            status={status}
            module={module && { key: module[0], label: module[1] }}
            focusHeading={mount.refocus}
          />
          {commands &&
            PANELS.filter(([owner]) => owner === root.dataset.module).map(
              ([module, name, Panel], i) => (
                <Panel
                  key={i + "-" + mount.generation}
                  client={commands}
                  scope={commandScope}
                  purpose={root.dataset[name + "Purpose"] ?? ""}
                  view={module + "/" + name}
                />
              ),
            )}
          <ActivityDrawer items={items} status={status} />
        </section>
      </div>
      <CommandPalette
        modules={modules ?? []}
        dialog={dialog}
        onClose={() => trigger.current?.focus()}
        search={search}
        onSearch={setSearch}
      >
        {results}
      </CommandPalette>
    </>
  );
}
