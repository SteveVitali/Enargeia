// Retry-After ownership across compound polls: a wait belongs to the response that carried it,
// through visibility, sibling failures and replacements.
import assert from "node:assert/strict";
import { test } from "node:test";
import { capabilityRead } from "../../../src/wire.generated.ts";
import {
  poll,
  type PollRequest,
  WorkbenchClient,
} from "../../../src/workbench-client.ts";
import {
  REGISTRATION_PATH,
  capacityProblem,
  deferred,
  dependencyProblem,
  dispatchVisibilityChange,
  emptyCapabilityPage,
  failureDetails,
  jsonResponse,
  nextMacrotask,
  observeFailure,
  pollBinding,
  registrationResponse,
  requestLimited,
  responseWithRetryAfter,
  terminalObservation,
  unexpected,
  visibleDocument,
} from "../client-fakes.ts";

test("a compound poll reports the failure that retired its completed reads", async () => {
  for (const [status, code] of [
    [401, "unauthenticated"],
    [403, "forbidden"],
    [404, "absent"],
    [503, "dependency_unavailable"],
    [429, "capacity"],
  ] as const) {
    const problem = { ...dependencyProblem, status, code };
    for (const lifecycle of [
      "complete",
      "reset pending",
      "reset settled",
      "dispose",
    ] as const) {
      const attached = deferred(),
        release = deferred(),
        caught = deferred();
      let controller!: ReadableStreamDefaultController<Uint8Array>;
      let calls = 0,
        cancellations = 0,
        replacement = false;
      const client = new WorkbenchClient(
        "scope",
        "token",
        async (path) => {
          calls++;
          if (replacement) return registrationResponse("renewed");
          if (path !== REGISTRATION_PATH)
            return jsonResponse(emptyCapabilityPage);
          return new Response(
            new ReadableStream<Uint8Array>(
              {
                pull(stream) {
                  controller = stream;
                  attached.resolve();
                },
                cancel() {
                  cancellations++;
                },
              },
              { highWaterMark: 0 },
            ),
            {
              status,
              headers: {
                "Content-Type": "application/problem+json",
                "Retry-After": "13",
              },
            },
          );
        },
        pollBinding,
      );
      const off = client.onAuthorityChange(() => {
        if (status !== 429) client.close();
      });
      const doc = visibleDocument();
      const read = async (request: PollRequest) => {
        await client.capabilities({}, request);
        try {
          return await client.registration(request);
        } catch (e) {
          caught.resolve();
          await release.promise;
          throw e;
        }
      };
      const observers = [observeFailure(read, doc), observeFailure(read, doc)];
      try {
        await attached.promise;
        assert.equal(calls, 2);
        if (lifecycle === "complete" || lifecycle === "reset settled") {
          controller.enqueue(new TextEncoder().encode(JSON.stringify(problem)));
          controller.close();
          await caught.promise;
        }
        off();
        if (lifecycle === "dispose") client.dispose();
        if (lifecycle.startsWith("reset")) {
          replacement = true;
          client.reset("renewed", "fresh", pollBinding);
          assert.equal((await client.registration()).policy_epoch, "renewed");
        }
        release.resolve();
        const outcomes = await Promise.all(
          observers.map(async (o) => failureDetails(await o.failure)),
        );
        const expected =
          lifecycle === "complete"
            ? { status, problem, retryAfter: 13000 }
            : {
                status:
                  lifecycle === "dispose" ||
                  (lifecycle === "reset pending" && status !== 429)
                    ? 401
                    : 409,
                problem: undefined,
                retryAfter: 0,
              };
        assert.deepEqual(
          outcomes,
          [expected, expected],
          `${status}: ${lifecycle}`,
        );
        assert.equal(
          cancellations,
          Number(lifecycle === "dispose" || lifecycle === "reset pending"),
        );
      } finally {
        release.resolve();
        off();
        observers.forEach((o) => o.stop());
        client.dispose();
      }
    }
  }
});

test("visibility keeps the Retry-After owned by a compound registration failure", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const doc = visibleDocument(),
    events: number[] = [];
  const body = { ...dependencyProblem, status: 429, code: "capacity" };
  let registrations = 0;
  const client = new WorkbenchClient(
    "scope",
    "token",
    async (path) => {
      if (path !== REGISTRATION_PATH) return jsonResponse(emptyCapabilityPage);
      registrations++;
      return new Response(JSON.stringify(body), {
        status: 429,
        headers: {
          "Content-Type": "application/problem+json",
          "Retry-After": "7",
        },
      });
    },
    pollBinding,
  );
  const stop = poll(
    async (request) => {
      await client.capabilities({}, request);
      return terminalObservation(await client.registration(request));
    },
    assert.fail,
    (e) => events.push(failureDetails(e).status),
    doc,
  );
  try {
    await nextMacrotask();
    doc.dispatchEvent(new Event("visibilitychange"));
    t.mock.timers.tick(6999);
    await nextMacrotask();
    assert.deepEqual(events, [429]);
    assert.equal(registrations, 1);
    t.mock.timers.tick(1);
    await nextMacrotask();
    assert.deepEqual(events, [429, 429]);
  } finally {
    stop();
    client.dispose();
  }
});

for (const change of [
  "same epoch",
  "new epoch",
  "new session",
  "first epoch",
] as const) {
  test(`registration Retry-After across a capability read: ${change}`, async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 100 });
    const doc = visibleDocument(),
      calls: number[] = [],
      observed: string[] = [];
    let epoch = "original";
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async (path) => {
        if (path !== REGISTRATION_PATH)
          return jsonResponse({ ...emptyCapabilityPage, policy_epoch: epoch });
        calls.push(Date.now());
        return calls.length === 1
          ? requestLimited()
          : registrationResponse(epoch);
      },
      pollBinding,
    );
    if (change !== "first epoch") await client.capabilities();
    const failures: ReturnType<typeof failureDetails>[] = [];
    const stop = poll(
      {
        source: (req) => client.registration(req),
        project: terminalObservation,
      },
      (value) => observed.push(value.state),
      (error) => failures.push(failureDetails(error)),
      doc,
    );
    try {
      await nextMacrotask();
      assert.deepEqual(failures, [
        { status: 429, retryAfter: 19000, problem: capacityProblem },
      ]);
      if (change === "new epoch") epoch = "replacement";
      if (change === "new session")
        client.reset("renewed", "new-token", pollBinding);
      assert.equal((await client.capabilities()).policy_epoch, epoch);
      doc.dispatchEvent(new Event("visibilitychange"));
      await nextMacrotask();
      if (change === "same epoch" || change === "first epoch") {
        t.mock.timers.tick(18999);
        await nextMacrotask();
        assert.deepEqual(
          calls,
          [100],
          "registration must wait for its server deadline",
        );
        t.mock.timers.tick(1);
        await nextMacrotask();
        assert.deepEqual(calls, [100, 19100]);
      } else {
        assert.deepEqual(
          calls,
          [100, 100],
          "a replacement can refresh immediately",
        );
      }
      assert.deepEqual(observed, [epoch]);
    } finally {
      stop();
      client.dispose();
    }
  });
}

for (const status of [200, 429]) {
  test(`capability HTTP ${status} retains its wait across registration failure and refresh`, async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 100 });
    const doc = visibleDocument(),
      calls: number[] = [],
      observed: number[] = [];
    let offline = false;
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async (path) => {
        if (path === REGISTRATION_PATH) {
          if (offline) throw new TypeError("offline");
          return registrationResponse(emptyCapabilityPage.policy_epoch);
        }
        calls.push(Date.now());
        if (calls.length === 1 && status === 429) return requestLimited();
        return Response.json(emptyCapabilityPage, {
          headers: { "Retry-After": "19" },
        });
      },
      pollBinding,
    );
    await client.registration();
    const stop = poll(
      async (req) => {
        // Both reads contribute, but only the capability GET sets a wait.
        await client.registration(req);
        const page = await client.capabilities({}, req);
        return {
          state: page.policy_epoch,
          terminal: false,
          retryAfter: client.observation(capabilityRead.operation)!.retryAfter,
        };
      },
      (value) => observed.push(value.retryAfter),
      (e) => {
        assert.deepEqual(failureDetails(e), {
          status: 429,
          retryAfter: 19000,
          problem: capacityProblem,
        });
        observed.push(19000);
      },
      doc,
    );
    try {
      await nextMacrotask();
      assert.deepEqual(observed, [19000]);
      offline = true;
      await assert.rejects(client.registration(), TypeError);
      offline = false;
      doc.dispatchEvent(new Event("visibilitychange"));
      await nextMacrotask();
      assert.deepEqual(calls, [100], "a failed peer cannot release this wait");
      assert.equal(
        (await client.registration(true)).policy_epoch,
        emptyCapabilityPage.policy_epoch,
      );
      doc.dispatchEvent(new Event("visibilitychange"));
      t.mock.timers.tick(18999);
      await nextMacrotask();
      assert.deepEqual(
        calls,
        [100],
        "an explicit registration refresh only replaces registration",
      );
      t.mock.timers.tick(1);
      await nextMacrotask();
      assert.deepEqual(calls, [100, 19100]);
      assert.deepEqual(observed, [19000, 19000]);
    } finally {
      stop();
      client.dispose();
    }
  });
}

for (const successFirst of ["registration", "capability"] as const) {
  test(`compound poll honors the successful ${successFirst} wait while reporting a shorter 429`, async (t) => {
    t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 100 });
    const calls: [string, number][] = [];
    const failures: ReturnType<typeof failureDetails>[] = [];
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async (path) => {
        const reg = path === REGISTRATION_PATH;
        calls.push([reg ? "registration" : "capability", Date.now()]);
        return reg === (successFirst === "registration")
          ? responseWithRetryAfter(
              reg
                ? { ...pollBinding, policy_epoch: "1", items: [] }
                : emptyCapabilityPage,
              37,
            )
          : responseWithRetryAfter(capacityProblem, 5, 429);
      },
      pollBinding,
    );
    const stop = poll(
      async (req) => {
        if (successFirst === "registration") {
          await client.registration(req);
          return terminalObservation(await client.capabilities({}, req));
        }
        await client.capabilities({}, req);
        return terminalObservation(await client.registration(req));
      },
      unexpected,
      (e) => failures.push(failureDetails(e)),
      visibleDocument(),
    );
    try {
      await nextMacrotask();
      const issue = { status: 429, retryAfter: 5000, problem: capacityProblem };
      assert.deepEqual(failures, [issue]);
      const first: [string, number][] = [
        [successFirst, 100],
        [successFirst === "registration" ? "capability" : "registration", 100],
      ];
      t.mock.timers.tick(5000);
      await nextMacrotask();
      assert.deepEqual(calls, first);
      t.mock.timers.tick(31999);
      await nextMacrotask();
      assert.deepEqual(calls, first);
      t.mock.timers.tick(1);
      await nextMacrotask();
      assert.deepEqual(calls, [
        ...first,
        ...first.map(([path]) => [path, 37100]),
      ]);
      assert.deepEqual(failures, [issue, issue]);
    } finally {
      stop();
      client.dispose();
    }
  });
}

test("visibility while a successful projection awaits stays fresh at the response deadline", async (t) => {
  t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 100 });
  const ready = deferred(),
    release = deferred(),
    doc = visibleDocument();
  const calls: number[] = [],
    fresh: boolean[] = [],
    seen: number[] = [];
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async () => {
      calls.push(Date.now());
      return responseWithRetryAfter(
        { ...pollBinding, policy_epoch: "one", items: [] },
        31,
      );
    },
    pollBinding,
  );
  const stop = poll(
    {
      source: (req) => {
        fresh.push(req.fresh);
        return client.registration(req);
      },
      project: async (page: { policy_epoch: string }) => {
        const wait = client.observation("registration")!.retryAfter;
        ready.resolve();
        await release.promise;
        return { state: page.policy_epoch, terminal: false, retryAfter: wait };
      },
    },
    (_, at) => seen.push(at),
    unexpected,
    doc,
  );
  try {
    await ready.promise;
    dispatchVisibilityChange(doc);
    await nextMacrotask();
    assert.deepEqual(calls, [100]);
    t.mock.timers.tick(30000);
    release.resolve();
    await nextMacrotask();
    assert.deepEqual(seen, [30100]);
    t.mock.timers.tick(999);
    await nextMacrotask();
    assert.deepEqual(calls, [100]);
    t.mock.timers.tick(1);
    await nextMacrotask();
    assert.deepEqual(calls, [100, 31100]);
    assert.deepEqual(fresh, [false, true]);
    assert.deepEqual(seen, [30100, 31100]);
  } finally {
    release.resolve();
    stop();
    client.dispose();
  }
});

test("a sibling response completed after Promise.all rejects extends the pending fresh read", async (t) => {
  t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 100 });
  const doc = visibleDocument(),
    late = deferred();
  const calls: [string, number][] = [],
    fresh: boolean[] = [];
  const failures: ReturnType<typeof failureDetails>[] = [];
  const client = new WorkbenchClient("scope", "csrf", async (path) => {
    const cursor = new URL(
      String(path),
      "https://fixture.invalid",
    ).searchParams.get("cursor");
    if (!cursor) return jsonResponse(emptyCapabilityPage);
    calls.push([cursor, Date.now()]);
    if (cursor === "slow") {
      await late.promise;
      return responseWithRetryAfter(emptyCapabilityPage, 37);
    }
    return responseWithRetryAfter(capacityProblem, 5, 429);
  });
  await client.capabilities();
  const stop = poll(
    async (req) => {
      fresh.push(req.fresh);
      const [page] = await Promise.all(
        ["fast", "slow"].map((cursor) => client.capabilities({ cursor }, req)),
      );
      return terminalObservation(page!);
    },
    unexpected,
    (e) => failures.push(failureDetails(e)),
    doc,
  );
  try {
    await nextMacrotask();
    assert.deepEqual(failures, [
      { status: 429, retryAfter: 5000, problem: capacityProblem },
    ]);
    dispatchVisibilityChange(doc);
    t.mock.timers.tick(3000);
    late.resolve();
    await nextMacrotask();
    t.mock.timers.tick(2000);
    await nextMacrotask();
    const first = [
      ["fast", 100],
      ["slow", 100],
    ];
    assert.deepEqual(calls, first);
    t.mock.timers.tick(34999);
    await nextMacrotask();
    assert.deepEqual(calls, first);
    t.mock.timers.tick(1);
    await nextMacrotask();
    assert.deepEqual(calls, [...first, ["fast", 40100], ["slow", 40100]]);
    assert.deepEqual(fresh, [false, true]);
  } finally {
    late.resolve();
    stop();
    client.dispose();
  }
});

test("a later poll checks its exact query, while ordinary direct GETs remain available", async (t) => {
  t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 100 });
  const calls: [string, number][] = [];
  const client = new WorkbenchClient("scope", "csrf", async (path) => {
    const cursor = new URL(
      String(path),
      "https://fixture.invalid",
    ).searchParams.get("cursor")!;
    calls.push([cursor, Date.now()]);
    return responseWithRetryAfter(
      emptyCapabilityPage,
      calls.length === 1 ? 19 : 0,
    );
  });
  const same = { cursor: "one", limit: 2 };
  await client.capabilities(same);
  const seen: number[] = [];
  const subscribe = (cursor: string) =>
    poll(
      {
        source: (req) => client.capabilities({ limit: 2, cursor }, req),
        project: terminalObservation,
      },
      (_, at) => seen.push(at),
      unexpected,
      visibleDocument(),
    );
  const stops = [subscribe("one"), subscribe("two"), subscribe("one")];
  try {
    stops[2]!();
    await nextMacrotask();
    assert.deepEqual(calls, [
      ["one", 100],
      ["two", 100],
    ]);
    t.mock.timers.tick(1100);
    await client.capabilities(same);
    t.mock.timers.tick(17899);
    await nextMacrotask();
    assert.deepEqual(calls, [
      ["one", 100],
      ["two", 100],
      ["one", 1200],
    ]);
    t.mock.timers.tick(1);
    await nextMacrotask();
    assert.deepEqual(calls.at(-1), ["one", 19100]);
    assert.deepEqual(seen, [100, 19100]);
  } finally {
    stops.forEach((stop) => stop());
    client.dispose();
  }
});

for (const absolute of [false, true]) {
  test(`a delayed 429 retains its own ${absolute ? "HTTP date" : "seconds"} across body and callback waits`, async (t) => {
    t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 1000 });
    const attached = deferred(),
      caught = deferred(),
      release = deferred();
    const doc = visibleDocument(),
      calls: number[] = [],
      flags: boolean[] = [];
    const errors: ReturnType<typeof failureDetails>[] = [];
    let stream!: ReadableStreamDefaultController<Uint8Array>;
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async () => {
        calls.push(Date.now());
        if (calls.length > 1) return registrationResponse("one");
        return new Response(
          new ReadableStream<Uint8Array>(
            {
              pull(controller) {
                stream = controller;
                attached.resolve();
              },
            },
            { highWaterMark: 0 },
          ),
          {
            status: 429,
            headers: {
              "Content-Type": "application/problem+json",
              "Retry-After": absolute ? new Date(21000).toUTCString() : "20",
            },
          },
        );
      },
      pollBinding,
    );
    const stop = poll(
      async (req) => {
        flags.push(req.fresh);
        try {
          return terminalObservation(await client.registration(req));
        } catch (error) {
          caught.resolve();
          await release.promise;
          throw error;
        }
      },
      () => {},
      (e) => errors.push(failureDetails(e)),
      doc,
    );
    try {
      await attached.promise;
      t.mock.timers.tick(8000);
      stream.enqueue(new TextEncoder().encode(JSON.stringify(capacityProblem)));
      stream.close();
      await caught.promise;
      dispatchVisibilityChange(doc);
      await nextMacrotask();
      assert.deepEqual(calls, [1000]);
      t.mock.timers.tick(6000);
      release.resolve();
      await nextMacrotask();
      assert.deepEqual(errors, [
        { status: 429, retryAfter: 20000, problem: capacityProblem },
      ]);
      const deadline = absolute ? 21000 : 29000;
      t.mock.timers.tick(deadline - 15000 - 1);
      await nextMacrotask();
      assert.deepEqual(calls, [1000]);
      t.mock.timers.tick(1);
      await nextMacrotask();
      assert.deepEqual(calls, [1000, deadline]);
      assert.deepEqual(flags, [false, true]);
    } finally {
      release.resolve();
      stop();
      client.dispose();
    }
  });
}
