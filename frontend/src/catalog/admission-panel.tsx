// The catalog module's mounted candidate triage and exact per-use admission
// (C201-UI06). A candidate is a catalog object; its detail keeps the four
// independent axes apart: catalog readiness, per-use admission, operational
// health and evidence availability (metadata only: no row is ever acquired
// here). Triage, a use review, an admission proposal and an activation
// decision are four commands on the shared protocol; each cites exact
// references the reviewer read from their owners, and the server decides. A
// proposal is a draft and grants nothing; an activation relies on current
// decisions and a current use review, never on an earlier answer.
import { useState, useSyncExternalStore } from "react";
import {
  admissionRoutes,
  isCatalogHistory,
  isCatalogInspection,
  isCatalogPage,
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

const F1 = "urn:enargeia:schema:F1:1.0.0#/$defs/";
const E201 = "urn:enargeia:phase2:E201:contracts:1#/$defs/";
const DECISIONS = ["approve", "reject", "abstain", "request_changes"] as const;
const DISPOSITIONS = ["admit", "deny", "defer"] as const;
const AXES: Record<string, string> = {
  use_resource: "F1 resource lifecycle",
  use_review: "Use review (act, result)",
  admission_proposal: "Admission proposal",
  reliance: "Activated use",
};

type Exact = { id: string; version: string; digest: string };
const EMPTY: Exact = { id: "", version: "", digest: "" };
const complete = (r: Exact) => Boolean(r.id && r.version && r.digest);

function ExactFields({
  legend,
  value,
  onChange,
}: {
  legend: string;
  value: Exact;
  onChange: (v: Exact) => void;
}) {
  return (
    <fieldset>
      <legend>{legend}</legend>
      {(["id", "version", "digest"] as const).map((f) => (
        <label key={f}>
          {`${legend}: ${f}`}
          <input
            value={value[f]}
            onChange={(e) => onChange({ ...value, [f]: e.target.value })}
          />
        </label>
      ))}
    </fieldset>
  );
}

const opaque = (kind: string, id: string) => ({
  schema_uri: E201 + kind,
  kind,
  id,
});
const exactRef = (schema: string, kind: string, r: Exact) => ({
  schema_uri: schema,
  kind,
  id: r.id,
  version: r.version,
  digest: r.digest,
});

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

export function AdmissionPanel({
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
  const [decision, setDecision] = useState<string>("approve");
  const [resource, setResource] = useState<Exact>(EMPTY);
  const [scopeText, setScopeText] = useState("");
  const [instrument, setInstrument] = useState("");
  const [lineage, setLineage] = useState<Exact>(EMPTY);
  const [epoch, setEpoch] = useState("");
  const [name, setName] = useState("");
  const [disposition, setDisposition] = useState<string>("admit");
  const [owner, setOwner] = useState("");
  const [proposal, setProposal] = useState<Exact>(EMPTY);
  const [verdict, setVerdict] = useState<string>("approve");
  const [admitting, setAdmitting] = useState<Exact>(EMPTY);
  const [evaluation, setEvaluation] = useState("");
  const [budgetRoot, setBudgetRoot] = useState("");
  const [reason, setReason] = useState("");
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
  const connected = Boolean(scope.realm && purpose);
  const list = useRead(
    client,
    connected ? admissionRoutes.candidates : null,
    isCatalogPage,
    generation,
  );
  const detail = useRead(
    client,
    connected && selected ? admissionRoutes.candidate(selected) : null,
    isCatalogInspection,
    generation,
  );
  const history = useRead(
    client,
    connected && selected ? admissionRoutes.history(selected) : null,
    isCatalogHistory,
    generation,
  );
  if (!connected)
    return (
      <section className="panel" aria-label="Candidate admission">
        <h2>Candidate admission</h2>
        <StateNotice
          state={{
            kind: "blocked",
            reason:
              "Candidate admission is unavailable: the admission owner is not connected.",
            owner: "the candidate admission service",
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
  const triage = current?.state.actions.find(
    (a) => a.operation_id === "c201_ui06_4",
  );
  const head = triage?.prerequisite_refs[0];
  const scopeValue = parsed(scopeText);
  return (
    <section
      className="panel command-panel admission"
      aria-label="Candidate admission"
    >
      <h2>Candidate admission</h2>
      <p>
        Triage candidates and review exact per-use admission. Metadata review
        never acquires a row and a proposal grants nothing.
      </p>
      {pending && (
        <section aria-label="Latest command">
          <h3>Latest command</h3>
          <PendingView client={client} pending={pending} />
        </section>
      )}
      <section aria-label="Candidates">
        <h3>Candidates</h3>
        {list && list.kind !== "current" && <ReadNotice read={list} />}
        {list?.kind === "current" && list.value.items.length === 0 && (
          <StateNotice
            state={{ kind: "empty", frame: "this realm's catalog" }}
          />
        )}
        {list?.kind === "current" && list.value.items.length > 0 && (
          <table>
            <caption>Candidates</caption>
            <thead>
              <tr>
                <th scope="col">Candidate</th>
                <th scope="col">Kind</th>
                <th scope="col">Readiness</th>
                <th scope="col">Health</th>
              </tr>
            </thead>
            <tbody>
              {list.value.items.map((c) => (
                <tr key={c.ref.id}>
                  <td>
                    <button type="button" onClick={() => setSelected(c.ref.id)}>
                      {c.names.join(", ") || c.ref.id}
                    </button>
                  </td>
                  <td>{c.kind}</td>
                  <td>{c.readiness}</td>
                  <td>{c.health}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
      {detail && detail.kind !== "current" && <ReadNotice read={detail} />}
      {current && (
        <section aria-label="Candidate axes">
          <h3>{"Candidate " + current.state.ref.id}</h3>
          <dl>
            <dt>Catalog readiness</dt>
            <dd data-axis="readiness">{current.state.lifecycle}</dd>
            <dt>Operational health</dt>
            <dd data-axis="health">{current.document.health}</dd>
            <dt>Transport head</dt>
            <dd data-axis="etag">{current.state.etag}</dd>
            <dt>F1 policy epoch</dt>
            <dd data-axis="f1-epoch">
              {current.state.links.find((l) => l.rel === "f1_policy_epoch")
                ?.resource_id ?? "not readable"}
            </dd>
            <dt>Evidence availability</dt>
            <dd data-axis="availability">
              {current.state.availability +
                " (" +
                current.state.omissions.join(", ").replaceAll("_", " ") +
                ")"}
            </dd>
          </dl>
          <ul aria-label="Actions">
            {current.state.actions.map((a) => (
              <li key={a.operation_id} data-action={a.operation_id}>
                {a.operation_id +
                  ": " +
                  a.state +
                  (a.reason_code
                    ? " (" + a.reason_code.replaceAll("_", " ") + ")"
                    : "")}
              </li>
            ))}
          </ul>
          <table>
            <caption>Per-use admission</caption>
            <thead>
              <tr>
                <th scope="col">Record</th>
                <th scope="col">State</th>
                <th scope="col">Identifier</th>
              </tr>
            </thead>
            <tbody>
              {current.state.links
                .filter((l) => (l.rel.split(":")[0] ?? "") in AXES)
                .map((l) => {
                  const [axis = "", ...rest] = l.rel.split(":");
                  return (
                    <tr key={l.rel + l.resource_id}>
                      <td>{AXES[axis]}</td>
                      <td>{rest.join(" ") || "recorded"}</td>
                      <td>{l.resource_id}</td>
                    </tr>
                  );
                })}
            </tbody>
          </table>
          <History read={history} />
        </section>
      )}
      <fieldset>
        <legend>Command reason and budget</legend>
        <label>
          Reason
          <input value={reason} onChange={(e) => setReason(e.target.value)} />
        </label>
        <label>
          Budget root
          <input
            value={budgetRoot}
            onChange={(e) => setBudgetRoot(e.target.value)}
          />
        </label>
      </fieldset>
      <fieldset>
        <legend>Triage the selected candidate</legend>
        <label>
          Triage decision
          <select
            value={decision}
            onChange={(e) => setDecision(e.target.value)}
          >
            {DECISIONS.map((d) => (
              <option key={d} value={d}>
                {d.replace("_", " ")}
              </option>
            ))}
          </select>
        </label>
        <ExactFields
          legend="Cited F1 source resource"
          value={resource}
          onChange={setResource}
        />
        <CommandReview
          client={client}
          label="Review the triage command"
          disabled={
            !ready || !head || !selected || triage?.state !== "available"
          }
          build={() =>
            command(
              "c201_ui06_4",
              admissionRoutes.triage(selected ?? ""),
              selected,
              {
                candidate_ref: head,
                decision,
                rubric_ref: opaque("Rubric", "triage-rubric"),
                readout_refs: complete(resource)
                  ? [
                      exactRef(
                        F1 + "SourceResource",
                        "F1.SourceResource",
                        resource,
                      ),
                    ]
                  : [],
                impact_ref: opaque("Impact", "triage-impact"),
                remaining_obligation_refs: [],
              } as unknown as CommandJson,
            )
          }
          onSent={sent}
        />
      </fieldset>
      <fieldset>
        <legend>Review one exact use</legend>
        <label>
          Use scope (F1 UseScope document)
          <textarea
            value={scopeText}
            onChange={(e) => setScopeText(e.target.value)}
          />
        </label>
        {scopeText && !scopeValue && (
          <p role="alert">The use scope is not a JSON object.</p>
        )}
        <label>
          Instrument identifier
          <input
            value={instrument}
            onChange={(e) => setInstrument(e.target.value)}
          />
        </label>
        <ExactFields
          legend="Input lineage"
          value={lineage}
          onChange={setLineage}
        />
        <label>
          Policy epoch you read
          <input
            inputMode="numeric"
            value={epoch}
            onChange={(e) => setEpoch(e.target.value)}
          />
        </label>
        <CommandReview
          client={client}
          label="Review the use review command"
          disabled={
            !ready ||
            !scopeValue ||
            !instrument ||
            !complete(lineage) ||
            !/^[0-9]+$/.test(epoch)
          }
          build={() =>
            command("c201_ui06_5", admissionRoutes.useEvaluations, null, {
              scope: scopeValue,
              instrument_refs: [opaque("Instrument", instrument)],
              input_lineage_refs: [
                exactRef(E201 + "LineageManifest", "LineageManifest", lineage),
              ],
              expected_policy_epoch: Number(epoch),
            } as unknown as CommandJson)
          }
          onSent={sent}
        />
      </fieldset>
      <fieldset>
        <legend>Propose an admission</legend>
        <label>
          Proposal name
          <input value={name} onChange={(e) => setName(e.target.value)} />
        </label>
        <label>
          Requested disposition
          <select
            value={disposition}
            onChange={(e) => setDisposition(e.target.value)}
          >
            {DISPOSITIONS.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </label>
        <label>
          Review owner
          <input value={owner} onChange={(e) => setOwner(e.target.value)} />
        </label>
        <p>
          The proposal names the cited F1 source resource above and the use
          scope document of the use review.
        </p>
        <CommandReview
          client={client}
          label="Review the proposal command"
          disabled={
            !ready || !name || !owner || !scopeValue || !complete(resource)
          }
          build={() =>
            command("c201_ui06_6", admissionRoutes.proposals, null, {
              name,
              version: "draft",
              expected_previous: complete(proposal)
                ? exactRef(
                    E201 + "AdmissionProposalDraft",
                    "AdmissionProposalDraft",
                    proposal,
                  )
                : null,
              resource_ref: exactRef(
                F1 + "SourceResource",
                "F1.SourceResource",
                resource,
              ),
              requested_scope: scopeValue,
              evidence_refs: [],
              field_policy_refs: [],
              uncertainties: [],
              requested_disposition: disposition,
              review_owner: owner,
            } as unknown as CommandJson)
          }
          onSent={sent}
        />
      </fieldset>
      <fieldset>
        <legend>Decide an admission proposal</legend>
        <ExactFields
          legend="Proposal"
          value={proposal}
          onChange={setProposal}
        />
        <label>
          Activation decision
          <select value={verdict} onChange={(e) => setVerdict(e.target.value)}>
            {DECISIONS.map((d) => (
              <option key={d} value={d}>
                {d.replace("_", " ")}
              </option>
            ))}
          </select>
        </label>
        <ExactFields
          legend="Cited F1 decision"
          value={admitting}
          onChange={setAdmitting}
        />
        <label>
          Use review (evaluation identifier)
          <input
            value={evaluation}
            onChange={(e) => setEvaluation(e.target.value)}
          />
        </label>
        <CommandReview
          client={client}
          label="Review the activation command"
          disabled={!ready || !complete(proposal)}
          build={() =>
            command("c201_ui06_7", admissionRoutes.activations, null, {
              candidate_ref: exactRef(
                E201 + "AdmissionProposalDraft",
                "AdmissionProposalDraft",
                proposal,
              ),
              decision: verdict,
              rubric_ref: opaque("Rubric", "activation-rubric"),
              readout_refs: [
                ...(complete(admitting)
                  ? [
                      exactRef(
                        F1 + "AdmissionDecision",
                        "F1.AdmissionDecision",
                        admitting,
                      ),
                    ]
                  : []),
                ...(evaluation
                  ? [
                      {
                        schema_uri: F1 + "UseEvaluation",
                        kind: "F1.UseEvaluation",
                        id: evaluation,
                      },
                    ]
                  : []),
              ],
              impact_ref: opaque("Impact", "activation-impact"),
              remaining_obligation_refs: [],
            } as unknown as CommandJson)
          }
          onSent={sent}
        />
      </fieldset>
    </section>
  );
}
