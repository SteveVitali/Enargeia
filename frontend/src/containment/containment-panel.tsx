// The operations module's mounted view of C201-UI17 suppression and recovery:
// lineage impact, containment (installing a proposed serving barrier, or
// advancing a propagation run one bounded step behind its installed barrier)
// and recovery plans. Every read and command goes through the one command
// client to the same HTTP handlers an engineering API client uses; nothing is
// computed here that the server did not answer. An impact without its semantic
// owner is partial, a run without a layer's consumer stays open, and a recovery
// plan shows the prerequisites a restore still lacks: none is presented as met.
// Every wire value is one the operator entered (or a visible, editable bound):
// no digest, reference, knowledge cut or plan control is filled in for them.
import { useState, useSyncExternalStore, type ReactNode } from "react";
import type { Ref } from "../wire.generated.ts";
import {
  containmentRoutes,
  isRecoveryPage,
  type CommandClient,
  type CommandJson,
  type Recovery,
} from "../workbench-client.ts";
import { StateNotice } from "../workbench-inspection.ts";
import {
  CommandReview,
  PageNotice,
  PendingView,
  ReadNotice,
  prepare,
  useRead,
  type CommandScope,
} from "../workbench-commands.ts";

const E201 = "urn:enargeia:phase2:E201:contracts:1";
const DIGEST = /^[a-f0-9]{64}$/;

function Field({
  label,
  value,
  onChange,
  type = "text",
  children,
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  type?: string;
  children?: ReactNode;
}) {
  return (
    <label>
      {label}
      <input
        type={type}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      />
      {children}
    </label>
  );
}

/** A reference exactly as entered: a versioned one carries the digest the
 * operator gave (the forms refuse to send a version without one). */
function ref(kind: string, id: string, version = "", digest = ""): Ref {
  return version
    ? { schema_uri: E201, kind, id, version, digest }
    : { schema_uri: E201, kind, id };
}

/** Unversioned references entered as `Kind/ID`, comma-separated; `null` when
 * any entry is malformed. */
function refList(text: string): Ref[] | null {
  const items = text
    .split(",")
    .map((t) => t.trim())
    .filter(Boolean);
  const refs = items.map((item) => {
    const [kind, id, ...rest] = item.split("/");
    return kind && id && !rest.length ? ref(kind, id) : null;
  });
  return refs.every((r) => r !== null) ? (refs as Ref[]) : null;
}

/** A digest field is complete when empty-and-unneeded or 64 lower-case hex. */
const digestOk = (needed: boolean, digest: string) =>
  needed ? DIGEST.test(digest) : !digest;

/** Shared command fields: the budget root and the stated reason. */
function useCommandFields() {
  const [budgetRoot, setBudgetRoot] = useState("");
  const [reason, setReason] = useState("");
  const fields = (
    <>
      <Field label="Budget root" value={budgetRoot} onChange={setBudgetRoot} />
      <Field label="Reason" value={reason} onChange={setReason} />
    </>
  );
  return { budgetRoot, reason, fields, ready: !!budgetRoot && !!reason };
}

function ImpactForm(props: Props) {
  const [kind, setKind] = useState("LineageManifest");
  const [id, setId] = useState("");
  const [version, setVersion] = useState("");
  const [digest, setDigest] = useState("");
  const [direction, setDirection] = useState("both");
  const [depth, setDepth] = useState("3");
  const [nodes, setNodes] = useState("200");
  const [edges, setEdges] = useState("500");
  const [cut, setCut] = useState("");
  const shared = useCommandFields();
  const boundsOk =
    /^[0-3]$/.test(depth) &&
    /^[1-9][0-9]*$/.test(nodes) &&
    Number(nodes) <= 200 &&
    /^(0|[1-9][0-9]*)$/.test(edges) &&
    Number(edges) <= 500;
  return (
    <fieldset>
      <legend>Inspect lineage impact</legend>
      <p>
        Every output whose lineage reaches the root, within the bounds. Without
        the semantic impact owner the result is partial and names no total.
      </p>
      <Field label="Root kind" value={kind} onChange={setKind} />
      <Field label="Root ID" value={id} onChange={setId} />
      <Field
        label="Root version (optional)"
        value={version}
        onChange={setVersion}
      />
      <Field
        label="Root digest (with a version: 64 hex)"
        value={digest}
        onChange={setDigest}
      />
      <label>
        Direction
        <select
          value={direction}
          onChange={(e) => setDirection(e.target.value)}
        >
          <option value="both">both</option>
          <option value="outbound">outbound (dependents)</option>
          <option value="inbound">inbound (inputs)</option>
        </select>
      </label>
      <Field label="Maximum depth (0 to 3)" value={depth} onChange={setDepth} />
      <Field
        label="Maximum nodes (1 to 200)"
        value={nodes}
        onChange={setNodes}
      />
      <Field
        label="Maximum edges (0 to 500)"
        value={edges}
        onChange={setEdges}
      />
      <Field label="Knowledge cut ID" value={cut} onChange={setCut} />
      {shared.fields}
      <CommandReview
        client={props.client}
        label="Review the impact command"
        disabled={
          !id ||
          !kind ||
          !cut ||
          !boundsOk ||
          !digestOk(!!version, digest) ||
          !shared.ready
        }
        build={() =>
          prepare(
            props.client,
            props.scope,
            props.purpose,
            "c201_ui17_1",
            containmentRoutes.impact,
            null,
            {
              root_refs: [ref(kind, id, version, digest)],
              direction,
              edge_kinds: [],
              max_depth: Number(depth),
              max_nodes: Number(nodes),
              max_edges: Number(edges),
              cut_ref: ref("KnowledgeCut", cut),
            } as unknown as CommandJson,
            shared.reason,
            shared.budgetRoot,
          )
        }
        onSent={props.onChanged}
      />
    </fieldset>
  );
}

function ContainmentForm(props: Props) {
  const [kind, setKind] = useState("ServingBarrier");
  const [id, setId] = useState("");
  const [checkpoint, setCheckpoint] = useState("");
  const [checkpointDigest, setCheckpointDigest] = useState("");
  const [basisKind, setBasisKind] = useState("");
  const [basis, setBasis] = useState("");
  const shared = useCommandFields();
  const basisOk = !basisKind === !basis;
  return (
    <fieldset>
      <legend>Contain: install a barrier or advance a run</legend>
      <p>
        A proposed serving barrier is installed only while current control is
        available; a run advances only behind its installed barrier. Name the
        exact version you inspected: a moved head is refused.
      </p>
      <label>
        Target
        <select value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="ServingBarrier">serving barrier</option>
          <option value="PropagationRun">propagation run</option>
        </select>
      </label>
      <Field label="Target ID" value={id} onChange={setId} />
      <Field
        label="Inspected version (barrier version or run revision)"
        value={checkpoint}
        onChange={setCheckpoint}
      />
      <Field
        label="Inspected digest (64 hex)"
        value={checkpointDigest}
        onChange={setCheckpointDigest}
      />
      <p>
        A cited reference is recorded as control basis, never as containment
        evidence: only a gate's owner shows containment, so the barrier stays
        unverified until then.
      </p>
      <Field
        label="Control basis kind (optional)"
        value={basisKind}
        onChange={setBasisKind}
      />
      <Field
        label="Control basis ID (optional)"
        value={basis}
        onChange={setBasis}
      />
      {shared.fields}
      <CommandReview
        client={props.client}
        label="Review the containment command"
        disabled={
          !id ||
          !checkpoint ||
          !DIGEST.test(checkpointDigest) ||
          !basisOk ||
          !shared.ready
        }
        build={() =>
          prepare(
            props.client,
            props.scope,
            props.purpose,
            "c201_ui17_3",
            containmentRoutes.contain,
            null,
            {
              target_ref: ref(kind, id),
              checkpoint_ref: ref(kind, id, checkpoint, checkpointDigest),
              basis_refs: basis ? [ref(basisKind, basis)] : [],
            } as unknown as CommandJson,
            shared.reason,
            shared.budgetRoot,
          )
        }
        onSent={props.onChanged}
      />
    </fieldset>
  );
}

function PlanForm(props: Props & { head: Ref | null; name: string }) {
  const [name, setName] = useState(props.name);
  const [version, setVersion] = useState("");
  const [deployment, setDeployment] = useState("");
  const [backup, setBackup] = useState("");
  const [backupDigest, setBackupDigest] = useState("");
  const [backupPoint, setBackupPoint] = useState("");
  const [schemaDigest, setSchemaDigest] = useState("");
  const [releaseDigest, setReleaseDigest] = useState("");
  const [oldIncarnation, setOldIncarnation] = useState("");
  const [newIncarnation, setNewIncarnation] = useState("");
  const [retention, setRetention] = useState("");
  const [retentionVersion, setRetentionVersion] = useState("");
  const [retentionDigest, setRetentionDigest] = useState("");
  const [witness, setWitness] = useState("");
  const [frontier, setFrontier] = useState("");
  const [controls, setControls] = useState("");
  const [elapsed, setElapsed] = useState("");
  const [scopes, setScopes] = useState("");
  const [negative, setNegative] = useState("");
  const [positive, setPositive] = useState("");
  const shared = useCommandFields();
  const digests = [backupDigest, schemaDigest, releaseDigest, retentionDigest];
  const controlList = controls
    .split(",")
    .map((c) => c.trim())
    .filter(Boolean);
  const [scopeRefs, negativeRefs, positiveRefs] = [
    scopes,
    negative,
    positive,
  ].map(refList);
  const complete =
    [
      name,
      version,
      deployment,
      backup,
      backupPoint,
      oldIncarnation,
      newIncarnation,
      retention,
      retentionVersion,
      witness,
      frontier,
    ].every(Boolean) &&
    digests.every((d) => DIGEST.test(d)) &&
    controlList.length > 0 &&
    /^[1-9][0-9]*$/.test(elapsed) &&
    !!scopeRefs &&
    !!negativeRefs &&
    !!positiveRefs;
  return (
    <fieldset>
      <legend>{props.head ? "Revise this plan" : "New recovery plan"}</legend>
      <p>
        A plan is a proposal: nothing is restored. A restore later applies the
        current barriers and retention first; an old snapshot never decides.
      </p>
      <Field label="Plan name" value={name} onChange={setName} />
      <Field label="Version" value={version} onChange={setVersion} />
      <Field label="Deployment" value={deployment} onChange={setDeployment} />
      <Field label="Backup ID" value={backup} onChange={setBackup} />
      <Field
        label="Backup digest"
        value={backupDigest}
        onChange={setBackupDigest}
      />
      <Field
        label="Backup point (UTC, ISO 8601)"
        value={backupPoint}
        onChange={setBackupPoint}
      />
      <Field
        label="Expected schema digest"
        value={schemaDigest}
        onChange={setSchemaDigest}
      />
      <Field
        label="Expected release digest"
        value={releaseDigest}
        onChange={setReleaseDigest}
      />
      <Field
        label="Old incarnation"
        value={oldIncarnation}
        onChange={setOldIncarnation}
      />
      <Field
        label="New incarnation"
        value={newIncarnation}
        onChange={setNewIncarnation}
      />
      <Field
        label="Retention disposition ID"
        value={retention}
        onChange={setRetention}
      />
      <Field
        label="Retention disposition version"
        value={retentionVersion}
        onChange={setRetentionVersion}
      />
      <Field
        label="Retention disposition digest"
        value={retentionDigest}
        onChange={setRetentionDigest}
      />
      <Field
        label="Witness endpoint ID"
        value={witness}
        onChange={setWitness}
      />
      <Field
        label="Original intent frontier ID"
        value={frontier}
        onChange={setFrontier}
      />
      <Field
        label="Required controls (comma-separated)"
        value={controls}
        onChange={setControls}
      />
      <Field
        label="Maximum elapsed time (ms)"
        value={elapsed}
        onChange={setElapsed}
      />
      <Field
        label="Scope references (Kind/ID, comma-separated, optional)"
        value={scopes}
        onChange={setScopes}
      />
      <Field
        label="Negative canaries (Kind/ID, comma-separated, optional)"
        value={negative}
        onChange={setNegative}
      />
      <Field
        label="Positive canaries (Kind/ID, comma-separated, optional)"
        value={positive}
        onChange={setPositive}
      />
      {shared.fields}
      <CommandReview
        client={props.client}
        label="Review the recovery plan"
        disabled={!complete || !shared.ready}
        build={() =>
          prepare(
            props.client,
            props.scope,
            props.purpose,
            "c201_ui17_4",
            containmentRoutes.plan,
            null,
            {
              name,
              version,
              expected_previous: props.head,
              deployment_id: deployment,
              backup_ref: ref("BackupSet", backup),
              backup_digest: backupDigest,
              backup_point: backupPoint,
              expected_schema_digest: schemaDigest,
              expected_release_digest: releaseDigest,
              old_incarnation: oldIncarnation,
              new_incarnation: newIncarnation,
              scope_refs: scopeRefs,
              network_isolation: true,
              witness_endpoint_ref: ref("WitnessEndpoint", witness),
              original_frontier_ref: ref("IntentFrontier", frontier),
              required_controls: controlList,
              retention_disposition_ref: ref(
                "RetentionDisposition",
                retention,
                retentionVersion,
                retentionDigest,
              ),
              negative_canary_refs: negativeRefs,
              positive_canary_refs: positiveRefs,
              max_elapsed_ms: Number(elapsed),
            } as unknown as CommandJson,
            shared.reason,
            shared.budgetRoot,
          )
        }
        onSent={props.onChanged}
      />
    </fieldset>
  );
}

function PlanRow({
  plan,
  selected,
  onSelect,
}: {
  plan: Recovery;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <tr>
      <th scope="row">
        <button type="button" aria-pressed={selected} onClick={onSelect}>
          {plan.plan.name}
        </button>
      </th>
      <td>{plan.plan.version}</td>
      <td data-field="receipt-state">{plan.operation.state}</td>
      <td>
        <ul aria-label={`Missing for ${plan.plan.name}`}>
          {plan.missing_prerequisites.map((m) => (
            <li key={m}>{m.replaceAll("_", " ")}</li>
          ))}
        </ul>
      </td>
    </tr>
  );
}

type Props = {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  onChanged: () => void;
};

export function ContainmentPanel({
  client,
  scope,
  purpose,
}: {
  client: CommandClient;
  scope: CommandScope;
  /** The fixed purpose of the UI17 operations; empty while no owner is connected. */
  purpose: string;
}) {
  const [generation, setGeneration] = useState(0);
  const [selected, setSelected] = useState<string>();
  const connected = !!scope.realm && !!purpose;
  const refresh = () => setGeneration((g) => g + 1);
  const plans = useRead(
    client,
    connected ? containmentRoutes.runs : null,
    isRecoveryPage,
    generation,
  );
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
  if (!connected)
    return (
      <section className="panel" aria-label="Suppression and recovery">
        <h2>Suppression and recovery</h2>
        <StateNotice
          state={{
            kind: "blocked",
            reason:
              "Suppression and recovery are unavailable: the provenance authority is not connected.",
            owner: "the provenance and retention service",
          }}
        />
      </section>
    );
  const props = { client, scope, purpose, onChanged: refresh };
  const chosen =
    plans?.kind === "current"
      ? plans.value.items.find((p) => p.plan.name === selected)
      : undefined;
  return (
    <section
      className="panel command-panel containment"
      aria-label="Suppression and recovery"
    >
      <h2>Suppression and recovery</h2>
      <button type="button" onClick={refresh}>
        Read recovery plans again
      </button>
      {pending && (
        <section aria-label="Latest containment command">
          <h3>Latest command</h3>
          <PendingView client={client} pending={pending} />
        </section>
      )}
      <section aria-labelledby="impact-heading">
        <h3 id="impact-heading">Impact</h3>
        <ImpactForm {...props} />
      </section>
      <section aria-labelledby="containment-heading">
        <h3 id="containment-heading">Barriers and obligations</h3>
        <ContainmentForm {...props} />
      </section>
      <section aria-labelledby="plans-heading">
        <h3 id="plans-heading">Recovery plans</h3>
        {plans && plans.kind !== "current" && <ReadNotice read={plans} />}
        {plans?.kind === "current" && <PageNotice page={plans.value} />}
        {plans?.kind === "current" &&
          (plans.value.items.length ? (
            <table>
              <caption>Recovery plans and what a restore still lacks</caption>
              <thead>
                <tr>
                  <th scope="col">Plan</th>
                  <th scope="col">Version</th>
                  <th scope="col">Receipt</th>
                  <th scope="col">Missing prerequisites</th>
                </tr>
              </thead>
              <tbody>
                {plans.value.items.map((p) => (
                  <PlanRow
                    key={p.plan.name}
                    plan={p}
                    selected={selected === p.plan.name}
                    onSelect={() => setSelected(p.plan.name)}
                  />
                ))}
              </tbody>
            </table>
          ) : (
            <StateNotice
              state={{ kind: "empty", frame: "your recovery plans" }}
            />
          ))}
        <PlanForm
          key={chosen ? chosen.plan.name + chosen.plan.version : "new"}
          {...props}
          head={chosen?.operation.target_ref ?? null}
          name={chosen?.plan.name ?? ""}
        />
      </section>
    </section>
  );
}
