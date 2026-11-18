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
    v.policy_epoch.length > 0 &&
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
): Promise<unknown> {
  const reader = response.body?.getReader();
  if (!reader) throw new ReadError(502, "Missing response body.");
  // One bounded bootstrap response. A producer with a larger representation must page it.
  const maximum = 2 * 1024 * 1024;
  const decoder = new TextDecoder("utf-8", { fatal: true });
  const parts: string[] = [];
  let bytes = 0;
  try {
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
    reader.releaseLock();
  }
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
  private token: string;
  private scope: string;
  private readonly fetcher: typeof fetch;
  private binding?: CatalogBinding;
  private policyEpoch?: string;
  private registrationRead?: Promise<Registration>;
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
    this.binding = binding && { ...binding };
    this.policyEpoch = undefined;
    this.registrationRead = undefined;
    this.version++;
    this.scope = scope;
    this.token = csrf;
    this.stopped = !scope || !csrf;
    this.observations.clear();
    this.cache.clear();
  }
  close(): void {
    this.reset("", "");
  }

  registration(): Promise<Registration> {
    const binding = this.binding;
    if (!binding?.stage || !binding.version)
      return Promise.reject(
        new ReadError(503, "Registration binding unavailable."),
      );
    // A visibility refresh can overlap a timer poll. Share the epoch transition and
    // its result as well as the HTTP request that QueryClient already deduplicates.
    if (this.registrationRead) return this.registrationRead;
    const pending = this.get(
      "/workbench/registration",
      (v): v is Registration => isRegistration(v, binding),
      (page) => page.policy_epoch,
    );
    this.registrationRead = pending;
    const finished = () => {
      if (this.registrationRead === pending) this.registrationRead = undefined;
    };
    void pending.then(finished, finished);
    return pending;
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
    return this.get(
      capabilityRead.path + (query.size ? "?" + query : ""),
      isWire_arch_c01_4,
    );
  }

  private async get<T>(
    path: string,
    accepts: (v: unknown) => v is T,
    policyEpoch?: (value: T) => string,
  ): Promise<T> {
    if (this.stopped || !this.scope || !this.token)
      throw new ReadError(401, "Sign in again.");
    const version = this.version;
    const current = () => {
      if (version !== this.version || this.stopped)
        throw new ReadError(401, "Session or realm changed.");
    };
    let result: { body: T; info: ReadObservation };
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
            signal,
          });
          current();
          const media = response.headers
            .get("Content-Type")
            ?.split(";")[0]
            ?.trim()
            .toLowerCase();
          const stop = [401, 403, 503].includes(response.status);
          if (!response.ok) {
            const after = retryDelay(
              response.headers.get("Retry-After"),
              Date.now(),
            );
            if (
              media === capabilityRead.problem ||
              media === capabilityRead.response
            ) {
              let body: unknown;
              try {
                body = await readJSON(response, current);
              } catch (error) {
                if (stop)
                  throw new ReadError(response.status, "Read refused.", after);
                throw error;
              }
              if (isProblem(body) && body.status === response.status)
                throw new ReadError(response.status, body.code, after, body);
            }
            throw new ReadError(
              stop ? response.status : 502,
              "Read refused.",
              after,
            );
          }
          if (media !== capabilityRead.response || response.status !== 200)
            throw new ReadError(502, "Unexpected read response.");
          const body = await readJSON(response, current);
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
      if (version !== this.version || this.stopped)
        throw new ReadError(401, "Session or realm changed.");
      if (error instanceof ReadError && [401, 403, 503].includes(error.status))
        this.close();
      else if (policyEpoch) this.reset(this.scope, this.token);
      throw error;
    }
    current();
    if (policyEpoch) {
      const epoch = policyEpoch(result.body);
      if (this.policyEpoch !== undefined && epoch !== this.policyEpoch)
        this.reset(this.scope, this.token);
      this.policyEpoch = epoch;
    }
    this.observations.set(
      path === "/workbench/registration" ? "registration" : "arch_c01_4",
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
  read: () => Promise<T>,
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
    void read().then(
      (value) => {
        if (!active || invocation !== generation) return;
        lastRead = now();
        if (value.state !== previous) {
          previous = value.state;
          since = lastRead;
        }
        observe(value, lastRead);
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
      (error) => {
        if (!active || invocation !== generation) return;
        lastRead = now();
        unavailable(error);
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
      },
    );
  };
  visibility.addEventListener("visibilitychange", visibilityChanged);
  refresh();
  return stop;
}
