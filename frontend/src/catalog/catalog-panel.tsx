// The catalog module's mounted view of the C201-UI01 catalog inventory and the
// C201-UI04 source groups. Every read and command goes through the one command
// client to the same HTTP handlers an engineering API client uses. It shows each
// catalog object's kind, names, native identities, parents, readiness, health
// and exact head (version, digest, transport head), its versions side by side,
// what depends on it and its history; each source group's frozen members and
// each member's eligibility when it was frozen. Equal names never merge records:
// every row is its own identity. A group grants nothing (it never unions its
// members' authority). Commands cite exactly the head the server publishes.
import { useState, useSyncExternalStore } from "react";
import type { ActionAvailability, Ref } from "../wire.generated.ts";
import {
  OBJECT_KINDS,
  catalogRoutes,
  isCatalogHistory,
  isCatalogInspection,
  isCatalogPage,
  isGroupInspection,
  isGroupPage,
  type C201Ref,
  type CatalogObject,
  type CommandClient,
  type CommandJson,
  type SourceGroup,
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

const ZERO = "0".repeat(64);
const words = (code: string) => code.replaceAll("_", " ");
const refText = (r: C201Ref) => `${r.kind} ${r.id}@${r.version}`;

const actionWords: Record<string, string> = {
  c201_ui01_5: "Propose a revision",
  c201_ui01_6: "Retire the object",
  c201_ui04_5: "Propose a group revision",
  c201_ui04_6: "Retire the group",
  c201_ui04_7: "Freeze the members again",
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
          {a.reason_code ? ` (${words(a.reason_code)})` : ""}
        </li>
      ))}
    </ul>
  );
}

type Retention = { id: string; version: string; digest: string };
const NO_RETENTION: Retention = { id: "", version: "", digest: "" };
const retentionComplete = (r: Retention) =>
  !!r.id && !!r.version && /^[0-9a-f]{64}$/.test(r.digest);

/** The client's proposal: the server replaces every server-owned member; the
 * retention class is the exact reference the operator entered, never invented. */
function proposal(retention: Retention) {
  return {
    envelope: {
      id: "proposed",
      schema_version: "proposed",
      recorded_at: "",
      producer_id: "proposed",
      retention_ref: {
        kind: "RetentionClass",
        id: retention.id,
        version: retention.version,
        digest: {
          algorithm: "sha256",
          hex: retention.digest,
          subject: "contract",
        },
      },
      input_refs: [],
    },
  };
}

/** The exact retention class reference of a new record. */
function RetentionFields({
  value,
  onChange,
}: {
  value: Retention;
  onChange: (r: Retention) => void;
}) {
  return (
    <fieldset>
      <legend>Retention class (exact reference)</legend>
      <label>
        Retention class ID
        <input
          value={value.id}
          onChange={(e) => onChange({ ...value, id: e.target.value })}
        />
      </label>
      <label>
        Retention class version
        <input
          value={value.version}
          onChange={(e) => onChange({ ...value, version: e.target.value })}
        />
      </label>
      <label>
        Retention class digest (SHA-256)
        <input
          value={value.digest}
          onChange={(e) => onChange({ ...value, digest: e.target.value })}
        />
      </label>
    </fieldset>
  );
}

/** Budget root, reason and the reviewed command; `build` makes the input. */
function CommandFields({
  client,
  label,
  disabled,
  build,
  onSent,
}: {
  client: CommandClient;
  label: string;
  disabled: boolean;
  build: (reason: string, budgetRoot: string) => ReturnType<typeof prepare>;
  onSent: () => void;
}) {
  const [budgetRoot, setBudgetRoot] = useState("");
  const [reason, setReason] = useState("");
  return (
    <>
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
        label={label}
        disabled={disabled || !reason || !budgetRoot}
        build={() => build(reason, budgetRoot)}
        onSent={onSent}
      />
    </>
  );
}

function ObjectEditor({
  client,
  scope,
  purpose,
  base,
  onSent,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  base: CatalogObject | null;
  onSent: () => void;
}) {
  const [kind, setKind] = useState<string>(base?.kind ?? "dataset");
  const [names, setNames] = useState(base?.names.join("\n") ?? "");
  const [retention, setRetention] = useState<Retention>(NO_RETENTION);
  const [namespace, setNamespace] = useState("");
  const [epoch, setEpoch] = useState("");
  const [literal, setLiteral] = useState("");
  // A native identity is the source's own fact: all three parts are entered, or none.
  const identityParts = [namespace, epoch, literal];
  const partialIdentity =
    identityParts.some(Boolean) && !identityParts.every(Boolean);
  const listed = names
    .split("\n")
    .map((n) => n.trim())
    .filter(Boolean);
  const input = (): CommandJson => {
    const identities = base
      ? base.native_identities
      : namespace && epoch && literal
        ? [{ namespace, epoch, literal, evidence_refs: [] }]
        : [];
    const body = base
      ? { ...base, names: listed, expected_prior_ref: base.ref }
      : {
          ...proposal(retention),
          ref: {
            kind,
            id: "proposed",
            version: "0",
            digest: { algorithm: "sha256", hex: ZERO, subject: "contract" },
          },
          kind,
          names: listed,
          native_identities: identities,
          parent_refs: [],
          authority_scope_claims: [],
          metadata_observation_refs: [],
          readiness: "discovered",
          health: "unknown",
          expected_prior_ref: null,
        };
    return body as unknown as CommandJson;
  };
  const label = base ? "Revise the names" : "Record a catalog object";
  return (
    <fieldset>
      <legend>{label}</legend>
      {!base && (
        <label>
          Kind
          <select value={kind} onChange={(e) => setKind(e.target.value)}>
            {OBJECT_KINDS.map((k) => (
              <option key={k} value={k}>
                {words(k)}
              </option>
            ))}
          </select>
        </label>
      )}
      <label>
        Names (one per line)
        <textarea value={names} onChange={(e) => setNames(e.target.value)} />
      </label>
      {!base && (
        <>
          <RetentionFields value={retention} onChange={setRetention} />
          <label>
            Native identifier namespace
            <input
              value={namespace}
              onChange={(e) => setNamespace(e.target.value)}
            />
          </label>
          <label>
            Native identifier epoch (as the source states it)
            <input value={epoch} onChange={(e) => setEpoch(e.target.value)} />
          </label>
          <label>
            Native identifier
            <input
              value={literal}
              onChange={(e) => setLiteral(e.target.value)}
            />
          </label>
        </>
      )}
      <CommandFields
        client={client}
        label={`Review the ${base ? "revision" : "record"} command`}
        disabled={
          !listed.length ||
          (!base && (!retentionComplete(retention) || partialIdentity))
        }
        build={(reason, budgetRoot) =>
          prepare(
            client,
            scope,
            purpose,
            base ? "c201_ui01_5" : "c201_ui01_4",
            base ? catalogRoutes.revise(base.ref.id) : catalogRoutes.objects,
            base ? base.ref.id : null,
            input(),
            reason,
            budgetRoot,
          )
        }
        onSent={onSent}
      />
    </fieldset>
  );
}

/** A retirement or member resolution: a ControlInput naming the exact head. */
function ControlCommand({
  client,
  scope,
  purpose,
  action,
  path,
  identifier,
  label,
  needsBasis,
  onSent,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  action: ActionAvailability;
  path: string;
  identifier: string;
  label: string;
  needsBasis: boolean;
  onSent: () => void;
}) {
  const [basis, setBasis] = useState("");
  if (action.state !== "available")
    return (
      <StateNotice
        state={{
          kind: "blocked",
          reason: `${label}: ${action.state} (${words(action.reason_code ?? "unavailable")}).`,
          owner: "the source catalog operators",
        }}
      />
    );
  const target: Ref | undefined = action.prerequisite_refs[0];
  return (
    <fieldset>
      <legend>{label}</legend>
      <p>Cites the exact head {target ? `${target.id}` : "(none)"}.</p>
      {needsBasis && (
        <label>
          Basis (decision or disposition ID)
          <input value={basis} onChange={(e) => setBasis(e.target.value)} />
        </label>
      )}
      <CommandFields
        client={client}
        label={`Review the ${label.toLowerCase()} command`}
        disabled={!target || (needsBasis && !basis)}
        build={(reason, budgetRoot) =>
          prepare(
            client,
            scope,
            purpose,
            action.operation_id,
            path,
            identifier,
            {
              target_ref: target,
              checkpoint_ref: null,
              basis_refs: basis
                ? [
                    {
                      schema_uri: "urn:enargeia:phase2:E201:contracts:1",
                      kind: "RetirementBasis",
                      id: basis,
                    },
                  ]
                : [],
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

function flat(doc: CatalogObject): Record<string, string> {
  return {
    names: doc.names.join("; "),
    "native identities":
      doc.native_identities
        .map((n) => `${n.namespace}/${n.epoch}: ${n.literal}`)
        .join("; ") || "none",
    parents: doc.parent_refs.map(refText).join("; ") || "none",
    readiness: doc.readiness,
    health: doc.health,
  };
}

function ObjectDetail({
  client,
  scope,
  purpose,
  id,
  generation,
  onChanged,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  id: string;
  generation: number;
  onChanged: () => void;
}) {
  const read = useRead(
    client,
    catalogRoutes.object(id),
    isCatalogInspection,
    generation,
  );
  const history = useRead(
    client,
    catalogRoutes.objectHistory(id),
    isCatalogHistory,
    generation,
  );
  const versions = useRead(
    client,
    catalogRoutes.versions(id),
    isCatalogPage,
    generation,
  );
  if (!read) return null;
  if (read.kind !== "current") return <ReadNotice read={read} />;
  const { state, document } = read.value;
  const action = (op: string) =>
    state.actions.find((a) => a.operation_id === op);
  const dependents = state.links.filter((l) => l.rel === "dependent");
  const earlier =
    versions?.kind === "current" &&
    !versions.value.next_cursor &&
    versions.value.items.length > 1
      ? versions.value.items[versions.value.items.length - 2]
      : undefined;
  const retire = action("c201_ui01_6");
  return (
    <section aria-labelledby="object-heading" className="panel">
      <h3 id="object-heading" tabIndex={-1}>
        {words(document.kind)} {document.ref.id}
      </h3>
      <dl>
        <dt>Readiness</dt>
        <dd data-field="lifecycle">{state.lifecycle}</dd>
        <dt>Health</dt>
        <dd data-field="health">{document.health}</dd>
        <dt>Head version</dt>
        <dd data-field="head">
          {document.ref.version} (digest{" "}
          <code data-field="digest">{document.ref.digest.hex}</code>)
        </dd>
        <dt>Transport head</dt>
        <dd>
          <code data-field="etag">{state.etag}</code>
        </dd>
        <dt>Observed</dt>
        <dd>
          <time dateTime={state.observed_at}>{state.observed_at}</time> (policy
          epoch {state.policy_epoch})
        </dd>
        <dt>Depended on by</dt>
        <dd data-field="dependents">
          {dependents.map((l) => l.resource_id).join(", ") || "nothing"}
        </dd>
      </dl>
      <Actions actions={state.actions} />
      <table>
        <caption>Names and native identities</caption>
        <thead>
          <tr>
            <th scope="col">Field</th>
            <th scope="col">Value</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(flat(document)).map(([k, v]) => (
            <tr key={k}>
              <th scope="row">{k}</th>
              <td>{v}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {earlier && (
        <VersionDiff
          before={{
            label: `version ${earlier.ref.version}`,
            values: flat(earlier),
          }}
          after={{
            label: `version ${document.ref.version}`,
            values: flat(document),
          }}
        />
      )}
      <History read={history} />
      {action("c201_ui01_5")?.state === "available" && (
        <ObjectEditor
          key={"revise-" + state.etag}
          client={client}
          scope={scope}
          purpose={purpose}
          base={document}
          onSent={onChanged}
        />
      )}
      {retire && (
        <ControlCommand
          client={client}
          scope={scope}
          purpose={purpose}
          action={retire}
          path={catalogRoutes.retire(id)}
          identifier={id}
          label="Retirement"
          needsBasis
          onSent={onChanged}
        />
      )}
    </section>
  );
}

function GroupEditor({
  client,
  scope,
  purpose,
  objects,
  onSent,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  objects: CatalogObject[];
  onSent: () => void;
}) {
  const [groupPurpose, setGroupPurpose] = useState("");
  const [retention, setRetention] = useState<Retention>(NO_RETENTION);
  const [chosen, setChosen] = useState<string[]>([]);
  const members = objects.filter((o) => chosen.includes(o.ref.id));
  const input = {
    ...proposal(retention),
    ref: {
      kind: "source_group",
      id: "proposed",
      version: "0",
      digest: { algorithm: "sha256", hex: ZERO, subject: "manifest" },
    },
    purpose: groupPurpose,
    selection_expression_ref: null,
    members: members.map((m) => m.ref),
    resolved_at: "",
    membership_digest: { algorithm: "sha256", hex: ZERO, subject: "manifest" },
    authority_union: false,
  };
  return (
    <fieldset>
      <legend>Freeze a new source group</legend>
      <label>
        Group purpose
        <input
          value={groupPurpose}
          onChange={(e) => setGroupPurpose(e.target.value)}
        />
      </label>
      <RetentionFields value={retention} onChange={setRetention} />
      <fieldset>
        <legend>Members (exact current versions)</legend>
        {objects.map((o) => (
          <label key={o.ref.id}>
            <input
              type="checkbox"
              checked={chosen.includes(o.ref.id)}
              onChange={(e) =>
                setChosen((c) =>
                  e.target.checked
                    ? [...c, o.ref.id]
                    : c.filter((x) => x !== o.ref.id),
                )
              }
            />
            {words(o.kind)} {o.names[0] ?? o.ref.id} @{o.ref.version}
          </label>
        ))}
      </fieldset>
      <p>A group grants nothing: each member keeps its own use policy.</p>
      <CommandFields
        client={client}
        label="Review the group command"
        disabled={
          !groupPurpose || !members.length || !retentionComplete(retention)
        }
        build={(reason, budgetRoot) =>
          prepare(
            client,
            scope,
            purpose,
            "c201_ui04_4",
            catalogRoutes.groups,
            null,
            input as unknown as CommandJson,
            reason,
            budgetRoot,
          )
        }
        onSent={onSent}
      />
    </fieldset>
  );
}

function GroupDetail({
  client,
  scope,
  purpose,
  id,
  generation,
  onChanged,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  id: string;
  generation: number;
  onChanged: () => void;
}) {
  const read = useRead(
    client,
    catalogRoutes.group(id),
    isGroupInspection,
    generation,
  );
  const history = useRead(
    client,
    catalogRoutes.groupHistory(id),
    isCatalogHistory,
    generation,
  );
  if (!read) return null;
  if (read.kind !== "current") return <ReadNotice read={read} />;
  const { state, document } = read.value;
  const eligibility = new Map(
    state.links
      .filter((l) => l.rel.startsWith("member_"))
      .map((l) => [l.resource_id, l.rel.slice("member_".length)]),
  );
  const action = (op: string) =>
    state.actions.find((a) => a.operation_id === op);
  const controls: [string, string, string, boolean][] = [
    ["c201_ui04_7", catalogRoutes.resolve(id), "Member resolution", false],
    ["c201_ui04_6", catalogRoutes.retireGroup(id), "Group retirement", true],
  ];
  return (
    <section aria-labelledby="group-heading" className="panel">
      <h3 id="group-heading" tabIndex={-1}>
        Source group {document.ref.id}
      </h3>
      <dl>
        <dt>State</dt>
        <dd data-field="lifecycle">{state.lifecycle}</dd>
        <dt>Purpose</dt>
        <dd>{document.purpose}</dd>
        <dt>Frozen at</dt>
        <dd>
          <time dateTime={document.resolved_at}>{document.resolved_at}</time>{" "}
          (version {document.ref.version})
        </dd>
        <dt>Membership digest</dt>
        <dd>
          <code data-field="membership">{document.membership_digest.hex}</code>
        </dd>
        <dt>Transport head</dt>
        <dd>
          <code data-field="etag">{state.etag}</code>
        </dd>
        <dt>Authority</dt>
        <dd>none: each member keeps its own use policy</dd>
      </dl>
      {state.availability === "partial" && (
        <StateNotice
          state={{
            kind: "partial",
            shown: document.members.length,
            denominator: document.members.length,
            omission: state.omissions.map(words).join(", "),
            next: "freeze a revision over current members",
          }}
        />
      )}
      <Actions actions={state.actions} />
      <table>
        <caption>Frozen members</caption>
        <thead>
          <tr>
            <th scope="col">Member</th>
            <th scope="col">Exact version</th>
            <th scope="col">Eligibility when frozen</th>
          </tr>
        </thead>
        <tbody>
          {document.members.map((m) => (
            <tr key={m.id}>
              <td>
                {words(m.kind)} {m.id}
              </td>
              <td>
                {m.version} <code>{m.digest.hex.slice(0, 12)}</code>
              </td>
              <td data-member={m.id}>{eligibility.get(m.id) ?? "unknown"}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <History read={history} />
      {controls.map(([op, path, label, needsBasis]) => {
        const found = action(op);
        return found ? (
          <ControlCommand
            key={op}
            client={client}
            scope={scope}
            purpose={purpose}
            action={found}
            path={path}
            identifier={id}
            label={label}
            needsBasis={needsBasis}
            onSent={onChanged}
          />
        ) : null;
      })}
    </section>
  );
}

export function CatalogPanel({
  client,
  scope,
  purpose,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
}) {
  const [generation, setGeneration] = useState(0);
  const [selected, setSelected] = useState<{ group: boolean; id: string }>();
  const connected = !!scope.realm && !!purpose;
  const refresh = () => setGeneration((g) => g + 1);
  const objects = useRead(
    client,
    connected ? catalogRoutes.objects + "?limit=200" : null,
    isCatalogPage,
    generation,
  );
  const groups = useRead(
    client,
    connected ? catalogRoutes.groups + "?limit=200" : null,
    isGroupPage,
    generation,
  );
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
  if (!connected)
    return (
      <section className="panel" aria-label="Source catalog">
        <h2>Source catalog</h2>
        <StateNotice
          state={{
            kind: "blocked",
            reason:
              "The source catalog is unavailable: its owner is not connected.",
            owner: "the source catalog service",
          }}
        />
      </section>
    );
  const current = objects?.kind === "current" ? objects.value.items : [];
  const live = current.filter((o) => o.readiness !== "retired");
  return (
    <section
      className="panel command-panel catalog"
      aria-label="Source catalog"
    >
      <h2>Source catalog</h2>
      <button type="button" onClick={refresh}>
        Read current state again
      </button>
      {pending && (
        <section aria-label="Latest command">
          <h3>Latest command</h3>
          <PendingView client={client} pending={pending} />
        </section>
      )}
      <section aria-labelledby="objects-heading">
        <h3 id="objects-heading">Catalog objects</h3>
        {objects && objects.kind !== "current" && <ReadNotice read={objects} />}
        {objects?.kind === "current" && <PageNotice page={objects.value} />}
        {objects?.kind === "current" &&
          (current.length ? (
            <table>
              <caption>Catalog inventory (each row its own identity)</caption>
              <thead>
                <tr>
                  <th scope="col">Kind</th>
                  <th scope="col">Names</th>
                  <th scope="col">Readiness</th>
                  <th scope="col">Version</th>
                  <th scope="col">Inspect</th>
                </tr>
              </thead>
              <tbody>
                {current.map((o) => (
                  <tr key={o.ref.id} data-object={o.ref.id}>
                    <td>{words(o.kind)}</td>
                    <td>{o.names.join("; ")}</td>
                    <td>{o.readiness}</td>
                    <td>{o.ref.version}</td>
                    <td>
                      <button
                        type="button"
                        aria-pressed={selected?.id === o.ref.id}
                        onClick={() =>
                          setSelected({ group: false, id: o.ref.id })
                        }
                      >
                        Inspect {o.ref.id}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <StateNotice
              state={{ kind: "empty", frame: "the catalog inventory" }}
            />
          ))}
        <ObjectEditor
          key={"create-" + generation}
          client={client}
          scope={scope}
          purpose={purpose}
          base={null}
          onSent={refresh}
        />
      </section>
      <section aria-labelledby="groups-heading">
        <h3 id="groups-heading">Source groups</h3>
        {groups && groups.kind !== "current" && <ReadNotice read={groups} />}
        {groups?.kind === "current" &&
          (groups.value.items.length ? (
            <ul aria-label="Groups">
              {groups.value.items.map((g: SourceGroup) => (
                <li key={g.ref.id}>
                  <button
                    type="button"
                    aria-pressed={selected?.id === g.ref.id}
                    onClick={() => setSelected({ group: true, id: g.ref.id })}
                  >
                    Inspect group {g.ref.id}
                  </button>{" "}
                  {g.purpose}: {g.members.length} frozen members
                </li>
              ))}
            </ul>
          ) : (
            <StateNotice
              state={{ kind: "empty", frame: "the source groups" }}
            />
          ))}
        <GroupEditor
          key={"group-" + generation}
          client={client}
          scope={scope}
          purpose={purpose}
          objects={live}
          onSent={refresh}
        />
      </section>
      {selected &&
        (selected.group ? (
          <GroupDetail
            client={client}
            scope={scope}
            purpose={purpose}
            id={selected.id}
            generation={generation}
            onChanged={refresh}
          />
        ) : (
          <ObjectDetail
            client={client}
            scope={scope}
            purpose={purpose}
            id={selected.id}
            generation={generation}
            onChanged={refresh}
          />
        ))}
    </section>
  );
}
