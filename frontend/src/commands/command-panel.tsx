// The command panels: author one closed-kind library document through the
// shared command path (precondition, preview, submit, receipt, recovery), and
// look up an original command's outcome or a receipt by its identity.
//
// Reading the precondition prepares the command: the preview shows the
// complete request the workbench will send (method, route, Idempotency-Key,
// If-Match, content type and the exact body text, with its fingerprint), and
// any edit of the draft discards that preview. An expired precondition cannot
// be submitted (read it again); a stale or conflicting answer keeps the draft
// and offers reload or a new command with a fresh, explicit base. A sent
// command is the client's pending command (`CommandClient.pending`), not this
// panel's: it survives the panel's remount at a transient read failure and is
// discarded only at a session change (ADR-105 §2). A lost response is shown as
// outcome unknown with the command's full lookup identity: "Stop waiting"
// only stops this page from waiting (it does not cancel the server's work),
// and only a valid authoritative absence enables resending the exact command.
import { useState, useSyncExternalStore } from "react";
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
  strictJSON,
  type CommandClient,
  type CommandJson,
  FingerprintError,
  type PendingCommand,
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
  | { readonly step: "preparing" }
  | {
      readonly step: "preview";
      readonly precondition: CommandPrecondition;
      readonly command: PreparedCommand;
    }
  | { readonly step: "refused"; readonly refusal: Refusal };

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

/** The document body as JSON, refusing what the server refuses (duplicate
 * members, lone surrogates, malformed text) instead of collapsing it. */
function parseBody(text: string): CommandJson | undefined {
  try {
    return strictJSON(text) as CommandJson;
  } catch {
    return undefined;
  }
}

/** The complete identity an outcome lookup names, and the exact request. */
export function CommandIdentity({ command }: { command: PreparedCommand }) {
  const parameters = command.target.path_parameters
    .map((p) => p.name + "=" + p.value)
    .join(", ");
  return (
    <dl className="command-identity">
      <dt>Operation</dt>
      <dd>{command.target.operation_id}</dd>
      <dt>Path parameters</dt>
      <dd>{parameters || "none"}</dd>
      <dt>Realm and tenant</dt>
      <dd>
        {command.target.realm} / {command.target.tenant_id ?? "none"}
      </dd>
      <dt>Purpose</dt>
      <dd>{command.target.purpose}</dd>
      <dt>Principal</dt>
      <dd>{command.principal_id}</dd>
      <dt>Idempotency-Key</dt>
      <dd>
        <code>{command.idempotency_key}</code>
      </dd>
      <dt>Request fingerprint</dt>
      <dd>
        <code>{command.fingerprint}</code>
      </dd>
      <dt>If-Match</dt>
      <dd>
        <code>{command.if_match}</code>
      </dd>
      <dt>Body</dt>
      <dd>
        <pre>
          <code>{command.body_text}</code>
        </pre>
      </dd>
    </dl>
  );
}

/** The pending command: sending, outcome unknown, or its settled answer. */
export function PendingView({
  client,
  pending,
}: {
  client: CommandClient;
  pending: PendingCommand;
}) {
  if (pending.step === "sending")
    return (
      <section aria-label="Sending">
        <StateNotice state={{ kind: "loading" }} />
        <button type="button" onClick={() => client.stopWaiting()}>
          Stop waiting (does not cancel the server's work)
        </button>
      </section>
    );
  if (pending.step === "admitted")
    return <ReceiptPanel operation={pending.operation} />;
  if (pending.step === "refused")
    return (
      <section aria-label="Command refused">
        <RefusalNotice refusal={pending.refusal} />
        {pending.refusal.kind === "refused" &&
          [409, 412, 428].includes(pending.refusal.problem.status) && (
            <p>
              Your draft is kept. Read the command precondition again to review
              the current version; a new command gets a new key.
            </p>
          )}
      </section>
    );
  return (
    <section aria-label="Outcome unknown">
      <StateNotice
        state={{
          kind: "outcome_unknown",
          effect: `Command ${pending.command.idempotency_key}`,
          reconcile: "look up the original command's outcome",
        }}
      />
      <h3>Lookup identity</h3>
      <p>
        A lookup names exactly this command; only the same signed-in principal
        can look it up.
      </p>
      <CommandIdentity command={pending.command} />
      <button type="button" onClick={() => void client.lookUpPending()}>
        Look up the outcome
      </button>
      {pending.lookup && <LookupResultView result={pending.lookup} />}
      {pending.lookupRefusal && (
        <RefusalNotice refusal={pending.lookupRefusal} />
      )}
      {pending.lookup && retryPermitted(pending.command, pending.lookup) && (
        <button type="button" onClick={() => void client.send(pending.command)}>
          Resend exactly the original command
        </button>
      )}
      <button type="button" onClick={() => client.setAside()}>
        Set this command aside (its outcome stays unknown)
      </button>
    </section>
  );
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
  const [discarded, setDiscarded] = useState(false);
  // The precondition the user last reviewed, and whether its successor's
  // intervening changes have been reviewed (never applied silently).
  const [reviewed, setReviewed] = useState<CommandPrecondition>();
  const [acknowledged, setAcknowledged] = useState(false);
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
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
  // Any edit of the draft discards a prepared preview: what is shown is sent.
  const edit =
    <T,>(set: (value: T) => void) =>
    (value: T) => {
      set(value);
      if (phase.step === "preview") {
        setReviewed(phase.precondition);
        setDiscarded(true);
      }
      if (phase.step !== "draft") setPhase({ step: "draft" });
    };
  const readPrecondition = async () => {
    const input = parseBody(body);
    if (input === undefined) {
      setBodyError(
        "The document body is not valid JSON, or it repeats a member name.",
      );
      return;
    }
    setBodyError(undefined);
    setDiscarded(false);
    const authority = client.authority;
    const base = phase.step === "preview" ? phase.precondition : reviewed;
    setPhase({ step: "preparing" });
    const answer = await client.precondition(target);
    if (answer.kind !== "current") {
      setPhase({ step: "refused", refusal: answer });
      return;
    }
    const precondition = answer.precondition;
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
        { kind, body: input },
      );
    } catch (error) {
      if (!(error instanceof FingerprintError)) throw error;
      setBodyError(
        "The document body holds a value the workbench cannot send exactly (a fraction or an out-of-range number).",
      );
      setPhase({ step: "draft" });
      return;
    }
    // A draft prepared under an earlier authority is discarded (ADR-103 §5).
    if (client.authority !== authority) return;
    setReviewed(base);
    setAcknowledged(!base || !bindingChanged(base, precondition));
    setPhase({ step: "preview", precondition, command });
  };
  const submit = (command: PreparedCommand) => {
    // Single flight: the preview and its submit control are gone before the
    // request starts, and the client sends one pending command at a time.
    setPhase({ step: "draft" });
    void client.send(command);
  };
  const expired = (p: CommandPrecondition) =>
    Date.parse(p.expires_at) <= Date.now();
  const busy = pending?.step === "sending" || phase.step === "preparing";
  const blockedByUnknown = pending?.step === "unknown";
  return (
    <section
      className="panel command-panel"
      aria-label="Author a library document"
    >
      <h2>Author a library document</h2>
      <label>
        Kind
        <select value={kind} onChange={(e) => edit(setKind)(e.target.value)}>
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
          onChange={(e) => edit(setPurpose)(e.target.value)}
        />
      </label>
      <label>
        Reason
        <input
          required
          value={reason}
          onChange={(e) => edit(setReason)(e.target.value)}
        />
      </label>
      <label>
        Budget root
        <input
          required
          value={budgetRoot}
          onChange={(e) => edit(setBudgetRoot)(e.target.value)}
        />
      </label>
      <label>
        Document body (JSON)
        <textarea
          value={body}
          onChange={(e) => edit(setBody)(e.target.value)}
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
        disabled={!purpose || !reason || !budgetRoot || busy}
        onClick={() => void readPrecondition()}
      >
        Read the command precondition
      </button>
      <div aria-live="polite">
        {discarded && phase.step === "draft" && (
          <p>
            The draft changed, so its preview was discarded. Read the command
            precondition again to prepare the changed command.
          </p>
        )}
        {phase.step === "preview" && (
          <section aria-label="Command preview">
            <h3>Preview</h3>
            <p>
              This is the complete request the workbench sends; it adds only
              this session&apos;s CSRF token, which is not shown. Editing the
              draft discards this preview.
            </p>
            <dl>
              <dt>Request</dt>
              <dd>
                <code>
                  POST {phase.command.path} (Content-Type: application/json)
                </code>
              </dd>
              <dt>Admission expires</dt>
              <dd>{phase.precondition.expires_at}</dd>
              <dt>Policy epoch and control generation</dt>
              <dd>
                {phase.precondition.policy_epoch} /{" "}
                {phase.precondition.control_generation}
              </dd>
            </dl>
            <CommandIdentity command={phase.command} />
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
            {blockedByUnknown && (
              <p>
                Look up or set aside the command whose outcome is unknown before
                sending another.
              </p>
            )}
            <button
              type="button"
              disabled={
                expired(phase.precondition) ||
                !acknowledged ||
                busy ||
                blockedByUnknown
              }
              onClick={() => submit(phase.command)}
            >
              Submit this command
            </button>
          </section>
        )}
        {phase.step === "preparing" && (
          <StateNotice state={{ kind: "loading" }} />
        )}
        {phase.step === "refused" && (
          <section aria-label="Precondition refused">
            <RefusalNotice refusal={phase.refusal} />
          </section>
        )}
        {pending && <PendingView client={client} pending={pending} />}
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
