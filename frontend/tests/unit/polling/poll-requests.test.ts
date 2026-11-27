// Each poll request owns its read: projections keep the request through every await, and a replaced
// request can publish nothing.
import assert from "node:assert/strict";
import { test } from "node:test";
import { capabilityRead } from "../../../src/wire.generated.ts";
import {
  poll,
  type PollRequest,
  WorkbenchClient,
} from "../../../src/workbench-client.ts";
import {
  deferred,
  dependencyProblem,
  dependencyRefusal,
  emptyCapabilityPage,
  failureDetails,
  jsonResponse,
  nextMacrotask,
  pollBinding,
  registrationResponse,
  terminalObservation,
  visibleDocument,
} from "../client-fakes.ts";

test("function and wrapped projections retain the request through every await", async () => {
  for (const wrapped of [false, true]) {
    for (const replace of [false, true]) {
      let calls = 0;
      const client = new WorkbenchClient(
        "scope",
        "token",
        async () => registrationResponse(String(++calls)),
        pollBinding,
      );
      const ready = deferred(),
        release = deferred();
      const delayed = async (request: PollRequest) => {
        await Promise.resolve();
        const page = await client.registration(request);
        ready.resolve();
        await release.promise;
        return page;
      };
      const events: (string | number)[] = [];
      const stop = poll(
        wrapped
          ? {
              source: async (request) => ({ page: await delayed(request) }),
              project: (w) => terminalObservation(w.page),
            }
          : async (request) => terminalObservation(await delayed(request)),
        (v) => events.push(v.state),
        (e) => events.push(failureDetails(e).status),
        visibleDocument(),
      );
      try {
        await ready.promise;
        if (replace)
          assert.equal((await client.registration(true)).policy_epoch, "2");
        release.resolve();
        await nextMacrotask();
        assert.deepEqual(events, [replace ? 409 : "1"]);
      } finally {
        stop();
        client.dispose();
      }
    }
  }
});

test("unbound projections cannot publish a client observation", async () => {
  const client = new WorkbenchClient(
    "scope",
    "token",
    async () => registrationResponse("valid"),
    pollBinding,
  );
  const events: (string | number)[] = [];
  const stop = poll(
    async () => terminalObservation(await client.registration()),
    (v) => events.push(v.state),
    (e) => events.push(failureDetails(e).status),
    visibleDocument(),
  );
  try {
    await nextMacrotask();
    assert.deepEqual(events, [502]);
  } finally {
    stop();
    client.dispose();
  }
});

test("an ordinary failure that resumes after a successful read has no stale detail or backoff", async () => {
  for (const transport of [true, false]) {
    const started = deferred(),
      release = deferred();
    let calls = 0;
    const client = new WorkbenchClient(
      "scope",
      "token",
      async () => {
        if (++calls > 1) return registrationResponse("next");
        if (transport) throw new TypeError("offline");
        return new Response(
          JSON.stringify({
            ...dependencyProblem,
            status: 429,
            code: "capacity",
          }),
          {
            status: 429,
            headers: {
              "Content-Type": "application/problem+json",
              "Retry-After": "67",
            },
          },
        );
      },
      pollBinding,
    );
    const events: unknown[] = [];
    const stop = poll(
      {
        source: async (request) => {
          try {
            return await client.registration(request);
          } catch (error) {
            started.resolve();
            await release.promise;
            throw error;
          }
        },
        project: terminalObservation,
      },
      (v) => events.push(v),
      (e) => events.push(failureDetails(e)),
      visibleDocument(),
    );
    try {
      await started.promise;
      if (transport) client.reset("replacement", "new", pollBinding);
      assert.equal((await client.registration(true)).policy_epoch, "next");
      release.resolve();
      await nextMacrotask();
      assert.deepEqual(events, [
        { status: 409, retryAfter: 0, problem: undefined },
      ]);
    } finally {
      stop();
      client.dispose();
    }
  }
});

test("supplying the missing binding from the 503 callback keeps the replacement poll", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const client = new WorkbenchClient("scope", "token", async () =>
    registrationResponse("bound"),
  );
  const events: (number | string)[] = [];
  let next: ReturnType<typeof client.registration> | undefined;
  const stop = poll(
    {
      source: (request) => client.registration(request),
      project: terminalObservation,
    },
    (v) => events.push(v.state),
    (e) => {
      events.push(failureDetails(e).status);
      client.reset("scope", "new", pollBinding);
      next = client.registration();
    },
    visibleDocument(),
  );
  try {
    await nextMacrotask();
    assert.equal((await next)?.policy_epoch, "bound");
    t.mock.timers.tick(2000);
    await nextMacrotask();
    assert.deepEqual(events, [503, "bound"]);
  } finally {
    stop();
    client.dispose();
  }
});

test("refresh inside the first 429 callback supersedes both observers' old backoff", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  let calls = 0;
  const client = new WorkbenchClient(
    "scope",
    "token",
    async () =>
      ++calls === 1
        ? new Response(
            JSON.stringify({
              ...dependencyProblem,
              status: 429,
              code: "capacity",
            }),
            {
              status: 429,
              headers: {
                "Content-Type": "application/problem+json",
                "Retry-After": "67",
              },
            },
          )
        : registrationResponse("fresh"),
    pollBinding,
  );
  const events: (string | number)[][] = [[], []];
  let next: ReturnType<typeof client.registration> | undefined;
  const stops = events.map((seen, i) =>
    poll(
      {
        source: (request) => client.registration(request),
        project: terminalObservation,
      },
      (value) => seen.push(value.state),
      (error) => {
        const detail = failureDetails(error);
        seen.push(detail.status);
        if (i === 0 && detail.status === 429) {
          assert.equal(detail.problem?.code, "capacity");
          assert.equal(detail.retryAfter, 67000);
          next = client.registration(true);
        } else {
          assert.equal(detail.problem, undefined);
          assert.equal(detail.retryAfter, 0);
        }
      },
      visibleDocument(),
    ),
  );
  try {
    await nextMacrotask();
    assert.equal((await next)?.policy_epoch, "fresh");
    t.mock.timers.tick(2000);
    await nextMacrotask();
    assert.deepEqual(events, [
      [429, "fresh"],
      [409, "fresh"],
    ]);
    assert.equal(calls, 3);
  } finally {
    stops.forEach((stop) => stop());
    client.dispose();
  }
});

test("same-epoch capability projection belongs to its request and query", async () => {
  for (const cursor of ["same", "other"]) {
    const client = new WorkbenchClient("scope", "token", async () =>
      jsonResponse(emptyCapabilityPage),
    );
    const ready = deferred(),
      release = deferred();
    const events: (string | number)[] = [];
    const stop = poll(
      async (request) => {
        const page = await client.capabilities({ cursor: "same" }, request);
        ready.resolve();
        await release.promise;
        return terminalObservation(page);
      },
      (value) => events.push(value.state),
      (error) => events.push(failureDetails(error).status),
      visibleDocument(),
    );
    try {
      await ready.promise;
      assert.deepEqual(
        await client.capabilities({ cursor }),
        emptyCapabilityPage,
      );
      release.resolve();
      await nextMacrotask();
      assert.deepEqual(events, [
        cursor === "same" ? 409 : emptyCapabilityPage.policy_epoch,
      ]);
    } finally {
      stop();
      client.dispose();
    }
  }
});

test("an observation accessor cannot deliver data after replacing its request", async () => {
  const client = new WorkbenchClient(
    "scope",
    "token",
    async () => registrationResponse("current"),
    pollBinding,
  );
  const seen: (number | string)[] = [];
  const stop = poll(
    async (request) => {
      const page = await client.registration(request);
      return {
        state: page.policy_epoch,
        terminal: true,
        get retryAfter() {
          client.reset("new", "token", pollBinding);
          return 0;
        },
      };
    },
    (v) => seen.push(v.state),
    (e) => seen.push(failureDetails(e).status),
    visibleDocument(),
  );
  try {
    await nextMacrotask();
    assert.deepEqual(seen, [409]);
    assert.equal((await client.registration()).policy_epoch, "current");
  } finally {
    stop();
    client.dispose();
  }
});

test("a retired poll waiting to start cannot invalidate the next visible GET", async () => {
  const client = new WorkbenchClient(
    "scope",
    "token",
    async () => registrationResponse("visible"),
    pollBinding,
  );
  const gate = deferred(),
    oldFinished = deferred();
  const doc = visibleDocument(),
    seen: (number | string)[] = [];
  let calls = 0;
  const stop = poll(
    async (request) => {
      if (++calls === 1) {
        await gate.promise;
        try {
          return terminalObservation(await client.registration(request));
        } finally {
          oldFinished.resolve();
        }
      }
      return terminalObservation(await client.registration(request));
    },
    (value) => seen.push(value.state),
    (e) => seen.push(failureDetails(e).status),
    doc,
  );
  try {
    doc.dispatchEvent(new Event("visibilitychange"));
    await nextMacrotask();
    gate.resolve();
    await oldFinished.promise;
    await nextMacrotask();
    assert.deepEqual(seen, ["visible"]);
    assert.equal(client.observation("registration")?.status, 200);
  } finally {
    gate.resolve();
    stop();
    client.dispose();
  }
});

test("a projected observation retains the current request's terminal Problem", async () => {
  const client = new WorkbenchClient(
    "scope",
    "token",
    async () => dependencyRefusal(),
    pollBinding,
  );
  const events: unknown[] = [];
  const stop = poll(
    async (request) => {
      try {
        await client.registration(request);
      } catch {
        return { state: "fallback", terminal: false, retryAfter: 0 };
      }
      throw Error("Expected fixture refusal");
    },
    (value) => events.push(value.state),
    (e) => events.push(failureDetails(e)),
    visibleDocument(),
  );
  try {
    await nextMacrotask();
    assert.deepEqual(events, [
      { status: 503, problem: dependencyProblem, retryAfter: 23000 },
    ]);
  } finally {
    stop();
    client.dispose();
  }
});

test("visible capability polling replaces a pending GET through the same read owner", async () => {
  const replies: ((response: Response) => void)[] = [];
  const signals: AbortSignal[] = [];
  const client = new WorkbenchClient("scope", "token", (_, init) => {
    assert.ok(init?.signal);
    signals.push(init.signal);
    return new Promise((resolve) => replies.push(resolve));
  });
  const doc = visibleDocument(),
    events: (string | number)[] = [];
  const stop = poll(
    {
      source: (request) => client.capabilities({}, request),
      project: terminalObservation,
    },
    (v) => events.push(v.state),
    (e) => events.push(failureDetails(e).status),
    doc,
  );
  try {
    assert.equal(replies.length, 1);
    doc.dispatchEvent(new Event("visibilitychange"));
    assert.equal(replies.length, 2);
    assert.deepEqual(
      signals.map((s) => s.aborted),
      [true, false],
    );
    replies[1]!(
      jsonResponse({ ...emptyCapabilityPage, policy_epoch: "visible" }),
    );
    replies[0]!(jsonResponse(emptyCapabilityPage));
    await nextMacrotask();
    assert.deepEqual(events, ["visible"]);
    assert.equal(client.observation(capabilityRead.operation)?.status, 200);
  } finally {
    stop();
    client.dispose();
  }
});
