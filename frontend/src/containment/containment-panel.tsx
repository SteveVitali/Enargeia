// The operations module's mounted view of C201-UI17 suppression and recovery:
// lineage impact, containment (installing a proposed serving barrier, or
// advancing a propagation run one bounded step behind its installed barrier)
// and recovery plans. Every read and command goes through the one command
// client to the same HTTP handlers an engineering API client uses; nothing is
// computed here that the server did not answer. An impact without its semantic
// owner is partial, a run without a layer's consumer stays open, and a recovery
// plan shows the prerequisites a restore still lacks: none is presented as met.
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

function ref(kind: string, id: string, version = "", digest = ""): Ref {
  return version
    ? { schema_uri: E201, kind, id, version, digest: digest || "0".repeat(64) }
    : { schema_uri: E201, kind, id };
}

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
  const [direction, setDirection] = useState("both");
  const [depth, setDepth] = useState("3");
  const shared = useCommandFields();
  const depthOk = /^[0-3]$/.test(depth);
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
      {shared.fields}
      <CommandReview
        client={props.client}
        label="Review the impact command"
        disabled={!id || !kind || !depthOk || !shared.ready}
        build={() =>
          prepare(
            props.client,
            props.scope,
            props.purpose,
            "c201_ui17_1",
            containmentRoutes.impact,
            null,
            {
              root_refs: [ref(kind, id, version)],
              direction,
              edge_kinds: [],
              max_depth: Number(depth),
              max_nodes: 200,
              max_edges: 500,
              cut_ref: ref("KnowledgeCut", "current"),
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
  const [basis, setBasis] = useState("");
  const shared = useCommandFields();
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
        label="Containment evidence ID (optional)"
        value={basis}
        onChange={setBasis}
      />
      {shared.fields}
      <CommandReview
        client={props.client}
        label="Review the containment command"
        disabled={!id || !checkpoint || !shared.ready}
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
              checkpoint_ref: ref(kind, id, checkpoint),
              basis_refs: basis ? [ref("ContainmentEvidence", basis)] : [],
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
  const shared = useCommandFields();
  const digests = [backupDigest, schemaDigest, releaseDigest];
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
    ].every(Boolean) && digests.every((d) => DIGEST.test(d));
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
        label="Retention disposition ID (version 1)"
        value={retention}
        onChange={setRetention}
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
              scope_refs: [],
              network_isolation: true,
              witness_endpoint_ref: ref("WitnessEndpoint", deployment),
              original_frontier_ref: ref("IntentFrontier", deployment),
              required_controls: ["current_barriers_applied"],
              retention_disposition_ref: ref(
                "RetentionDisposition",
                retention,
                "1",
              ),
              negative_canary_refs: [],
              positive_canary_refs: [],
              max_elapsed_ms: 60000,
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
