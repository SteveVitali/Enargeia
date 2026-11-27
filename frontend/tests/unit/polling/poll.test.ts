// The poll loop's delivery: terminal refusals, failure reasons, callbacks that reset or refresh the
// session, and projections of retired reads.
import assert from "node:assert/strict";
import { test } from "node:test";
import { capabilityRead } from "../../../src/wire.generated.ts";
import {
  poll,
  type PollRequest,
  ReadError,
  WorkbenchClient,
} from "../../../src/workbench-client.ts";
import {
  REGISTRATION_PATH,
  dependencyProblem,
  dependencyRefusal,
  failureDetails,
  jsonResponse,
  nextMacrotask,
  observeFailure,
  visibleDocument,
} from "../client-fakes.ts";

test("refresh and later polls report the terminal response that retired the client", async () => {
  const binding = { stage: "O208", version: "catalog" };
  const page = { ...binding, policy_epoch: "current", items: [] };
  for (const [status, code] of [
    [503, "current_authority_unknown"],
    [403, "forbidden"],
    [404, "absent"],
    [401, "unauthenticated"],
  ] as const) {
    let calls = 0,
      cancels = 0,
      notices = 0;
    const problem = {
      type: "urn:enargeia:engine:error",
      status,
      code,
      detail: "Unavailable",
      request_id: "fixture",
      operation_id: capabilityRead.operation,
      retryable: false,
      next_operation_ids: [],
      field_errors: [],
    };
    let finish!: () => void, attach!: () => void;
    const attached = new Promise<void>((resolve) => {
      attach = resolve;
    });
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async () => {
        if (++calls !== 2) return jsonResponse(page);
        return new Response(
          new ReadableStream<Uint8Array>(
            {
              pull(controller) {
                finish = () => {
                  controller.enqueue(
                    new TextEncoder().encode(JSON.stringify(problem)),
                  );
                  controller.close();
                };
                attach();
              },
              cancel() {
                cancels++;
              },
            },
            { highWaterMark: 0 },
          ),
          {
            status,
            headers: {
              "Content-Type": capabilityRead.problem,
              "Retry-After": "19",
            },
          },
        );
      },
      binding,
    );
    assert.deepEqual(await client.registration(), page);
    const unbind = client.onAuthorityChange(() => {
      notices++;
      client.close();
    });
    const doc = visibleDocument();
    let polls = 0;
    const read = (fresh: PollRequest) => {
      polls++;
      return client.registration(fresh);
    };
    const pending = observeFailure(read, doc);
    try {
      await attached;
      assert.equal(client.observation("registration"), undefined);
      doc.dispatchEvent(new Event("visibilitychange"));
      await assert.rejects(
        client.registration(true),
        (e: unknown) => e instanceof ReadError && e.status === 401,
      );
      if (!cancels) finish();
      const error = await pending.failure;
      assert.ok(error instanceof ReadError);
      assert.equal(error.status, status);
      assert.deepEqual(error.problem, problem);
      assert.equal(error.retryAfter, 19000);
      const settled = await observeFailure(read, doc).failure;
      assert.deepEqual(failureDetails(settled), failureDetails(error));
      assert.equal(cancels, 0);
      assert.equal(notices, 1);
      const completedPolls = polls;
      doc.dispatchEvent(new Event("visibilitychange"));
      assert.equal(polls, completedPolls);
      assert.equal(calls, 2);
      // Queue a stopped read, then explicitly dispose before its poll consumes the error.
      const disposed = observeFailure(read, doc);
      client.dispose();
      const cleared = await disposed.failure;
      assert.deepEqual(failureDetails(cleared), {
        status: 401,
        retryAfter: 0,
        problem: undefined,
      });
      unbind();
      client.reset("new", "token", binding);
      assert.deepEqual(await client.registration(true), page);
      assert.equal(calls, 3);
    } finally {
      pending.stop();
      unbind();
      client.dispose();
    }
  }
});

test("a capability poll learns why its sibling retired the shared read scope", async () => {
  let attach!: () => void;
  const attached = new Promise<void>((resolve) => {
    attach = resolve;
  });
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async (path) =>
      path === REGISTRATION_PATH
        ? new Response(null, { status: 403, headers: { "Retry-After": "7" } })
        : new Response(
            new ReadableStream({ pull: attach }, { highWaterMark: 0 }),
            { headers: { "Content-Type": "application/json" } },
          ),
    { stage: "O208", version: "catalog" },
  );
  const doc = visibleDocument();
  const observe = () =>
    observeFailure((request) => client.capabilities({}, request), doc).failure;
  try {
    const inFlight = observe();
    await attached;
    const refusal = await client.registration().catch((e: unknown) => e);
    assert.ok(
      refusal instanceof ReadError &&
        refusal.status === 403 &&
        refusal.retryAfter === 7000,
    );
    assert.deepEqual(failureDetails(await inFlight), failureDetails(refusal));
    assert.deepEqual(failureDetails(await observe()), failureDetails(refusal));
    client.reset("", "");
    const explicit = await observe();
    assert.ok(
      explicit instanceof ReadError &&
        explicit.status === 401 &&
        !explicit.problem,
    );
  } finally {
    client.dispose();
  }
});

for (const firstStatus of [200, 503]) {
  test(`a poll callback for HTTP ${firstStatus} can refresh a replacement session`, async () => {
    const binding = { stage: "O208", version: "catalog" };
    const observed: string[] = [];
    let reads = 0;
    const client = new WorkbenchClient(
      "scope",
      "token",
      async () => {
        if (++reads === 1 && firstStatus === 503)
          return new Response(null, { status: firstStatus });
        return jsonResponse({
          ...binding,
          policy_epoch: reads === 1 ? "old" : "replacement",
          items: [],
        });
      },
      binding,
    );
    const doc = visibleDocument();
    const replace = () => {
      client.reset("replacement", "new", binding);
      doc.dispatchEvent(new Event("visibilitychange"));
    };
    const stop = poll(
      async (fresh) => {
        const page = await client.registration(fresh);
        return { state: page.policy_epoch, terminal: true, retryAfter: 0 };
      },
      (value) => {
        observed.push(value.state);
        if (value.state === "old") replace();
      },
      (error) => {
        assert.ok(error instanceof ReadError && error.status === 503);
        replace();
      },
      doc,
    );
    try {
      await nextMacrotask();
      assert.equal(reads, 2);
      assert.equal(client.observation("registration")?.status, 200);
      assert.deepEqual(
        observed,
        firstStatus === 200 ? ["old", "replacement"] : ["replacement"],
      );
    } finally {
      stop();
      client.dispose();
    }
  });
}

for (const initialStatus of [200, 503]) {
  test(`coalesced HTTP ${initialStatus} polls keep the replacement after callback delivery`, async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
    const binding = { stage: "O208", version: "fixture" };
    const page = { ...binding, items: [], policy_epoch: "replacement" };
    const calls: string[] = [];
    const client = new WorkbenchClient(
      "scope",
      "first",
      async (_, init) => {
        const token = new Headers(init?.headers).get(capabilityRead.csrf)!;
        calls.push(token);
        if (token === "second") return jsonResponse(page);
        return initialStatus === 503
          ? dependencyRefusal()
          : jsonResponse({ ...page, policy_epoch: "first" });
      },
      binding,
    );
    const doc = visibleDocument();
    const events: (string | number)[][] = [[], []];
    const failures: ReturnType<typeof failureDetails>[] = [];
    let replacement: ReturnType<WorkbenchClient["registration"]> | undefined;
    const stops = events.map((seen, index) => {
      const record = (v: string | number) => {
        seen.push(v);
        if (!index && seen.length === 1) {
          client.reset("renewed", "second", binding);
          replacement = client.registration();
        }
      };
      return poll(
        {
          source: async (fresh) => {
            // A read may start after its caller has yielded.
            await Promise.resolve();
            return client.registration(fresh);
          },
          project: async (page) => {
            // A projection may yield again and return only scalar state.
            await Promise.resolve();
            return { state: page.policy_epoch, terminal: true, retryAfter: 0 };
          },
        },
        (value) => record(value.state),
        (error) => {
          const failure = failureDetails(error);
          failures.push(failure);
          record(failure.status);
        },
        doc,
      );
    });
    try {
      await nextMacrotask();
      assert.deepEqual(await replacement, page);
      assert.deepEqual(calls, ["first", "second"]);
      assert.deepEqual(events, [
        [initialStatus === 503 ? 503 : "first"],
        [409],
      ]);
      const superseded = { status: 409, problem: undefined, retryAfter: 0 };
      const refused = {
        status: 503,
        problem: dependencyProblem,
        retryAfter: 23000,
      };
      assert.deepEqual(
        failures,
        initialStatus === 503 ? [refused, superseded] : [superseded],
      );
      // Existing periodic cadence, with no synthetic visibility event or retry.
      t.mock.timers.tick(2000);
      await nextMacrotask();
      assert.deepEqual(events, [
        [initialStatus === 503 ? 503 : "first", "replacement"],
        [409, "replacement"],
      ]);
      assert.deepEqual(calls, ["first", "second", "second"]);
      assert.equal(client.observation("registration")?.status, 200);
    } finally {
      stops.forEach((stop) => stop());
      client.dispose();
    }
  });
}

test("a delayed source cannot hand a retired success to the projection", async () => {
  const binding = { stage: "O208", version: "fixture" };
  const page = { ...binding, items: [], policy_epoch: "first" };
  const client = new WorkbenchClient(
    "scope",
    "token",
    async () => jsonResponse(page),
    binding,
  );
  const doc = visibleDocument();
  const projected: string[] = [];
  const observed: (string | number)[] = [];
  const stop = poll(
    {
      source: async (fresh) => {
        const result = await client.registration(fresh);
        client.reset("renewed", "new", binding);
        return result;
      },
      project: (result) => {
        projected.push(result.policy_epoch);
        return { state: result.policy_epoch, terminal: true, retryAfter: 0 };
      },
    },
    (value) => observed.push(value.state),
    (failure) => observed.push(failureDetails(failure).status),
    doc,
  );
  try {
    await nextMacrotask();
    assert.deepEqual(projected, []);
    assert.deepEqual(observed, [409]);
    assert.deepEqual(await client.registration(), page);
  } finally {
    stop();
    client.dispose();
  }
});
