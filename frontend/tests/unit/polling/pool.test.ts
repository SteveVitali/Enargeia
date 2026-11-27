// Shared reads: coalesced callers get one GET and independent, intact copies of its outcome.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  poll,
  type PollRequest,
  WorkbenchClient,
} from "../../../src/workbench-client.ts";
import {
  REGISTRATION_PATH,
  deferred,
  dependencyProblem,
  dependencyRefusal,
  emptyCapabilityPage,
  failureDetails,
  jsonResponse,
  nextMacrotask,
  observeFailure,
  pollBinding,
  registrationResponse,
  terminalObservation,
  visibleDocument,
} from "../client-fakes.ts";

test("overlapping registration polls share the outcome across epoch changes and invalid pages", async () => {
  const binding = { stage: "O208", version: "pinned" };
  let page = { ...binding, items: [], policy_epoch: "first" };
  let calls = 0;
  const c = new WorkbenchClient(
    "scope",
    "csrf",
    async () => {
      calls++;
      return jsonResponse(page);
    },
    binding,
  );
  await c.registration();
  page = { ...page, policy_epoch: "second" };
  const both = await Promise.all([c.registration(), c.registration()]);
  assert.deepEqual(both, [page, page]);
  page = { ...page, version: "unrelated" };
  const errors = await Promise.allSettled([c.registration(), c.registration()]);
  assert.deepEqual(
    errors.map((r) => r.status === "rejected" && r.reason.status),
    [502, 502],
  );
  assert.equal(calls, 3);
});

test("coalesced callers and later polls own independent nested Problem data", async () => {
  let calls = 0;
  const client = new WorkbenchClient(
    "scope",
    "token",
    async () => {
      calls++;
      return dependencyRefusal();
    },
    { stage: "O208", version: "fixture" },
  );
  const doc = visibleDocument();
  try {
    const first = client.registration();
    const second = client.registration();
    assert.equal(first, second);
    const consume = first.catch((error: unknown) => {
      const problem = failureDetails(error).problem;
      assert.ok(problem);
      assert.equal(problem.next_operation_ids.shift(), "check_status");
      problem.field_errors[0]!.code = "consumed";
    });
    await consume;
    const expected = {
      status: 503,
      retryAfter: 23000,
      problem: dependencyProblem,
    };
    assert.deepEqual(await second.catch(failureDetails), expected);
    const observed = await observeFailure(
      (request) => client.registration(request),
      doc,
    ).failure;
    assert.deepEqual(failureDetails(observed), expected);
    assert.equal(calls, 1);
  } finally {
    client.dispose();
  }
});

test("coalesced successes keep nested registration and capability data intact", async () => {
  let calls = 0;
  const client = new WorkbenchClient(
    "scope",
    "token",
    async (path) => {
      calls++;
      if (path === REGISTRATION_PATH) return registrationResponse("one");
      return jsonResponse({
        ...emptyCapabilityPage,
        omission_codes: ["z", "a"],
      });
    },
    pollBinding,
  );
  try {
    const first = client.capabilities(),
      peer = client.capabilities();
    assert.equal(first, peer);
    const codes = (await first).omission_codes;
    assert.deepEqual(codes.toSorted(), ["a", "z"]);
    assert.throws(() => Array.prototype.sort.call(codes), TypeError);
    assert.deepEqual((await peer).omission_codes, ["z", "a"]);
    const reg = client.registration(),
      other = client.registration();
    assert.equal(reg, other);
    const items = (await reg).items;
    assert.throws(() => Array.prototype.push.call(items, {}), TypeError);
    assert.deepEqual((await other).items, []);
    assert.equal(calls, 2);
  } finally {
    client.dispose();
  }
});

test("direct and polling subscribers receive stable transport errors from one failed GET", async () => {
  const original = new TypeError("Network request failed", {
    cause: { route: ["registration"] },
  });
  const release = deferred(),
    doc = visibleDocument();
  let calls = 0;
  const client = new WorkbenchClient(
    "scope",
    "token",
    async () => {
      calls++;
      await release.promise;
      throw original;
    },
    pollBinding,
  );
  const first = client.registration();
  assert.equal(first, client.registration());
  const direct = first.catch((error: unknown) => {
    assert.ok(error instanceof TypeError);
    Reflect.set(error, "message", "another display");
    (error.cause as { route: string[] }).route.pop();
    return error;
  });
  const events: unknown[] = [];
  const stops = [0, 1].map(() =>
    poll(
      {
        source: (request) => client.registration(request),
        project: terminalObservation,
      },
      assert.fail,
      (error) => {
        assert.ok(error instanceof TypeError);
        events.push([error.message, structuredClone(error.cause)]);
        error.message = "changed here";
        (error.cause as { route: string[] }).route.pop();
      },
      doc,
    ),
  );
  try {
    release.resolve();
    await nextMacrotask();
    assert.ok((await direct) instanceof TypeError);
    const expected = ["Network request failed", { route: ["registration"] }];
    assert.deepEqual(events, [expected, expected]);
    assert.deepEqual(original.cause, { route: ["registration"] });
    assert.equal(calls, 1);
  } finally {
    stops.forEach((stop) => stop());
    client.dispose();
  }
});

test("subscribers can consume fresh class projections of one shared page", async () => {
  class Display {
    readonly #labels = ["ready"];
    readonly state: string;
    readonly terminal = true;
    readonly retryAfter = 0;
    constructor(page: { policy_epoch: string }) {
      this.state = page.policy_epoch;
    }
    takeLabel() {
      return this.#labels.pop();
    }
  }
  let calls = 0;
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async () => {
      calls++;
      return registrationResponse("current");
    },
    pollBinding,
  );
  const doc = visibleDocument(),
    labels: (string | undefined)[] = [];
  const source = (req: PollRequest) => client.registration(req);
  const stops = [0, 1].map(() =>
    poll(
      { source, project: (page) => new Display(page) },
      (value: Display) => labels.push(value.takeLabel()),
      (failure) => assert.fail(String(failure)),
      doc,
    ),
  );
  try {
    await nextMacrotask();
    assert.deepEqual(labels, ["ready", "ready"]);
    assert.equal(calls, 1);
  } finally {
    stops.forEach((stop) => stop());
    client.dispose();
  }
});

test("pending capability reads share exactly the same named parameters and values", async () => {
  const release = deferred();
  let gets = 0;
  const client = new WorkbenchClient("scope", "csrf", async () => {
    const id = ++gets;
    if (id > 1) await release.promise;
    return jsonResponse({ ...emptyCapabilityPage, next_cursor: String(id) });
  });
  await client.capabilities(); // Establish the epoch before starting independent reads.
  const params = { limit: 50, cursor: "a&b", filter_ref: "x+y" };
  try {
    const first = client.capabilities(params);
    const reordered = client.capabilities({
      filter_ref: params.filter_ref,
      cursor: params.cursor,
      limit: params.limit,
    });
    const neighbors = [
      { ...params, cursor: "a+b" },
      { ...params, filter_ref: "x y" },
      { ...params, limit: 49 },
      { cursor: params.cursor, filter_ref: params.filter_ref },
    ].map((query) => client.capabilities(query));
    release.resolve();
    const pages = await Promise.all([first, reordered, ...neighbors]);
    assert.ok(
      first === reordered,
      "equivalent pending queries share one promise",
    );
    assert.deepEqual(
      pages.map((p) => p.next_cursor),
      ["2", "2", "3", "4", "5", "6"],
    );
    assert.equal(gets, 6);
  } finally {
    release.resolve();
    client.dispose();
  }
});
