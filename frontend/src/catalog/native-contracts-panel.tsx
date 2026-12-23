// The catalog module's mounted native schemas and stream contracts
// (C201-UI03). A stream contract is the versioned recipe of one native
// namespace and source epoch; its native schema is recorded as the source
// states it (unresolved meaning stays unresolved); its connector profile
// claims capabilities as documentation only. The stream shows, for each
// claimed capability, whether it is qualified now for this exact stream,
// deployment and epoch or why not: documentation alone never enables one.
// Capability probe plans are plans: nothing here contacts a source. Every
// command goes through the shared protocol and the server decides.
import { useState, useSyncExternalStore } from "react";
import {
  contractRoutes,
  isConnectorInspection,
  isConnectorPage,
  isContractHistory,
  isProbeInspection,
  isSchemaInspection,
  isSchemaPage,
  isStreamInspection,
  isStreamPage,
  qualificationOf,
  type CommandClient,
  type CommandJson,
} from "../workbench-client.ts";
import { StateNotice } from "../workbench-inspection.ts";
import {
  CommandReview,
  History,
  PageNotice,
  PendingView,
  ReadNotice,
  prepare,
  useRead,
  type CommandScope,
} from "../workbench-commands.ts";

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

const DOCUMENTS = [
  ["stream", "Stream contract (C201 StreamContract document)"],
  ["schema", "Native schema revision (C201 NativeSchemaRevision document)"],
  ["connector", "Connector profile (E201 ConnectorDraft document)"],
  ["probe", "Capability probe plan (E201 CapabilityProbeDraft document)"],
] as const;
type DocumentKind = (typeof DOCUMENTS)[number][0];
// The E201 definitions a retirement may cite as its basis (the server's
// RETIREMENT_BASIS_KINDS); the operator chooses one and enters its ID.
const BASIS_KINDS = [
  "DispositionRequest",
  "RepairProposalDraft",
  "DriftInspection",
];

export function NativeContractsPanel({
  client,
  scope,
  purpose,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
}) {
  const [generation, setGeneration] = useState(0);
  const [stream, setStream] = useState<string | null>(null);
  const [schema, setSchema] = useState("");
  const [connector, setConnector] = useState("");
  const [probe, setProbe] = useState("");
  const [reason, setReason] = useState("");
  const [budgetRoot, setBudgetRoot] = useState("");
  const [basisKind, setBasisKind] = useState("");
  const [basisId, setBasisId] = useState("");
  const [texts, setTexts] = useState<Record<DocumentKind, string>>({
    stream: "",
    schema: "",
    connector: "",
    probe: "",
  });
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
  const connected = Boolean(scope.realm && purpose);
  const streams = useRead(
    client,
    connected ? contractRoutes.streams : null,
    isStreamPage,
    generation,
  );
  const schemas = useRead(
    client,
    connected ? contractRoutes.schemas : null,
    isSchemaPage,
    generation,
  );
  const connectors = useRead(
    client,
    connected ? contractRoutes.connectors : null,
    isConnectorPage,
    generation,
  );
  const detail = useRead(
    client,
    connected && stream ? contractRoutes.stream(stream) : null,
    isStreamInspection,
    generation,
  );
  const history = useRead(
    client,
    connected && stream ? contractRoutes.streamHistory(stream) : null,
    isContractHistory,
    generation,
  );
  const schemaRead = useRead(
    client,
    connected && schema ? contractRoutes.schema(schema) : null,
    isSchemaInspection,
    generation,
  );
  const connectorRead = useRead(
    client,
    connected && connector ? contractRoutes.connector(connector) : null,
    isConnectorInspection,
    generation,
  );
  const probeRead = useRead(
    client,
    connected && probe ? contractRoutes.probe(probe) : null,
    isProbeInspection,
    generation,
  );
  if (!connected)
    return (
      <section
        className="panel"
        aria-label="Native schemas and stream contracts"
      >
        <h2>Native schemas and stream contracts</h2>
        <StateNotice
          state={{
            kind: "blocked",
            reason:
              "Stream contracts are unavailable: the native contract owner is not connected.",
            owner: "the native contract service",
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
  const value = (kind: DocumentKind) => parsed(texts[kind]);
  const action = (operation: string) =>
    current?.state.actions.find((a) => a.operation_id === operation);
  const shownSchema = schemaRead?.kind === "current" ? schemaRead.value : null;
  const shownConnector =
    connectorRead?.kind === "current" ? connectorRead.value : null;
  const shownProbe = probeRead?.kind === "current" ? probeRead.value : null;
  return (
    <section
      className="panel command-panel native-contracts"
      aria-label="Native schemas and stream contracts"
    >
      <h2>Native schemas and stream contracts</h2>
      <p>
        Versioned acquisition recipes over exact catalog objects. A capability
        is enabled only when it is qualified for the exact stream, deployment
        and epoch; documentation alone never enables one, and nothing here
        contacts a source.
      </p>
      {pending && (
        <section aria-label="Latest native contract command">
          <h3>Latest command</h3>
          <PendingView client={client} pending={pending} />
        </section>
      )}
      <section aria-label="Stream contracts">
        <h3>Stream contracts</h3>
        {streams && streams.kind !== "current" && <ReadNotice read={streams} />}
        {streams?.kind === "current" && streams.value.items.length === 0 && (
          <StateNotice
            state={{ kind: "empty", frame: "this tenant's stream contracts" }}
          />
        )}
        {streams?.kind === "current" && streams.value.items.length > 0 && (
          <>
            <PageNotice page={streams.value} />
            <table>
              <caption>Stream contracts</caption>
              <thead>
                <tr>
                  <th scope="col">Native namespace</th>
                  <th scope="col">Version</th>
                  <th scope="col">Source epoch</th>
                  <th scope="col">Claimed capabilities</th>
                </tr>
              </thead>
              <tbody>
                {streams.value.items.map((s) => (
                  <tr key={s.ref.id}>
                    <td>
                      <button type="button" onClick={() => setStream(s.ref.id)}>
                        {s.native_namespace}
                      </button>
                    </td>
                    <td>{s.ref.version}</td>
                    <td>{s.source_epoch}</td>
                    <td>
                      {s.capabilities
                        .map((c) => c.name + " (" + words(c.status) + ")")
                        .join(", ")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </>
        )}
      </section>
      {detail && detail.kind !== "current" && <ReadNotice read={detail} />}
      {current && (
        <section aria-label="Stream contract detail">
          <h3>{"Stream " + current.state.ref.id}</h3>
          <dl>
            <dt>Lifecycle</dt>
            <dd data-field="lifecycle">{current.state.lifecycle}</dd>
            <dt>Version</dt>
            <dd data-field="version">{current.document.ref.version}</dd>
            <dt>Grain</dt>
            <dd>{current.document.grain_statement}</dd>
            <dt>Universe</dt>
            <dd>{current.document.universe_statement}</dd>
            <dt>Source epoch</dt>
            <dd>{current.document.source_epoch}</dd>
            <dt>Native schema</dt>
            <dd data-field="schema">
              {current.state.omissions.includes("schema_unbound")
                ? "unbound: " + current.document.schema_ref.id + " (cited only)"
                : current.document.schema_ref.id +
                  " version " +
                  current.document.schema_ref.version}
            </dd>
            <dt>Connector</dt>
            <dd data-field="connector">
              {current.state.omissions.includes("connector_unbound")
                ? "unbound: " +
                  current.document.connector_ref.id +
                  " (cited only)"
                : current.document.connector_ref.id +
                  " version " +
                  current.document.connector_ref.version}
            </dd>
            <dt>Policy evaluation</dt>
            <dd>{current.document.policy_evaluation.id}</dd>
            <dt>Availability</dt>
            <dd data-field="availability">{current.state.availability}</dd>
          </dl>
          <table>
            <caption>
              Capabilities: claimed status and qualification now
            </caption>
            <thead>
              <tr>
                <th scope="col">Capability</th>
                <th scope="col">Claimed status</th>
                <th scope="col">API version</th>
                <th scope="col">Expires</th>
                <th scope="col">Enabled now</th>
              </tr>
            </thead>
            <tbody>
              {current.document.capabilities.map((c) => {
                const refused = qualificationOf(current.state, c.name);
                return (
                  <tr key={c.name} data-capability={c.name}>
                    <td>{c.name}</td>
                    <td>{words(c.status)}</td>
                    <td>{c.api_version ?? "unknown"}</td>
                    <td>{c.expires_at ?? "no expiry recorded"}</td>
                    <td data-field="enabled">
                      {refused === null
                        ? "qualified for this stream, deployment and epoch"
                        : "not enabled: " + words(refused)}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <ul aria-label="Stream actions">
            {current.state.actions.map((a) => (
              <li key={a.operation_id} data-action={a.operation_id}>
                {a.operation_id +
                  ": " +
                  a.state +
                  (a.reason_code ? " (" + words(a.reason_code) + ")" : "")}
              </li>
            ))}
          </ul>
          <History read={history} />
        </section>
      )}
      <section aria-label="Native schemas">
        <h3>Native schemas</h3>
        {schemas && schemas.kind !== "current" && <ReadNotice read={schemas} />}
        {schemas?.kind === "current" && schemas.value.items.length === 0 && (
          <StateNotice
            state={{ kind: "empty", frame: "this tenant's native schemas" }}
          />
        )}
        {schemas?.kind === "current" && schemas.value.items.length > 0 && (
          <ul aria-label="Native schema list">
            {schemas.value.items.map((s) => (
              <li key={s.ref.id}>
                <button type="button" onClick={() => setSchema(s.ref.id)}>
                  {s.ref.id + " for stream " + s.stream_id}
                </button>
              </li>
            ))}
          </ul>
        )}
        {schemaRead && schemaRead.kind !== "current" && (
          <ReadNotice read={schemaRead} />
        )}
        {shownSchema && (
          <table>
            <caption>
              {"Native fields (drift " +
                words(shownSchema.document.drift_class) +
                ")"}
            </caption>
            <thead>
              <tr>
                <th scope="col">Selector</th>
                <th scope="col">Declared type</th>
                <th scope="col">Observed types</th>
                <th scope="col">Units</th>
                <th scope="col">Key role</th>
                <th scope="col">Missingness</th>
              </tr>
            </thead>
            <tbody>
              {shownSchema.document.fields.map((f) => (
                <tr key={f.selector}>
                  <td>{f.selector}</td>
                  <td data-field="declared-type">
                    {f.declared_type ?? "not declared by the source"}
                  </td>
                  <td>{f.observed_types.join(", ") || "none observed"}</td>
                  <td>
                    {f.units_claim ? f.units_claim.id : "no units claimed"}
                  </td>
                  <td>{words(f.key_role)}</td>
                  <td>{f.missingness_states.map(words).join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      <section aria-label="Connector profiles">
        <h3>Connector profiles</h3>
        {connectors && connectors.kind !== "current" && (
          <ReadNotice read={connectors} />
        )}
        {connectors?.kind === "current" &&
          connectors.value.items.length === 0 && (
            <StateNotice
              state={{
                kind: "empty",
                frame: "this tenant's connector profiles",
              }}
            />
          )}
        {connectors?.kind === "current" &&
          connectors.value.items.length > 0 && (
            <ul aria-label="Connector profile list">
              {connectors.value.items.map((c, index) => (
                <li key={index}>
                  {c.name + " " + c.version + " (" + words(c.platform) + ")"}
                </li>
              ))}
            </ul>
          )}
        <label>
          Connector profile identifier
          <input
            value={connector}
            onChange={(e) => setConnector(e.target.value)}
          />
        </label>
        {connectorRead && connectorRead.kind !== "current" && (
          <ReadNotice read={connectorRead} />
        )}
        {shownConnector && (
          <dl>
            <dt>Connector</dt>
            <dd data-field="connector-name">
              {shownConnector.document.name +
                " " +
                shownConnector.document.version}
            </dd>
            <dt>Claims (documentation only)</dt>
            <dd data-field="claims">
              {shownConnector.document.claimed_capabilities
                .map((c) => c.name + " " + words(c.status))
                .join(", ")}
            </dd>
            <dt>Bounds</dt>
            <dd>
              {shownConnector.document.max_response_bytes +
                " bytes per response, " +
                shownConnector.document.max_page_count +
                " pages"}
            </dd>
          </dl>
        )}
        <label>
          Capability probe plan identifier
          <input value={probe} onChange={(e) => setProbe(e.target.value)} />
        </label>
        {probeRead && probeRead.kind !== "current" && (
          <ReadNotice read={probeRead} />
        )}
        {shownProbe && (
          <dl>
            <dt>Probe plan</dt>
            <dd data-field="probe">
              {shownProbe.document.body.name +
                " (" +
                words(shownProbe.document.body.probe_class) +
                ")"}
            </dd>
            <dt>State</dt>
            <dd data-field="probe-state">
              {shownProbe.state.lifecycle +
                (shownProbe.state.omissions.length
                  ? " (" +
                    shownProbe.state.omissions.map(words).join(", ") +
                    ")"
                  : "")}
            </dd>
          </dl>
        )}
      </section>
      <fieldset>
        <legend>Native contract command reason and budget</legend>
        <label>
          Native contract reason
          <input value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
        <label>
          Native contract budget root
          <input
            value={budgetRoot}
            onChange={(e) => setBudgetRoot(e.target.value)}
          />
        </label>
      </fieldset>
      {DOCUMENTS.map(([kind, label]) => (
        <fieldset key={kind}>
          <legend>{label}</legend>
          <label>
            {label}
            <textarea
              value={texts[kind]}
              onChange={(e) => setTexts({ ...texts, [kind]: e.target.value })}
            />
          </label>
          {texts[kind] && !value(kind) && (
            <p role="alert">The document is not a JSON object.</p>
          )}
          {kind === "stream" && current && (
            <button
              type="button"
              onClick={() =>
                setTexts({
                  ...texts,
                  stream: JSON.stringify(current.document, null, 2),
                })
              }
            >
              Load the selected stream's current version
            </button>
          )}
          {kind === "stream" && (
            <>
              <CommandReview
                client={client}
                label="Review the create stream contract command"
                disabled={!ready || !value("stream")}
                build={() =>
                  command(
                    "c201_ui03_4",
                    contractRoutes.streams,
                    null,
                    value("stream") ?? {},
                  )
                }
                onSent={sent}
              />
              <CommandReview
                client={client}
                label="Review the revise stream contract command"
                disabled={
                  !ready ||
                  !value("stream") ||
                  !stream ||
                  action("c201_ui03_5")?.state !== "available"
                }
                build={() =>
                  command(
                    "c201_ui03_5",
                    contractRoutes.reviseStream(stream ?? ""),
                    stream,
                    value("stream") ?? {},
                  )
                }
                onSent={sent}
              />
            </>
          )}
          {kind === "schema" && (
            <>
              <CommandReview
                client={client}
                label="Review the create native schema command"
                disabled={!ready || !value("schema")}
                build={() =>
                  command(
                    "c201_ui03_10",
                    contractRoutes.schemas,
                    null,
                    value("schema") ?? {},
                  )
                }
                onSent={sent}
              />
              <CommandReview
                client={client}
                label="Review the revise native schema command"
                disabled={!ready || !value("schema") || !schema}
                build={() =>
                  command(
                    "c201_ui03_11",
                    contractRoutes.reviseSchema(schema),
                    schema,
                    value("schema") ?? {},
                  )
                }
                onSent={sent}
              />
            </>
          )}
          {kind === "connector" && (
            <>
              <CommandReview
                client={client}
                label="Review the create connector profile command"
                disabled={!ready || !value("connector")}
                build={() =>
                  command(
                    "c201_ui03_15",
                    contractRoutes.connectors,
                    null,
                    value("connector") ?? {},
                  )
                }
                onSent={sent}
              />
              <CommandReview
                client={client}
                label="Review the revise connector profile command"
                disabled={!ready || !value("connector") || !connector}
                build={() =>
                  command(
                    "c201_ui03_16",
                    contractRoutes.reviseConnector(connector),
                    connector,
                    value("connector") ?? {},
                  )
                }
                onSent={sent}
              />
            </>
          )}
          {kind === "probe" && (
            <CommandReview
              client={client}
              label="Review the capability probe plan command"
              disabled={!ready || !value("probe")}
              build={() =>
                command(
                  "c201_ui03_17",
                  contractRoutes.probes,
                  null,
                  value("probe") ?? {},
                )
              }
              onSent={sent}
            />
          )}
        </fieldset>
      ))}
      {current && (
        <fieldset>
          <legend>Retire the stream contract</legend>
          <label>
            Retirement basis kind
            <select
              value={basisKind}
              onChange={(e) => setBasisKind(e.target.value)}
            >
              <option value="">Choose the basis kind</option>
              {BASIS_KINDS.map((k) => (
                <option key={k}>{k}</option>
              ))}
            </select>
          </label>
          <label>
            Retirement basis ID
            <input
              value={basisId}
              onChange={(e) => setBasisId(e.target.value)}
            />
          </label>
          <CommandReview
            client={client}
            label="Review: Retire the stream contract"
            disabled={
              !ready ||
              !basisKind ||
              !basisId.trim() ||
              action("c201_ui03_6")?.state !== "available"
            }
            build={() =>
              command(
                "c201_ui03_6",
                contractRoutes.retireStream(stream ?? ""),
                stream,
                {
                  target_ref: action("c201_ui03_6")?.prerequisite_refs[0],
                  checkpoint_ref: null,
                  basis_refs: [
                    {
                      schema_uri: `urn:enargeia:phase2:E201:contracts:1#/$defs/${basisKind}`,
                      kind: basisKind,
                      id: basisId.trim(),
                    },
                  ],
                } as unknown as CommandJson,
              )
            }
            onSent={sent}
          />
        </fieldset>
      )}
    </section>
  );
}
