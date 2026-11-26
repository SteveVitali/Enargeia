import { QueryClient } from "@tanstack/react-query";
import { parseTree, type Node, type ParseError } from "jsonc-parser";
import {
  capabilityRead,
  isProblem,
  isWire_arch_c01_4,
  type Problem,
  type Wire_arch_c01_4,
} from "./wire.generated.ts";

type TransportRefusal = "fetch_metadata_required" | "csrf_rejected";

export class ReadError extends Error {
  readonly status: number;
  readonly retryAfter: number;
  readonly transportCode?: TransportRefusal;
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
    transportCode?: TransportRefusal,
  ) {
    super(message);
    this.status = status;
    this.retryAfter = retryAfter;
    this.transportCode = transportCode;
    this.#problem = problem;
  }
}

type Ownership = () => "current" | "replaced" | "closed";
type ReadDelivery = {
  client: WorkbenchClient;
  owner: Ownership;
  currentRefusal: () => ReadDelivery | undefined;
  timing: RetrySchedule;
  resource?: string;
  joinable?: (batch: Refresh) => boolean;
  version: number;
  observers: number;
  release?: () => void;
  retryAfter?: number;
  retiredVersion?: number;
  failure?: { reason: unknown; snapshot: unknown };
  superseded?: "ordinary" | "refresh";
  diagnostic?: Promise<ReadError>;
};
type SharedRead<T> = {
  promise: Promise<T>;
  delivery: ReadDelivery;
  startedAfter: number;
  pollEligibleAt: number;
  visible: boolean;
  retire: () => void;
};

// Only timing survives ordinary cache invalidation. Keys identify physical
// resources (including query parameters), never pages, Problems or credentials.
class RetrySchedule extends EventTarget {
  private readonly deadlines = new Map<string, number>();
  generation = 0;

  deadline(resource: string): number {
    return this.deadlines.get(resource) ?? 0;
  }

  remaining(resource: string): number {
    return Math.max(0, this.deadline(resource) - Date.now());
  }

  record(resource: string, receivedAt: number, delay: number): void {
    if (!delay) return;
    for (const [key, until] of this.deadlines)
      if (until <= receivedAt) this.deadlines.delete(key);
    const until = receivedAt + delay;
    if (until > (this.deadlines.get(resource) ?? 0)) {
      this.deadlines.set(resource, until);
      this.dispatchEvent(new Event("change"));
    }
  }

  reset(): void {
    this.generation++;
    this.deadlines.clear();
    this.dispatchEvent(new Event("change"));
  }

  // Wake to re-evaluate the path on expiry, replacement or poll teardown.
  wait(remainingDelay: () => number, signal: AbortSignal): Promise<void> {
    return new Promise((resolve) => {
      let timer: ReturnType<typeof setTimeout>;
      const wake = () => {
        clearTimeout(timer);
        this.removeEventListener("change", check);
        signal.removeEventListener("abort", wake);
        resolve();
      };
      const check = () => {
        clearTimeout(timer);
        const remaining = remainingDelay();
        if (remaining <= 0) wake();
        else timer = setTimeout(check, Math.min(remaining, 2147483647));
      };
      this.addEventListener("change", check);
      signal.addEventListener("abort", wake);
      check();
    });
  }
}

// Keep a visible read shareable through asynchronous source composition. A
// later physical read invalidates it via the normal per-resource ownership check.
class ReadPool<T> extends Map<string, SharedRead<T>> {
  readonly timing = new RetrySchedule();
  private readonly observed = new Map<string, SharedRead<T>>();
  override clear() {
    super.clear();
    this.observed.clear();
  }

  available(resource: string, refresh?: Refresh) {
    const read = this.get(resource) ?? (refresh && this.observed.get(resource));
    if (
      read &&
      (!refresh || read.startedAfter >= refresh) &&
      read.delivery.owner() === "current"
    )
      return read;
    return undefined;
  }

  canJoinDuringBackoff(resource: string, refresh?: Refresh): boolean {
    // A direct GET may start early. After its original deadline, peers can
    // share this delivery even when the response sets a new wait for another GET.
    const read = this.available(resource, refresh);
    return !!read && Date.now() >= read.pollEligibleAt;
  }

  override set(resource: string, read: SharedRead<T>): this {
    super.set(resource, read);
    this.timing.dispatchEvent(new Event("change"));
    return this;
  }

  hold(resource: string, read: SharedRead<T>) {
    this.observed.set(resource, read);
    read.delivery.release = () => {
      if (this.observed.get(resource) === read) this.observed.delete(resource);
    };
    this.timing.dispatchEvent(new Event("change"));
  }
}

// The request follows the caller through awaits, including before starting a GET.
// Only the client binds a request. Projected values and thrown values carry no authority.
export interface PollRequest {
  readonly fresh: boolean;
}
type Invocation = {
  owners: Set<ReadDelivery>;
  waiting: number;
  lifetime: AbortController;
  refreshed?: Refresh;
  reschedule: () => void;
};
const invocations = new WeakMap<PollRequest, Invocation>();

type Visibility = Pick<
  Document,
  "hidden" | "addEventListener" | "removeEventListener"
>;
// Dispatch order, independent of wall-clock deadlines or the number of documents.
let visibilitySequence = 0;
type Refresh = number;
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
      const refresh = (latest = ++visibilitySequence);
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
      error.transportCode,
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
  const decode = (chunk?: Uint8Array) => {
    try {
      return decoder.decode(chunk, { stream: chunk !== undefined });
    } catch (error) {
      if (error instanceof TypeError)
        throw new ReadError(502, "Invalid UTF-8 response.");
      throw error;
    }
  };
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
      parts.push(decode(chunk.value));
    }
    parts.push(decode());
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
  validated?: (
    receivedAt: number,
    wait: number,
    diagnosticWait: number,
  ) => void,
): Promise<ReadError> {
  const header = response.headers.get("Retry-After");
  const after = retryDelay(header, Date.now());
  const media = mediaType(response);
  // FUND03 rejects a browser request before the operation can return its E201 Problem.
  const transport = response.status === 403 && media === "application/json";
  if (media === capabilityRead.problem || transport) {
    let body: unknown;
    try {
      body = await readJSON(response, current, maximum, signal);
    } catch (error) {
      current();
      if (!scopeLost) throw error;
    }
    current();
    if (
      transport &&
      object(body) &&
      Object.keys(body).length === 1 &&
      (body.code === "fetch_metadata_required" || body.code === "csrf_rejected")
    )
      return new ReadError(
        response.status,
        "Read refused.",
        after,
        undefined,
        body.code,
      );
    if (
      media === capabilityRead.problem &&
      isProblem(body) &&
      body.status === response.status
    ) {
      const at = Date.now();
      validated?.(at, retryDelay(header, at), after);
      return new ReadError(response.status, body.code, after, body);
    }
  } else void response.body?.cancel().catch(() => undefined);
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
    this.registrations.timing.reset();
    this.pages.timing.reset();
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

  private delivery(timing: RetrySchedule): ReadDelivery {
    const session = this.session;
    const delivery: ReadDelivery = {
      client: this,
      timing,
      version: this.version,
      observers: 0,
      owner: () =>
        this.ownership(
          session,
          delivery.version,
          delivery.superseded !== undefined,
        ),
      currentRefusal: () => {
        const winner = this.closedRead?.delivery;
        return winner &&
          delivery.superseded !== "refresh" &&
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
    resource?: string,
  ): void {
    if (!request) return;
    const invocation = invocations.get(request);
    if (!invocation || invocation.lifetime.signal.aborted) throw superseded();
    if (invocation.owners.has(delivery)) return;
    invocation.owners.add(delivery);
    delivery.observers++;
    delivery.timing.addEventListener("change", invocation.reschedule, {
      signal: invocation.lifetime.signal,
    });
    if (resource) {
      // A subsequent physical GET of this resource also supersedes a projection
      // when its policy epoch stays equal. Keep listeners only while observing.
      this.requestStarts.addEventListener(
        resource,
        (event) => {
          // Ordinary reads replace the projection within its generation. A fresh
          // read also retires that generation's claim on later diagnostics.
          if ((event as CustomEvent<boolean>).detail)
            delivery.superseded = "refresh";
          else delivery.superseded ??= "ordinary";
        },
        { signal: invocation.lifetime.signal },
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
    const delivery = this.delivery(this.registrations.timing);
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
    if (refresh === true) this.registrations.timing.reset();
    delivery.resource = "/workbench/registration";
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
    const delivery = this.delivery(this.pages.timing);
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
    // Transport preserves caller order. Read ownership and retry timing share the sorted key.
    const fetchPath = capabilityRead.path + (query.size ? "?" + query : "");
    query.sort();
    delivery.resource = capabilityRead.path + (query.size ? "?" + query : "");
    return this.share(
      this.pages,
      fetchPath,
      isWire_arch_c01_4,
      delivery,
      request,
    );
  }

  // Share validation and the authority transition as well as the transport response.
  private share<T extends { policy_epoch: string }>(
    pool: ReadPool<T>,
    fetchPath: string,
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
    if (invocation?.lifetime.signal.aborted)
      return Promise.reject(superseded());
    const batch = invocation?.refreshed;
    const resource = delivery.resource!;
    const remainingDelay = () =>
      pool.canJoinDuringBackoff(resource, batch)
        ? 0
        : pool.timing.remaining(resource);
    if (invocation && remainingDelay()) {
      const session = this.session;
      invocation.waiting++;
      return pool.timing
        .wait(remainingDelay, invocation.lifetime.signal)
        .then(() => {
          invocation.waiting--;
          if (invocation.lifetime.signal.aborted) throw superseded();
          if (session !== this.session) {
            this.bind(request, delivery);
            throw superseded();
          }
          delivery.version = this.version;
          return this.share(pool, fetchPath, accepts, delivery, request, fresh);
        });
    }

    if (fresh && !batch) {
      // Explicit manual registration refresh retains its client-wide replacement semantics.
      delivery.version = this.retireReads();
      if (delivery.version !== this.version)
        return Promise.reject(superseded());
    }
    const shared = pool.available(resource, batch);
    if (shared) {
      this.bind(request, shared.delivery, resource);
      if (batch) shared.visible = true;
      return shared.promise;
    }

    // Reserve the new read before aborting its predecessor or calling transport.
    // Either operation can reenter the client synchronously.
    const previous = pool.get(resource);
    this.requestStarts.dispatchEvent(
      new CustomEvent(resource, { detail: fresh }),
    );
    delivery.joinable = (refresh) =>
      pool.canJoinDuringBackoff(resource, refresh);
    this.bind(request, delivery, resource);
    const lifetime = new AbortController();
    const queryKey = [this.version, this.scope, resource, visibilitySequence];
    let resolve!: (read: Promise<T>) => void;
    const promise = new Promise<T>((accept) => {
      resolve = accept;
    });
    const started: SharedRead<T> = {
      promise,
      delivery,
      startedAfter: visibilitySequence,
      pollEligibleAt: pool.timing.deadline(resource),
      visible: !!batch,
      retire: () => {
        delivery.superseded = "refresh";
        this.cache.removeQueries({ queryKey, exact: true });
        lifetime.abort();
      },
    };
    pool.set(resource, started);
    previous?.retire();
    resolve(
      delivery.owner() === "current"
        ? this.get(fetchPath, accepts, delivery, lifetime, queryKey)
        : Promise.reject(superseded()),
    );

    const finished = () => {
      if (pool.get(resource) === started) pool.delete(resource);
      // An epoch transition can clear the pool while its winning read validates.
      if (
        started.visible &&
        delivery.observers &&
        delivery.owner() === "current"
      )
        pool.hold(resource, started);
    };
    void promise.then(finished, finished);
    return promise;
  }

  private async get<T extends { policy_epoch: string }>(
    path: string,
    accepts: (v: unknown) => v is T,
    delivery: ReadDelivery,
    lifetime: AbortController,
    queryKey: (string | number)[],
  ): Promise<T> {
    this.reads.add(lifetime);
    try {
      return await this.read(path, accepts, lifetime, delivery, queryKey);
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
    queryKey: (string | number)[],
  ): Promise<T> {
    const session = this.session;
    const current = () => {
      if (session !== this.session || this.stopped) {
        if (
          session + 1 === this.session &&
          this.closedRead &&
          delivery.superseded !== "refresh"
        )
          throw this.stoppedRead(delivery);
        throw new ReadError(401, "Session or realm changed.");
      }
      if (delivery.version !== this.version || delivery.superseded)
        throw superseded();
    };
    const registration = path === "/workbench/registration";
    // The local bootstrap has its own bound. E201 §3 limits list responses to 1 MiB.
    const maximum = registration ? 2 * 1024 * 1024 : 1024 * 1024;
    const losesScope = (status: number) =>
      [401, 403, 503].includes(status) || (registration && status === 404);
    const recordWait = (at: number, wait: number, diagnosticWait = wait) => {
      delivery.retryAfter = diagnosticWait;
      delivery.timing.record(delivery.resource!, at, wait);
    };
    let result: { body: T; info: ReadObservation } | { refused: Response };
    try {
      const candidate = await this.cache.fetchQuery({
        queryKey,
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
            // Its 401 still ends this session: the server has already ended it
            // and rotated the token a replacement read would present. A reset
            // or a winning refusal since the read began (each advances the
            // session) owns the client instead.
            if (response.status === 401 && session === this.session)
              this.close();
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
            return { refused: response } as const;
          }
          if (!response.ok)
            throw await refusal(
              response,
              current,
              maximum,
              false,
              lifetime.signal,
              recordWait,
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
          const observedAt = Date.now();
          const retryAfter = retryDelay(
            response.headers.get("Retry-After"),
            observedAt,
          );
          return {
            body,
            info: {
              observedAt,
              status: response.status,
              retryAfter,
            },
          };
        },
      });
      current();
      if (candidate.refused) result = { refused: candidate.refused };
      else {
        if (!accepts(candidate.body))
          throw new ReadError(
            502,
            "Response differs from the registered operation.",
          );
        result = { body: candidate.body, info: candidate.info };
      }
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
    const previous = this.policyEpoch;
    if (result.body.policy_epoch !== previous) {
      this.policyEpoch = result.body.policy_epoch;
      if (this.backoffEpoch === undefined) this.backoffEpoch = this.policyEpoch;
      else if (this.backoffEpoch !== this.policyEpoch)
        this.replaceBackoffEpoch(this.policyEpoch);
    }
    // Commit the validated response to its winning epoch before retirement
    // can notify application code. A losing candidate never installs a wait.
    recordWait(result.info.observedAt, result.info.retryAfter);
    if (result.body.policy_epoch !== previous) {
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
    projectionDeadline = 0;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let cadenceDeadline: number | undefined;
  let presenting = false;
  let projectionScopes: { timing: RetrySchedule; generation: number }[] = [];
  let visibleDuringDelivery: Refresh | undefined;
  const standalone = typeof read !== "function" && "standalone" in read;

  const retireInvocation = () => {
    invocation?.lifetime.abort();
    for (const owner of invocation?.owners ?? []) {
      if (--owner.observers === 0) owner.release?.();
    }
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
    projectionScopes = [];
    cadenceDeadline = undefined;
    clearTimeout(timer);
    unsubscribe();
  };
  const schedule = (cadence: number) => {
    clearTimeout(timer);
    cadenceDeadline = cadence;
    const deadline = Math.max(cadence, currentDeadline());
    const remaining = Math.max(0, deadline - now());
    timer = setTimeout(
      () => {
        if (now() < Math.max(cadence, currentDeadline())) schedule(cadence);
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
        delivery.superseded !== "refresh" &&
        delivery.version === reporting.retiredVersion
      )
        continue;
      const owner = delivery.owner();
      if (owner === "closed") return owner;
      if (owner === "replaced") state = owner;
    }
    return state;
  }

  function currentDeadline(batch = freshAtDeadline) {
    let remaining = 0;
    for (const owner of invocation?.owners ?? [])
      if (owner.resource && !(batch && owner.joinable?.(batch)))
        remaining = Math.max(remaining, owner.timing.remaining(owner.resource));
    return Math.max(
      remaining ? now() + remaining : 0,
      projectionScopes.every(
        ({ timing, generation }) => timing.generation === generation,
      )
        ? projectionDeadline
        : 0,
    );
  }

  function visibilityChanged(batch: Refresh) {
    if (!active) return;
    if (presenting) {
      if (!visibility.hidden) visibleDuringDelivery = batch;
      return;
    }
    const deadline = currentDeadline(batch);
    if (visibility.hidden) {
      // A source still waiting to send its GET already has a wake-up.
      // Replacing it with a hidden cadence tick would drop its fresh intent.
      if (!invocation?.waiting || cadenceDeadline !== undefined)
        schedule(lastRead + 30000);
    } else if (now() >= deadline) refresh(batch);
    else {
      // The eventual timer read must retain the fresh-visibility intent.
      freshAtDeadline = batch;
      schedule(0);
    }
  }

  let freshAtDeadline: Refresh | undefined;
  function refresh(batch = freshAtDeadline) {
    if (!active) return;
    clearTimeout(timer);
    cadenceDeadline = undefined;
    projectionDeadline = 0;
    projectionScopes = [];
    retireInvocation();
    const run: Invocation = {
      owners: new Set(),
      waiting: 0,
      refreshed: batch,
      lifetime: new AbortController(),
      reschedule: () =>
        queueMicrotask(() => {
          if (active && invocation === run && cadenceDeadline !== undefined)
            schedule(cadenceDeadline);
        }),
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
      const contributors = reporting ? [reporting] : [...run.owners];
      // Forwarding a wire interval does not start it over at presentation.
      // A producer can also request a distinct delay for its own projection.
      if (
        after > 0 &&
        !contributors.some((owner) => owner.retryAfter === after)
      ) {
        projectionDeadline = lastRead + after;
        projectionScopes = contributors.map(({ timing }) => ({
          timing,
          generation: timing.generation,
        }));
      }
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
            else if (freshAtDeadline && !visibility.hidden) schedule(0);
            else
              schedule(
                lastRead + pollDelay(visibility.hidden, lastRead - since, 0),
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
