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
  readonly #problem?: Problem;
  // Coalesced direct callers share one promise. Its typed arrays belong to
  // the caller inspecting them, never to another observer of that promise.
  get problem(): Problem | undefined {
    return this.#problem && structuredClone(this.#problem);
  }
  constructor(
    status: number,
    message: string,
    retryAfter = 0,
    problem?: Problem,
  ) {
    super(message);
    this.status = status;
    this.retryAfter = retryAfter;
    this.#problem = problem;
  }
}

type Ownership = () => "current" | "replaced" | "closed";
type ReadDelivery = {
  client: WorkbenchClient;
  owner: Ownership;
  currentRefusal: () => ReadDelivery | undefined;
  backoffScope: () => number;
  version: number;
  observers: number;
  retryAfter?: number;
  retiredVersion?: number;
  failure?: { reason: unknown; snapshot: unknown };
  superseded?: boolean;
  diagnostic?: Promise<ReadError>;
};
type SharedRead<T> = { promise: Promise<T>; delivery: ReadDelivery };

// Keep a visible read shareable through asynchronous source composition. A
// later physical read invalidates it via the normal per-path ownership check.
class ReadPool<T> extends Map<string, SharedRead<T>> {
  private visible = new WeakMap<Refresh, Map<string, SharedRead<T>>>();
  override clear() {
    super.clear();
    this.visible = new WeakMap();
  }
  inRefresh(batch: Refresh) {
    let reads = this.visible.get(batch);
    if (!reads) {
      reads = new Map();
      this.visible.set(batch, reads);
    }
    return reads;
  }
}

// The request follows the caller through awaits, including before starting a GET.
// Only the client binds a request. Projected values and thrown values carry no authority.
export interface PollRequest {
  readonly fresh: boolean;
}
type Invocation = {
  owners: Set<ReadDelivery>;
  lifetime: AbortController;
  refreshed?: Refresh;
};
const invocations = new WeakMap<PollRequest, Invocation>();

type Visibility = Pick<
  Document,
  "hidden" | "addEventListener" | "removeEventListener"
>;
class Refresh extends WeakSet<WorkbenchClient> {
  private deadlines = new Map<number, Refresh>();
  at(deadline: number) {
    let batch = this.deadlines.get(deadline);
    if (!batch) this.deadlines.set(deadline, (batch = new Refresh()));
    return batch;
  }
}
type VisibilityListener = (refresh: Refresh) => void;
type VisibilityGroup = {
  listeners: Set<VisibilityListener>;
  changed: () => void;
};
const visibilityGroups = new WeakMap<Visibility, VisibilityGroup>();

// One dispatch is one refresh, even when the same Event object is dispatched
// twice. Deferred reads retain the refresh they received from their document.
function subscribeVisibility(
  visibility: Visibility,
  listener: VisibilityListener,
) {
  let group = visibilityGroups.get(visibility);
  if (!group) {
    const listeners = new Set<VisibilityListener>();
    let latest: Refresh;
    const changed = () => {
      const refresh = (latest = new Refresh());
      for (const subscriber of [...listeners]) {
        if (latest !== refresh) break;
        if (listeners.has(subscriber)) subscriber(refresh);
      }
    };
    group = { listeners, changed };
    visibilityGroups.set(visibility, group);
    visibility.addEventListener("visibilitychange", changed);
  }
  const { listeners, changed } = group;
  listeners.add(listener);
  return () => {
    if (listeners.delete(listener) && !listeners.size) {
      visibility.removeEventListener("visibilitychange", changed);
      visibilityGroups.delete(visibility);
    }
  };
}

function copyFailure(error: unknown): unknown {
  if (error instanceof ReadError)
    return new ReadError(
      error.status,
      error.message,
      error.retryAfter,
      error.problem,
    );
  if (
    error === null ||
    (typeof error !== "object" && typeof error !== "function")
  )
    return error;
  try {
    return structuredClone(error);
  } catch {
    return new Error(error instanceof Error ? error.message : "Read failed.");
  }
}

function superseded(): ReadError {
  return new ReadError(409, "Read superseded. Refresh current access.");
}

type Immutable<T> = { readonly [K in keyof T]: Immutable<T[K]> };
function freezePage(page: object): void {
  for (const child of Object.values(page)) {
    if (child !== null && typeof child === "object") freezePage(child);
  }
  Object.freeze(page);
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
export type Registration = Immutable<{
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
}>;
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
type ReadOperation = "registration" | "arch_c01_4";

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
  observation(operation: ReadOperation): Readonly<ReadObservation> | undefined {
    return this.observations.get(operation);
  }
  private version = 0;
  private readonly backoffVersions = { registration: 0, arch_c01_4: 0 };
  // Invalidating displayed data cannot by itself revoke a server's retry
  // instruction. Remember the last validated epoch only for scheduling.
  private backoffEpoch?: string;
  private stopped = false;
  private session = 0;
  private readonly authorityEvents = new EventTarget();
  private readonly reads = new Set<AbortController>();
  private retiringAfterRefusal = false;
  private closedRead?: { error: ReadError; delivery: ReadDelivery };
  private readonly requestStarts = new EventTarget();

  onAuthorityChange(clear: () => void): () => void {
    this.authorityEvents.addEventListener("change", clear);
    return () => this.authorityEvents.removeEventListener("change", clear);
  }
  private token: string;
  private scope: string;
  private readonly fetcher: typeof fetch;
  private binding?: CatalogBinding;
  private policyEpoch?: string;
  private readonly registrations = new ReadPool<Registration>();
  private readonly pages = new ReadPool<Immutable<Wire_arch_c01_4>>();
  /** Injected transports should reject with native fetch Errors for stable
   * shared diagnostics. Treat other shared rejection values as read-only. */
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
    diagnostic?: {
      lifetime: AbortController;
      closedRead: NonNullable<WorkbenchClient["closedRead"]>;
    },
  ): void {
    this.binding = binding && { ...binding };
    this.policyEpoch = undefined;
    this.replaceBackoffEpoch(undefined);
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
  private replaceBackoffEpoch(epoch: string | undefined): void {
    this.backoffEpoch = epoch;
    this.backoffVersions.registration++;
    this.backoffVersions.arch_c01_4++;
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
    const version = this.retireReads();
    if (hasDependents && this.session === session && this.version === version)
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

  private delivery(operation: ReadOperation): ReadDelivery {
    const session = this.session;
    const delivery: ReadDelivery = {
      client: this,
      backoffScope: () => this.backoffVersions[operation],
      version: this.version,
      observers: 0,
      owner: () =>
        this.ownership(session, delivery.version, delivery.superseded),
      currentRefusal: () => {
        const winner = this.closedRead?.delivery;
        return winner &&
          session + 1 === this.session &&
          delivery.version === winner.retiredVersion
          ? winner
          : undefined;
      },
    };
    return delivery;
  }

  private bind(
    request: PollRequest | undefined,
    delivery: ReadDelivery,
    path?: string,
  ): void {
    if (!request) return;
    const invocation = invocations.get(request);
    if (!invocation || invocation.lifetime.signal.aborted) throw superseded();
    if (invocation.owners.has(delivery)) return;
    invocation.owners.add(delivery);
    delivery.observers++;
    if (path) {
      // A subsequent physical GET of this resource also supersedes a projection
      // when its policy epoch stays equal. Keep listeners only while observing.
      this.requestStarts.addEventListener(
        path,
        () => {
          delivery.superseded = true;
        },
        { once: true, signal: invocation.lifetime.signal },
      );
    }
  }

  private stoppedRead(delivery: ReadDelivery): ReadError {
    if (this.closedRead) {
      const retired = this.closedRead.delivery;
      delivery.owner = retired.owner;
      delivery.version = retired.version;
      delivery.retiredVersion = retired.retiredVersion;
      delivery.diagnostic = retired.diagnostic;
      return this.closedRead.error;
    }
    return new ReadError(401, "Sign in again.");
  }

  registration(refresh: boolean | PollRequest = false): Promise<Registration> {
    const request = typeof refresh === "boolean" ? undefined : refresh;
    const fresh = typeof refresh === "boolean" ? refresh : refresh.fresh;
    const delivery = this.delivery("registration");
    if (request && invocations.get(request)?.lifetime.signal.aborted !== false)
      return Promise.reject(superseded());
    if (this.stopped) {
      this.bind(request, delivery);
      return Promise.reject(this.stoppedRead(delivery));
    }
    const binding = this.binding;
    if (
      typeof binding?.stage !== "string" ||
      !binding.stage ||
      typeof binding.version !== "string" ||
      !binding.version
    ) {
      this.bind(request, delivery);
      const reason = new ReadError(503, "Registration binding unavailable.");
      delivery.failure = { reason, snapshot: reason };
      delivery.retiredVersion = delivery.version;
      delivery.version++;
      this.invalidateRegistration();
      return Promise.reject(reason);
    }
    if (refresh === true) this.backoffVersions.registration++;
    return this.share(
      this.registrations,
      "/workbench/registration",
      (v): v is Registration => isRegistration(v, binding),
      delivery,
      request,
      fresh,
    );
  }

  capabilities(
    params: { limit?: number; cursor?: string; filter_ref?: string } = {},
    request?: PollRequest,
  ): Promise<Immutable<Wire_arch_c01_4>> {
    const delivery = this.delivery("arch_c01_4");
    if (request && invocations.get(request)?.lifetime.signal.aborted !== false)
      return Promise.reject(superseded());
    const query = new URLSearchParams();
    for (const [name, value] of Object.entries(params)) {
      if (name === "limit") {
        const { minimum, maximum } = capabilityRead.parameters.limit;
        if (
          typeof value !== "number" ||
          !Number.isInteger(value) ||
          value < minimum ||
          value > maximum
        ) {
          this.bind(request, delivery);
          throw new ReadError(400, "Invalid page size.");
        }
      } else if (
        (name !== "cursor" && name !== "filter_ref") ||
        typeof value !== "string" ||
        !scalarString(value) ||
        [...value].length < capabilityRead.parameters[name].minLength ||
        [...value].length > capabilityRead.parameters[name].maxLength
      ) {
        this.bind(request, delivery);
        throw new ReadError(400, "Invalid page parameter.");
      }
      query.set(name, String(value));
    }
    return this.share(
      this.pages,
      capabilityRead.path + (query.size ? "?" + query : ""),
      isWire_arch_c01_4,
      delivery,
      request,
    );
  }

  // Share validation and the authority transition as well as the transport response.
  private share<T extends { policy_epoch: string }>(
    pool: ReadPool<T>,
    path: string,
    accepts: (v: unknown) => v is T,
    delivery: ReadDelivery,
    request?: PollRequest,
    fresh = request?.fresh ?? false,
  ): Promise<T> {
    if (this.stopped || !this.scope || !this.token) {
      this.bind(request, delivery);
      return Promise.reject(this.stoppedRead(delivery));
    }
    const invocation = request && invocations.get(request);
    // One visibility refresh retires the prior generation once per client. A
    // second resource contributing to this projection shares the new generation.
    if (fresh && !invocation?.refreshed?.has(this)) {
      invocation?.refreshed?.add(this);
      delivery.version = this.retireReads();
      if (delivery.version !== this.version) {
        this.bind(request, delivery);
        return Promise.reject(superseded());
      }
    }
    const batch = invocation?.refreshed;
    const visibleReads = batch && pool.inRefresh(batch);
    const earlier = visibleReads?.get(path);
    // With no observers there was no listener to witness an intervening GET.
    const pending =
      pool.get(path) ??
      (earlier &&
      earlier.delivery.observers &&
      earlier.delivery.owner() === "current"
        ? earlier
        : undefined);
    if (pending) {
      visibleReads?.set(path, pending);
      this.bind(request, pending.delivery, path);
      return pending.promise;
    }
    this.requestStarts.dispatchEvent(new Event(path));
    this.bind(request, delivery, path);
    const version = this.version;
    const read = this.get(path, accepts, delivery);
    const shared = { promise: read, delivery };
    if (version === this.version) {
      pool.set(path, shared);
      visibleReads?.set(path, shared);
    }
    const finished = () => {
      if (pool.get(path)?.promise === read) pool.delete(path);
      // The response may have established the epoch or invalidated registration,
      // clearing the old generation's maps. Only its own current result survives.
      if (batch && delivery.observers && delivery.owner() === "current")
        pool.inRefresh(batch).set(path, shared);
    };
    void read.then(finished, finished);
    return read;
  }

  private async get<T extends { policy_epoch: string }>(
    path: string,
    accepts: (v: unknown) => v is T,
    delivery: ReadDelivery,
  ): Promise<T> {
    const lifetime = new AbortController();
    this.reads.add(lifetime);
    try {
      return await this.read(path, accepts, lifetime, delivery);
    } catch (error) {
      if (error instanceof ReadError) Object.freeze(error);
      throw error;
    } finally {
      this.reads.delete(lifetime);
    }
  }

  private ownership(
    session: number,
    version: number,
    superseded = false,
  ): ReturnType<Ownership> {
    if (
      !superseded &&
      !this.stopped &&
      session === this.session &&
      version === this.version
    )
      return "current";
    return this.stopped ? "closed" : "replaced";
  }

  private async read<T extends { policy_epoch: string }>(
    path: string,
    accepts: (v: unknown) => v is T,
    lifetime: AbortController,
    delivery: ReadDelivery,
  ): Promise<T> {
    const session = this.session;
    const current = () => {
      if (session !== this.session || this.stopped) {
        if (session + 1 === this.session && this.closedRead)
          throw this.stoppedRead(delivery);
        throw new ReadError(401, "Session or realm changed.");
      }
      if (delivery.version !== this.version) throw superseded();
    };
    const registration = path === "/workbench/registration";
    // The local bootstrap has its own bound. E201 §3 limits list responses to 1 MiB.
    const maximum = registration ? 2 * 1024 * 1024 : 1024 * 1024;
    const losesScope = (status: number) =>
      [401, 403, 503].includes(status) || (registration && status === 404);
    let result: { body: T; info: ReadObservation } | { refused: Response };
    try {
      result = await this.cache.fetchQuery({
        queryKey: [delivery.version, this.scope, path],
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
      // A native shared promise also shares its rejection. Keep the transport's
      // own Error independent and expose a stable failure to direct readers.
      const snapshot = error instanceof ReadError ? error : copyFailure(error);
      const reason = error instanceof ReadError ? error : copyFailure(snapshot);
      if (reason instanceof Error && snapshot instanceof Error) {
        if (Object.hasOwn(snapshot, "cause"))
          Object.defineProperty(reason, "cause", {
            get: () => copyFailure(snapshot.cause),
          });
        Object.freeze(reason);
      }
      delivery.failure = { reason, snapshot };
      current();
      if (error instanceof ReadError && losesScope(error.status)) this.close();
      else if (registration) {
        // A subscriber can replace the session during the synchronous notification.
        delivery.retiredVersion = delivery.version;
        delivery.version++;
        this.invalidateRegistration();
        current();
      }
      throw reason;
    }
    current();
    if ("refused" in result) {
      const error = Object.freeze(new ReadError(401, "Sign in again."));
      const closedRead = { error, delivery };
      delivery.retiredVersion = delivery.version;
      delivery.owner = () =>
        this.closedRead === closedRead && !lifetime.signal.aborted
          ? "current"
          : this.ownership(session, delivery.version);
      const sameRefusal = () => {
        if (delivery.owner() !== "current")
          throw new ReadError(401, "Session or realm changed.");
      };
      // Bind one diagnostic to the retirement before cancellation calls subscribers.
      delivery.diagnostic = Promise.resolve().then(() => {
        sameRefusal();
        return refusal(
          result.refused,
          sameRefusal,
          maximum,
          true,
          lifetime.signal,
        );
      });
      this.changeSession("", "", this.binding, { lifetime, closedRead });
      const cause = await delivery.diagnostic;
      sameRefusal();
      throw cause;
    }
    if (result.body.policy_epoch !== this.policyEpoch) {
      const previous = this.policyEpoch;
      this.policyEpoch = result.body.policy_epoch;
      if (this.backoffEpoch === undefined) this.backoffEpoch = this.policyEpoch;
      else if (this.backoffEpoch !== this.policyEpoch)
        this.replaceBackoffEpoch(this.policyEpoch);
      delivery.version = this.retireReads(lifetime);
      if (
        previous !== undefined &&
        delivery.version === this.version &&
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
    delivery.retryAfter = result.info.retryAfter;
    freezePage(result.body);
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

/** Pass the request to each contributing client read. Standalone producers
 * receive a freshness flag. The producer owns T, including class instances.
 * Return fresh mutable state for each observer, or share a read-only value.
 * observe receives that value directly after poll takes its scheduling snapshot. */
export function poll<T extends Observation, Page extends object = object>(
  read:
    | ((request: PollRequest) => Promise<T>)
    | {
        source: (request: PollRequest) => Promise<Page>;
        project: (page: Page) => T | Promise<T>;
      }
    | { standalone: (fresh: boolean) => Promise<T> },
  observe: (value: T, observedAt: number) => void,
  unavailable: (failure: unknown) => void,
  visibility: Visibility,
  now = Date.now,
): () => void {
  let active = true;
  let invocation: Invocation | undefined;
  let previous = "",
    since = now(),
    lastRead = since,
    serverDeadline = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let presenting = false;
  let deadlineOwners: { current: () => boolean; until: number }[] = [];
  let visibleDuringDelivery: Refresh | undefined;
  const standalone = typeof read !== "function" && "standalone" in read;

  const retireInvocation = () => {
    invocation?.lifetime.abort();
    for (const owner of invocation?.owners ?? []) owner.observers--;
    invocation?.owners.clear();
    if (invocation) {
      invocation.refreshed = undefined;
    }
    invocation = undefined;
  };
  const stop = () => {
    active = false;
    retireInvocation();
    visibleDuringDelivery = freshAtDeadline = undefined;
    deadlineOwners = [];
    clearTimeout(timer);
    unsubscribe();
  };
  const schedule = (deadline: number) => {
    clearTimeout(timer);
    const remaining = Math.max(0, deadline - now());
    timer = setTimeout(
      () => {
        if (now() < deadline) schedule(deadline);
        else refresh();
      },
      Math.min(remaining, 2147483647),
    );
  };

  function ownership(
    run: Invocation,
    reporting?: ReadDelivery,
  ): ReturnType<Ownership> | "unbound" {
    if (standalone) return "current";
    if (!run.owners.size) return "unbound";
    let state = reporting?.owner() ?? "current";
    if (state === "closed") return state;
    for (const delivery of run.owners) {
      // Only the error that caused a retirement can report on that generation.
      // Success still requires every contributing read to be current.
      if (
        reporting &&
        delivery !== reporting &&
        delivery.client === reporting.client &&
        delivery.version === reporting.retiredVersion
      )
        continue;
      const owner = delivery.owner();
      if (owner === "closed") return owner;
      if (owner === "replaced") state = owner;
    }
    return state;
  }

  function currentDeadline() {
    let survivingDeadline = 0;
    let allCurrent = true;
    for (const owner of deadlineOwners) {
      if (owner.current())
        survivingDeadline = Math.max(survivingDeadline, owner.until);
      else allCurrent = false;
    }
    // A composite projection can be replaced while a contributing HTTP
    // response still requires this poll to wait before requesting it again.
    return allCurrent ? serverDeadline : survivingDeadline;
  }

  function visibilityChanged(batch: Refresh) {
    if (!active) return;
    if (presenting) {
      if (!visibility.hidden) visibleDuringDelivery = batch;
      return;
    }
    const deadline = currentDeadline();
    if (visibility.hidden) schedule(Math.max(lastRead + 30000, deadline));
    else if (now() >= deadline) refresh(batch);
    else {
      // The eventual timer read must retain the fresh-visibility intent.
      freshAtDeadline = batch.at(deadline);
      schedule(deadline);
    }
  }

  let freshAtDeadline: Refresh | undefined;
  function refresh(batch = freshAtDeadline) {
    if (!active) return;
    clearTimeout(timer);
    retireInvocation();
    const run: Invocation = {
      owners: new Set(),
      refreshed: batch,
      lifetime: new AbortController(),
    };
    invocation = run;
    const current = () => active && invocation === run;
    const request = Object.freeze({ fresh: batch !== undefined });
    freshAtDeadline = undefined;
    invocations.set(request, run);

    const present = (
      terminal: boolean,
      after: number,
      callback: () => void,
      reporting?: ReadDelivery,
    ) => {
      // Capture the producer's scheduling decision before entering application code.
      serverDeadline = lastRead + after;
      deadlineOwners =
        after > 0
          ? (reporting ? [reporting] : [...run.owners]).map(
              ({ backoffScope, retryAfter }) => {
                const scope = backoffScope();
                return {
                  current: () => backoffScope() === scope,
                  until: lastRead + Math.min(after, retryAfter ?? 0),
                };
              },
            )
          : [];
      presenting = true;
      visibleDuringDelivery = undefined;
      try {
        callback();
      } finally {
        presenting = false;
        if (current()) {
          const state = ownership(run, reporting);
          if (
            state === "unbound" ||
            state === "closed" ||
            (state === "current" && terminal)
          )
            stop();
          else {
            if (state === "replaced") {
              previous = "";
              since = lastRead;
            }
            if (visibleDuringDelivery && !visibility.hidden)
              visibilityChanged(visibleDuringDelivery);
            else
              schedule(
                Math.max(
                  currentDeadline(),
                  lastRead + pollDelay(visibility.hidden, lastRead - since, 0),
                ),
              );
          }
        }
      }
    };
    const failed = (
      failure: unknown,
      replacedStatus = 409,
      reporting?: ReadDelivery,
    ) => {
      if (!current()) return;
      let error = failure;
      if (
        ownership(run, reporting) === "current" &&
        (failure instanceof ReadError || reporting?.failure)
      ) {
        try {
          error = copyFailure(
            reporting?.failure ? reporting.failure.snapshot : failure,
          );
        } catch (snapshotError) {
          error = snapshotError;
        }
      }
      const observedAt = now();
      if (!current()) return;
      const state = ownership(run, reporting);
      if (state === "unbound")
        error = new ReadError(
          502,
          "Poll source did not bind a workbench read.",
        );
      else if (state !== "current")
        error = new ReadError(
          state === "closed" ? 401 : replacedStatus,
          "Session or realm changed.",
        );
      lastRead = observedAt;
      present(
        error instanceof ReadError &&
          [401, 403, 404, 503].includes(error.status),
        error instanceof ReadError ? error.retryAfter : 0,
        () => unavailable(error),
        reporting,
      );
    };
    const diagnostic = () => {
      for (const owner of run.owners) {
        const refused =
          owner.currentRefusal() ?? (owner.diagnostic ? owner : undefined);
        if (refused) return refused;
      }
      return undefined;
    };
    const rejected = (error: unknown) => {
      if (!current()) return;
      // A scope-losing response and all reads retired by it share one bounded
      // decode. Its rejection identifies a cancelled pending body.
      const reporting = diagnostic();
      if (reporting?.diagnostic) {
        void reporting.diagnostic.then(
          (cause) => failed(cause, 409, reporting),
          (cause) => failed(cause, 401, reporting),
        );
      } else {
        const origin = [...run.owners].find(
          (owner) => owner.failure && Object.is(owner.failure.reason, error),
        );
        failed(error, 409, origin);
      }
    };
    let result: Promise<T>;
    try {
      if (typeof read === "function") result = read(request);
      else if ("standalone" in read) result = read.standalone(request.fresh);
      else
        result = read.source(request).then((page) => {
          if (!current() || ownership(run) !== "current" || diagnostic())
            throw superseded();
          return read.project(page);
        });
    } catch (error) {
      result = Promise.reject(error);
    }
    void result.then((value) => {
      if (!current()) return;
      if (diagnostic() || ownership(run) !== "current") {
        rejected(undefined);
        return;
      }
      // Projection properties may themselves be accessors. Take a scheduling
      // snapshot, then check ownership at the actual presentation boundary.
      let state: string, terminal: boolean, retryAfter: number;
      try {
        ({ state, terminal, retryAfter } = value);
      } catch (error) {
        rejected(error);
        return;
      }
      const observedAt = now();
      if (!current()) return;
      if (ownership(run) !== "current" || diagnostic()) {
        rejected(undefined);
        return;
      }
      lastRead = observedAt;
      if (state !== previous) {
        previous = state;
        since = observedAt;
      }
      present(terminal, retryAfter, () => observe(value, observedAt));
    }, rejected);
  }
  const unsubscribe = subscribeVisibility(visibility, visibilityChanged);
  refresh();
  return stop;
}
