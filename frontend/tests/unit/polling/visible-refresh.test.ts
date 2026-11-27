// Visible refresh: a visibility transition starts one fresh read per resource that current
// subscribers share, and later events or peers cannot steal it.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  poll,
  type PollRequest,
  ReadError,
  WorkbenchClient,
} from "../../../src/workbench-client.ts";
import {
  REGISTRATION_PATH,
  deferred,
  dependencyProblem,
  dependencyRefusal,
  dispatchVisibilityChange,
  emptyCapabilityPage,
  failureDetails,
  jsonResponse,
  nextMacrotask,
  pollBinding,
  registrationResponse,
  responseWithRetryAfter,
  terminalObservation,
  unexpected,
  visibleDocument,
} from "../client-fakes.ts";

test("visible generation makes a second physical registration read", async () => {
  const binding = { stage: "O208", version: "pinned" };
  const replies: ((r: Response) => void)[] = [];
  const c = new WorkbenchClient(
    "scope",
    "csrf",
    () => new Promise<Response>((resolve) => replies.push(resolve)),
    binding,
  );
  const visible = Object.assign(new EventTarget(), { hidden: true });
  const seen: string[] = [];
  const stop = poll(
    async (fresh) => {
      const page = await c.registration(fresh);
      return { state: page.policy_epoch, terminal: false, retryAfter: 0 };
    },
    (value) => seen.push(value.state),
    () => seen.push("failed"),
    visible,
  );
  try {
    assert.equal(replies.length, 1);
    visible.hidden = false;
    visible.dispatchEvent(new Event("visibilitychange"));
    assert.equal(replies.length, 2);
    replies[0]!(
      jsonResponse({ ...binding, items: [], policy_epoch: "before" }),
    );
    replies[1]!(
      jsonResponse({ ...binding, items: [], policy_epoch: "visible" }),
    );
    await nextMacrotask();
    assert.deepEqual(seen, ["visible"]);
  } finally {
    stop();
    c.close();
  }
});

test("two resources in a visible projection share its fresh client generation", async () => {
  let calls = 0;
  const client = new WorkbenchClient("scope", "token", async () => {
    calls++;
    return jsonResponse(emptyCapabilityPage);
  });
  const doc = visibleDocument(),
    seen: (string | number)[] = [];
  const read = (cursor: string, request: PollRequest) =>
    client.capabilities({ cursor }, request);
  await client.capabilities();
  const stop = poll(
    async (request) => {
      const [left, right] = await Promise.all([
        read("left", request),
        read("right", request),
      ]);
      return {
        state: left.policy_epoch + right.policy_epoch,
        terminal: false,
        retryAfter: 0,
      };
    },
    (value) => seen.push(value.state),
    (error) => seen.push(failureDetails(error).status),
    doc,
  );
  try {
    await nextMacrotask();
    doc.dispatchEvent(new Event("visibilitychange"));
    await nextMacrotask();
    assert.deepEqual(seen, ["11", "11"]);
    assert.equal(calls, 5);
  } finally {
    stop();
    client.dispose();
  }
});

test("one visible transition shares each current resource across asynchronous subscribers", async () => {
  const doc = visibleDocument(),
    delayed = deferred(),
    projected = deferred();
  const calls: string[] = [],
    events: (string | number)[][] = [[], []];
  const client = new WorkbenchClient(
    "scope",
    "token",
    async (path) => {
      calls.push(String(path));
      return path === REGISTRATION_PATH
        ? registrationResponse(emptyCapabilityPage.policy_epoch)
        : jsonResponse(emptyCapabilityPage);
    },
    pollBinding,
  );
  await client.registration();
  const stops = events.map((seen, index) =>
    poll(
      async (request) => {
        if (index === 1 && request.fresh) await delayed.promise;
        const [page, caps] = await Promise.all([
          client.registration(request),
          client.capabilities({ limit: 1 }, request),
        ]);
        if (index === 0 && request.fresh) await projected.promise;
        return {
          state: page.policy_epoch + caps.policy_epoch,
          terminal: false,
          retryAfter: 0,
        };
      },
      (value) => seen.push(value.state),
      (error) => seen.push(failureDetails(error).status),
      doc,
    ),
  );
  try {
    await nextMacrotask();
    const event = new Event("visibilitychange");
    doc.hidden = true;
    doc.dispatchEvent(event);
    doc.hidden = false;
    doc.dispatchEvent(event);
    await nextMacrotask();
    delayed.resolve();
    await nextMacrotask();
    projected.resolve();
    await nextMacrotask();
    assert.deepEqual(events, [
      ["11", "11"],
      ["11", "11"],
    ]);
    assert.equal(calls.length, 5);
    doc.dispatchEvent(event);
    await nextMacrotask();
    assert.deepEqual(events, [
      ["11", "11", "11"],
      ["11", "11", "11"],
    ]);
    assert.equal(calls.length, 7);
    stops[0]!();
    doc.dispatchEvent(event);
    await nextMacrotask();
    assert.deepEqual(events, [
      ["11", "11", "11"],
      ["11", "11", "11", "11"],
    ]);
    assert.equal(calls.length, 9);
  } finally {
    projected.resolve();
    delayed.resolve();
    stops.forEach((stop) => stop());
    client.dispose();
  }
});

test("a shared visible refresh respects a peer's later deadline", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 100 });
  const doc = visibleDocument(),
    calls: number[] = [],
    seen: number[][] = [[], []];
  const client = new WorkbenchClient(
    "scope",
    "token",
    async () => {
      calls.push(Date.now());
      return registrationResponse("current");
    },
    pollBinding,
  );
  const stops = seen.map((times, index) =>
    poll(
      {
        source: (request) => client.registration(request),
        project: (page) => ({
          state: page.policy_epoch,
          terminal: false,
          retryAfter: index * 8000,
        }),
      },
      (_, at) => times.push(at),
      (failure) => assert.fail(String(failure)),
      doc,
    ),
  );
  try {
    await nextMacrotask();
    doc.dispatchEvent(new Event("visibilitychange"));
    await nextMacrotask();
    assert.deepEqual(seen, [[100, 100], [100]]);
    stops[0]!();
    doc.dispatchEvent(new Event("visibilitychange"));
    t.mock.timers.tick(7999);
    await nextMacrotask();
    assert.deepEqual(calls, [100, 100]);
    t.mock.timers.tick(1);
    await nextMacrotask();
    assert.deepEqual(calls, [100, 100, 8100]);
    assert.deepEqual(seen[1], [100, 8100]);
  } finally {
    stops.forEach((stop) => stop());
    client.dispose();
  }
});

test("a concurrent manual read supersedes an earlier visible result before projection", async () => {
  const doc = visibleDocument(),
    ready = deferred(),
    finish = deferred();
  let calls = 0;
  const client = new WorkbenchClient(
    "scope",
    "token",
    async () => {
      calls++;
      return registrationResponse("current");
    },
    pollBinding,
  );
  const events: (string | number)[] = [];
  const stop = poll(
    async (request) => {
      const page = await client.registration(request);
      if (request.fresh) {
        ready.resolve();
        await finish.promise;
      }
      return { state: page.policy_epoch, terminal: false, retryAfter: 0 };
    },
    (v) => events.push(v.state),
    (e) => events.push(failureDetails(e).status),
    doc,
  );
  try {
    await nextMacrotask();
    doc.dispatchEvent(new Event("visibilitychange"));
    await ready.promise;
    assert.equal((await client.registration(true)).policy_epoch, "current");
    finish.resolve();
    await nextMacrotask();
    assert.deepEqual(events, ["current", 409]);
    assert.equal(calls, 3);
  } finally {
    finish.resolve();
    stop();
    client.dispose();
  }
});

test("a settled source awaiting projection observes its sibling's current refusal", async () => {
  const ready = deferred(),
    finish = deferred();
  const client = new WorkbenchClient(
    "scope",
    "token",
    async (path) =>
      path === REGISTRATION_PATH
        ? dependencyRefusal()
        : jsonResponse(emptyCapabilityPage),
    pollBinding,
  );
  const events: unknown[] = [];
  const stop = poll(
    {
      source: (request) => client.capabilities({}, request),
      project: async (page) => {
        ready.resolve();
        await finish.promise;
        return terminalObservation(page);
      },
    },
    (v) => events.push(v.state),
    (e) => events.push(failureDetails(e)),
    visibleDocument(),
  );
  try {
    await ready.promise;
    await assert.rejects(client.registration(), ReadError);
    finish.resolve();
    await nextMacrotask();
    assert.deepEqual(events, [
      { status: 503, problem: dependencyProblem, retryAfter: 23000 },
    ]);
  } finally {
    finish.resolve();
    stop();
    client.dispose();
  }
});

test("a queued fresh registration resumes when its genuine epoch is replaced", async (t) => {
  t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 100 });
  const doc = visibleDocument(),
    calls: number[] = [],
    fresh: boolean[] = [];
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async (path) => {
      if (path !== REGISTRATION_PATH)
        return jsonResponse({ ...emptyCapabilityPage, policy_epoch: "new" });
      calls.push(Date.now());
      return calls.length === 1
        ? responseWithRetryAfter(
            { ...pollBinding, items: [], policy_epoch: "old" },
            31,
          )
        : registrationResponse("new");
    },
    pollBinding,
  );
  const stop = poll(
    {
      source: (req) => {
        fresh.push(req.fresh);
        return client.registration(req);
      },
      project: (page: { policy_epoch: string }) => ({
        ...terminalObservation(page),
        terminal: false,
      }),
    },
    () => {},
    unexpected,
    doc,
  );
  try {
    await nextMacrotask();
    dispatchVisibilityChange(doc);
    t.mock.timers.tick(3000);
    await nextMacrotask();
    assert.deepEqual(calls, [100]);
    await client.capabilities();
    await nextMacrotask();
    t.mock.timers.tick(1);
    await nextMacrotask();
    assert.deepEqual(calls, [100, 3101]);
    assert.deepEqual(fresh, [false, true]);
  } finally {
    stop();
    client.dispose();
  }
});

test("hiding a later subscriber preserves the fresh GET it is already waiting to send", async (t) => {
  t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 100 });
  const calls: number[] = [],
    completed: boolean[] = [];
  const doc = visibleDocument();
  const client = new WorkbenchClient("scope", "csrf", async () => {
    calls.push(Date.now());
    return responseWithRetryAfter(
      emptyCapabilityPage,
      calls.length === 1 ? 41 : 0,
    );
  });
  await client.capabilities();
  const stop = poll(
    async (request) => {
      const page = await client.capabilities({}, request);
      completed.push(request.fresh);
      return terminalObservation(page);
    },
    () => {},
    unexpected,
    doc,
  );
  try {
    dispatchVisibilityChange(doc);
    doc.hidden = true;
    doc.dispatchEvent(new Event("visibilitychange"));
    t.mock.timers.tick(30000);
    await nextMacrotask();
    assert.deepEqual(calls, [100]);
    t.mock.timers.tick(11000);
    await nextMacrotask();
    assert.deepEqual(calls, [100, 41100]);
    assert.deepEqual(completed, [true]);
  } finally {
    stop();
    client.dispose();
  }
});

test("a peer waking just after the shared fresh GET validates can join that delivery", async (t) => {
  t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 100 });
  const calls: number[] = [],
    seen: number[][] = [[], []];
  const doc = visibleDocument();
  const client = new WorkbenchClient("scope", "csrf", async () => {
    calls.push(Date.now());
    return responseWithRetryAfter(emptyCapabilityPage, 31);
  });
  const stops = seen.map((events) =>
    poll(
      {
        source: (request) => client.capabilities({}, request),
        project: (page: { policy_epoch: string }) => ({
          ...terminalObservation(page),
          terminal: false,
          retryAfter: 31000,
        }),
      },
      (_, at) => events.push(at),
      unexpected,
      doc,
    ),
  );
  try {
    await nextMacrotask();
    // Model two browser timer tasks with a response microtask checkpoint between them.
    // Only stagger the second deadline wake by one millisecond.
    let installed = 0;
    const original = globalThis.setTimeout;
    const stagger = t.mock.method(
      globalThis,
      "setTimeout",
      (fn: () => void, ms: number) =>
        original(fn, ms === 31000 && ++installed === 2 ? ms + 1 : ms),
    );
    dispatchVisibilityChange(doc);
    stagger.mock.restore();
    t.mock.timers.tick(31000);
    await nextMacrotask();
    t.mock.timers.tick(1);
    await nextMacrotask();
    assert.deepEqual(calls, [100, 31100]);
    assert.deepEqual(seen, [
      [100, 31100],
      [100, 31101],
    ]);
  } finally {
    stops.forEach((stop) => stop());
    client.dispose();
  }
});

for (const laterEvent of [false, true]) {
  test(`staggered visible resources keep their own GETs (later event: ${laterEvent})`, async (t) => {
    t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 1000 });
    const doc = visibleDocument();
    const release = deferred();
    const starts = new Map<string, number[]>();
    const pending: AbortSignal[] = [];
    const client = new WorkbenchClient("scope", "csrf", async (url, init) => {
      const cursor = new URL(String(url), "http://localhost").searchParams.get(
        "cursor",
      );
      if (!cursor) return jsonResponse(emptyCapabilityPage);
      const times = starts.get(cursor) ?? [];
      times.push(Date.now());
      starts.set(cursor, times);
      if (cursor === "A" && times.length > 1) {
        assert.ok(init?.signal);
        pending.push(init.signal);
        await release.promise;
      }
      const delay = times.length === 1 ? ({ B: 7, C: 11 }[cursor] ?? 0) : 0;
      return responseWithRetryAfter(emptyCapabilityPage, delay);
    });
    await client.capabilities();
    const cursors = ["A", "B", "B", "C"];
    const observed = cursors.map(() => [] as string[]);
    const stops = cursors.map((cursor, index) =>
      poll(
        async (request) => ({
          ...terminalObservation(
            await client.capabilities({ cursor }, request),
          ),
          terminal: request.fresh,
        }),
        (v) => observed[index]!.push(v.state),
        (e) => observed[index]!.push(String(failureDetails(e).status)),
        doc,
      ),
    );
    try {
      await nextMacrotask();
      dispatchVisibilityChange(doc);
      await nextMacrotask();
      t.mock.timers.tick(6999);
      await nextMacrotask();
      assert.deepEqual(starts.get("B"), [1000]);
      t.mock.timers.tick(1);
      await nextMacrotask();
      assert.deepEqual(starts.get("B"), [1000, 8000]);
      assert.deepEqual(
        pending.map((s) => s.aborted),
        [false],
        "B's due GET preserves A",
      );
      if (laterEvent) {
        dispatchVisibilityChange(doc);
        assert.deepEqual(
          pending.map((s) => s.aborted),
          [true, false],
        );
      } else {
        release.resolve();
        await nextMacrotask();
      }
      t.mock.timers.tick(3999);
      await nextMacrotask();
      assert.deepEqual(starts.get("C"), [1000]);
      t.mock.timers.tick(1);
      await nextMacrotask();
      assert.deepEqual(starts.get("C"), [1000, 12000]);
      assert.equal(pending.at(-1)?.aborted, false);
      release.resolve();
      await nextMacrotask();
      assert.deepEqual(
        starts.get("A"),
        laterEvent ? [1000, 1000, 8000] : [1000, 1000],
      );
      assert.deepEqual(
        observed,
        cursors.map(() => ["1", "1"]),
      );
    } finally {
      release.resolve();
      stops.forEach((stop) => stop());
      client.dispose();
    }
  });
}

for (const replaceEpoch of [false, true]) {
  test(`first-bind waiters can join a visible result through renewed delay (epoch changes: ${replaceEpoch})`, async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1000 });
    const doc = visibleDocument(),
      held = deferred();
    const calls: number[] = [],
      seen: number[][] = [[], []];
    const client = new WorkbenchClient("scope", "csrf", async () => {
      calls.push(Date.now());
      return responseWithRetryAfter(
        {
          ...emptyCapabilityPage,
          policy_epoch: replaceEpoch && calls.length > 1 ? "next" : "1",
        },
        7,
      );
    });
    await client.capabilities();
    const stops = seen.map((row, index) =>
      poll(
        {
          source: (req) => client.capabilities({}, req),
          project: async (page) => {
            if (!index) await held.promise;
            return terminalObservation(page);
          },
        },
        (_, at) => row.push(at),
        unexpected,
        doc,
      ),
    );
    try {
      let armed = 0;
      const timer = globalThis.setTimeout;
      const stagger = t.mock.method(
        globalThis,
        "setTimeout",
        (fn: () => void, ms: number) =>
          timer(fn, ms === 7000 && ++armed === 2 ? ms + 1 : ms),
      );
      dispatchVisibilityChange(doc);
      stagger.mock.restore();
      t.mock.timers.tick(6999);
      await nextMacrotask();
      assert.deepEqual(calls, [1000]);
      t.mock.timers.tick(1);
      await nextMacrotask();
      t.mock.timers.tick(1);
      await nextMacrotask();
      assert.deepEqual(calls, [1000, 8000]);
      assert.equal(
        seen[1]!.length,
        1,
        "the peer receives the already projected result at its first wake",
      );
      assert.deepEqual(seen[0], []);
      held.resolve();
      await nextMacrotask();
      assert.deepEqual(seen[0], [8001]);
    } finally {
      held.resolve();
      stops.forEach((stop) => stop());
      client.dispose();
    }
  });
}

for (const phase of ["pending", "projecting", "released"] as const) {
  test(`a delayed visible source meets a newer event with its peer ${phase}`, async () => {
    const older = visibleDocument(),
      newer = visibleDocument();
    const bind = deferred(),
      body = deferred(),
      projection = deferred();
    let gets = 0;
    const signals: AbortSignal[] = [];
    const client = new WorkbenchClient("scope", "csrf", async (_, init) => {
      gets++;
      assert.ok(init?.signal);
      signals.push(init.signal);
      if (gets === 3 && phase === "pending") await body.promise;
      if (gets === 3 && phase === "projecting")
        return responseWithRetryAfter(emptyCapabilityPage, 7);
      return jsonResponse(emptyCapabilityPage);
    });
    await client.capabilities();
    const seen: (string | number)[][] = [[], []];
    const stops = [older, newer].map((doc, i) =>
      poll(
        async (req) => {
          if (!i && req.fresh) await bind.promise;
          const page = await client.capabilities({}, req);
          if (i && req.fresh && phase === "projecting")
            await projection.promise;
          return { ...terminalObservation(page), terminal: req.fresh };
        },
        (v) => seen[i]!.push(v.state),
        (e) => seen[i]!.push(failureDetails(e).status),
        doc,
      ),
    );
    try {
      await nextMacrotask();
      dispatchVisibilityChange(older);
      dispatchVisibilityChange(newer);
      await nextMacrotask();
      assert.equal(gets, 3);
      bind.resolve();
      await nextMacrotask();
      assert.equal(
        signals[2]!.aborted,
        false,
        "older event must not cancel newer transport",
      );
      assert.equal(
        gets,
        phase === "released" ? 4 : 3,
        "only a released result needs another GET",
      );
      body.resolve();
      projection.resolve();
      await nextMacrotask();
      assert.deepEqual(seen, [
        ["1", "1"],
        ["1", "1"],
      ]);
    } finally {
      bind.resolve();
      body.resolve();
      projection.resolve();
      stops.forEach((stop) => stop());
      client.dispose();
    }
  });
}

test("transport reentry keeps the newest visible GET and direct promise for the resource", async () => {
  const doc = visibleDocument(),
    held = deferred();
  const signals: AbortSignal[] = [];
  const events: (string | number)[] = [];
  let joined: ReturnType<WorkbenchClient["capabilities"]> | undefined;
  const client: WorkbenchClient = new WorkbenchClient(
    "scope",
    "csrf",
    async (_, init) => {
      assert.ok(init?.signal);
      signals.push(init.signal);
      if (signals.length === 3) {
        dispatchVisibilityChange(doc);
        joined = client.capabilities();
      }
      if (signals.length >= 3) await held.promise;
      return jsonResponse(emptyCapabilityPage);
    },
  );
  await client.capabilities();
  const stop = poll(
    async (req) => ({
      ...terminalObservation(await client.capabilities({}, req)),
      terminal: req.fresh,
    }),
    (v) => events.push(v.state),
    (e) => events.push(failureDetails(e).status),
    doc,
  );
  try {
    await nextMacrotask();
    dispatchVisibilityChange(doc);
    assert.deepEqual(
      signals.map((s) => s.aborted),
      [false, false, true, false],
    );
    assert.equal(client.capabilities(), joined);
    held.resolve();
    await joined;
    await nextMacrotask();
    assert.deepEqual(events, ["1", "1"]);
  } finally {
    held.resolve();
    stop();
    client.dispose();
  }
});

test("only observers in the refused read generation inherit the terminal Problem", async () => {
  for (const refresh of [false, true]) {
    const held = deferred(),
      docs = [visibleDocument(), visibleDocument()];
    const seen: (string | ReturnType<typeof failureDetails>)[][] = [[], []];
    let refuse = false;
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async () =>
        refuse ? dependencyRefusal() : registrationResponse("current"),
      pollBinding,
    );
    await client.registration();
    const stops = docs.map((doc, i) =>
      poll(
        {
          source: (req) => client.registration(req),
          project: async (page) => {
            if (!i) await held.promise;
            return { ...terminalObservation(page), terminal: false };
          },
        },
        (v) => seen[i]!.push(v.state),
        (e) => seen[i]!.push(failureDetails(e)),
        doc,
      ),
    );
    try {
      await nextMacrotask();
      refuse = true;
      if (refresh) dispatchVisibilityChange(docs[1]!);
      else await assert.rejects(client.registration(), ReadError);
      await nextMacrotask();
      held.resolve();
      await nextMacrotask();
      const terminal = {
        status: 503,
        problem: dependencyProblem,
        retryAfter: 23000,
      };
      assert.deepEqual(seen[0], [
        refresh ? { status: 401, problem: undefined, retryAfter: 0 } : terminal,
      ]);
      assert.deepEqual(seen[1], refresh ? ["current", terminal] : ["current"]);
    } finally {
      held.resolve();
      stops.forEach((stop) => stop());
      client.dispose();
    }
  }
});

for (const phase of ["pending", "projecting"] as const) {
  for (const cursor of ["record", "other"] as const) {
    test(`visible capability read with reordered parameters: ${phase} peer, cursor ${cursor}`, async () => {
      const resume = visibleDocument();
      const release = deferred();
      const signals: AbortSignal[] = [];
      const client = new WorkbenchClient("scope", "csrf", async (_, init) => {
        assert.ok(init?.signal);
        signals.push(init.signal);
        const id = signals.length;
        if (id === 2 && phase === "pending") await release.promise;
        return jsonResponse({
          ...emptyCapabilityPage,
          next_cursor: "page-" + id,
        });
      });
      const updated: string[] = [];
      const older: (string | number)[] = [];
      const stopVisible = poll(
        async (req) => {
          const query = req.fresh
            ? { limit: 2, cursor }
            : { cursor: "initial" };
          const page = await client.capabilities(query, req);
          return {
            state: page.next_cursor!,
            terminal: req.fresh,
            retryAfter: 0,
          };
        },
        (value) => updated.push(value.state),
        unexpected,
        resume,
      );
      await nextMacrotask();
      const stopOlder = poll(
        {
          source: (req) =>
            client.capabilities({ cursor: "record", limit: 2 }, req),
          project: async (page) => {
            await release.promise;
            return { state: page.next_cursor!, terminal: true, retryAfter: 0 };
          },
        },
        (value) => older.push(value.state),
        (err) => older.push(failureDetails(err).status),
        visibleDocument(),
      );
      try {
        await nextMacrotask();
        dispatchVisibilityChange(resume);
        await nextMacrotask();
        const replaced = cursor === "record";
        assert.equal(signals.length, 3);
        assert.equal(signals[1]!.aborted, replaced && phase === "pending");
        assert.deepEqual(updated, ["page-1", "page-3"]);
        release.resolve();
        await nextMacrotask();
        assert.deepEqual(older, replaced ? [409] : ["page-2"]);
      } finally {
        release.resolve();
        stopOlder();
        stopVisible();
        client.dispose();
      }
    });
  }
}

for (const earlyDirect of [false, true]) {
  test(`reordered first-bind peer joins through renewed delay (early direct pending: ${earlyDirect})`, async (t) => {
    t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 100 });
    const doc = visibleDocument(),
      directBody = deferred(),
      bindPeer = deferred(),
      projecting = deferred();
    const starts: number[] = [];
    const seen: number[][] = [[], []];
    const client = new WorkbenchClient("scope", "csrf", async () => {
      starts.push(Date.now());
      const id = starts.length;
      if (earlyDirect && id === 2) await directBody.promise;
      return responseWithRetryAfter(
        { ...emptyCapabilityPage, next_cursor: String(id) },
        7,
      );
    });
    await client.capabilities({ limit: 2, cursor: "record" });
    const stops = seen.map((row, i) =>
      poll(
        {
          source: async (req) => {
            if (i && req.fresh) await bindPeer.promise;
            const query = i
              ? { limit: 2, cursor: "record" }
              : { cursor: "record", limit: 2 };
            return client.capabilities(query, req);
          },
          project: async (page) => {
            if (!i) await projecting.promise;
            return { state: page.next_cursor!, terminal: false, retryAfter: 0 };
          },
        },
        (value) => row.push(Number(value.state)),
        unexpected,
        doc,
      ),
    );
    try {
      dispatchVisibilityChange(doc);
      await nextMacrotask();
      t.mock.timers.tick(1000);
      const direct = earlyDirect
        ? client.capabilities({ limit: 2, cursor: "record" })
        : undefined;
      t.mock.timers.tick(5999);
      await nextMacrotask();
      assert.deepEqual(starts, earlyDirect ? [100, 1100] : [100]);
      t.mock.timers.tick(1);
      await nextMacrotask();
      const firstTwo = [100, earlyDirect ? 1100 : 7100];
      assert.deepEqual(starts, firstTwo);
      directBody.resolve();
      if (direct) assert.equal((await direct).next_cursor, "2");
      await nextMacrotask();
      bindPeer.resolve();
      await nextMacrotask();
      assert.deepEqual(
        seen,
        [[], [2]],
        "the peer joins the observed page immediately",
      );
      projecting.resolve();
      await nextMacrotask();
      dispatchVisibilityChange(doc);
      t.mock.timers.tick(6999);
      await nextMacrotask();
      assert.deepEqual(starts, firstTwo);
      t.mock.timers.tick(1);
      await nextMacrotask();
      assert.deepEqual(starts, [...firstTwo, 14100]);
      assert.deepEqual(seen, [
        [2, 3],
        [2, 3],
      ]);
    } finally {
      directBody.resolve();
      bindPeer.resolve();
      projecting.resolve();
      stops.forEach((stop) => stop());
      client.dispose();
    }
  });
}

test("a visible poll keeps its deadline when a reordered direct GET is sent early", async (t) => {
  t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 100 });
  const doc = visibleDocument(),
    directBody = deferred();
  const starts: number[] = [],
    seen: string[] = [];
  const client = new WorkbenchClient("scope", "csrf", async () => {
    starts.push(Date.now());
    const id = starts.length;
    if (id === 2) await directBody.promise;
    return responseWithRetryAfter(
      { ...emptyCapabilityPage, next_cursor: String(id) },
      id === 1 ? 19 : 0,
    );
  });
  const original = { cursor: "record", limit: 2 };
  await client.capabilities(original);
  const stop = poll(
    async (req) => {
      const page = await client.capabilities(
        { limit: 2, cursor: "record" },
        req,
      );
      return { state: page.next_cursor!, terminal: true, retryAfter: 0 };
    },
    (value) => seen.push(value.state),
    unexpected,
    doc,
  );
  try {
    dispatchVisibilityChange(doc);
    t.mock.timers.tick(1100);
    const direct = client.capabilities(original);
    await nextMacrotask();
    directBody.resolve();
    assert.equal((await direct).next_cursor, "2");
    await nextMacrotask();
    t.mock.timers.tick(17899);
    await nextMacrotask();
    assert.deepEqual(
      seen,
      [],
      "the early direct GET belongs to its direct readers",
    );
    assert.deepEqual(starts, [100, 1200]);
    t.mock.timers.tick(1);
    await nextMacrotask();
    assert.deepEqual(starts, [100, 1200, 19100]);
    assert.deepEqual(seen, ["3"]);
  } finally {
    directBody.resolve();
    stop();
    client.dispose();
  }
});
