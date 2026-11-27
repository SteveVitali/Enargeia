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
}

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
  constructor(transport: CommandTransport) {
    this.#transport = transport;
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
}
