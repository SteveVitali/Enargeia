import { useEffect, useRef, useState } from "react";
import {
  poll,
  type Registration,
  type WorkbenchClient,
} from "../workbench-client.ts";
import { CommandPalette } from "./command-palette.tsx";
import { workbenchModules } from "./modules.ts";
import { OperationResults } from "./operation-results.tsx";
import { refusalStatus, statusMessages, type Status } from "./status.ts";
import { UnavailablePanels } from "./unavailable-panels.tsx";

// The workbench shell: polls the registration while mounted, shows the
// permitted operations and the read status, and closes the client on exit.
export function Shell({
  root,
  client,
}: {
  root: HTMLElement;
  client: WorkbenchClient;
}) {
  const [items, setItems] = useState<Registration["items"]>([]);
  const [status, setStatus] = useState<Status>("checking");
  const [search, setSearch] = useState("");
  const [observed, setObserved] = useState<number>();
  const dialog = useRef<HTMLDialogElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    let live = true;
    const unsubscribe = client.onAuthorityChange(() => {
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
        }
      },
      (error) => {
        if (live) {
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
  const module = workbenchModules.find(([key]) => key === root.dataset.module);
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
          {workbenchModules.map(([key, label]) => (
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
          <UnavailablePanels />
        </section>
      </div>
      <CommandPalette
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
