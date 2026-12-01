// The command adapter of the one workbench client: the precondition read,
// submission of one prepared command, outcome lookup, the exact-retry rule
// and receipt reads, over the same session, CSRF token and transport as the
// read client (`WorkbenchClient.commands()`).
//
// A prepared command fixes its Idempotency-Key, If-Match, body text and
// fingerprint once. A lost response (network error, timeout or an aborted
// fetch) is `outcome_unknown`, never failure and never cancellation: aborting
// a fetch does not cancel the server's job. Only an `authoritative_absent`
// lookup for exactly that command, still valid, permits resending it, and it
// is resent byte for byte; no new key is ever generated automatically.
import {
  commandWire,
  isCommandPrecondition,
  isLookupResult,
  isOperation,
  isProblem,
  type CommandContext,
  type CommandPrecondition,
  type CommandTarget,
  type LookupResult,
  type Operation,
  type Problem,
} from "../wire.generated.ts";
import { commandFingerprint, type CommandJson } from "./fingerprint.ts";
import { mediaType, readJSON } from "./json.ts";

const MAXIMUM = 1024 * 1024;

/** What the command adapter needs from the read client's session. */
export interface CommandTransport {
  readonly fetcher: typeof fetch;
  token(): string;
  stopped(): boolean;
  /** The server ended the session (401): end it in the client too. */
  signedOut(): void;
  /** The read client's session generation: it changes on sign-out, session
   * replacement and every scope loss, never on a transient read failure. */
  session(): number;
  /** The read client's authority-change signal (every failed registration
   * read, a changed policy epoch and every session change). */
  onAuthorityChange(listener: () => void): () => void;
}

/**
 * The page's one command whose outcome is not yet settled, kept by the client
 * (not by a panel) so a remounted panel shows it again (ADR-105 §2): its
 * identity (key, If-Match, exact body text, fingerprint, principal, target)
 * survives transient read failures and policy-epoch changes under the same
 * session; a lookup answer is shown only under the authority it was read
 * under; a session change discards it entirely.
 */
export type PendingCommand =
  | {
      readonly step: "sending";
      readonly command: PreparedCommand;
    }
  | {
      readonly step: "unknown";
      readonly command: PreparedCommand;
      readonly lookup?: LookupResult;
      /** A refused lookup: the outcome is still unknown. */
      readonly lookupRefusal?: Refusal;
    }
  | { readonly step: "admitted"; readonly operation: Operation }
  | {
      readonly step: "refused";
      readonly refusal: Refusal;
      readonly command: PreparedCommand;
    };

export type Refusal =
  | { readonly kind: "refused"; readonly problem: Problem }
  | {
      readonly kind: "transport";
      readonly status: number;
      readonly code: string;
    };

export interface PreparedCommand {
  readonly operation_id: string;
  readonly path: string;
  readonly target: CommandTarget;
  readonly principal_id: string;
  readonly idempotency_key: string;
  readonly if_match: string;
  readonly body_text: string;
  readonly fingerprint: string;
}

export type SubmitOutcome =
  | { readonly kind: "admitted"; readonly operation: Operation }
  | { readonly kind: "outcome_unknown"; readonly command: PreparedCommand }
  | Refusal;

export type LookupOutcome =
  | { readonly kind: "result"; readonly result: LookupResult }
  | Refusal;

/** Whether `result` licenses resending exactly `command` now. */
export function retryPermitted(
  command: PreparedCommand,
  result: LookupResult,
  now = Date.now(),
): boolean {
  return (
    result.state === "authoritative_absent" &&
    result.safe_to_retry_same_key &&
    result.identity.idempotency_key === command.idempotency_key &&
    result.identity.request_fingerprint === command.fingerprint &&
    result.identity.principal_id === command.principal_id &&
    result.identity.target.operation_id === command.operation_id &&
    Date.parse(result.absence.valid_until) > now
  );
}

export class CommandClient {
  readonly #transport: CommandTransport;
  #pending?: { readonly session: number; readonly state: PendingCommand };
  #waiting?: AbortController;
  #authority = 0;
  readonly #listeners = new Set<() => void>();
  constructor(transport: CommandTransport) {
    this.#transport = transport;
    transport.onAuthorityChange(() => this.#authorityChanged());
  }

  /** Counts authority changes; a continuation started under an earlier
   * count must not act (a prepared draft is discarded, ADR-103 §5). */
  get authority(): number {
    return this.#authority;
  }

  #current(): boolean {
    return (
      !!this.#pending &&
      !this.#transport.stopped() &&
      this.#pending.session === this.#transport.session()
    );
  }

  #set(state: PendingCommand | undefined): void {
    this.#pending =
      state && !this.#transport.stopped()
        ? { session: this.#transport.session(), state }
        : undefined;
    for (const listener of [...this.#listeners]) listener();
  }

  #authorityChanged(): void {
    this.#authority++;
    if (!this.#pending) return;
    if (!this.#current()) {
      // Another session (sign-out, another principal, a lost scope): nothing
      // of this command is shown or looked up under it.
      this.#waiting?.abort();
      this.#set(undefined);
      return;
    }
    const state = this.#pending.state;
    // Same session and principal: the identity stays; an answer read under
    // the earlier authority (a lookup, a receipt, a refusal) is not shown
    // under the new one, and its resend licence is withdrawn.
    if (state.step === "unknown")
      this.#set({ step: "unknown", command: state.command });
    else if (state.step === "admitted" || state.step === "refused")
      this.#set(undefined);
  }

  /** The pending command of this session, if any. */
  pending(): PendingCommand | undefined {
    return this.#current() ? this.#pending!.state : undefined;
  }

  /** Notified whenever `pending()` may have changed. */
  subscribe(listener: () => void): () => void {
    this.#listeners.add(listener);
    return () => this.#listeners.delete(listener);
  }

  /** Send `command` as this page's pending command and keep its outcome. */
  async send(command: PreparedCommand): Promise<void> {
    const pending = this.pending();
    if (pending?.step === "sending") return; // single flight
    const abort = new AbortController();
    this.#waiting = abort;
    this.#set({ step: "sending", command });
    const session = this.#transport.session();
    const outcome = await this.submit(command, abort.signal);
    if (this.#waiting === abort) this.#waiting = undefined;
    const now = this.pending();
    if (
      session !== this.#transport.session() ||
      now?.step !== "sending" ||
      now.command !== command
    )
      return;
    if (outcome.kind === "admitted")
      this.#set({ step: "admitted", operation: outcome.operation });
    else if (outcome.kind === "outcome_unknown")
      this.#set({ step: "unknown", command });
    else this.#set({ step: "refused", refusal: outcome, command });
  }

  /** Stop this page waiting for the pending send (never cancels the work). */
  stopWaiting(): void {
    this.#waiting?.abort();
  }

  /** Look up the pending command's outcome; the answer is kept only when
   * the authority it was read under is still current. */
  async lookUpPending(): Promise<void> {
    const pending = this.pending();
    if (pending?.step !== "unknown") return;
    const authority = this.#authority;
    const answer = await this.lookup(pending.command);
    const now = this.pending();
    if (
      authority !== this.#authority ||
      now?.step !== "unknown" ||
      now.command !== pending.command
    )
      return;
    this.#set(
      answer.kind === "result"
        ? { step: "unknown", command: pending.command, lookup: answer.result }
        : { step: "unknown", command: pending.command, lookupRefusal: answer },
    );
  }

  /** Set the pending command aside by the user's explicit choice. */
  setAside(): void {
    if (this.pending()?.step !== "sending") this.#set(undefined);
  }

  async #send(
    path: string,
    method: "GET" | "POST",
    accepts: (v: unknown) => boolean,
    body?: string,
    headers: Record<string, string> = {},
    signal?: AbortSignal,
  ): Promise<{ status: number; value: unknown } | Refusal> {
    if (this.#transport.stopped())
      return { kind: "transport", status: 401, code: "signed_out" };
    let response: Response;
    try {
      response = await this.#transport.fetcher(path, {
        method,
        credentials: "same-origin",
        redirect: "error",
        mode: "same-origin",
        cache: "no-store",
        headers: {
          Accept: "application/json, application/problem+json",
          "X-CSRF-Token": this.#transport.token(),
          ...(body === undefined ? {} : { "Content-Type": "application/json" }),
          ...headers,
        },
        body,
        signal,
      });
    } catch {
      return { kind: "transport", status: 0, code: "network" };
    }
    const media = mediaType(response);
    const lifetime = new AbortController();
    let value: unknown;
    try {
      value = await readJSON(
        response,
        () => undefined,
        MAXIMUM,
        lifetime.signal,
      );
    } catch {
      return { kind: "transport", status: 502, code: "unreadable_response" };
    }
    if (response.status === 401) this.#transport.signedOut();
    if (media === commandWire.problem) {
      if (isProblem(value) && value.status === response.status)
        return { kind: "refused", problem: value };
      return { kind: "transport", status: 502, code: "malformed_problem" };
    }
    if (media === "application/json" && accepts(value))
      return { status: response.status, value };
    const code =
      typeof value === "object" && value && "code" in value
        ? String((value as { code: unknown }).code)
        : "unexpected_response";
    return { kind: "transport", status: response.status, code };
  }

  /** The current admission precondition of `target`. */
  async precondition(
    target: CommandTarget,
  ): Promise<
    | { readonly kind: "current"; readonly precondition: CommandPrecondition }
    | Refusal
  > {
    const sent = await this.#send(
      commandWire.routes.e201_precondition_read.path,
      "POST",
      isCommandPrecondition,
      JSON.stringify(target),
    );
    if ("kind" in sent) return sent;
    return {
      kind: "current",
      precondition: sent.value as CommandPrecondition,
    };
  }

  /** Fix one command's key, If-Match, exact body and fingerprint. */
  async prepare(
    operation_id: string,
    path: string,
    precondition: CommandPrecondition,
    context: CommandContext,
    input: CommandJson,
    idempotency_key: string = crypto.randomUUID(),
  ): Promise<PreparedCommand> {
    const body = { context, input } as unknown as CommandJson;
    const fingerprint = await commandFingerprint({
      principal_id: precondition.principal_id,
      tenant_id: precondition.target.tenant_id,
      realm: precondition.target.realm,
      method: "POST",
      operation_id,
      path_parameters: precondition.target.path_parameters,
      if_match: precondition.admission_etag,
      input_body: body,
    });
    return Object.freeze({
      operation_id,
      path,
      target: precondition.target,
      principal_id: precondition.principal_id,
      idempotency_key,
      if_match: precondition.admission_etag,
      body_text: JSON.stringify(body),
      fingerprint,
    });
  }

  /** Send a prepared command; a lost response is `outcome_unknown`. */
  async submit(
    command: PreparedCommand,
    signal?: AbortSignal,
  ): Promise<SubmitOutcome> {
    const sent = await this.#send(
      command.path,
      "POST",
      isOperation,
      command.body_text,
      {
        [commandWire.idempotencyHeader]: command.idempotency_key,
        [commandWire.preconditionHeader]: command.if_match,
      },
      signal,
    );
    if ("kind" in sent) {
      // Once sent, a lost or unreadable answer, a non-Problem server failure
      // or the server's own outcome_unknown leaves the effect undetermined.
      // Transport refusals (4xx before the handler) admitted nothing.
      if (
        (sent.kind === "refused" && sent.problem.code === "outcome_unknown") ||
        (sent.kind === "transport" &&
          (sent.status === 0 ||
            sent.status >= 500 ||
            (sent.status >= 200 && sent.status < 300) ||
            sent.code === "unreadable_response"))
      )
        return { kind: "outcome_unknown", command };
      return sent;
    }
    // A 5xx answer is never an admission, whatever its body says.
    if (sent.status >= 500) return { kind: "outcome_unknown", command };
    if (sent.status !== 202)
      return {
        kind: "transport",
        status: sent.status,
        code: "unexpected_status",
      };
    return { kind: "admitted", operation: sent.value as Operation };
  }

  /** Look up the outcome of exactly `command` (creates no effect). */
  async lookup(command: PreparedCommand): Promise<LookupOutcome> {
    const sent = await this.#send(
      commandWire.routes.e201_ops_2.path,
      "POST",
      isLookupResult,
      JSON.stringify({
        target: command.target,
        idempotency_key: command.idempotency_key,
        request_fingerprint: command.fingerprint,
      }),
    );
    if ("kind" in sent) return sent;
    return { kind: "result", result: sent.value as LookupResult };
  }

  /** Resend exactly `command`, only when `result` permits it now. */
  async retry(
    command: PreparedCommand,
    result: LookupResult,
  ): Promise<SubmitOutcome> {
    if (!retryPermitted(command, result))
      return { kind: "transport", status: 409, code: "retry_not_permitted" };
    return this.submit(command);
  }

  /** The current receipt of one operation. */
  async status(
    operationId: string,
  ): Promise<
    { readonly kind: "receipt"; readonly operation: Operation } | Refusal
  > {
    const path = commandWire.routes.e201_ops_1.path.replace(
      "{id}",
      encodeURIComponent(operationId),
    );
    const sent = await this.#send(path, "GET", isOperation);
    if ("kind" in sent) return sent;
    return { kind: "receipt", operation: sent.value as Operation };
  }

  /** One owner read of a command target (the ARCH-C15/C16 inspections), over
   * the same session, CSRF token and transport; `accepts` is the read's
   * closed wire predicate, so any other shape is a transport refusal. */
  async inspect<T>(
    path: string,
    accepts: (v: unknown) => v is T,
  ): Promise<{ readonly kind: "current"; readonly value: T } | Refusal> {
    const sent = await this.#send(path, "GET", accepts);
    if ("kind" in sent) return sent;
    if (sent.status !== 200)
      return {
        kind: "transport",
        status: sent.status,
        code: "unexpected_status",
      };
    return { kind: "current", value: sent.value as T };
  }
}
