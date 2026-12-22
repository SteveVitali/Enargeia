// The catalog module's mounted discovery campaigns (C201-UI05) and metadata
// freshness (C201-UI07). A campaign starts from admitted seeds and produces
// candidates within its finite depth, new-origin and candidate ceilings, its
// exploration share and its budget root; the frontier shows each entry's
// parent path, rank explanation and unexpanded, blocked or stopped state.
// Iterations are separate from refresh schedules. Metadata freshness keeps the
// source-observed, last-checked and last-changed clocks apart and says when a
// 304 renewed nothing. Every command goes through the shared protocol and the
// server decides; a check draft grants nothing.
import { useState, useSyncExternalStore } from "react";
import {
  SEED_KINDS,
  discoveryRoutes,
  isCampaignHistory,
  isCampaignInspection,
  isCampaignPage,
  isFreshnessInspection,
  isFrontierPage,
  type CommandClient,
  type CommandJson,
} from "../workbench-client.ts";
import { StateNotice } from "../workbench-inspection.ts";
import {
  CommandReview,
  History,
  PendingView,
  ReadNotice,
  prepare,
  useRead,
  type CommandScope,
} from "../workbench-commands.ts";

const E201 = "urn:enargeia:phase2:E201:contracts:1#/$defs/";
const F1_EVALUATION = "urn:enargeia:schema:F1:1.0.0#/$defs/UseEvaluation";
const CONTROLS = [
  ["c201_ui05_6", "Start an iteration", discoveryRoutes.iterate],
  ["c201_ui05_7", "Pause", discoveryRoutes.pause],
  ["c201_ui05_8", "Resume", discoveryRoutes.resume],
  ["c201_ui05_9", "Cancel", discoveryRoutes.cancel],
] as const;

/** A JSON document field: the same closed value the API takes, parsed here. */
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

const words = (code: string) => code.replaceAll("_", " ");

export function DiscoveryPanel({
  client,
  scope,
  purpose,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
}) {
  const [generation, setGeneration] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [reason, setReason] = useState("");
  const [budgetRoot, setBudgetRoot] = useState("");
  const [locator, setLocator] = useState("");
  const [seedKind, setSeedKind] = useState<string>("catalog");
  const [cell, setCell] = useState({ id: "", version: "", digest: "" });
  const [useId, setUseId] = useState("");
  const [seedReason, setSeedReason] = useState("");
  const [documentText, setDocumentText] = useState("");
  const [objectId, setObjectId] = useState("");
  const [checkText, setCheckText] = useState("");
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
  const connected = Boolean(scope.realm && purpose);
  const list = useRead(
    client,
    connected ? discoveryRoutes.campaigns : null,
    isCampaignPage,
    generation,
  );
  const detail = useRead(
    client,
    connected && selected ? discoveryRoutes.campaign(selected) : null,
    isCampaignInspection,
    generation,
  );
  const history = useRead(
    client,
    connected && selected ? discoveryRoutes.history(selected) : null,
    isCampaignHistory,
    generation,
  );
  const frontier = useRead(
    client,
    connected && selected ? discoveryRoutes.frontier(selected) : null,
    isFrontierPage,
    generation,
  );
  const freshness = useRead(
    client,
    connected && objectId ? discoveryRoutes.freshness(objectId) : null,
    isFreshnessInspection,
    generation,
  );
  if (!connected)
    return (
      <section className="panel" aria-label="Discovery campaigns">
        <h2>Discovery campaigns</h2>
        <StateNotice
          state={{
            kind: "blocked",
            reason:
              "Discovery campaigns are unavailable: the discovery owner is not connected.",
            owner: "the source discovery service",
          }}
        />
      </section>
    );
  const sent = () => setGeneration((g) => g + 1);
  const command = (
    operation: string,
    path: string,
    identifier: string | null,
    input: CommandJson,
  ) =>
    prepare(
      client,
      scope,
      purpose,
      operation,
      path,
      identifier,
      input,
      reason,
      budgetRoot,
    );
  const ready = Boolean(reason && budgetRoot);
  const current = detail?.kind === "current" ? detail.value : null;
  const documentValue = parsed(documentText);
  const checkValue = parsed(checkText);
  const action = (operation: string) =>
    current?.state.actions.find((a) => a.operation_id === operation);
  const cellReady = Boolean(cell.id && cell.version && cell.digest);
  return (
    <section
      className="panel command-panel discovery"
      aria-label="Discovery campaigns"
    >
      <h2>Discovery campaigns</h2>
      <p>
        Seeded, finite campaigns that produce source candidates. Discovery never
        admits data use and is separate from refresh schedules.
      </p>
      {pending && (
        <section aria-label="Latest discovery command">
          <h3>Latest command</h3>
          <PendingView client={client} pending={pending} />
        </section>
      )}
      <section aria-label="Campaigns">
        <h3>Campaigns</h3>
        {list && list.kind !== "current" && <ReadNotice read={list} />}
        {list?.kind === "current" && list.value.items.length === 0 && (
          <StateNotice
            state={{ kind: "empty", frame: "this tenant's campaigns" }}
          />
        )}
        {list?.kind === "current" && list.value.items.length > 0 && (
          <table>
            <caption>Campaigns</caption>
            <thead>
              <tr>
                <th scope="col">Purpose</th>
                <th scope="col">State</th>
                <th scope="col">Depth</th>
                <th scope="col">New origins</th>
                <th scope="col">Candidates</th>
                <th scope="col">Exploration share</th>
                <th scope="col">Budget root</th>
              </tr>
            </thead>
            <tbody>
              {list.value.items.map((c) => (
                <tr key={c.ref.id}>
                  <td>
                    <button type="button" onClick={() => setSelected(c.ref.id)}>
                      {c.purpose}
                    </button>
                  </td>
                  <td>{c.state}</td>
                  <td>{c.max_depth}</td>
                  <td>{c.max_new_origins}</td>
                  <td>{c.max_candidates}</td>
                  <td>
                    {c.discovery_disabled
                      ? "discovery disabled"
                      : String(c.exploration_share)}
                  </td>
                  <td>{c.budget.root_id}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      {detail && detail.kind !== "current" && <ReadNotice read={detail} />}
      {current && (
        <section aria-label="Campaign detail">
          <h3>{"Campaign " + current.state.ref.id}</h3>
          <dl>
            <dt>State</dt>
            <dd data-field="state">{current.state.lifecycle}</dd>
            <dt>Version</dt>
            <dd data-field="version">{current.document.ref.version}</dd>
            <dt>Ranking policy</dt>
            <dd>
              {current.document.ranking_policy_ref.id +
                " " +
                current.document.ranking_policy_ref.version}
            </dd>
            <dt>Stop rule</dt>
            <dd>{current.document.stop_rule}</dd>
            <dt>Budget</dt>
            <dd data-field="budget">
              {current.document.budget.root_id +
                (current.document.budget.execution_enabled
                  ? ""
                  : " (execution disabled)") +
                ": " +
                current.document.budget.dimensions
                  .map((d) => d.name + " " + (d.limit ?? "no limit"))
                  .join(", ")}
            </dd>
            <dt>Availability</dt>
            <dd>
              {current.state.availability +
                (current.state.omissions.length
                  ? " (" + current.state.omissions.map(words).join(", ") + ")"
                  : "")}
            </dd>
          </dl>
          <ul aria-label="Campaign actions">
            {current.state.actions.map((a) => (
              <li key={a.operation_id} data-action={a.operation_id}>
                {a.operation_id +
                  ": " +
                  a.state +
                  (a.reason_code ? " (" + words(a.reason_code) + ")" : "")}
              </li>
            ))}
          </ul>
          {frontier && frontier.kind !== "current" && (
            <ReadNotice read={frontier} />
          )}
          {frontier?.kind === "current" && (
            <table>
              <caption>
                {"Frontier" +
                  (frontier.value.omission_codes.length
                    ? " (" +
                      frontier.value.omission_codes.map(words).join(", ") +
                      ")"
                    : "")}
              </caption>
              <thead>
                <tr>
                  <th scope="col">Locator</th>
                  <th scope="col">Depth</th>
                  <th scope="col">Parent</th>
                  <th scope="col">State</th>
                  <th scope="col">Stop reason</th>
                  <th scope="col">Rank explanation</th>
                </tr>
              </thead>
              <tbody>
                {frontier.value.items.map((e) => (
                  <tr key={e.envelope.id} data-entry-state={e.state}>
                    <td>{e.locator_ref.locator_id ?? e.locator_ref.id}</td>
                    <td>{e.depth}</td>
                    <td>{e.parent_entry_id ?? "seed"}</td>
                    <td>{words(e.state)}</td>
                    <td>{e.stop_reason ? words(e.stop_reason) : ""}</td>
                    <td>{e.priority_explanation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
          <History read={history} />
        </section>
      )}
      <fieldset>
        <legend>Discovery command reason and budget</legend>
        <label>
          Discovery reason
          <input value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
        <label>
          Discovery budget root
          <input
            value={budgetRoot}
            onChange={(e) => setBudgetRoot(e.target.value)}
          />
        </label>
      </fieldset>
      <fieldset>
        <legend>Record an admitted seed</legend>
        <label>
          Seed locator
          <input value={locator} onChange={(e) => setLocator(e.target.value)} />
        </label>
        <label>
          Seed kind
          <select
            value={seedKind}
            onChange={(e) => setSeedKind(e.target.value)}
          >
            {SEED_KINDS.map((k) => (
              <option key={k} value={k}>
                {words(k)}
              </option>
            ))}
          </select>
        </label>
        {(["id", "version", "digest"] as const).map((f) => (
          <label key={f}>
            {"Coverage cell " + f}
            <input
              value={cell[f]}
              onChange={(e) => setCell({ ...cell, [f]: e.target.value })}
            />
          </label>
        ))}
        <label>
          Metadata use evaluation
          <input value={useId} onChange={(e) => setUseId(e.target.value)} />
        </label>
        <label>
          Why this seed
          <input
            value={seedReason}
            onChange={(e) => setSeedReason(e.target.value)}
          />
        </label>
        <CommandReview
          client={client}
          label="Review the seed command"
          disabled={!ready || !locator || !cellReady || !useId || !seedReason}
          build={() =>
            command("c201_ui05_11", discoveryRoutes.seeds, null, {
              locator,
              kind: seedKind,
              coverage_cell_ref: {
                schema_uri: E201 + "CoverageCell",
                kind: "CoverageCell",
                ...cell,
              },
              metadata_use_ref: {
                schema_uri: F1_EVALUATION,
                kind: "F1.UseEvaluation",
                id: useId,
              },
              reason: seedReason,
            } as unknown as CommandJson)
          }
          onSent={sent}
        />
      </fieldset>
      <fieldset>
        <legend>Campaign document</legend>
        <label>
          Campaign (C201 Campaign document)
          <textarea
            value={documentText}
            onChange={(e) => setDocumentText(e.target.value)}
          />
        </label>
        {documentText && !documentValue && (
          <p role="alert">The campaign document is not a JSON object.</p>
        )}
        {current && (
          <button
            type="button"
            onClick={() =>
              setDocumentText(JSON.stringify(current.document, null, 2))
            }
          >
            Load the selected campaign's current version
          </button>
        )}
        <CommandReview
          client={client}
          label="Review the create campaign command"
          disabled={!ready || !documentValue}
          build={() =>
            command(
              "c201_ui05_4",
              discoveryRoutes.campaigns,
              null,
              documentValue ?? {},
            )
          }
          onSent={sent}
        />
        <CommandReview
          client={client}
          label="Review the revise campaign command"
          disabled={
            !ready ||
            !documentValue ||
            !selected ||
            action("c201_ui05_5")?.state !== "available"
          }
          build={() =>
            command(
              "c201_ui05_5",
              discoveryRoutes.revise(selected ?? ""),
              selected,
              documentValue ?? {},
            )
          }
          onSent={sent}
        />
      </fieldset>
      {current && (
        <fieldset>
          <legend>Campaign controls</legend>
          {CONTROLS.map(([operation, label, route]) => {
            const available = action(operation);
            return (
              <CommandReview
                key={operation}
                client={client}
                label={"Review: " + label}
                disabled={!ready || available?.state !== "available"}
                build={() =>
                  command(operation, route(selected ?? ""), selected, {
                    target_ref: available?.prerequisite_refs[0],
                    checkpoint_ref: null,
                    basis_refs: [],
                  } as unknown as CommandJson)
                }
                onSent={sent}
              />
            );
          })}
        </fieldset>
      )}
      <section aria-label="Metadata freshness">
        <h3>Metadata freshness</h3>
        <label>
          Catalog object
          <input
            value={objectId}
            onChange={(e) => setObjectId(e.target.value)}
          />
        </label>
        {freshness && freshness.kind !== "current" && (
          <ReadNotice read={freshness} />
        )}
        {freshness?.kind === "current" && (
          <>
            <dl>
              <dt>Freshness</dt>
              <dd data-field="freshness">{freshness.value.state.lifecycle}</dd>
              <dt>Last check</dt>
              <dd>
                {words(freshness.value.document.http_result) +
                  (freshness.value.document.validator
                    ? " for validator " + freshness.value.document.validator
                    : "")}
              </dd>
              <dt>304 scope</dt>
              <dd data-field="scope">
                {freshness.value.state.omissions.length
                  ? freshness.value.state.omissions.map(words).join(", ")
                  : "the exact retained representation only; row freshness is never claimed"}
              </dd>
            </dl>
            <table>
              <caption>Field clocks</caption>
              <thead>
                <tr>
                  <th scope="col">Field</th>
                  <th scope="col">Value state</th>
                  <th scope="col">Freshness</th>
                  <th scope="col">Source observed</th>
                  <th scope="col">Last checked</th>
                  <th scope="col">Last changed</th>
                  <th scope="col">Next due</th>
                </tr>
              </thead>
              <tbody>
                {freshness.value.document.fields.map((f) => (
                  <tr key={f.selector}>
                    <td>{f.selector}</td>
                    <td>{words(f.value_state)}</td>
                    <td>{words(f.freshness)}</td>
                    <td>{f.observed_at}</td>
                    <td>{f.last_checked_at}</td>
                    <td>{f.last_changed_at ?? "unknown"}</td>
                    <td>{f.next_due_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
        <label>
          Metadata check draft (E201 MetadataCheckDraft document)
          <textarea
            value={checkText}
            onChange={(e) => setCheckText(e.target.value)}
          />
        </label>
        {checkText && !checkValue && (
          <p role="alert">The check draft is not a JSON object.</p>
        )}
        <CommandReview
          client={client}
          label="Review the metadata check draft command"
          disabled={!ready || !checkValue}
          build={() =>
            command(
              "c201_ui07_2",
              discoveryRoutes.metadataChecks,
              null,
              checkValue ?? {},
            )
          }
          onSent={sent}
        />
      </section>
    </section>
  );
}
