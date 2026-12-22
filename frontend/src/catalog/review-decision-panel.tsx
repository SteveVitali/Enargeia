// The evaluation module's mounted form of the one shared semantic
// review-decision command. A reviewer cites the exact candidate (its schema,
// kind, identifier, version and digest), the published rubric, one readout and
// the exact impact, and chooses approve, reject or request changes; the server
// checks the candidate is current, that the reviewer did not author it, that
// the kind's owner is connected and that the reviewer holds the kind's own
// permission, then records the decision. Its outcome is the command receipt,
// whose result names the exact recorded decision. Nothing here computes a
// reference: every field is what the reviewer read from its owner.
import { useState, useSyncExternalStore } from "react";
import {
  catalogRoutes,
  type CommandClient,
  type CommandJson,
} from "../workbench-client.ts";
import { StateNotice } from "../workbench-inspection.ts";
import {
  CommandReview,
  PendingView,
  prepare,
  type CommandScope,
} from "../workbench-commands.ts";

const DECISIONS = ["approve", "reject", "request_changes"] as const;
const FIELDS = ["schema_uri", "kind", "id", "version", "digest"] as const;
type Cited = Record<(typeof FIELDS)[number], string>;
const EMPTY: Cited = {
  schema_uri: "",
  kind: "",
  id: "",
  version: "",
  digest: "",
};

function RefFields({
  legend,
  value,
  onChange,
}: {
  legend: string;
  value: Cited;
  onChange: (v: Cited) => void;
}) {
  return (
    <fieldset>
      <legend>{legend}</legend>
      {FIELDS.map((f) => (
        <label key={f}>
          {`${legend}: ${f.replace("_", " ")}`}
          <input
            value={value[f]}
            onChange={(e) => onChange({ ...value, [f]: e.target.value })}
          />
        </label>
      ))}
    </fieldset>
  );
}

const complete = (r: Cited) => FIELDS.every((f) => r[f]);

export function ReviewDecisionPanel({
  client,
  scope,
  purpose,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
}) {
  const [candidate, setCandidate] = useState<Cited>(EMPTY);
  const [rubric, setRubric] = useState<Cited>(EMPTY);
  const [readout, setReadout] = useState<Cited>(EMPTY);
  const [impact, setImpact] = useState<Cited>(EMPTY);
  const [decision, setDecision] = useState<string>("approve");
  const [budgetRoot, setBudgetRoot] = useState("");
  const [reason, setReason] = useState("");
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
  if (!scope.realm || !purpose)
    return (
      <section className="panel" aria-label="Review decisions">
        <h2>Review decisions</h2>
        <StateNotice
          state={{
            kind: "blocked",
            reason:
              "Review decisions are unavailable: the review-decision owner is not connected.",
            owner: "the semantic review service",
          }}
        />
      </section>
    );
  const ready = [candidate, rubric, readout, impact].every(complete);
  return (
    <section
      className="panel command-panel review"
      aria-label="Review decisions"
    >
      <h2>Review decisions</h2>
      <p>
        Record one independent decision over an exact current candidate. A
        decision is never an activation and grants nothing.
      </p>
      {pending && (
        <section aria-label="Latest command">
          <h3>Latest command</h3>
          <PendingView client={client} pending={pending} />
        </section>
      )}
      <fieldset>
        <legend>Record a review decision</legend>
        <RefFields
          legend="Candidate"
          value={candidate}
          onChange={setCandidate}
        />
        <RefFields legend="Rubric" value={rubric} onChange={setRubric} />
        <RefFields legend="Readout" value={readout} onChange={setReadout} />
        <RefFields legend="Impact" value={impact} onChange={setImpact} />
        <label>
          Decision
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
          label="Review the decision command"
          disabled={!ready || !reason || !budgetRoot}
          build={() =>
            prepare(
              client,
              scope,
              purpose,
              "sem_review_decisions_create",
              catalogRoutes.reviewDecisions,
              null,
              {
                candidate_ref: candidate,
                decision,
                rubric_ref: rubric,
                readout_refs: [readout],
                impact_ref: impact,
                remaining_obligation_refs: [],
              } as unknown as CommandJson,
              reason,
              budgetRoot,
            )
          }
          onSent={() => undefined}
        />
      </fieldset>
    </section>
  );
}
