// Shared fakes for the client and polling unit tests: wire pages and responses,
// visibility documents, named flushes and poll observers. Each is named by what
// it does; module-level fixtures are deep-frozen so no test can change them for
// another. This module is support, not a test file (the runner collects only
// *.test.ts).
import assert from "node:assert/strict";
import {
  poll,
  type PollRequest,
  ReadError,
  WorkbenchClient,
} from "../../src/workbench-client.ts";
import { capabilityRead } from "../../src/wire.generated.ts";

function frozen<T>(value: T): T {
  if (value !== null && typeof value === "object") {
    for (const member of Object.values(value)) frozen(member);
    Object.freeze(value);
  }
  return value;
}

/** The workbench's registration route; it is the workbench's own, not a generated wire read. */
export const REGISTRATION_PATH = "/workbench/registration";

/** A valid, empty capability page (the generated `capabilityRead` wire shape). */
export const emptyCapabilityPage = frozen({
  items: [],
  next_cursor: null,
  snapshot_ref: { schema_uri: "test", kind: "fixture", id: "only" },
  completeness: "complete_in_frame",
  omission_codes: [],
  policy_epoch: "1",
});

/** A 200 `application/json` response carrying `v`. */
export const jsonResponse = (v: unknown) =>
  new Response(JSON.stringify(v), {
    headers: { "Content-Type": "application/json" },
  });

/** Runs two microtask turns (promise reactions only; no timer or I/O turn). */
export const flushMicrotasks = async () => {
  await Promise.resolve();
  await Promise.resolve();
};

/** Yields one macrotask turn (`setImmediate`). */
export const nextMacrotask = () =>
  new Promise<void>((resolve) => setImmediate(resolve));

/** Yields five macrotask turns: enough for a released fetch to reach a poll callback. */
export const flushMacrotasks = async () => {
  for (let i = 0; i < 5; i++)
    await new Promise((resolve) => setImmediate(resolve));
};

/** A document fake that is visible; tests dispatch `visibilitychange` on it. */
export const visibleDocument = () =>
  Object.assign(new EventTarget(), { hidden: false });

/** Dispatches the `visibilitychange` event a visible refresh reacts to. */
export const dispatchVisibilityChange = (doc: EventTarget) =>
  doc.dispatchEvent(new Event("visibilitychange"));

/** A promise and the function that resolves it. */
export function deferred() {
  let resolve!: () => void;
  const promise = new Promise<void>((r) => {
    resolve = r;
  });
  return { promise, resolve };
}

/** Fails the test with `value`; for callbacks that must never run. */
export const unexpected = (value: unknown): never => assert.fail(String(value));

/**
 * A registration poll whose reads wait until the test releases them, and reject
 * with AbortError when retired: the browser has resolved a cadence read's fetch,
 * and a visibility refresh retires that read before the client handles it (F-039).
 */
export const racingRegistrationPoll = (binding: {
  stage: string;
  version: string;
}) => {
  const replies: ((r: Response) => void)[] = [];
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    (_path, init) =>
      new Promise<Response>((resolve, reject) => {
        replies.push(resolve);
        init?.signal?.addEventListener(
          "abort",
          () => reject(new DOMException("Aborted", "AbortError")),
          { once: true },
        );
      }),
    binding,
  );
  let notices = 0;
  client.onAuthorityChange(() => notices++);
  const doc = visibleDocument();
  const seen: (string | number)[] = [];
  /** The failures the poll reported, as delivered (for their status mapping). */
  const errors: unknown[] = [];
  const stop = poll(
    async (request) => {
      const page = await client.registration(request);
      return { state: page.policy_epoch, terminal: false, retryAfter: 0 };
    },
    (value) => seen.push(value.state),
    (error) => {
      errors.push(error);
      seen.push(error instanceof ReadError ? error.status : "other");
    },
    doc,
  );
  return { client, replies, doc, seen, errors, stop, notices: () => notices };
};

/** The security middleware's 403 for a CSRF token from an ended session. */
export const staleTokenRefusal = () =>
  new Response(JSON.stringify({ code: "csrf_rejected" }), {
    status: 403,
    headers: { "Content-Type": "application/json" },
  });

/** Starts a poll over `read` that resolves `failure` with its first outcome. */
export function observeFailure(
  read: (fresh: PollRequest) => Promise<unknown>,
  doc: EventTarget & { hidden: boolean },
) {
  let report!: (value: unknown) => void;
  const failure = new Promise<unknown>((resolve) => {
    report = resolve;
  });
  const stop = poll(
    async (fresh) => {
      await read(fresh);
      return { state: "unexpected success", terminal: true, retryAfter: 0 };
    },
    report,
    report,
    doc,
  );
  return { failure, stop };
}

/** The comparable part of a ReadError; fails the test for any other value. */
export function failureDetails(error: unknown) {
  assert.ok(error instanceof ReadError);
  return {
    status: error.status,
    retryAfter: error.retryAfter,
    problem: error.problem,
  };
}

/** A typed 503 Problem with nested next operations and field errors. */
export const dependencyProblem = frozen({
  type: "urn:enargeia:engine:error",
  status: 503,
  code: "dependency_unavailable",
  detail: "Control is unavailable.",
  request_id: "fixture-request",
  operation_id: null,
  retryable: false,
  next_operation_ids: ["check_status"],
  field_errors: [{ pointer: "/selection", code: "unavailable" }],
});

/** `dependencyProblem` as its 503 response with Retry-After 23 seconds. */
export function dependencyRefusal() {
  return new Response(JSON.stringify(dependencyProblem), {
    status: 503,
    headers: {
      "Content-Type": capabilityRead.problem,
      "Retry-After": "23",
    },
  });
}

/** The registration binding the poll tests declare. */
export const pollBinding = frozen({ stage: "O208", version: "poll-fixture" });

/** A registration page under `pollBinding` with `epoch`, as a response. */
export const registrationResponse = (epoch: string) =>
  jsonResponse({ ...pollBinding, policy_epoch: epoch, items: [] });

/** The terminal poll observation of a page: its epoch is the state. */
export const terminalObservation = (page: { policy_epoch: string }) => ({
  state: page.policy_epoch,
  terminal: true,
  retryAfter: 0,
});

/** A 429 Problem (`capacity`) with the nested data of `dependencyProblem`. */
export const capacityProblem = frozen({
  ...dependencyProblem,
  status: 429,
  code: "capacity",
});

/** `capacityProblem` as its 429 response with Retry-After 19 seconds. */
export function requestLimited() {
  return Response.json(capacityProblem, {
    status: 429,
    headers: {
      "Content-Type": capabilityRead.problem,
      "Retry-After": "19",
    },
  });
}

/** A JSON (200) or Problem (other status) response with Retry-After `seconds`. */
export function responseWithRetryAfter(
  body: unknown,
  seconds: number,
  status = 200,
) {
  return Response.json(body, {
    status,
    headers: {
      "Content-Type":
        status === 200 ? capabilityRead.response : capabilityRead.problem,
      "Retry-After": String(seconds),
    },
  });
}
