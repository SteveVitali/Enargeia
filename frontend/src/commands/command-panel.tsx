// The command panels: author one closed-kind library document through the
// shared command path (precondition, preview, submit, receipt, recovery), and
// look up an original command's outcome or a receipt by its identity.
//
// The preview shows exactly what will be sent. An expired precondition cannot
// be submitted (read it again); a stale or conflicting answer keeps the draft
// and offers reload or a new command with a fresh, explicit base. A lost
// response is shown as outcome unknown: "Stop waiting" only stops this page
// from waiting (it does not cancel the server's work), and only a valid
// authoritative absence enables resending the exact original command.
import { useRef, useState } from "react";
import {
  commandWire,
  type CommandContext,
  type CommandPrecondition,
  type CommandTarget,
  type LookupResult,
  type Operation,
} from "../wire.generated.ts";
import {
  retryPermitted,
  type CommandClient,
  FingerprintError,
  type PreparedCommand,
  type Refusal,
} from "../workbench-client.ts";
import { StateNotice, VersionDiff } from "../workbench-inspection.ts";
import { LookupResultView, ReceiptPanel, RefusalNotice } from "./receipt.tsx";

export type CommandScope = {
  /** The signed-in owner's tenant. */
  readonly tenant: string;
  /** The connected command realm; empty while no command service is connected. */
  readonly realm: string;
};

const UNCONNECTED = {
  kind: "blocked",
  reason: "Commands are unavailable: the command service is not connected.",
  owner: "the current-control service",
} as const;

type Phase =
  | { readonly step: "draft" }
  | { readonly step: "preview"; readonly precondition: CommandPrecondition }
  | { readonly step: "sending"; readonly command: PreparedCommand }
  | { readonly step: "admitted"; readonly operation: Operation }
  | {
      readonly step: "unknown";
      readonly command: PreparedCommand;
      readonly lookup?: LookupResult;
      /** A refused lookup: the outcome is still unknown and the lookup stays available. */
      readonly lookupRefusal?: Refusal;
    }
  | { readonly step: "preparing" }
  | {
      readonly step: "refused";
      readonly refusal: Refusal;
      readonly command?: PreparedCommand;
    };

const CREATE = "e201_authoring_create";

/** The admission binding values a user reviews before submitting. */
function bindingValues(p: CommandPrecondition): Record<string, string> {
  return {
    "policy epoch": p.policy_epoch,
    "control generation": String(p.control_generation),
    "target version": p.target_etag ?? "none (empty collection)",
    "owner heads":
      p.owner_head_refs.map((r) => r.kind + " " + r.id).join(", ") || "none",
    "operation schema": p.capability_schema_digest,
  };
}

function bindingChanged(
  a: CommandPrecondition,
  b: CommandPrecondition,
): boolean {
  return JSON.stringify(bindingValues(a)) !== JSON.stringify(bindingValues(b));
}

/** Author one library document of a closed kind (E201 authoring convention). */
export function AuthoringPanel({
  client,
  scope,
}: {
  client: CommandClient;
  scope: CommandScope;
}) {
  const [kind, setKind] = useState<string>(commandWire.authoringKinds[0]);
  const [purpose, setPurpose] = useState("");
  const [reason, setReason] = useState("");
  const [budgetRoot, setBudgetRoot] = useState("");
  const [body, setBody] = useState("{}");
  const [phase, setPhase] = useState<Phase>({ step: "draft" });
  const [bodyError, setBodyError] = useState<string>();
  // The precondition the user last reviewed, and whether its successor's
  // intervening changes have been reviewed (never applied silently).
  const [reviewed, setReviewed] = useState<CommandPrecondition>();
  const [acknowledged, setAcknowledged] = useState(false);
  const waiting = useRef<AbortController | null>(null);
  if (!scope.realm)
    return (
      <section
        className="panel command-panel"
        aria-label="Author a library document"
      >
        <h2>Author a library document</h2>
        <StateNotice state={UNCONNECTED} />
      </section>
    );
  const target: CommandTarget = {
    operation_id: CREATE,
    path_parameters: [],
    realm: scope.realm as CommandTarget["realm"],
    tenant_id: scope.tenant,
    purpose,
  };
  const readPrecondition = async () => {
    const answer = await client.precondition(target);
    if (answer.kind === "current") {
      const base = phase.step === "preview" ? phase.precondition : reviewed;
      setReviewed(base);
      setAcknowledged(!base || !bindingChanged(base, answer.precondition));
      setPhase({ step: "preview", precondition: answer.precondition });
    } else setPhase({ step: "refused", refusal: answer });
  };
  const submit = async (precondition: CommandPrecondition) => {
    let input: unknown;
    try {
      input = JSON.parse(body);
      setBodyError(undefined);
    } catch {
      setBodyError("The document body is not valid JSON.");
      return;
    }
    // Single flight: the submit control is gone before any await, so one intent is one key.
    setPhase({ step: "preparing" });
    const context: CommandContext = {
      reason,
      guard: {
        expected_policy_epoch: precondition.policy_epoch,
        expected_control_generation: precondition.control_generation,
        scope: {
          tenant_id: scope.tenant,
          realm: target.realm,
          purpose,
          source_refs: [],
          module_refs: [],
        },
        budget_root_id: budgetRoot,
        authority_refs: [],
      },
      evidence_refs: [],
    };
    let command: PreparedCommand;
    try {
      command = await client.prepare(
        CREATE,
        commandWire.routes[CREATE].path,
        precondition,
        context,
        { kind, body: input as never },
      );
    } catch (error) {
      if (!(error instanceof FingerprintError)) throw error;
      setBodyError(
        "The document body holds a value the workbench cannot send exactly (a fraction or an out-of-range number).",
      );
      setPhase({ step: "preview", precondition });
      return;
    }
    await send(command);
  };
  const send = async (command: PreparedCommand) => {
    const abort = new AbortController();
    waiting.current = abort;
    setPhase({ step: "sending", command });
    const outcome = await client.submit(command, abort.signal);
    waiting.current = null;
    if (outcome.kind === "admitted")
      setPhase({ step: "admitted", operation: outcome.operation });
    else if (outcome.kind === "outcome_unknown")
      setPhase({ step: "unknown", command });
    else setPhase({ step: "refused", refusal: outcome, command });
  };
  const lookup = async (command: PreparedCommand) => {
    const answer = await client.lookup(command);
    setPhase(
      answer.kind === "result"
        ? { step: "unknown", command, lookup: answer.result }
        : { step: "unknown", command, lookupRefusal: answer },
    );
  };
  const expired = (p: CommandPrecondition) =>
    Date.parse(p.expires_at) <= Date.now();
  return (
    <section
      className="panel command-panel"
      aria-label="Author a library document"
    >
      <h2>Author a library document</h2>
      <label>
        Kind
        <select value={kind} onChange={(e) => setKind(e.target.value)}>
          {commandWire.authoringKinds.map((name) => (
            <option key={name}>{name}</option>
          ))}
        </select>
      </label>
      <label>
        Purpose
        <input
          required
          value={purpose}
          onChange={(e) => setPurpose(e.target.value)}
        />
      </label>
      <label>
        Reason
        <input
          required
          value={reason}
          onChange={(e) => setReason(e.target.value)}
        />
      </label>
      <label>
        Budget root
        <input
          required
          value={budgetRoot}
          onChange={(e) => setBudgetRoot(e.target.value)}
        />
      </label>
      <label>
        Document body (JSON)
        <textarea
          value={body}
          onChange={(e) => setBody(e.target.value)}
          aria-invalid={bodyError ? true : undefined}
          aria-describedby={bodyError ? "body-error" : undefined}
        />
      </label>
      {bodyError && (
        <p id="body-error" role="alert">
          {bodyError}
        </p>
      )}
      <button
        type="button"
        disabled={
          !purpose || phase.step === "sending" || phase.step === "preparing"
        }
        onClick={() => void readPrecondition()}
      >
        Read the command precondition
      </button>
      <div aria-live="polite">
        {phase.step === "preview" && (
          <section aria-label="Command preview">
            <h3>Preview</h3>
            <dl>
              <dt>Operation</dt>
              <dd>{CREATE}</dd>
              <dt>Route</dt>
              <dd>POST {commandWire.routes[CREATE].path}</dd>
              <dt>If-Match</dt>
              <dd>
                <code>{phase.precondition.admission_etag}</code>
              </dd>
              <dt>Admission expires</dt>
              <dd>{phase.precondition.expires_at}</dd>
              <dt>Policy epoch and control generation</dt>
              <dd>
                {phase.precondition.policy_epoch} /{" "}
                {phase.precondition.control_generation}
              </dd>
            </dl>
            {reviewed && bindingChanged(reviewed, phase.precondition) && (
              <>
                <VersionDiff
                  before={{
                    label: "the reviewed base",
                    values: bindingValues(reviewed),
                  }}
                  after={{
                    label: "the current precondition",
                    values: bindingValues(phase.precondition),
                  }}
                />
                <label>
                  <input
                    type="checkbox"
                    checked={acknowledged}
                    onChange={(e) => setAcknowledged(e.target.checked)}
                  />
                  I reviewed the intervening changes
                </label>
              </>
            )}
            {expired(phase.precondition) ? (
              <StateNotice
                state={{
                  kind: "stale",
                  observedAt: Date.parse(phase.precondition.issued_at),
                  base: "Read the command precondition again before submitting.",
                }}
              />
            ) : null}
            <button
              type="button"
              disabled={
                expired(phase.precondition) ||
                !acknowledged ||
                !reason ||
                !budgetRoot
              }
              onClick={() => void submit(phase.precondition)}
            >
              Submit this command
            </button>
          </section>
        )}
        {phase.step === "preparing" && (
          <StateNotice state={{ kind: "loading" }} />
        )}
        {phase.step === "sending" && (
          <section aria-label="Sending">
            <StateNotice state={{ kind: "loading" }} />
            <button type="button" onClick={() => waiting.current?.abort()}>
              Stop waiting (does not cancel the server's work)
            </button>
          </section>
        )}
        {phase.step === "admitted" && (
          <ReceiptPanel operation={phase.operation} />
        )}
        {phase.step === "unknown" && (
          <section aria-label="Outcome unknown">
            <StateNotice
              state={{
                kind: "outcome_unknown",
                effect: `Command ${phase.command.idempotency_key}`,
                reconcile: "look up the original command's outcome",
              }}
            />
            <button type="button" onClick={() => void lookup(phase.command)}>
              Look up the outcome
            </button>
            {phase.lookup && <LookupResultView result={phase.lookup} />}
            {phase.lookupRefusal && (
              <RefusalNotice refusal={phase.lookupRefusal} />
            )}
            {phase.lookup && retryPermitted(phase.command, phase.lookup) && (
              <button type="button" onClick={() => void send(phase.command)}>
                Resend exactly the original command
              </button>
            )}
          </section>
        )}
        {phase.step === "refused" && (
          <section aria-label="Command refused">
            <RefusalNotice refusal={phase.refusal} />
            {phase.refusal.kind === "refused" &&
              [409, 412, 428].includes(phase.refusal.problem.status) && (
                <p>
                  Your draft is kept. Read the command precondition again to
                  review the current version; a new command gets a new key.
                </p>
              )}
          </section>
        )}
      </div>
    </section>
  );
}

/** Look up an original command's outcome, or read a receipt by operation ID. */
export function RecoveryPanel({
  client,
  scope,
}: {
  client: CommandClient;
  scope: CommandScope;
}) {
  const [operationId, setOperationId] = useState("");
  const [purpose, setPurpose] = useState("");
  const [key, setKey] = useState("");
  const [fingerprint, setFingerprint] = useState("");
  const [receiptId, setReceiptId] = useState("");
  const [shown, setShown] = useState<
    | { readonly lookup: LookupResult }
    | { readonly receipt: Operation }
    | { readonly refusal: Refusal }
  >();
  if (!scope.realm)
    return (
      <section
        className="panel command-panel"
        aria-label="Command status and recovery"
      >
        <h2>Command status and recovery</h2>
        <StateNotice state={UNCONNECTED} />
      </section>
    );
  const lookUp = async () => {
    const command = {
      operation_id: operationId,
      path: "",
      target: {
        operation_id: operationId,
        path_parameters: [],
        realm: scope.realm as CommandTarget["realm"],
        tenant_id: scope.tenant,
        purpose,
      },
      principal_id: "",
      idempotency_key: key,
      if_match: "",
      body_text: "",
      fingerprint,
    };
    const answer = await client.lookup(command);
    setShown(
      answer.kind === "result"
        ? { lookup: answer.result }
        : { refusal: answer },
    );
  };
  const read = async () => {
    const answer = await client.status(receiptId);
    setShown(
      answer.kind === "receipt"
        ? { receipt: answer.operation }
        : { refusal: answer },
    );
  };
  return (
    <section
      className="panel command-panel"
      aria-label="Command status and recovery"
    >
      <h2>Command status and recovery</h2>
      <fieldset>
        <legend>Look up an original command</legend>
        <label>
          Operation
          <input
            value={operationId}
            onChange={(e) => setOperationId(e.target.value)}
          />
        </label>
        <label>
          Purpose
          <input value={purpose} onChange={(e) => setPurpose(e.target.value)} />
        </label>
        <label>
          Idempotency key
          <input value={key} onChange={(e) => setKey(e.target.value)} />
        </label>
        <label>
          Request fingerprint
          <input
            value={fingerprint}
            onChange={(e) => setFingerprint(e.target.value)}
          />
        </label>
        <button
          type="button"
          disabled={
            !operationId ||
            !purpose ||
            !key ||
            !/^[a-f0-9]{64}$/.test(fingerprint)
          }
          onClick={() => void lookUp()}
        >
          Look up the outcome
        </button>
      </fieldset>
      <fieldset>
        <legend>Read a receipt</legend>
        <label>
          Operation receipt ID
          <input
            value={receiptId}
            onChange={(e) => setReceiptId(e.target.value)}
          />
        </label>
        <button type="button" disabled={!receiptId} onClick={() => void read()}>
          Read the receipt
        </button>
      </fieldset>
      <div aria-live="polite">
        {shown && "lookup" in shown && (
          <LookupResultView result={shown.lookup} />
        )}
        {shown && "receipt" in shown && (
          <ReceiptPanel operation={shown.receipt} />
        )}
        {shown && "refusal" in shown && (
          <RefusalNotice refusal={shown.refusal} />
        )}
      </div>
    </section>
  );
}
