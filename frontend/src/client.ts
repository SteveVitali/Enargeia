import { QueryClient } from "@tanstack/react-query";
import { parseTree, type Node, type ParseError } from "jsonc-parser";
import {
  capabilityRead,
  isProblem,
  isWire_arch_c01_4,
  type Problem,
  type Wire_arch_c01_4,
} from "./wire.generated.ts";

export class ReadError extends Error {
  readonly status: number;
  readonly retryAfter: number;
  readonly problem?: Problem;
  constructor(
    status: number,
    message: string,
    retryAfter = 0,
    problem?: Problem,
  ) {
    super(message);
    this.status = status;
    this.retryAfter = retryAfter;
    this.problem = problem;
  }
}

// A new read on a retired client is locally closed. A poll still observes the
// HTTP refusal that stopped it, until an explicit reset or disposal.
class ReadAfterRefusal extends ReadError {
  readonly report: (receiver: (failure: unknown) => void) => void;
  constructor(report: (receiver: (failure: unknown) => void) => void) {
    super(401, "Sign in again.");
    this.report = report;
  }
}

function scalarString(text: string): boolean {
  return !/[\uD800-\uDFFF]/u.test(text);
}

function integerToken(literal: string): boolean {
  // The JSON parser has already checked number grammar. An integer-valued JS
  // result may still come from a nonintegral token (including underflow to zero).
  const [coefficient = "", exponent = "0"] = literal.toLowerCase().split("e");
  const fractionLength = coefficient.split(".")[1]?.length ?? 0;
  const digits = coefficient.replace(/[-.]/g, "");
  const significant = digits.replace(/0+$/, "");
  return (
    !significant ||
    Number(exponent) >= fractionLength - (digits.length - significant.length)
  );
}

export function strictJSON(text: string): unknown {
  // jsonc-parser exposes duplicate member occurrences that JSON.parse would discard.
  const errors: ParseError[] = [];
  const root = parseTree(text, errors, {
    disallowComments: true,
    allowTrailingComma: false,
  });
  if (!root || errors.length)
    throw new ReadError(502, "Invalid JSON response.");
  const stack: Node[] = [root];
  while (stack.length) {
    const node = stack.pop()!;
    if (node.type === "object") {
      const keys = node.children?.map((p) => p.children?.[0]?.value) ?? [];
      if (new Set(keys).size !== keys.length)
        throw new ReadError(502, "Duplicate JSON member.");
    }
    if (
      (node.type === "number" &&
        (!Number.isFinite(node.value) ||
          (Number.isInteger(node.value) &&
            !integerToken(
              text.slice(node.offset, node.offset + node.length),
            )))) ||
      (node.type === "string" && !scalarString(node.value))
    )
      throw new ReadError(502, "Invalid JSON scalar.");
    if (node.children) for (const child of node.children) stack.push(child);
  }
  return JSON.parse(text) as unknown;
}

export type Maturity = {
  version: string;
  capability_id: string;
  stage: string;
  designed: boolean;
  implemented: boolean | null;
  bound: boolean | null;
  fixture_tested: boolean | null;
  runtime_verified: boolean | null;
  quality_demonstrated: boolean | null;
};
export type Registration = {
  version: string;
  stage: string;
  policy_epoch: string;
  items: {
    capability_id: string;
    ui_route: string;
    operations: {
      operation_id: string;
      handler_owner: string;
      state: "unsupported";
      reason_code: "handler_unavailable";
    }[];
    evidence: Maturity;
  }[];
};
function object(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}
function isMaturity(
  v: unknown,
  cap: unknown,
  stage: unknown,
  version: unknown,
): v is Maturity {
  if (
    !object(v) ||
    Object.keys(v).length !== 9 ||
    v.version !== version ||
    v.capability_id !== cap ||
    v.stage !== stage ||
    typeof v.designed !== "boolean"
  )
    return false;
  return [
    "implemented",
    "bound",
    "fixture_tested",
    "runtime_verified",
    "quality_demonstrated",
  ].every((k) => v[k] === null || typeof v[k] === "boolean");
}
type CatalogBinding = Readonly<Pick<Registration, "stage" | "version">>;

function isRegistration(
  v: unknown,
  binding: CatalogBinding,
): v is Registration {
  return (
    object(v) &&
    Object.keys(v).length === 4 &&
    v.version === binding.version &&
    v.stage === binding.stage &&
    typeof v.policy_epoch === "string" &&
    v.policy_epoch.length >= capabilityRead.policyEpoch.minLength &&
    [...v.policy_epoch].length <= capabilityRead.policyEpoch.maxLength &&
    Array.isArray(v.items) &&
    v.items.every(
      (row: unknown) =>
        object(row) &&
        Object.keys(row).length === 4 &&
        isMaturity(row.evidence, row.capability_id, v.stage, v.version) &&
        typeof row.capability_id === "string" &&
        typeof row.ui_route === "string" &&
        Array.isArray(row.operations) &&
        row.operations.every(
          (op: unknown) =>
            object(op) &&
            Object.keys(op).length === 4 &&
            typeof op.operation_id === "string" &&
            typeof op.handler_owner === "string" &&
            op.state === "unsupported" &&
            op.reason_code === "handler_unavailable",
        ),
    )
  );
}

export function retryDelay(header: string | null, now: number): number {
  if (!header) return 0;
  if (/^\d+$/.test(header))
    return Math.min(Number(header) * 1000, Number.MAX_SAFE_INTEGER);
  const deadline = Date.parse(header);
  return Number.isFinite(deadline) ? Math.max(0, deadline - now) : 0;
}

async function readJSON(
  response: Response,
  current: () => void,
  maximum: number,
  signal: AbortSignal,
): Promise<unknown> {
  const reader = response.body?.getReader();
  if (!reader) throw new ReadError(502, "Missing response body.");
  const decoder = new TextDecoder("utf-8", { fatal: true });
  const parts: string[] = [];
  let bytes = 0;
  const cancel = () => {
    void reader.cancel().catch(() => undefined);
  };
  signal.addEventListener("abort", cancel);
  try {
    current();
    while (true) {
      const chunk = await reader.read();
      current();
      if (chunk.done) break;
      bytes += chunk.value.byteLength;
      if (bytes > maximum)
        throw new ReadError(502, "Read exceeds the workbench response bound.");
      parts.push(decoder.decode(chunk.value, { stream: true }));
    }
    parts.push(decoder.decode());
    return strictJSON(parts.join(""));
  } catch (error) {
    await reader.cancel().catch(() => undefined);
    throw error;
  } finally {
    signal.removeEventListener("abort", cancel);
    reader.releaseLock();
  }
}

function mediaType(response: Response): string | undefined {
  return response.headers
    .get("Content-Type")
    ?.split(";")[0]
    ?.trim()
    .toLowerCase();
}

async function refusal(
  response: Response,
  current: () => void,
  maximum: number,
  scopeLost: boolean,
  signal: AbortSignal,
): Promise<ReadError> {
  const after = retryDelay(response.headers.get("Retry-After"), Date.now());
  if (mediaType(response) === capabilityRead.problem) {
    let body: unknown;
    try {
      body = await readJSON(response, current, maximum, signal);
    } catch (error) {
      current();
      if (!scopeLost) throw error;
    }
    current();
    if (isProblem(body) && body.status === response.status)
      return new ReadError(response.status, body.code, after, body);
  }
  if (mediaType(response) !== capabilityRead.problem)
    void response.body?.cancel().catch(() => undefined);
  return new ReadError(
    scopeLost ? response.status : 502,
    "Read refused.",
    after,
  );
}

export interface ReadObservation {
  observedAt: number;
  status: number;
  retryAfter: number;
}
export class WorkbenchClient {
  private readonly cache = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        refetchOnWindowFocus: false,
        refetchOnReconnect: false,
        staleTime: 0,
        gcTime: 0,
      },
      mutations: { retry: false },
    },
  });
  private readonly observations = new Map<string, Readonly<ReadObservation>>();
  observation(
    operation: "registration" | "arch_c01_4",
  ): Readonly<ReadObservation> | undefined {
    return this.observations.get(operation);
  }
  private version = 0;
  private stopped = false;
  private session = 0;
  private readonly authorityEvents = new EventTarget();
  private readonly reads = new Set<AbortController>();
  private retiringAfterRefusal = false;
  private closedRead?: ReadAfterRefusal;

  onAuthorityChange(clear: () => void): () => void {
    this.authorityEvents.addEventListener("change", clear);
    return () => this.authorityEvents.removeEventListener("change", clear);
  }
  private token: string;
  private scope: string;
  private readonly fetcher: typeof fetch;
  private binding?: CatalogBinding;
  private policyEpoch?: string;
  private readonly registrations = new Map<string, Promise<Registration>>();
  private readonly pages = new Map<string, Promise<Wire_arch_c01_4>>();
  constructor(
    scope: string,
    csrf: string,
    fetcher: typeof fetch = fetch,
    binding?: CatalogBinding,
  ) {
    this.binding = binding && { ...binding };
    this.scope = scope;
    this.token = csrf;
    this.fetcher = fetcher.bind(globalThis);
  }
  reset(scope: string, csrf: string, binding = this.binding): void {
    this.changeSession(scope, csrf, binding);
  }
  private changeSession(
    scope: string,
    csrf: string,
    binding?: CatalogBinding,
    diagnostic?: { lifetime: AbortController; closedRead: ReadAfterRefusal },
  ): void {
    this.binding = binding && { ...binding };
    this.policyEpoch = undefined;
    this.scope = scope;
    this.token = csrf;
    this.stopped = !scope || !csrf;
    const session = ++this.session;
    this.closedRead = diagnostic?.closedRead;
    const prior = this.retiringAfterRefusal;
    this.retiringAfterRefusal = diagnostic !== undefined;
    try {
      this.retireReads(diagnostic?.lifetime);
      if (this.session !== session) return;
      this.authorityEvents.dispatchEvent(new Event("change"));
    } finally {
      this.retiringAfterRefusal = prior;
    }
  }
  private cancelReads(keep?: AbortController): void {
    for (const read of [...this.reads]) {
      if (read !== keep) read.abort();
    }
  }
  private retireReads(keep?: AbortController): number {
    const cache = this.cache.getQueryCache();
    const obsolete = cache.getAll();
    const version = ++this.version;
    this.registrations.clear();
    this.pages.clear();
    this.observations.clear();
    // Aborting a body can synchronously reset the client and start a new query.
    // Retire only the queries that belonged to us before running any callbacks.
    this.cancelReads(keep);
    for (const query of obsolete) cache.remove(query);
    return version;
  }
  private invalidateRegistration(): void {
    const hasDependents =
      this.policyEpoch !== undefined ||
      this.registrations.size > 0 ||
      this.pages.size > 0;
    const session = this.session;
    this.policyEpoch = undefined;
    this.retireReads();
    if (hasDependents && this.session === session)
      this.authorityEvents.dispatchEvent(new Event("change"));
  }
  close(): void {
    if (this.stopped && this.retiringAfterRefusal) return;
    this.dispose();
  }

  dispose(): void {
    if (this.stopped) {
      this.closedRead = undefined;
      this.cancelReads();
    } else this.reset("", "");
  }

  registration(fresh = false): Promise<Registration> {
    if (this.stopped)
      return Promise.reject(
        this.closedRead ?? new ReadError(401, "Sign in again."),
      );
    const binding = this.binding;
    if (
      typeof binding?.stage !== "string" ||
      !binding.stage ||
      typeof binding.version !== "string" ||
      !binding.version
    ) {
      this.invalidateRegistration();
      return Promise.reject(
        new ReadError(503, "Registration binding unavailable."),
      );
    }
    if (fresh) {
      const version = this.retireReads();
      if (version !== this.version)
        return Promise.reject(
          new ReadError(409, "Read superseded. Refresh current access."),
        );
    }
    return this.share(
      this.registrations,
      "/workbench/registration",
      (v): v is Registration => isRegistration(v, binding),
    );
  }

  capabilities(
    params: { limit?: number; cursor?: string; filter_ref?: string } = {},
  ): Promise<Wire_arch_c01_4> {
    const query = new URLSearchParams();
    for (const [name, value] of Object.entries(params)) {
      if (name === "limit") {
        const { minimum, maximum } = capabilityRead.parameters.limit;
        if (
          typeof value !== "number" ||
          !Number.isInteger(value) ||
          value < minimum ||
          value > maximum
        )
          throw new ReadError(400, "Invalid page size.");
      } else if (
        (name !== "cursor" && name !== "filter_ref") ||
        typeof value !== "string" ||
        !scalarString(value) ||
        [...value].length < capabilityRead.parameters[name].minLength ||
        [...value].length > capabilityRead.parameters[name].maxLength
      )
        throw new ReadError(400, "Invalid page parameter.");
      query.set(name, String(value));
    }
    return this.share(
      this.pages,
      capabilityRead.path + (query.size ? "?" + query : ""),
      isWire_arch_c01_4,
    );
  }

  // Share validation and the authority transition as well as the transport response.
  private share<T extends { policy_epoch: string }>(
    pool: Map<string, Promise<T>>,
    path: string,
    accepts: (v: unknown) => v is T,
  ): Promise<T> {
    const pending = pool.get(path);
    if (pending) return pending;
    const version = this.version;
    const read = this.get(path, accepts);
    if (version === this.version) pool.set(path, read);
    const finished = () => {
      if (pool.get(path) === read) pool.delete(path);
    };
    void read.then(finished, finished);
    return read;
  }

  private async get<T extends { policy_epoch: string }>(
    path: string,
    accepts: (v: unknown) => v is T,
  ): Promise<T> {
    if (this.stopped || !this.scope || !this.token)
      throw this.closedRead ?? new ReadError(401, "Sign in again.");
    const lifetime = new AbortController();
    this.reads.add(lifetime);
    try {
      return await this.read(path, accepts, lifetime);
    } finally {
      this.reads.delete(lifetime);
    }
  }

  private async read<T extends { policy_epoch: string }>(
    path: string,
    accepts: (v: unknown) => v is T,
    lifetime: AbortController,
  ): Promise<T> {
    let version = this.version;
    const session = this.session;
    const current = () => {
      if (session !== this.session || this.stopped) {
        if (session + 1 === this.session && this.closedRead)
          throw this.closedRead;
        throw new ReadError(401, "Session or realm changed.");
      }
      if (version !== this.version)
        throw new ReadError(409, "Read superseded. Refresh current access.");
    };
    const registration = path === "/workbench/registration";
    // The local bootstrap has its own bound. E201 §3 limits list responses to 1 MiB.
    const maximum = registration ? 2 * 1024 * 1024 : 1024 * 1024;
    const losesScope = (status: number) =>
      [401, 403, 503].includes(status) || (registration && status === 404);
    let result: { body: T; info: ReadObservation } | { refused: Response };
    try {
      result = await this.cache.fetchQuery({
        queryKey: [version, this.scope, path],
        queryFn: async ({ signal }) => {
          const response = await this.fetcher(path, {
            method: "GET",
            credentials: "same-origin",
            redirect: "error",
            mode: "same-origin",
            cache: "no-store",
            headers: {
              Accept: "application/json, application/problem+json",
              [capabilityRead.csrf]: this.token,
            },
            signal: AbortSignal.any([signal, lifetime.signal]),
          });
          // A transport may finish after its query has been retired. It still owns a body.
          if (lifetime.signal.aborted) {
            void response.body?.cancel().catch(() => undefined);
            current();
            throw new ReadError(401, "Read disposed.");
          }
          current();
          // Leave the query before retiring it, so cancellation cannot erase its Problem.
          if (!response.ok && losesScope(response.status)) {
            const discard = () => {
              if (!response.body?.locked)
                void response.body?.cancel().catch(() => undefined);
            };
            lifetime.signal.addEventListener("abort", discard, { once: true });
            return { refused: response };
          }
          if (!response.ok)
            throw await refusal(
              response,
              current,
              maximum,
              false,
              lifetime.signal,
            );
          if (
            mediaType(response) !== capabilityRead.response ||
            response.status !== 200
          ) {
            void response.body?.cancel().catch(() => undefined);
            throw new ReadError(502, "Unexpected read response.");
          }
          const body = await readJSON(
            response,
            current,
            maximum,
            lifetime.signal,
          );
          current();
          if (!accepts(body))
            throw new ReadError(
              502,
              "Response differs from the registered operation.",
            );
          return {
            body,
            info: {
              observedAt: Date.now(),
              status: response.status,
              retryAfter: retryDelay(
                response.headers.get("Retry-After"),
                Date.now(),
              ),
            },
          };
        },
      });
    } catch (error) {
      current();
      if (error instanceof ReadError && losesScope(error.status)) this.close();
      else if (registration) {
        // A subscriber can replace the session during the synchronous notification.
        version++;
        this.invalidateRegistration();
        current();
      }
      throw error;
    }
    current();
    if ("refused" in result) {
      const sameRefusal = () => {
        if (this.closedRead !== closedRead || lifetime.signal.aborted)
          throw new ReadError(401, "Session or realm changed.");
      };
      // Publish the terminal owner before retiring siblings or notifying listeners.
      // Decode its one body only after those synchronous transitions have finished.
      const body = Promise.resolve().then(() => {
        sameRefusal();
        return refusal(
          result.refused,
          sameRefusal,
          maximum,
          true,
          lifetime.signal,
        );
      });
      const closedRead = new ReadAfterRefusal((report) => {
        void body.then(
          (error) =>
            report(this.closedRead === closedRead ? error : closedRead),
          report,
        );
      });
      this.changeSession("", "", this.binding, { lifetime, closedRead });
      const error = await body;
      sameRefusal();
      throw error;
    }
    if (result.body.policy_epoch !== this.policyEpoch) {
      const previous = this.policyEpoch;
      this.policyEpoch = result.body.policy_epoch;
      version = this.retireReads(lifetime);
      if (
        previous !== undefined &&
        session === this.session &&
        this.policyEpoch === result.body.policy_epoch
      )
        this.authorityEvents.dispatchEvent(new Event("change"));
      current();
    }
    this.observations.set(
      registration ? "registration" : "arch_c01_4",
      Object.freeze(result.info),
    );
    return result.body;
  }
}

export interface Observation {
  state: string;
  terminal: boolean;
  retryAfter: number;
}
export function pollDelay(
  hidden: boolean,
  unchangedMs: number,
  retryAfter: number,
): number {
  return Math.max(
    hidden ? 30000 : unchangedMs >= 60000 ? 10000 : 2000,
    retryAfter,
  );
}

export function poll<T extends Observation>(
  read: (fresh: boolean) => Promise<T>,
  observe: (value: T, observedAt: number) => void,
  unavailable: (failure: unknown) => void,
  visibility: Pick<
    Document,
    "hidden" | "addEventListener" | "removeEventListener"
  >,
  now = Date.now,
): () => void {
  let active = true,
    generation = 0,
    fresh = false,
    previous = "",
    since = now(),
    serverDeadline = 0,
    lastRead = now();
  let timer: ReturnType<typeof setTimeout> | undefined;
  const stop = () => {
    active = false;
    generation++;
    clearTimeout(timer);
    visibility.removeEventListener("visibilitychange", visibilityChanged);
  };
  const schedule = (deadline: number) => {
    clearTimeout(timer);
    // Native browsers clamp long timers to a signed 32-bit range. Recheck the deadline
    // after each bounded wait so a large Retry-After cannot turn into an immediate retry.
    const remaining = Math.max(0, deadline - now());
    timer = setTimeout(
      () => {
        if (now() < deadline) schedule(deadline);
        else refresh();
      },
      Math.min(remaining, 2147483647),
    );
  };
  const visibilityChanged = () => {
    if (!active) return;
    if (!visibility.hidden) {
      generation++;
      fresh = true;
      if (now() >= serverDeadline) refresh();
      else schedule(serverDeadline);
    } else {
      schedule(Math.max(lastRead + 30000, serverDeadline));
    }
  };
  const refresh = () => {
    if (!active) return;
    clearTimeout(timer);
    const invocation = ++generation;
    const current = () => active && invocation === generation;
    const currentRead = read(fresh);
    fresh = false;
    const failed = (error: unknown) => {
      if (!current()) return;
      lastRead = now();
      unavailable(error);
      if (!current()) return;
      if (
        error instanceof ReadError &&
        [401, 403, 404, 503].includes(error.status)
      ) {
        stop();
        return;
      }
      const after = error instanceof ReadError ? error.retryAfter : 0;
      serverDeadline = lastRead + after;
      schedule(
        lastRead + pollDelay(visibility.hidden, lastRead - since, after),
      );
    };
    void currentRead.then(
      (value) => {
        if (!current()) return;
        lastRead = now();
        if (value.state !== previous) {
          previous = value.state;
          since = lastRead;
        }
        observe(value, lastRead);
        if (!current()) return;
        if (value.terminal) {
          stop();
          return;
        }
        serverDeadline = lastRead + value.retryAfter;
        schedule(
          lastRead +
            pollDelay(visibility.hidden, lastRead - since, value.retryAfter),
        );
      },
      (error: unknown) => {
        if (error instanceof ReadAfterRefusal) error.report(failed);
        else failed(error);
      },
    );
  };
  visibility.addEventListener("visibilitychange", visibilityChanged);
  refresh();
  return stop;
}
