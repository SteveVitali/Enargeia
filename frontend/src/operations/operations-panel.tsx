// The operations module's mounted view of ARCH-C16 barriers and ARCH-C15
// recovery rehearsals. Every read and command goes through the one command
// client (same session, CSRF token and transport as the shell) to the same
// HTTP handlers an engineering API client uses; nothing is computed here that
// the server did not answer. It shows each scope's control phase, current
// generation and recovery floor, its barrier, its control history, every
// refusal, the recovery decision and the caller's actual scoped permission
// (each action's state and reason). Barrier impact stays unavailable until its
// semantic owner is connected. A restore cutover is never offered; under a
// reset-only recovery decision the server offers RB7 reset and readmission
// (arch_c15_5), reviewed against exactly that decision before it is sent. RB7
// retires every scope of the plan for good and readmits new scopes into the new
// incarnation; the old history and replay are lost (ADR-116).
import { useEffect, useState, useSyncExternalStore } from "react";
import type { CommandContext, Ref } from "../wire.generated.ts";
import {
  FingerprintError,
  isBarrierInspection,
  isBarrierPage,
  isHistoryPage,
  isRecoveryInspection,
  isRecoveryPage,
  operationsRoutes,
  strictJSON,
  type Barrier,
  type CommandClient,
  type CommandJson,
  type HistoryEntry,
  type Inspected,
  type Page,
  type PreparedCommand,
  type Recovery,
  type Refusal,
  type ResourceState,
} from "../workbench-client.ts";
import { StateNotice } from "../workbench-inspection.ts";
import {
  CommandIdentity,
  PendingView,
  RefusalNotice,
  type CommandScope,
} from "../workbench-commands.ts";

type Read<T> =
  | { readonly kind: "loading" }
  | { readonly kind: "current"; readonly value: T }
  | Refusal;

const IMPACT =
  "Barrier impact is unavailable: the semantic impact provider is not connected, so no positive reliance on it is permitted.";

function useRead<T>(
  client: CommandClient,
  path: string | null,
  accepts: (v: unknown) => v is T,
  generation: number,
): Read<T> | null {
  const [read, setRead] = useState<Read<T> | null>(null);
  useEffect(() => {
    if (path === null) {
      setRead(null);
      return;
    }
    let live = true;
    setRead({ kind: "loading" });
    void client.inspect(path, accepts).then((answer) => {
      if (live) setRead(answer);
    });
    return () => {
      live = false;
    };
  }, [client, path, accepts, generation]);
  return read;
}

function ReadNotice<T>({ read }: { read: Read<T> }) {
  if (read.kind === "loading")
    return <StateNotice state={{ kind: "loading" }} />;
  if (read.kind === "current") return null;
  return <RefusalNotice refusal={read} />;
}

const actionWords: Record<string, string> = {
  arch_c16_5: "Change current control",
  arch_c16_4: "Barrier impact",
  arch_c15_4: "Validate the current version",
  arch_c15_5: "Cut over",
};

/** The caller's actual scoped permission: every action's state and reason. */
function Actions({ state }: { state: ResourceState }) {
  return (
    <ul aria-label="Your current permission">
      {state.actions.map((a) => (
        <li
          key={a.operation_id}
          data-action={a.operation_id}
          data-state={a.state}
        >
          {actionWords[a.operation_id] ?? a.operation_id}: {a.state}
          {a.reason_code ? ` (${a.reason_code.replaceAll("_", " ")})` : ""}
          {a.operation_id === "arch_c16_4" && <> — {IMPACT}</>}
        </li>
      ))}
    </ul>
  );
}

function History({ read }: { read: Read<Page<HistoryEntry>> | null }) {
  if (!read) return null;
  if (read.kind !== "current") return <ReadNotice read={read} />;
  if (!read.value.items.length)
    return <StateNotice state={{ kind: "empty", frame: "this history" }} />;
  const partial = <PageNotice page={read.value} />;
  return (
    <>
      {partial}
      <table>
        <caption>History</caption>
        <thead>
          <tr>
            <th scope="col">Sequence</th>
            <th scope="col">At</th>
            <th scope="col">Actor</th>
            <th scope="col">Action</th>
            <th scope="col">Receipt or evidence</th>
          </tr>
        </thead>
        <tbody>
          {read.value.items.map((h) => (
            <tr key={h.sequence}>
              <td>{h.sequence}</td>
              <td>
                <time dateTime={h.at}>{h.at}</time>
              </td>
              <td>{h.actor_display}</td>
              <td>{h.action}</td>
              <td>{h.operation_id}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

/** A page that is not complete in its frame says what it omits. */
function PageNotice<T>({ page }: { page: Page<T> }) {
  if (page.completeness === "complete_in_frame" && !page.next_cursor)
    return null;
  return (
    <StateNotice
      state={{
        kind: "partial",
        shown: page.items.length,
        denominator: null,
        omission:
          page.omission_codes.join(", ").replaceAll("_", " ") || "more items",
        next: page.next_cursor
          ? "more items follow; narrow the view"
          : "read the current state again",
      }}
    />
  );
}

function floorText(document: Barrier): string {
  const floor = document.evidence_refs.find((r) => r.kind === "RecoveryFloor");
  return floor && "version" in floor
    ? floor.version
    : "No recovery floor is recorded for this incarnation.";
}

/** Read the precondition and fix one command (key, If-Match, exact body). */
async function prepare(
  client: CommandClient,
  scope: CommandScope,
  purpose: string,
  operation: string,
  path: string,
  identifier: string | null,
  input: CommandJson,
  reason: string,
  budgetRoot: string,
): Promise<PreparedCommand | Refusal> {
  const target = {
    operation_id: operation,
    path_parameters:
      identifier === null ? [] : [{ name: "id", value: identifier }],
    realm: scope.realm as "synthetic" | "evaluation" | "production",
    tenant_id: scope.tenant,
    purpose,
  };
  const answer = await client.precondition(target);
  if (answer.kind !== "current") return answer;
  const p = answer.precondition;
  const context: CommandContext = {
    reason,
    guard: {
      expected_policy_epoch: p.policy_epoch,
      expected_control_generation: p.control_generation,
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
  return client.prepare(operation, path, p, context, input);
}

/** Review then send one prepared command; its outcome is the client's pending command. */
function CommandReview({
  client,
  label,
  disabled,
  build,
  onSent,
}: {
  client: CommandClient;
  label: string;
  disabled: boolean;
  build: () => Promise<PreparedCommand | Refusal>;
  onSent: () => void;
}) {
  const [shown, setShown] = useState<PreparedCommand | Refusal | "preparing">();
  const pending = useSyncExternalStore(
    (listener) => client.subscribe(listener),
    () => client.pending(),
    () => client.pending(),
  );
  const busy = pending?.step === "sending" || pending?.step === "unknown";
  const review = async () => {
    const authority = client.authority;
    setShown("preparing");
    let prepared: PreparedCommand | Refusal;
    try {
      prepared = await build();
    } catch (error) {
      if (!(error instanceof FingerprintError)) throw error;
      prepared = { kind: "transport", status: 400, code: "unsendable_value" };
    }
    // A command prepared under an earlier authority is discarded.
    if (client.authority === authority) setShown(prepared);
  };
  const send = async (command: PreparedCommand) => {
    setShown(undefined);
    await client.send(command);
    onSent();
  };
  return (
    <div className="command-review">
      <button
        type="button"
        disabled={disabled || busy}
        onClick={() => void review()}
      >
        {label}
      </button>
      {shown === "preparing" && <StateNotice state={{ kind: "loading" }} />}
      {shown && shown !== "preparing" && "kind" in shown && (
        <RefusalNotice refusal={shown} />
      )}
      {shown && shown !== "preparing" && !("kind" in shown) && (
        <section aria-label="Review the command">
          <h4>Review the command</h4>
          <CommandIdentity command={shown} />
          <button
            type="button"
            disabled={busy}
            onClick={() => void send(shown)}
          >
            Send exactly this command
          </button>
        </section>
      )}
    </div>
  );
}

function BarrierDetail({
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
    operationsRoutes.barrier(id),
    isBarrierInspection,
    generation,
  );
  const history = useRead(
    client,
    operationsRoutes.barrierHistory(id),
    isHistoryPage,
    generation,
  );
  const [requestId, setRequestId] = useState("");
  const [requestDigest, setRequestDigest] = useState("");
  const [requestVersion, setRequestVersion] = useState("");
  const [budgetRoot, setBudgetRoot] = useState("");
  const [reason, setReason] = useState("");
  if (!read) return null;
  if (read.kind !== "current") return <ReadNotice read={read} />;
  const { state, document } = read.value as Inspected<Barrier>;
  const control = state.actions.find((a) => a.operation_id === "arch_c16_5");
  const target: Ref = {
    schema_uri: "urn:enargeia:schema:G5:1.0.0",
    kind: "G5.ControlMutation",
    id: requestId,
    version: requestVersion,
    digest: requestDigest,
  };
  return (
    <section aria-labelledby="barrier-heading" className="panel">
      <h3 id="barrier-heading" tabIndex={-1}>
        Scope {document.id}
      </h3>
      <dl>
        <dt>Control phase</dt>
        <dd data-field="phase">{state.lifecycle}</dd>
        <dt>Barrier</dt>
        <dd>{document.reason}</dd>
        <dt>Current generation</dt>
        <dd data-field="generation">{document.current_generation}</dd>
        <dt>Current floor</dt>
        <dd data-field="floor">{floorText(document)}</dd>
        <dt>Reopen eligible</dt>
        <dd>{document.reopen_eligible ? "yes" : "no"}</dd>
        <dt>Observed</dt>
        <dd>
          <time dateTime={state.observed_at}>{state.observed_at}</time> (policy
          epoch {state.policy_epoch})
        </dd>
        <dt>Omitted</dt>
        <dd>{state.omissions.join(", ").replaceAll("_", " ") || "nothing"}</dd>
      </dl>
      <Actions state={state} />
      <History read={history} />
      {control?.state === "available" ? (
        <fieldset>
          <legend>Change current control</legend>
          <p>
            Name the live control request the controller holds; the whole G5
            protocol runs and the scope stays denied until it completes.
          </p>
          <label>
            Control request ID
            <input
              value={requestId}
              onChange={(e) => setRequestId(e.target.value)}
            />
          </label>
          <label>
            Control request version
            <input
              value={requestVersion}
              onChange={(e) => setRequestVersion(e.target.value)}
            />
          </label>
          <label>
            Control request digest
            <input
              value={requestDigest}
              onChange={(e) => setRequestDigest(e.target.value)}
            />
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
            label="Review the control command"
            disabled={
              !requestId ||
              !requestVersion ||
              !reason ||
              !budgetRoot ||
              !/^[a-f0-9]{64}$/.test(requestDigest)
            }
            build={() =>
              prepare(
                client,
                scope,
                purpose,
                "arch_c16_5",
                operationsRoutes.control,
                null,
                {
                  target_ref: target,
                  checkpoint_ref: null,
                  basis_refs: [],
                } as unknown as CommandJson,
                reason,
                budgetRoot,
              )
            }
            onSent={onChanged}
          />
        </fieldset>
      ) : (
        <StateNotice
          state={{
            kind: "blocked",
            reason: `Current control cannot be changed now (${(control?.reason_code ?? "unavailable").replaceAll("_", " ")}).`,
            owner: "the operations controller",
          }}
        />
      )}
    </section>
  );
}

function RecoveryDetail({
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
    operationsRoutes.recovery(id),
    isRecoveryInspection,
    generation,
  );
  const history = useRead(
    client,
    operationsRoutes.recoveryHistory(id),
    isHistoryPage,
    generation,
  );
  const [budgetRoot, setBudgetRoot] = useState("");
  const [reason, setReason] = useState("");
  if (!read) return null;
  if (read.kind !== "current") return <ReadNotice read={read} />;
  const { state, document } = read.value as Inspected<Recovery>;
  const validate = state.actions.find((a) => a.operation_id === "arch_c15_4");
  const readmit = state.actions.find((a) => a.operation_id === "arch_c15_5");
  // The scopes RB7 retires: exactly the plan's.
  const retiring = planScopeIds(document.plan.scope_refs);
  // The reset-only decision the operator reviews: the latest validation readout.
  const decision =
    document.operation.operation_id && document.operation.result_refs.length
      ? document.operation.result_refs.find(
          (r) => r.kind === "RecoveryValidation",
        )
      : undefined;
  return (
    <section aria-labelledby="recovery-heading" className="panel">
      <h3 id="recovery-heading" tabIndex={-1}>
        Rehearsal {document.plan.name}
      </h3>
      <dl>
        <dt>Recovery state</dt>
        <dd data-field="recovery">{state.lifecycle.replaceAll("_", " ")}</dd>
        <dt>Deployment and incarnations</dt>
        <dd>
          {document.plan.deployment_id}: {document.plan.old_incarnation} →{" "}
          {document.plan.new_incarnation}
        </dd>
        <dt>Restore manifest and readiness</dt>
        <dd>Not available: the candidate restore is not connected.</dd>
        <dt>Missing before any cutover</dt>
        <dd data-field="missing">
          {document.missing_prerequisites.join(", ").replaceAll("_", " ")}
        </dd>
        <dt>Latest receipt</dt>
        <dd>
          {document.operation.operation_id}: {document.operation.state}
        </dd>
      </dl>
      <Actions state={state} />
      <History read={history} />
      {validate?.state === "available" && (
        <fieldset>
          <legend>Validate the current version</legend>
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
            label="Review the validation"
            disabled={!reason || !budgetRoot}
            build={() =>
              prepare(
                client,
                scope,
                purpose,
                "arch_c15_4",
                operationsRoutes.validate(id),
                id,
                {
                  target_ref: state.ref,
                  checkpoint_ref: null,
                  basis_refs: [],
                } as unknown as CommandJson,
                reason,
                budgetRoot,
              )
            }
            onSent={onChanged}
          />
        </fieldset>
      )}
      {readmit?.state === "available" && decision && (
        <fieldset>
          <legend>Retire every scope and readmit new scopes (RB7)</legend>
          <p data-field="rb7-effect">
            Every scope of {document.plan.deployment_id} (
            {retiring.join(", ") || "none listed"}) is retired for good: its
            data is never served again and its old history and replay are lost.
            New scopes with a new baseline from current authority are readmitted
            into {document.plan.new_incarnation}; the deployment reopens only
            when every new scope matches one coverage manifest. The history
            below names what was retired and readmitted.
          </p>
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
            label="Review the readmission"
            disabled={!reason || !budgetRoot}
            build={() =>
              prepare(
                client,
                scope,
                purpose,
                "arch_c15_5",
                operationsRoutes.cutover(id),
                id,
                {
                  candidate_ref: state.ref,
                  decision: "approve",
                  rubric_ref: decision,
                  readout_refs: [decision],
                  impact_ref: state.ref,
                  remaining_obligation_refs: [],
                } as unknown as CommandJson,
                reason,
                budgetRoot,
              )
            }
            onSent={onChanged}
          />
        </fieldset>
      )}
    </section>
  );
}

function planScopeIds(refs: unknown): string[] {
  if (!Array.isArray(refs)) return [];
  return refs.flatMap((r: unknown) => {
    const id: unknown =
      typeof r === "object" && r !== null ? (r as { id?: unknown }).id : null;
    return typeof id === "string" ? [id] : [];
  });
}

function PlanForm({
  client,
  scope,
  purpose,
  onChanged,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  onChanged: () => void;
}) {
  const [draft, setDraft] = useState("");
  const [budgetRoot, setBudgetRoot] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string>();
  return (
    <fieldset>
      <legend>Propose a recovery rehearsal</legend>
      <label>
        Rehearsal draft (JSON)
        <textarea
          value={draft}
          rows={6}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? "plan-error" : undefined}
          onChange={(e) => setDraft(e.target.value)}
        />
      </label>
      {error && (
        <p id="plan-error" role="alert">
          {error}
        </p>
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
        label="Review the proposal"
        disabled={!draft || !reason || !budgetRoot}
        build={async () => {
          let input: CommandJson;
          try {
            input = strictJSON(draft) as CommandJson;
          } catch {
            setError(
              "The rehearsal draft is not valid JSON, or it repeats a member name.",
            );
            return { kind: "transport", status: 400, code: "malformed_draft" };
          }
          setError(undefined);
          return prepare(
            client,
            scope,
            purpose,
            "arch_c15_6",
            operationsRoutes.plan,
            null,
            input,
            reason,
            budgetRoot,
          );
        }}
        onSent={onChanged}
      />
    </fieldset>
  );
}

/** The operations module's barrier and recovery views. */
export function OperationsPanel({
  client,
  scope,
  purpose,
}: {
  client: CommandClient;
  scope: CommandScope;
  /** The fixed purpose of the operations reads; empty while no owner is connected. */
  purpose: string;
}) {
  const [generation, setGeneration] = useState(0);
  const [barrier, setBarrier] = useState<string>();
  const [rehearsal, setRehearsal] = useState<string>();
  const connected = !!scope.realm && !!purpose;
  const refresh = () => setGeneration((g) => g + 1);
  const barriers = useRead(
    client,
    connected ? operationsRoutes.barriers : null,
    isBarrierPage,
    generation,
  );
  const recoveries = useRead(
    client,
    connected ? operationsRoutes.recoveries : null,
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
      <section className="panel" aria-label="Barriers and recovery">
        <h2>Barriers and recovery</h2>
        <StateNotice
          state={{
            kind: "blocked",
            reason:
              "Barriers and recovery are unavailable: the current-control controller is not connected.",
            owner: "the current-control service",
          }}
        />
      </section>
    );
  return (
    <section
      className="panel command-panel operations"
      aria-label="Barriers and recovery"
    >
      <h2>Barriers and recovery</h2>
      <button type="button" onClick={refresh}>
        Read current state again
      </button>
      {pending && (
        <section aria-label="Latest command">
          <h3>Latest command</h3>
          <PendingView client={client} pending={pending} />
        </section>
      )}
      <section aria-labelledby="barriers-heading">
        <h3 id="barriers-heading">Barriers and current control</h3>
        {barriers && barriers.kind !== "current" && (
          <ReadNotice read={barriers} />
        )}
        {barriers?.kind === "current" && <PageNotice page={barriers.value} />}
        {barriers?.kind === "current" &&
          (barriers.value.items.length ? (
            <ul aria-label="Control scopes">
              {barriers.value.items.map((b) => (
                <li key={b.id}>
                  <button
                    type="button"
                    aria-pressed={barrier === b.id}
                    onClick={() => setBarrier(b.id)}
                  >
                    Inspect scope {b.id}
                  </button>{" "}
                  {b.reason}
                </li>
              ))}
            </ul>
          ) : (
            <StateNotice
              state={{ kind: "empty", frame: "the scopes you can inspect" }}
            />
          ))}
        {barrier && (
          <BarrierDetail
            client={client}
            scope={scope}
            purpose={purpose}
            id={barrier}
            generation={generation}
            onChanged={refresh}
          />
        )}
      </section>
      <section aria-labelledby="recovery-list-heading">
        <h3 id="recovery-list-heading">Recovery rehearsals</h3>
        {recoveries && recoveries.kind !== "current" && (
          <ReadNotice read={recoveries} />
        )}
        {recoveries?.kind === "current" && (
          <PageNotice page={recoveries.value} />
        )}
        {recoveries?.kind === "current" &&
          (recoveries.value.items.length ? (
            <ul aria-label="Rehearsals">
              {recoveries.value.items.map((r) => {
                const id = r.operation.target_ref?.id ?? "";
                return (
                  <li key={id}>
                    <button
                      type="button"
                      aria-pressed={rehearsal === id}
                      onClick={() => setRehearsal(id)}
                    >
                      Inspect rehearsal {r.plan.name}
                    </button>{" "}
                    missing:{" "}
                    {r.missing_prerequisites.join(", ").replaceAll("_", " ")}
                  </li>
                );
              })}
            </ul>
          ) : (
            <StateNotice
              state={{ kind: "empty", frame: "the recovery rehearsals" }}
            />
          ))}
        <PlanForm
          client={client}
          scope={scope}
          purpose={purpose}
          onChanged={refresh}
        />
        {rehearsal && (
          <RecoveryDetail
            client={client}
            scope={scope}
            purpose={purpose}
            id={rehearsal}
            generation={generation}
            onChanged={refresh}
          />
        )}
      </section>
    </section>
  );
}
