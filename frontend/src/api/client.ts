// The workbench read client: one session's same-origin GETs, coalesced per
// resource, strictly decoded and retired when authority changes. Its
// capabilities() page read targets the operational capability GET, which no
// server route mounts until FUND05 lands.
import { QueryClient } from "@tanstack/react-query";
import {
  capabilityRead,
  isProblem,
  isWire_arch_c01_4,
  type Wire_arch_c01_4,
} from "../wire.generated.ts";
import {
  invocations,
  ReadPool,
  type Ownership,
  type PollRequest,
  type ReadDelivery,
  type SharedRead,
} from "../polling/pool.ts";
import { retryDelay, RetrySchedule } from "../polling/schedule.ts";
import { latestRefresh } from "../polling/visibility.ts";
import { CommandClient } from "./commands.ts";
import { copyFailure, ReadError, superseded } from "./errors.ts";
import {
  freezePage,
  isObject,
  mediaType,
  readJSON,
  scalarString,
  type Immutable,
} from "./json.ts";
import {
  isRegistration,
  type CatalogBinding,
  type Registration,
} from "./registration.ts";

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
      isObject(body) &&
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
  /** The command adapter over this session's token and transport. */
  commands(): CommandClient {
    return new CommandClient({
      fetcher: this.fetcher,
      token: () => this.token,
      stopped: () => this.stopped,
      signedOut: () => this.close(),
      session: () => this.session,
      onAuthorityChange: (listener) => this.onAuthorityChange(listener),
    });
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

  /** Reads one E201 capability page. No server route mounts this path yet;
   * the operational capability GET is pending FUND05, so only unit tests
   * exercise it today. */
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
    const queryKey = [this.version, this.scope, resource, latestRefresh()];
    let resolve!: (read: Promise<T>) => void;
    const promise = new Promise<T>((accept) => {
      resolve = accept;
    });
    const started: SharedRead<T> = {
      promise,
      delivery,
      startedAfter: latestRefresh(),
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
