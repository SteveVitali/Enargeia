import { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  WorkbenchClient,
  poll,
  ReadError,
  type Registration,
} from "./client.ts";
import "./workbench.css";

const modules = [
  ["catalog", "Catalog & acquisition"],
  ["meaning", "Meaning & models"],
  ["knowledge", "Knowledge explorer & resolution"],
  ["evaluation", "Evaluation & autonomy"],
  ["operations", "Operations & recovery"],
  ["access", "Access & obligations"],
] as const;

const messages = {
  checking: "Checking current access…",
  current: "Current registration checked.",
  signedOut: "Session ended. Sign in again.",
  sessionCheck:
    "Reload this page to check your session. Sign in again if prompted.",
  browser:
    "Use a browser that sends Fetch Metadata and allows same-origin referrer information for this site. Then reload the workbench.",
  absent: "Registration is inaccessible or absent.",
  unreadable: "The registration response could not be verified.",
  unverified:
    "Current registration is unknown. The response could not be verified.",
  dependency: "A required registration service is unavailable.",
  restricted: "Current access is restricted.",
  unavailable:
    "Current authority could not be verified. OPS01 owns the current-control witness.",
  unknown: "Connection lost. Current registration is unknown.",
  closed: "Sign in again to check current access.",
} as const;

function refusalStatus(error: unknown): keyof typeof messages {
  if (!(error instanceof ReadError)) return "unknown";
  if (error.status === 401) return "signedOut";
  if (error.status === 404)
    return error.problem?.code === "absent" ? "absent" : "unreadable";
  if (error.status === 503) {
    if (error.problem?.code === "current_authority_unknown")
      return "unavailable";
    if (error.problem?.code === "dependency_unavailable") return "dependency";
    return "unverified";
  }
  if (error.status !== 403) return "unverified";
  if (error.transportCode === "fetch_metadata_required") return "browser";
  if (error.transportCode === "csrf_rejected") return "sessionCheck";
  return error.problem?.code === "forbidden" ? "restricted" : "unverified";
}

function Shell({
  root,
  client,
}: {
  root: HTMLElement;
  client: WorkbenchClient;
}) {
  const [items, setItems] = useState<Registration["items"]>([]);
  const [status, setStatus] = useState<keyof typeof messages>("checking");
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
  const module = modules.find(([key]) => key === root.dataset.module);
  const modulePath = module ? "/workbench/" + module[0] : "/workbench";
  const results = (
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
  return (
    <>
      <p role="status" className="banner">
        {messages[status]}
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
          {modules.map(([key, label]) => (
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
          <div className="panel" id="inspection">
            <h2>Inspection</h2>
            <p>Common inspection panels are unavailable until ADMIN01A2.</p>
            <p>
              Ontology registration requires FUND05. Retention and lineage
              inspection require OPS03.
            </p>
          </div>
          <details className="panel" id="activity">
            <summary>Activity</summary>
            <p>
              Command receipts and status are unavailable until ADMIN01B. Jobs
              and budgets require FUND06 and OPS02.
            </p>
          </details>
        </section>
      </div>
      <dialog
        ref={dialog}
        onClose={() => trigger.current?.focus()}
        aria-labelledby="palette-title"
      >
        <h2 id="palette-title">Command palette</h2>
        <label>
          Find an operation or module
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </label>
        <nav aria-label="Matching modules">
          {modules
            .filter(([, label]) =>
              label.toLowerCase().includes(search.toLowerCase()),
            )
            .map(([key, label]) => (
              <a key={key} href={"/workbench/" + key}>
                {label}
              </a>
            ))}
        </nav>
        {results}
        <button onClick={() => dialog.current?.close()}>Close palette</button>
      </dialog>
    </>
  );
}

const root = document.getElementById("workbench");
if (root) {
  const csrf =
    document.querySelector<HTMLMetaElement>('meta[name="csrf-token"]')
      ?.content ?? "";
  const client = new WorkbenchClient(
    [root.dataset.realm, root.dataset.scope].join("/"),
    csrf,
    fetch,
    {
      stage: root.dataset.catalogStage ?? "",
      version: root.dataset.catalogVersion ?? "",
    },
  );
  createRoot(root).render(<Shell root={root} client={client} />);
}
