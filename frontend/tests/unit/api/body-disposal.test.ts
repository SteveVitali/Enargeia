// Response bodies the client no longer needs are cancelled exactly once, and their retirement
// cannot replace the winning outcome.
import assert from "node:assert/strict";
import { test } from "node:test";
import { capabilityRead } from "../../../src/wire.generated.ts";
import {
  poll,
  ReadError,
  WorkbenchClient,
} from "../../../src/workbench-client.ts";
import {
  REGISTRATION_PATH,
  deferred,
  dispatchVisibilityChange,
  emptyCapabilityPage,
  jsonResponse,
  nextMacrotask,
  pollBinding,
  registrationResponse,
  terminalObservation,
  unexpected,
  visibleDocument,
} from "../client-fakes.ts";

test("a registration started by obsolete body cleanup owns its new lifetime", async () => {
  const initial = { stage: "O208", version: "first catalog" };
  const replacement = { ...initial, version: "next catalog" };
  const nextPage = { ...replacement, policy_epoch: "next epoch", items: [] };
  for (const trigger of ["epoch", "fresh", "dispose", "reset"] as const) {
    let epoch = "initial epoch";
    let cancels = 0,
      notices = 0;
    let attached!: () => void, finish!: (response: Response) => void;
    const reading = new Promise<void>((resolve) => {
      attached = resolve;
    });
    let next: ReturnType<WorkbenchClient["registration"]> | undefined;
    let nextSignal: AbortSignal | undefined;
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async (path, init) => {
        if (path !== REGISTRATION_PATH) {
          return new Response(
            new ReadableStream(
              {
                pull: attached,
                cancel() {
                  cancels++;
                  client.reset("scope", "csrf", replacement);
                  next = client.registration();
                },
              },
              { highWaterMark: 0 },
            ),
            { headers: { "Content-Type": "application/json" } },
          );
        }
        if (!cancels)
          return jsonResponse({ ...initial, policy_epoch: epoch, items: [] });
        assert.ok(init?.signal);
        nextSignal = init.signal;
        return new Promise<Response>((resolve) => {
          finish = resolve;
        });
      },
      initial,
    );
    await client.registration();
    client.onAuthorityChange(() => {
      notices++;
    });
    const old = assert.rejects(client.capabilities(), ReadError);
    await reading;
    epoch = "outgoing epoch";
    if (trigger === "dispose") client.dispose();
    else if (trigger === "reset") client.reset("scope", "csrf", initial);
    else
      await assert.rejects(client.registration(trigger === "fresh"), ReadError);
    await old;
    assert.equal(cancels, 1, trigger);
    assert.ok(next && nextSignal);
    assert.equal(nextSignal.aborted, false, trigger);
    assert.equal(client.registration(), next, trigger);
    finish(jsonResponse(nextPage));
    assert.deepEqual(await next, nextPage);
    assert.equal(client.observation("registration")?.status, 200);
    assert.equal(client.observation(capabilityRead.operation), undefined);
    assert.equal(notices, 1, trigger);
    client.dispose();
  }
});

test("registration retires subscribed display before reading a stalled refusal", async () => {
  const binding = { stage: "O208", version: "fixture" };
  for (const status of [401, 403, 404, 503]) {
    let bodyStarted!: () => void;
    const started = new Promise<void>((resolve) => {
      bodyStarted = resolve;
    });
    let stream!: ReadableStreamDefaultController<Uint8Array>;
    const problem = {
      type: "urn:enargeia:engine:error",
      status,
      code: "absent",
      detail: "Read refused.",
      request_id: "fixture",
      operation_id: null,
      retryable: false,
      next_operation_ids: [],
      field_errors: [],
    };
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async (path) =>
        path === REGISTRATION_PATH
          ? new Response(
              new ReadableStream<Uint8Array>(
                {
                  pull(controller) {
                    stream = controller;
                    bodyStarted();
                  },
                },
                { highWaterMark: 0 },
              ),
              {
                status,
                headers: {
                  "Content-Type": "application/problem+json",
                  "Retry-After": "17",
                },
              },
            )
          : jsonResponse(emptyCapabilityPage),
      binding,
    );
    let displayed = !!(await client.capabilities());
    let notices = 0;
    client.onAuthorityChange(() => {
      notices++;
      if (notices === 1) client.close(); // Reentrant close must be idempotent.
      displayed = false;
    });
    const response = Promise.allSettled([
      client.registration(),
      client.registration(),
    ]);
    assert.equal(
      await Promise.race([
        started.then(() => "body started"),
        response.then(() => "read ended before diagnostics"),
      ]),
      "body started",
    );
    const whileStalled = [
      displayed,
      notices,
      client.observation(capabilityRead.operation),
    ];
    stream.enqueue(new TextEncoder().encode(JSON.stringify(problem)));
    stream.close();
    const outcomes = await response;
    assert.deepEqual(whileStalled, [false, 1, undefined]);
    for (const outcome of outcomes) {
      assert.ok(
        outcome.status === "rejected" && outcome.reason instanceof ReadError,
      );
      assert.deepEqual(outcome.reason.problem, problem);
      assert.equal(outcome.reason.retryAfter, 17000);
    }
    assert.equal(notices, 1);
  }
});

test("reset during a refusal cancels the old diagnostic and preserves the new session", async () => {
  const binding = { stage: "O208", version: "bound" };
  let cancelled = false,
    fresh = false;
  let started!: () => void, finish!: () => void;
  const bodyRead = new Promise<void>((resolve) => {
    started = resolve;
  });
  const client = new WorkbenchClient(
    "old",
    "token",
    async () =>
      fresh
        ? jsonResponse({ ...binding, policy_epoch: "next", items: [] })
        : new Response(
            new ReadableStream(
              {
                pull(c) {
                  finish = () => c.close();
                  started();
                },
                cancel() {
                  cancelled = true;
                },
              },
              { highWaterMark: 0 },
            ),
            {
              status: 503,
              headers: { "Content-Type": "application/problem+json" },
            },
          ),
    binding,
  );
  const old = Promise.allSettled([client.registration()]);
  await bodyRead;
  fresh = true;
  client.reset("new", "fresh", binding);
  const cancelledAtReset = cancelled;
  if (!cancelled) finish();
  assert.equal((await client.registration()).policy_epoch, "next");
  const [outcome] = await old;
  assert.ok(outcome?.status === "rejected" && outcome.reason.status === 401);
  assert.equal(cancelledAtReset, true);
  assert.equal(client.observation("registration")?.status, 200);
});

test("diagnostic disposal owns unattached, attached and unused bodies", async () => {
  const binding = { stage: "O208", version: "fixture" };
  for (const when of [
    "notification",
    "later close",
    "unexpected media",
    "late fetch",
  ]) {
    let cancels = 0,
      notices = 0;
    let start!: () => void, deliver!: (response: Response) => void;
    const started = new Promise<void>((resolve) => {
      start = resolve;
    });
    const headers = new Promise<Response>((resolve) => {
      deliver = resolve;
    });
    const stream = new ReadableStream<Uint8Array>(
      {
        pull() {
          start();
        },
        cancel() {
          cancels++;
        },
      },
      { highWaterMark: 0 },
    );
    const response = new Response(stream, {
      status: 503,
      headers: {
        "Content-Type":
          when === "unexpected media"
            ? "text/plain"
            : "application/problem+json",
        "Retry-After": "5",
      },
    });
    const c = new WorkbenchClient("scope", "token", () => headers, binding);
    c.onAuthorityChange(() => {
      notices++;
      if (when === "notification") c.dispose();
    });
    const result = assert.rejects(
      c.registration(),
      (e: unknown) =>
        e instanceof ReadError &&
        (when === "unexpected media"
          ? e.status === 503 && e.retryAfter === 5000 && e.problem === undefined
          : e.status === 401),
    );
    if (when === "late fetch") c.reset("replacement", "new-token");
    deliver(response);
    if (when === "later close") {
      await started;
      assert.equal(stream.locked, true);
      c.close();
    }
    await result;
    await nextMacrotask();
    assert.equal(cancels, 1, when);
    assert.equal(stream.locked, false, when);
    assert.equal(notices, 1, when);
  }
});

test("closing during obsolete body retirement preserves the winning refusal", async () => {
  const binding = { stage: "O208", version: "catalog" };
  let attach!: () => void;
  const attached = new Promise<void>((resolve) => {
    attach = resolve;
  });
  let cancelled = 0;
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async (path) => {
      if (path === REGISTRATION_PATH)
        return new Response(null, {
          status: 503,
          headers: { "Retry-After": "11" },
        });
      return new Response(
        new ReadableStream(
          {
            pull: attach,
            cancel() {
              cancelled++;
              client.close();
            },
          },
          { highWaterMark: 0 },
        ),
        { headers: { "Content-Type": "application/json" } },
      );
    },
    binding,
  );
  const obsolete = assert.rejects(client.capabilities(), ReadError);
  await attached;
  await assert.rejects(
    client.registration(),
    (e: unknown) =>
      e instanceof ReadError && e.status === 503 && e.retryAfter === 11000,
  );
  await obsolete;
  assert.equal(cancelled, 1);
  client.dispose();
});

test("a stalled successful body may be superseded before its Retry-After is validated", async (t) => {
  t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 100 });
  const doc = visibleDocument(),
    attached = deferred();
  const calls: number[] = [],
    seen: string[] = [];
  let cancelled = 0;
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async () => {
      calls.push(Date.now());
      if (calls.length > 1) return registrationResponse("current");
      return new Response(
        new ReadableStream(
          {
            pull: () => attached.resolve(),
            cancel: () => {
              cancelled++;
            },
          },
          { highWaterMark: 0 },
        ),
        {
          headers: { "Content-Type": "application/json", "Retry-After": "31" },
        },
      );
    },
    pollBinding,
  );
  const stop = poll(
    { source: (req) => client.registration(req), project: terminalObservation },
    (value) => seen.push(value.state),
    unexpected,
    doc,
  );
  try {
    await attached.promise;
    t.mock.timers.tick(3000);
    dispatchVisibilityChange(doc);
    await nextMacrotask();
    assert.deepEqual(calls, [100, 3100]);
    assert.equal(cancelled, 1);
    assert.deepEqual(seen, ["current"]);
  } finally {
    stop();
    client.dispose();
  }
});
