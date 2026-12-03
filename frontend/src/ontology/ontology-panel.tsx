// The meaning module's mounted view of the ONT-REG module, type and predicate
// registry. Every read and command goes through the one command client to the
// same HTTP handlers an engineering API client uses. It shows the eight ontology
// families and the separate research-application map, every registered module
// version, a module's lifecycle, types (with their grain), predicates
// (endpoints, value, cardinality, temporal mode), dependencies, the head's
// compatibility as the server computed it, history, and the caller's actual scoped
// permission on each action with the reason it is blocked. Review, activation,
// suspension and retirement cite exactly the references the server publishes
// for that action (the target version, the rubric, the impact, the approving
// review); nothing is computed here that the server did not answer.
import { useState, useSyncExternalStore } from "react";
import type { ActionAvailability, Ref } from "../wire.generated.ts";
import {
  isOntologyHistory,
  isOntologyInspection,
  isOntologyPage,
  ontologyRoutes,
  type CommandClient,
  type CommandJson,
  type OntologyVersion,
} from "../workbench-client.ts";
import { StateNotice, VersionDiff } from "../workbench-inspection.ts";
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
import { servedFamilies, type Families } from "./families.ts";
import { VersionEditor } from "./version-editor.tsx";

const actionWords: Record<string, string> = {
  ont_reg_5: "Propose a new version",
  ont_reg_6: "Review the head version",
  ont_reg_7: "Activate",
  ont_reg_8: "Suspend the active version",
  ont_reg_9: "Retire the module",
};

function Actions({ actions }: { actions: ActionAvailability[] }) {
  return (
    <ul aria-label="Your current permission">
      {actions.map((a) => (
        <li
          key={a.operation_id}
          data-action={a.operation_id}
          data-state={a.state}
        >
          {actionWords[a.operation_id] ?? a.operation_id}: {a.state}
          {a.reason_code ? ` (${a.reason_code.replaceAll("_", " ")})` : ""}
        </li>
      ))}
    </ul>
  );
}

function FamilyTables({ families }: { families: Families }) {
  return (
    <>
      <table>
        <caption>Ontology families (H1–H8)</caption>
        <thead>
          <tr>
            <th scope="col">Family</th>
            <th scope="col">Meaning</th>
            <th scope="col">Activation</th>
          </tr>
        </thead>
        <tbody>
          {families.horizons.map(([id, label, held]) => (
            <tr key={id}>
              <td>{id}</td>
              <td>{label}</td>
              <td>
                {held ? "held: design only" : "under review and authority"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <table>
        <caption>Research applications (D1–D8; not ontology families)</caption>
        <thead>
          <tr>
            <th scope="col">Application</th>
            <th scope="col">Title</th>
            <th scope="col">Families it applies</th>
          </tr>
        </thead>
        <tbody>
          {families.applications.map(([id, title, horizons, service]) => (
            <tr key={id}>
              <td>{id}</td>
              <td>{title}</td>
              <td>
                {service
                  ? "cross-domain record and change service over every family"
                  : horizons.join(", ")}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

const refText = (r: Ref | null) =>
  r ? r.id + ("version" in r ? `@${r.version}` : "") : "none";

function flat(doc: OntologyVersion): Record<string, string> {
  const out: Record<string, string> = {
    families: doc.horizon_ids.join(", "),
    dependencies: doc.dependency_refs.map(refText).join(", ") || "none",
  };
  for (const t of doc.type_signatures)
    out[`type ${t.type_id}`] =
      `grain ${t.identity_policy_ref.id}; ${t.definition}`;
  for (const p of doc.predicate_signatures)
    out[`predicate ${p.predicate_id}`] = [
      refText(p.subject_type_ref),
      p.object_type_ref
        ? refText(p.object_type_ref)
        : `literal ${p.literal_type}`,
      p.cardinality,
      p.temporal_policy_ref.id,
      p.definition,
    ].join("; ");
  return out;
}

function Signatures({ doc }: { doc: OntologyVersion }) {
  return (
    <>
      <table>
        <caption>Types</caption>
        <thead>
          <tr>
            <th scope="col">Type</th>
            <th scope="col">Grain</th>
            <th scope="col">Parents</th>
            <th scope="col">Definition</th>
          </tr>
        </thead>
        <tbody>
          {doc.type_signatures.map((t) => (
            <tr key={t.type_id}>
              <td>{t.type_id}</td>
              <td data-field="grain">{t.identity_policy_ref.id}</td>
              <td>{t.parent_type_refs.map(refText).join(", ") || "none"}</td>
              <td>{t.definition}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <table>
        <caption>Predicates</caption>
        <thead>
          <tr>
            <th scope="col">Predicate</th>
            <th scope="col">Subject</th>
            <th scope="col">Value</th>
            <th scope="col">Cardinality</th>
            <th scope="col">Temporal mode</th>
            <th scope="col">Evidence</th>
          </tr>
        </thead>
        <tbody>
          {doc.predicate_signatures.map((p) => (
            <tr key={p.predicate_id}>
              <td>{p.predicate_id}</td>
              <td>{refText(p.subject_type_ref)}</td>
              <td>
                {p.object_type_ref
                  ? refText(p.object_type_ref)
                  : `literal ${p.literal_type}`}
              </td>
              <td>{p.cardinality}</td>
              <td>{p.temporal_policy_ref.id}</td>
              <td>{p.evidence_requirement_ref.id}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

/** One lifecycle command: a ReviewInput citing exactly the action's prerequisites. */
function LifecycleCommand({
  client,
  scope,
  purpose,
  moduleId,
  action,
  path,
  label,
  decisions,
  onSent,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  moduleId: string;
  action: ActionAvailability;
  path: string;
  label: string;
  decisions: readonly string[];
  onSent: () => void;
}) {
  const [decision, setDecision] = useState(decisions[0] ?? "approve");
  const [budgetRoot, setBudgetRoot] = useState("");
  const [reason, setReason] = useState("");
  const cited = action.prerequisite_refs;
  if (action.state !== "available")
    return (
      <StateNotice
        state={{
          kind: "blocked",
          reason: `${label}: ${action.state} (${(action.reason_code ?? "unavailable").replaceAll("_", " ")}).`,
          owner: "the ontology registry reviewers and operators",
        }}
      />
    );
  return (
    <fieldset>
      <legend>{label}</legend>
      <p>
        Cites version {refText(cited[0] ?? null)}, the published review rubric
        and the exact impact {cited[2]?.id ?? ""}
        {cited.length > 3 ? ", and the approving review in force" : ""}.
      </p>
      {decisions.length > 1 && (
        <label>
          Decision
          <select
            value={decision}
            onChange={(e) => setDecision(e.target.value)}
          >
            {decisions.map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </label>
      )}
      <label>
        Budget root
        <input
          value={budgetRoot}
          onChange={(e) => setBudgetRoot(e.target.value)}
        />
      </label>
      <label>
        Reason
        <input value={reason} onChange={(e) => setReason(e.target.value)} />
      </label>
      <CommandReview
        client={client}
        label={`Review the ${label.toLowerCase()} command`}
        disabled={!reason || !budgetRoot || cited.length < 3}
        build={() =>
          prepare(
            client,
            scope,
            purpose,
            action.operation_id,
            path,
            moduleId,
            {
              candidate_ref: cited[0],
              decision,
              rubric_ref: cited[1],
              readout_refs: cited.slice(3),
              impact_ref: cited[2],
              remaining_obligation_refs: [],
            } as unknown as CommandJson,
            reason,
            budgetRoot,
          )
        }
        onSent={onSent}
      />
    </fieldset>
  );
}

function ModuleDetail({
  client,
  scope,
  purpose,
  families,
  id,
  generation,
  onChanged,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  families: Families;
  id: string;
  generation: number;
  onChanged: () => void;
}) {
  const read = useRead(
    client,
    ontologyRoutes.module(id),
    isOntologyInspection,
    generation,
  );
  const history = useRead(
    client,
    ontologyRoutes.history(id),
    isOntologyHistory,
    generation,
  );
  const versions = useRead(
    client,
    ontologyRoutes.versions(id),
    isOntologyPage,
    generation,
  );
  if (!read) return null;
  if (read.kind !== "current") return <ReadNotice read={read} />;
  const { state, document } = read.value;
  const link = (rel: string) =>
    state.links.find((l) => l.rel === rel)?.resource_id;
  const activeVersion = link("active_version");
  // The head's activation impact as the server computed it: never derived here.
  const classification = link("impact_classification") ?? "unknown";
  const baseVersion = link("impact_base");
  const changes = state.links
    .filter((l) => l.rel === "impact_change")
    .map((l) => l.resource_id);
  const dependents = state.links
    .filter((l) => l.rel === "dependent")
    .map((l) => l.resource_id);
  const base =
    versions?.kind === "current"
      ? versions.value.items.find((v) => v.version === baseVersion)
      : undefined;
  const action = (op: string) =>
    state.actions.find((a) => a.operation_id === op);
  const head = state.ref;
  const lifecycle: [string, string, string, readonly string[]][] = [
    [
      "ont_reg_6",
      ontologyRoutes.review(id),
      "Review",
      ["approve", "reject", "request_changes", "abstain"],
    ],
    ["ont_reg_7", ontologyRoutes.activate(id), "Activation", ["approve"]],
    ["ont_reg_8", ontologyRoutes.suspend(id), "Suspension", ["approve"]],
    ["ont_reg_9", ontologyRoutes.retire(id), "Retirement", ["approve"]],
  ];
  return (
    <section aria-labelledby="module-heading" className="panel">
      <h3 id="module-heading" tabIndex={-1}>
        Module {document.module_id}
      </h3>
      <dl>
        <dt>Lifecycle</dt>
        <dd data-field="lifecycle">{state.lifecycle}</dd>
        <dt>Head version</dt>
        <dd data-field="head">
          {document.version} (digest{" "}
          <code data-field="digest">
            {"digest" in head ? head.digest : "none"}
          </code>
          )
        </dd>
        <dt>Transport head</dt>
        <dd>
          <code data-field="etag">{state.etag}</code>
        </dd>
        <dt>Active version</dt>
        <dd data-field="active">{activeVersion ?? "no active version"}</dd>
        <dt>Families</dt>
        <dd>
          {document.horizon_ids
            .map(
              (h) =>
                `${h} ${families.horizons.find(([k]) => k === h)?.[1] ?? ""}`,
            )
            .join("; ")}
        </dd>
        <dt>Dependencies</dt>
        <dd>{document.dependency_refs.map(refText).join(", ") || "none"}</dd>
        <dt>Compatibility declaration</dt>
        <dd>{document.compatibility_plan_ref.kind}</dd>
        <dt>Observed</dt>
        <dd>
          <time dateTime={state.observed_at}>{state.observed_at}</time> (policy
          epoch {state.policy_epoch})
        </dd>
        <dt>Omitted</dt>
        <dd>{state.omissions.join(", ").replaceAll("_", " ") || "nothing"}</dd>
      </dl>
      {state.availability === "partial" && (
        <StateNotice
          state={{
            kind: "partial",
            shown: 1,
            denominator: null,
            omission: state.omissions.join(", ").replaceAll("_", " "),
            next: "activate its dependencies first",
          }}
        />
      )}
      <Actions actions={state.actions} />
      <Signatures doc={document} />
      <section aria-label="Compatibility">
        <h4>Compatibility of the head version</h4>
        <p data-field="classification">
          {classification === "initial"
            ? "Initial: no version has been served; activation would be the first."
            : classification === "unchanged"
              ? "Unchanged: the head is the version consumers are served."
              : `${classification} against version ${baseVersion ?? "unknown"}` +
                (classification === "breaking"
                  ? " (needs an exact breaking-migration declaration)"
                  : "")}
        </p>
        {changes.length > 0 && (
          <ul aria-label="Changes">
            {changes.map((c) => (
              <li key={c}>{c.replaceAll("_", " ")}</li>
            ))}
          </ul>
        )}
        {dependents.length > 0 && (
          <p data-field="dependents">
            Active modules that depend on it (it keeps serving them):{" "}
            {dependents.join(", ")}
          </p>
        )}
        {base && base.version !== document.version && (
          <VersionDiff
            before={{ label: `served ${base.version}`, values: flat(base) }}
            after={{
              label: `head ${document.version}`,
              values: flat(document),
            }}
          />
        )}
      </section>
      <History read={history} />
      {lifecycle.map(([op, path, label, decisions]) => {
        const found = action(op);
        return found ? (
          <LifecycleCommand
            key={op}
            client={client}
            scope={scope}
            purpose={purpose}
            moduleId={id}
            action={found}
            path={path}
            label={label}
            decisions={decisions}
            onSent={onChanged}
          />
        ) : null;
      })}
      {action("ont_reg_5")?.state === "available" && (
        <VersionEditor
          key={"revise-" + state.etag}
          client={client}
          scope={scope}
          purpose={purpose}
          families={families}
          base={document}
          parent={action("ont_reg_5")?.prerequisite_refs[0] ?? null}
          onSent={onChanged}
        />
      )}
    </section>
  );
}

export function OntologyPanel({
  client,
  scope,
  purpose,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
}) {
  const [generation, setGeneration] = useState(0);
  const [selected, setSelected] = useState<string>();
  const families = servedFamilies(document);
  const connected = !!scope.realm && !!purpose;
  const refresh = () => setGeneration((g) => g + 1);
  const modules = useRead(
    client,
    connected ? ontologyRoutes.modules : null,
    isOntologyPage,
    generation,
  );
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
  if (!families)
    return (
      <StateNotice
        state={{
          kind: "unknown",
          missing:
            "The ontology family table this page serves could not be read; reload this page.",
        }}
      />
    );
  if (!connected)
    return (
      <section className="panel" aria-label="Ontology registry">
        <h2>Ontology registry</h2>
        <FamilyTables families={families} />
        <StateNotice
          state={{
            kind: "blocked",
            reason:
              "The ontology registry is unavailable: its owner is not connected.",
            owner: "the ontology registry service",
          }}
        />
      </section>
    );
  const byModule = new Map<string, OntologyVersion[]>();
  if (modules?.kind === "current")
    for (const v of modules.value.items)
      byModule.set(v.module_id, [...(byModule.get(v.module_id) ?? []), v]);
  return (
    <section
      className="panel command-panel ontology"
      aria-label="Ontology registry"
    >
      <h2>Ontology registry</h2>
      <button type="button" onClick={refresh}>
        Read current state again
      </button>
      {pending && (
        <section aria-label="Latest command">
          <h3>Latest command</h3>
          <PendingView client={client} pending={pending} />
        </section>
      )}
      <FamilyTables families={families} />
      <section aria-labelledby="modules-heading">
        <h3 id="modules-heading">Registered modules</h3>
        {modules && modules.kind !== "current" && <ReadNotice read={modules} />}
        {modules?.kind === "current" && <PageNotice page={modules.value} />}
        {modules?.kind === "current" &&
          (byModule.size ? (
            <ul aria-label="Modules">
              {[...byModule].map(([moduleId, versions]) => (
                <li key={moduleId}>
                  <button
                    type="button"
                    aria-pressed={selected === moduleId}
                    onClick={() => setSelected(moduleId)}
                  >
                    Inspect module {moduleId}
                  </button>{" "}
                  versions {versions.map((v) => v.version).join(", ")}; families{" "}
                  {versions[versions.length - 1]?.horizon_ids.join(", ")}
                </li>
              ))}
            </ul>
          ) : (
            <StateNotice
              state={{ kind: "empty", frame: "the registered modules" }}
            />
          ))}
        <VersionEditor
          key={"create-" + generation}
          client={client}
          scope={scope}
          purpose={purpose}
          families={families}
          base={null}
          parent={null}
          onSent={refresh}
        />
        {selected && (
          <ModuleDetail
            client={client}
            scope={scope}
            purpose={purpose}
            families={families}
            id={selected}
            generation={generation}
            onChanged={refresh}
          />
        )}
      </section>
    </section>
  );
}
