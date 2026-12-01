// The operations module's mounted view of the ARCH-C01 inventory: the
// capabilities this runtime actually serves to the caller (each permitted
// operation available only when its owner is installed, and the capability's
// feature state), and the storage components with their state, history and
// latest health observation. Reads only, through the one command client to the
// same handlers an engineering API client uses.
import { useState } from "react";
import {
  inventoryRoutes,
  isCapabilityPage,
  isComponentInspection,
  isComponentPage,
  isHealthInspection,
  isHistoryPage,
  type CommandClient,
} from "../workbench-client.ts";
import { StateNotice } from "../workbench-inspection.ts";
import {
  History,
  PageNotice,
  ReadNotice,
  useRead,
} from "../workbench-commands.ts";

function ComponentDetail({
  client,
  id,
  generation,
}: {
  client: CommandClient;
  id: string;
  generation: number;
}) {
  const read = useRead(
    client,
    inventoryRoutes.component(id),
    isComponentInspection,
    generation,
  );
  const history = useRead(
    client,
    inventoryRoutes.history(id),
    isHistoryPage,
    generation,
  );
  const health = useRead(
    client,
    inventoryRoutes.health(id),
    isHealthInspection,
    generation,
  );
  if (!read) return null;
  if (read.kind !== "current") return <ReadNotice read={read} />;
  const { state, document } = read.value;
  return (
    <section aria-labelledby="component-heading" className="panel">
      <h4 id="component-heading" tabIndex={-1}>
        Component {document.component_id}
      </h4>
      <dl>
        <dt>Kind</dt>
        <dd>{document.kind}</dd>
        <dt>State</dt>
        <dd data-field="component-state">{state.lifecycle}</dd>
        <dt>Required</dt>
        <dd>{document.required ? "yes" : "no"}</dd>
        <dt>Snapshot</dt>
        <dd>{document.snapshot_id}</dd>
        <dt>Digest</dt>
        <dd>
          <code>{document.digest}</code>
        </dd>
        <dt>Observed</dt>
        <dd>
          <time dateTime={state.observed_at}>{state.observed_at}</time>
        </dd>
      </dl>
      {health && health.kind !== "current" && <ReadNotice read={health} />}
      {health?.kind === "current" && (
        <p data-field="health">
          Health {health.value.document.metric}: {health.value.document.status}{" "}
          observation for {health.value.document.scope}
          {health.value.document.status === "synthetic"
            ? " (synthetic: not a measurement)"
            : ""}
        </p>
      )}
      <History read={history} />
    </section>
  );
}

export function InventoryPanel({ client }: { client: CommandClient }) {
  const [generation, setGeneration] = useState(0);
  const [selected, setSelected] = useState<string>();
  const capabilities = useRead(
    client,
    inventoryRoutes.capabilities,
    isCapabilityPage,
    generation,
  );
  const components = useRead(
    client,
    inventoryRoutes.components,
    isComponentPage,
    generation,
  );
  return (
    <section
      className="panel inventory"
      aria-label="Capabilities and components"
    >
      <h2>Capabilities and components</h2>
      <button type="button" onClick={() => setGeneration((g) => g + 1)}>
        Read the inventory again
      </button>
      <section aria-labelledby="capabilities-heading">
        <h3 id="capabilities-heading">Capabilities this runtime serves you</h3>
        {capabilities && capabilities.kind !== "current" && (
          <ReadNotice read={capabilities} />
        )}
        {capabilities?.kind === "current" && (
          <PageNotice page={capabilities.value} />
        )}
        {capabilities?.kind === "current" &&
          (capabilities.value.items.length ? (
            <div
              className="scroll"
              role="region"
              aria-label="Capabilities"
              tabIndex={0}
            >
              <table>
                <caption>Capabilities</caption>
                <thead>
                  <tr>
                    <th scope="col">Capability</th>
                    <th scope="col">Feature state</th>
                    <th scope="col">Operations available</th>
                    <th scope="col">View</th>
                  </tr>
                </thead>
                <tbody>
                  {capabilities.value.items.map((c) => (
                    <tr key={c.capability_id} data-capability={c.capability_id}>
                      <td>{c.capability_id}</td>
                      <td data-field="feature">
                        {c.feature_state.replaceAll("_", " ")}
                      </td>
                      <td>
                        {
                          c.operations.filter((o) => o.state === "available")
                            .length
                        }{" "}
                        of {c.operations.length}
                      </td>
                      <td>
                        <a href={c.ui_route}>{c.ui_route}</a>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <StateNotice
              state={{ kind: "empty", frame: "the capabilities you may use" }}
            />
          ))}
      </section>
      <section aria-labelledby="components-heading">
        <h3 id="components-heading">Storage components</h3>
        {components && components.kind !== "current" && (
          <ReadNotice read={components} />
        )}
        {components?.kind === "current" && (
          <PageNotice page={components.value} />
        )}
        {components?.kind === "current" &&
          (components.value.items.length ? (
            <ul aria-label="Components">
              {components.value.items.map((c) => (
                <li key={c.component_id}>
                  <button
                    type="button"
                    aria-pressed={selected === c.component_id}
                    onClick={() => setSelected(c.component_id)}
                  >
                    Inspect component {c.component_id}
                  </button>{" "}
                  {c.kind}
                </li>
              ))}
            </ul>
          ) : (
            <StateNotice
              state={{ kind: "empty", frame: "the storage components" }}
            />
          ))}
        {selected && (
          <ComponentDetail
            client={client}
            id={selected}
            generation={generation}
          />
        )}
      </section>
    </section>
  );
}
