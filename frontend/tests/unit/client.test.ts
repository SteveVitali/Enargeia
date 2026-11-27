import assert from "node:assert/strict";
import { test } from "node:test";
import {
  poll,
  pollDelay,
  type PollRequest,
  type Observation,
  ReadError,
  retryDelay,
  strictJSON,
  WorkbenchClient,
} from "../../src/workbench-client.ts";

const wire = {
  items: [],
  next_cursor: null,
  snapshot_ref: { schema_uri: "test", kind: "fixture", id: "only" },
  completeness: "complete_in_frame",
  omission_codes: [],
  policy_epoch: "1",
};
const json = (v: unknown) =>
  new Response(JSON.stringify(v), {
    headers: { "Content-Type": "application/json" },
  });

test("registered GET supplies only same-origin credentials and browser-controlled proof", async () => {
  const c = new WorkbenchClient(
    "session/fixture",
    "masked",
    async (path, init) => {
      assert.equal(
        path,
        "/v1/engine/capabilities?limit=200&cursor=c&filter_ref=ref",
      );
      assert.equal(init?.credentials, "same-origin");
      assert.equal(init?.redirect, "error");
      assert.equal(init?.method, "GET");
      assert.equal(init?.mode, "same-origin");
      assert.equal(init?.cache, "no-store");
      const headers = new Headers(init?.headers);
      assert.equal(headers.get("X-CSRF-Token"), "masked");
      for (const name of ["Origin", "Referer", "Sec-Fetch-Site"])
        assert.equal(headers.get(name), null);
      return json(wire);
    },
  );
  assert.deepEqual(
    await c.capabilities({ limit: 200, cursor: "c", filter_ref: "ref" }),
    wire,
  );
  for (const limit of [0, 201, 1.5])
    assert.throws(() => c.capabilities({ limit }), ReadError);
  assert.throws(() => c.capabilities({ cursor: "" }), ReadError);
});

test("closed typed response and strict JSON reject a different or ambiguous representation", async () => {
  for (const value of [
    '{"x":1,"x":2}',
    '{"x":"\\ud800"}',
    '{"x":1,}',
    "1e999",
    "//hello\n1",
  ])
    assert.throws(() => strictJSON(value), ReadError);
  for (const obj of [
    { ...wire, private: true },
    { ...wire, completeness: "ok" },
    { ...wire, snapshot_ref: { kind: "test" } },
  ]) {
    const c = new WorkbenchClient("a", "b", async () => json(obj));
    await assert.rejects(c.capabilities(), ReadError);
  }
  const c = new WorkbenchClient(
    "a",
    "b",
    async () =>
      new Response(new Uint8Array([5]), {
        headers: { "Content-Type": "application/octet-stream" },
      }),
  );
  await assert.rejects(c.capabilities(), ReadError);
});

test("old response cannot survive realm change, and loss stops further fetches", async () => {
  let release!: (r: Response) => void;
  const c = new WorkbenchClient(
    "a",
    "b",
    () =>
      new Promise((r) => {
        release = r;
      }),
  );
  const first = c.capabilities();
  c.reset("next", "new");
  release(json(wire));
  await assert.rejects(first);
  let requests = 0;
  const lost = new WorkbenchClient("a", "b", async () => {
    requests++;
    return new Response(null, { status: 401 });
  });
  await assert.rejects(lost.capabilities());
  await assert.rejects(lost.capabilities());
  assert.equal(requests, 1);
});

test("poll intervals respect elapsed state, hidden tabs and longer server delay", () => {
  assert.equal(pollDelay(false, 59999, 0), 2000);
  assert.equal(pollDelay(false, 60000, 0), 10000);
  assert.equal(pollDelay(true, 0, 0), 30000);
  assert.equal(pollDelay(true, 60001, 89000), 89000);
  assert.equal(retryDelay("120", 0), 120000);
  assert.equal(retryDelay("Thu, 01 Jan 1970 00:02:00 GMT", 30000), 90000);
  assert.equal(retryDelay("invalid", 0), 0);
});

test("poll schedules actual reads, respects Retry-After across visibility, stops on terminal", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const doc = Object.assign(new EventTarget(), { hidden: false });
  const observed: number[] = [];
  let reads = 0,
    terminal = false;
  const stop = poll(
    {
      standalone: async () => ({
        state: "active",
        terminal,
        retryAfter: ++reads === 1 ? 45000 : 0,
      }),
    },
    (_, at) => observed.push(at),
    (err) => {
      throw err;
    },
    doc,
  );
  const settle = async () => {
    await Promise.resolve();
    await Promise.resolve();
  };
  await settle();
  doc.hidden = true;
  doc.dispatchEvent(new Event("visibilitychange"));
  t.mock.timers.tick(30000);
  await settle();
  assert.equal(reads, 1);
  doc.hidden = false;
  doc.dispatchEvent(new Event("visibilitychange"));
  t.mock.timers.tick(14999);
  await settle();
  assert.equal(reads, 1);
  t.mock.timers.tick(1);
  await settle();
  assert.equal(reads, 2);
  t.mock.timers.tick(2000);
  await settle();
  assert.equal(reads, 3);
  doc.dispatchEvent(new Event("visibilitychange"));
  await settle();
  assert.equal(reads, 4);
  terminal = true;
  t.mock.timers.tick(2000);
  await settle();
  assert.equal(reads, 5);
  assert.equal(observed.length, 5);
  doc.dispatchEvent(new Event("visibilitychange"));
  t.mock.timers.tick(90000);
  await settle();
  assert.equal(reads, 5);
  stop();
});

test("typed refusal stops polling and preserves the safe Problem", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const doc = Object.assign(new EventTarget(), { hidden: false });
  const problem = {
    type: "urn:enargeia:engine:error",
    status: 503,
    code: "current_authority_unknown",
    detail: "Unavailable",
    request_id: "r",
    operation_id: null,
    retryable: false,
    next_operation_ids: [],
    field_errors: [],
  };
  const c = new WorkbenchClient(
    "a",
    "b",
    async () =>
      new Response(JSON.stringify(problem), {
        status: 503,
        headers: { "Content-Type": "application/problem+json" },
      }),
  );
  await assert.rejects(
    c.capabilities(),
    (err: unknown) =>
      err instanceof ReadError &&
      err.status === 503 &&
      err.problem?.code === problem.code,
  );
  let reads = 0;
  const failures: unknown[] = [];
  const stop = poll(
    {
      standalone: async () => {
        reads++;
        throw new ReadError(503, "unavailable");
      },
    },
    () => {
      throw Error("unexpected result");
    },
    (err) => failures.push(err),
    doc,
  );
  await Promise.resolve();
  doc.dispatchEvent(new Event("visibilitychange"));
  t.mock.timers.tick(90000);
  assert.equal(reads, 1);
  assert.equal(failures.length, 1);
  stop();
});

test("read rejects invalid UTF-8, oversize payloads and wrong successful status", async () => {
  for (const response of [
    new Response(new Uint8Array([34, 255, 34]), {
      headers: { "Content-Type": "application/json" },
    }),
    new Response(" ".repeat(2 * 1024 * 1024 + 1), {
      headers: { "Content-Type": "application/json" },
    }),
    new Response(JSON.stringify(wire), {
      status: 202,
      headers: { "Content-Type": "application/json" },
    }),
  ]) {
    const c = new WorkbenchClient("a", "b", async () => response);
    await assert.rejects(c.capabilities());
  }
});

test("registration requires the exact associated maturity fields and records actual wait", async () => {
  const evidence = {
    version: "pinned-fixture",
    capability_id: "ARCH-C01",
    stage: "O208",
    designed: true,
    implemented: null,
    bound: false,
    fixture_tested: true,
    runtime_verified: null,
    quality_demonstrated: null,
  };
  const item = {
    capability_id: "ARCH-C01",
    ui_route: "/workbench/operations",
    operations: [
      {
        operation_id: "arch_c01_4",
        handler_owner: "FUND05",
        state: "unsupported",
        reason_code: "handler_unavailable",
      },
    ],
    evidence,
  };
  const page = {
    stage: "O208",
    version: "pinned-fixture",
    policy_epoch: "e",
    items: [item],
  };
  let body: unknown = page;
  const c = new WorkbenchClient(
    "a",
    "b",
    async () =>
      new Response(JSON.stringify(body), {
        headers: { "Content-Type": "application/json", "Retry-After": "73" },
      }),
    { stage: page.stage, version: page.version },
  );
  assert.deepEqual(await c.registration(), page);
  assert.equal(c.observation("registration")?.retryAfter, 73000);
  for (const wrong of [
    { ...evidence, implemented: "yes" },
    { ...evidence, version: "old-same-stage" },
    { ...evidence, stage: "original" },
    { ...evidence, extra: true },
    { ...evidence, capability_id: "another" },
  ]) {
    body = { ...page, items: [{ ...item, evidence: wrong }] };
    await assert.rejects(c.registration(), ReadError);
  }
  c.reset("other", "other-token");
  assert.equal(c.observation("registration"), undefined);
});

test("a real state transition resets the one-minute backoff", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const doc = Object.assign(new EventTarget(), { hidden: false });
  let reads = 0,
    state = "waiting";
  const stop = poll(
    {
      standalone: async () => {
        reads++;
        return { state, terminal: false, retryAfter: 0 };
      },
    },
    () => {},
    () => {},
    doc,
  );
  await Promise.resolve();
  t.mock.timers.tick(60000);
  await Promise.resolve();
  assert.equal(reads, 2);
  state = "running";
  t.mock.timers.tick(9999);
  await Promise.resolve();
  assert.equal(reads, 2);
  t.mock.timers.tick(1);
  await Promise.resolve();
  assert.equal(reads, 3);
  t.mock.timers.tick(2000);
  await Promise.resolve();
  assert.equal(reads, 4);
  stop();
});

test("registration rejects historical stages and nonstring versions even on empty pages", async () => {
  for (const [stage, version] of [
    ["original", "fixture"],
    ["O208", { length: 1 }],
  ]) {
    const c = new WorkbenchClient(
      "a",
      "b",
      async () => json({ stage, version, policy_epoch: "1", items: [] }),
      { stage: "O208", version: "fixture" },
    );
    await assert.rejects(c.registration(), ReadError);
  }
});

test("HTTP status must agree before a Problem is exposed", async () => {
  const body = {
    type: "urn:enargeia:engine:error",
    status: 404,
    code: "absent",
    detail: "Unavailable",
    request_id: "fixture",
    operation_id: null,
    retryable: false,
    next_operation_ids: [],
    field_errors: [],
  };
  const c = new WorkbenchClient(
    "a",
    "b",
    async () =>
      new Response(JSON.stringify(body), {
        status: 503,
        headers: { "Content-Type": "application/problem+json" },
      }),
  );
  await assert.rejects(
    c.capabilities(),
    (e: unknown) => e instanceof ReadError && e.status === 503 && !e.problem,
  );
});

test("both original E201 descriptor examples and their nested negatives use the typed GET", async () => {
  const { readFileSync } = await import("node:fs");
  const original = JSON.parse(
    readFileSync(
      new URL(
        "../../../docs/design/engine-phase2/E201-journeys.json",
        import.meta.url,
      ),
      "utf8",
    ),
  );
  const examples = original.capability_discovery_examples;
  const fixture = { ...wire, items: examples };
  let value: unknown = fixture;
  const c = new WorkbenchClient("scoped", "masked", async () => json(value));
  assert.deepEqual(await c.capabilities(), fixture);
  const d = examples[0],
    op = d.operations[0];
  for (const changed of [
    { ...d, capability_id: "not-registered" },
    { ...d, schema_digest: "g".repeat(64) },
    { ...d, schema_digest: "a".repeat(63) + "\n" },
    { ...d, feature_state: "unknown" },
    { ...d, ui_route: "" },
    { ...d, current_policy_epoch: "x".repeat(257) },
    {
      ...d,
      producer_contract_ref: { ...d.producer_contract_ref, version: "" },
    },
    { ...d, operations: [{ ...op, operation_id: "" }] },
    { ...d, operations: [{ ...op, state: "pending" }] },
    { ...d, operations: [{ ...op, reason_code: 3 }] },
    { ...d, operations: [{ ...op, owner_role: "" }] },
    { ...d, operations: [{ ...op, precondition_operation_id: "other" }] },
    { ...d, operations: [{ ...op, prerequisite_refs: [{ kind: "invalid" }] }] },
  ]) {
    value = { ...fixture, items: [changed] };
    await assert.rejects(c.capabilities(), ReadError);
  }
  for (const changed of [
    { ...fixture, items: Array(201).fill(d) },
    { ...fixture, next_cursor: "" },
    { ...fixture, omission_codes: [null] },
    { ...fixture, policy_epoch: "" },
  ]) {
    value = changed;
    await assert.rejects(c.capabilities(), ReadError);
  }
});

test("wire decoding preserves the integer constraint before JavaScript rounding", () => {
  for (const raw of [
    "503.00000000000000000001",
    "502.99999999999999999999",
    "1e-400",
  ]) {
    assert.throws(() => strictJSON(raw), ReadError);
  }
  for (const raw of ["503", "503.00", "5.030e2", "50300e-2"])
    assert.equal(strictJSON(raw), 503);
  assert.equal(strictJSON("0e-99999"), 0);
  assert.equal(strictJSON("0.125"), 0.125);
});

test("registration binds empty and populated pages to the server declaration and epoch", async () => {
  const binding = { stage: "O208", version: "catalog-fixture-1" };
  const evidence = {
    ...binding,
    capability_id: "ARCH-C01",
    designed: true,
    implemented: null,
    bound: null,
    fixture_tested: null,
    runtime_verified: null,
    quality_demonstrated: null,
  };
  for (const items of [
    [],
    [
      {
        capability_id: "ARCH-C01",
        ui_route: "/workbench/operations",
        operations: [],
        evidence,
      },
    ],
  ]) {
    const page = { ...binding, policy_epoch: "current", items };
    for (const change of [
      { version: "catalog-fixture-2" },
      { stage: "O207" },
      { policy_epoch: "" },
    ]) {
      let data: unknown = page;
      const client = new WorkbenchClient(
        "actor",
        "csrf",
        async () => json(data),
        binding,
      );
      assert.deepEqual(await client.registration(), page);
      const modified = { ...page, ...change };
      data = {
        ...modified,
        items: items.map((row) => ({
          ...row,
          evidence: {
            ...evidence,
            version: modified.version,
            stage: modified.stage,
          },
        })),
      };
      await assert.rejects(client.registration(), ReadError);
      assert.equal(client.observation("registration"), undefined);
    }
  }
});

test("changing only the registration version drops a late page", async () => {
  const first = { stage: "O208", version: "one" },
    second = { ...first, version: "two" };
  let finish!: (response: Response) => void;
  let next = false;
  const page = { ...second, policy_epoch: "e", items: [] };
  const c = new WorkbenchClient(
    "actor",
    "csrf",
    async () =>
      next
        ? json(page)
        : new Promise<Response>((resolve) => {
            finish = resolve;
          }),
    first,
  );
  const pending = c.registration();
  c.reset("actor", "csrf", second);
  next = true;
  assert.deepEqual(await c.registration(), page);
  finish(json({ ...page, version: first.version }));
  await assert.rejects(pending, ReadError);
  assert.equal(c.observation("registration")?.status, 200);
});

test("a missing server declaration never starts a registration read", async () => {
  for (const binding of [
    undefined,
    { stage: "", version: "v" },
    { stage: "O208", version: "" },
    { stage: 1 as unknown as string, version: "fixture" },
    { stage: "O208", version: 1 as unknown as string },
  ]) {
    let calls = 0;
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async () => {
        calls++;
        return json({});
      },
      binding,
    );
    await assert.rejects(client.registration(), ReadError);
    assert.equal(calls, 0);
  }
});

test("a new current epoch discards earlier observations and in-flight reads", async () => {
  const binding = { stage: "O208", version: "fixture-version" };
  let epoch = "first",
    hold = false;
  let registrationSignal: AbortSignal | undefined;
  let pendingSignal: AbortSignal | undefined;
  let finish!: (value: Response) => void;
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async (url, init) => {
      assert.ok(init?.signal);
      if (url === "/workbench/registration") {
        registrationSignal = init.signal;
        return json({ ...binding, policy_epoch: epoch, items: [] });
      }
      if (hold) {
        pendingSignal = init.signal;
        return new Promise<Response>((resolve) => {
          finish = resolve;
        });
      }
      return json(wire);
    },
    binding,
  );
  await client.registration();
  assert.equal(registrationSignal?.aborted, false);
  await client.capabilities();
  assert.equal(client.observation("arch_c01_4")?.status, 200);
  hold = true;
  const pending = client.capabilities({ cursor: "pending" });
  const refused = assert.rejects(pending, ReadError);
  epoch = "second";
  assert.equal((await client.registration()).policy_epoch, epoch);
  assert.equal(registrationSignal?.aborted, false);
  assert.equal(pendingSignal?.aborted, true);
  finish(json(wire));
  await refused;
  assert.equal(client.observation("arch_c01_4"), undefined);
  assert.equal(client.observation("registration")?.status, 200);
});

test("overlapping registration polls share the outcome across epoch changes and invalid pages", async () => {
  const binding = { stage: "O208", version: "pinned" };
  let page = { ...binding, items: [], policy_epoch: "first" };
  let calls = 0;
  const c = new WorkbenchClient(
    "scope",
    "csrf",
    async () => {
      calls++;
      return json(page);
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
        if (path !== "/workbench/registration") {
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
          return json({ ...initial, policy_epoch: epoch, items: [] });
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
    finish(json(nextPage));
    assert.deepEqual(await next, nextPage);
    assert.equal(client.observation("registration")?.status, 200);
    assert.equal(client.observation("arch_c01_4"), undefined);
    assert.equal(notices, 1, trigger);
    client.dispose();
  }
});

test("a retired read cannot detach a new pending registration or change its failure", async () => {
  const first = { stage: "O208", version: "one" };
  const second = { ...first, version: "two" };
  const releases: ((response: Response) => void)[] = [];
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    () => new Promise((resolve) => releases.push(resolve)),
    first,
  );
  const retired = assert.rejects(client.registration(), ReadError);
  client.reset("scope", "csrf", second);
  const fresh = client.registration();
  releases[0]!(json({ ...first, policy_epoch: "e", items: [] }));
  await retired;
  const outcomes = Promise.allSettled([fresh, client.registration()]);
  releases[1]!(json({ ...first, policy_epoch: "e", items: [] }));
  assert.deepEqual(
    (await outcomes).map((r) => r.status === "rejected" && r.reason.status),
    [502, 502],
  );
  assert.equal(releases.length, 2);
});

test("an outgoing transport cannot reclaim the shared promise after a synchronous reset", async () => {
  const binding = { stage: "O208", version: "catalog" };
  const page = { ...binding, policy_epoch: "current", items: [] };
  let calls = 0;
  let next: ReturnType<WorkbenchClient["registration"]> | undefined;
  let finish!: (response: Response) => void;
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async () => {
      if (++calls === 1) {
        client.reset("scope", "csrf", binding);
        next = client.registration();
        return json({ ...page, policy_epoch: "previous" });
      }
      return new Promise<Response>((resolve) => {
        finish = resolve;
      });
    },
    binding,
  );
  const outgoing = assert.rejects(client.registration(), ReadError);
  assert.ok(next);
  assert.equal(client.registration(), next);
  finish(json(page));
  await outgoing;
  assert.deepEqual(await next, page);
  assert.equal(calls, 2);
  client.dispose();
});

test("registration keeps its declared binding until explicit reset", async () => {
  const original = { stage: "O208", version: "one" };
  let page = { ...original, policy_epoch: "e", items: [] };
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async () => json(page),
    original,
  );
  original.version = "mutated";
  assert.deepEqual(await client.registration(), page);
  const replacement = { ...original, version: "two" };
  client.reset("scope", "csrf", replacement);
  page = { ...page, version: "two" };
  replacement.version = "mutated";
  assert.deepEqual(await client.registration(), page);
});

test("capability and registration reads share one current opaque epoch", async () => {
  const binding = { stage: "O208", version: "bound" };
  const oldEpoch = "z",
    newEpoch = "a";
  for (const [oldSurface, newSurface] of [
    ["capability", "capability"],
    ["registration", "capability"],
    ["capability", "registration"],
  ]) {
    for (const freshFirst of [false, true]) {
      const replies: ((r: Response) => void)[] = [];
      const c = new WorkbenchClient(
        "scope",
        "csrf",
        () => new Promise<Response>((resolve) => replies.push(resolve)),
        binding,
      );
      const reg = (epoch: string) =>
        json({ ...binding, policy_epoch: epoch, items: [] });
      const cap = (epoch: string) => json({ ...wire, policy_epoch: epoch });
      const seed = c.registration();
      replies.shift()!(reg(oldEpoch));
      await seed;
      const old =
        oldSurface === "registration"
          ? c.registration()
          : c.capabilities({ cursor: "previous" });
      const oldResult = Promise.allSettled([old]);
      const latest = () =>
        newSurface === "registration"
          ? c.registration()
          : c.capabilities({ cursor: "latest" });
      const fresh = latest();
      const coalesced = latest();
      assert.equal(replies.length, 2);
      const [finishOld, finishFresh] = replies;
      if (!freshFirst) {
        finishOld!(
          oldSurface === "registration" ? reg(oldEpoch) : cap(oldEpoch),
        );
        assert.equal((await oldResult)[0].status, "fulfilled");
      }
      finishFresh!(
        newSurface === "registration" ? reg(newEpoch) : cap(newEpoch),
      );
      assert.deepEqual(
        (await Promise.all([fresh, coalesced])).map(
          (page) => page.policy_epoch,
        ),
        [newEpoch, newEpoch],
      );
      if (freshFirst) {
        finishOld!(
          oldSurface === "registration" ? reg(oldEpoch) : cap(oldEpoch),
        );
        assert.equal((await oldResult)[0].status, "rejected");
      }
      const registrationWon = newSurface === "registration";
      assert.equal(
        c.observation(registrationWon ? "arch_c01_4" : "registration"),
        undefined,
      );
      assert.equal(
        c.observation(registrationWon ? "registration" : "arch_c01_4")?.status,
        200,
      );
      c.close();
    }
  }
});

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
    replies[0]!(json({ ...binding, items: [], policy_epoch: "before" }));
    replies[1]!(json({ ...binding, items: [], policy_epoch: "visible" }));
    await new Promise((resolve) => setImmediate(resolve));
    assert.deepEqual(seen, ["visible"]);
  } finally {
    stop();
    c.close();
  }
});

// F-039: the browser has resolved a cadence read's fetch, and a visibility
// refresh retires that read before the client handles it.
const settle = async () => {
  for (let i = 0; i < 5; i++)
    await new Promise((resolve) => setImmediate(resolve));
};
const racing = (binding: { stage: string; version: string }) => {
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
  const doc = Object.assign(new EventTarget(), { hidden: false });
  const seen: (string | number)[] = [];
  const stop = poll(
    async (request) => {
      const page = await client.registration(request);
      return { state: page.policy_epoch, terminal: false, retryAfter: 0 };
    },
    (value) => seen.push(value.state),
    (error) => seen.push(error instanceof ReadError ? error.status : "other"),
    doc,
  );
  return { client, replies, doc, seen, stop, notices: () => notices };
};
const staleToken = () =>
  new Response(JSON.stringify({ code: "csrf_rejected" }), {
    status: 403,
    headers: { "Content-Type": "application/json" },
  });

test("a retired read's 401 ends the session once before its replacement refusal", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const binding = { stage: "O208", version: "pinned" };
  const race = racing(binding);
  try {
    assert.equal(race.replies.length, 1);
    race.replies[0]!(new Response(null, { status: 401 }));
    race.doc.dispatchEvent(new Event("visibilitychange"));
    assert.equal(race.replies.length, 2);
    await settle();
    assert.equal(race.notices(), 1);
    assert.deepEqual(race.seen, [401]);
    // The replacement's stale-token refusal cannot replace the 401.
    race.replies[1]!(staleToken());
    await settle();
    t.mock.timers.tick(60000);
    await settle();
    assert.deepEqual(race.seen, [401]);
    assert.equal(race.notices(), 1);
    await assert.rejects(
      race.client.registration(),
      (e: unknown) => e instanceof ReadError && e.status === 401,
    );
    assert.equal(race.replies.length, 2);
  } finally {
    race.stop();
    race.client.close();
  }
});

test("a retired read's 403 or 200 is still discarded for its replacement", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const binding = { stage: "O208", version: "pinned" };
  for (const retired of [
    staleToken,
    () => json({ ...binding, items: [], policy_epoch: "before" }),
  ]) {
    const race = racing(binding);
    try {
      race.replies[0]!(retired());
      race.doc.dispatchEvent(new Event("visibilitychange"));
      assert.equal(race.replies.length, 2);
      race.replies[1]!(
        json({ ...binding, items: [], policy_epoch: "visible" }),
      );
      await settle();
      assert.deepEqual(race.seen, ["visible"]);
      assert.equal(race.notices(), 0);
    } finally {
      race.stop();
      race.client.close();
    }
  }
});

test("a visibility-retired 401 handled after a reset cannot close the new session", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const binding = { stage: "O208", version: "pinned" };
  const race = racing(binding);
  try {
    race.replies[0]!(new Response(null, { status: 401 }));
    race.doc.dispatchEvent(new Event("visibilitychange"));
    assert.equal(race.replies.length, 2);
    race.client.reset("next", "new");
    await settle();
    assert.equal(race.notices(), 1);
    const current = race.client.registration();
    assert.equal(race.replies.length, 3);
    race.replies[2]!(json({ ...binding, items: [], policy_epoch: "next" }));
    assert.equal((await current).policy_epoch, "next");
    assert.equal(race.notices(), 1);
  } finally {
    race.stop();
    race.client.close();
  }
});

test("a read retired by a reset cannot end the new session with its 401", async () => {
  const replies: ((r: Response) => void)[] = [];
  const binding = { stage: "O208", version: "pinned" };
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    () => new Promise<Response>((resolve) => replies.push(resolve)),
    binding,
  );
  let notices = 0;
  client.onAuthorityChange(() => notices++);
  const old = assert.rejects(client.registration());
  replies[0]!(new Response(null, { status: 401 }));
  client.reset("next", "new");
  await old;
  assert.equal(notices, 1);
  const current = client.registration();
  assert.equal(replies.length, 2);
  replies[1]!(json({ ...binding, items: [], policy_epoch: "next" }));
  assert.equal((await current).policy_epoch, "next");
  assert.equal(notices, 1);
  client.close();
});

test("only declared Problem media exposes an error body, preserving refusal status", async () => {
  for (const status of [409, 401, 403, 503]) {
    for (const media of ["application/json", "application/problem+json"]) {
      let calls = 0;
      const problem = {
        type: "urn:enargeia:engine:error",
        status,
        code: "conflict",
        detail: "safe",
        request_id: "fixture",
        operation_id: "arch_c01_4",
        retryable: false,
        next_operation_ids: [],
        field_errors: [],
      };
      const c = new WorkbenchClient("scope", "csrf", async () => {
        calls++;
        return new Response(JSON.stringify(problem), {
          status,
          headers: { "Content-Type": media },
        });
      });
      const typed = media === "application/problem+json";
      const expected = typed || status !== 409 ? status : 502;
      await assert.rejects(
        c.capabilities(),
        (e: unknown) =>
          e instanceof ReadError &&
          e.status === expected &&
          (typed
            ? e.problem?.request_id === "fixture"
            : e.problem === undefined),
      );
      if (status !== 409) {
        await assert.rejects(c.capabilities());
        assert.equal(calls, 1);
      }
    }
  }
});

test("a capability epoch transition invalidates dependent views and allows the next registration", async () => {
  let epoch = "a";
  const binding = { stage: "O208", version: "fixed" };
  let delayed: ((value: Response) => void) | undefined;
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async (path) => {
      if (String(path).includes("capabilities"))
        return json({ ...wire, policy_epoch: epoch });
      if (!delayed && epoch === "waiting")
        return new Promise<Response>((resolve) => {
          delayed = resolve;
        });
      return json({ ...binding, policy_epoch: epoch, items: [] });
    },
    binding,
  );
  await client.registration();
  let changes = 0;
  const unbind = client.onAuthorityChange(() => changes++);
  epoch = "waiting";
  const retired = assert.rejects(
    client.registration(),
    (e: unknown) => e instanceof ReadError && e.status === 409,
  );
  epoch = "b";
  await client.capabilities();
  delayed!(json({ ...binding, items: [], policy_epoch: "a" }));
  await retired;
  assert.equal(changes, 1);
  assert.equal((await client.registration()).policy_epoch, "b");
  unbind();
  epoch = "c";
  await client.capabilities();
  assert.equal(changes, 1);
});

test("an authority subscriber can close the session before a replacement page is published", async () => {
  let epoch = "initial";
  const client = new WorkbenchClient("scope", "csrf", async () =>
    json({ ...wire, policy_epoch: epoch }),
  );
  await client.capabilities();
  const unsubscribe = client.onAuthorityChange(() => {
    unsubscribe();
    client.close();
  });
  epoch = "changed";
  await assert.rejects(
    client.capabilities(),
    (error: unknown) => error instanceof ReadError && error.status === 401,
  );
  assert.equal(client.observation("arch_c01_4"), undefined);
});

test("registration 404 retires the shared scope and stops the actual poll", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  for (const [media, body] of [
    [
      "application/problem+json",
      JSON.stringify({
        type: "urn:enargeia:engine:error",
        status: 404,
        code: "absent",
        request_id: "fixture",
        detail: "Absent",
        operation_id: null,
        retryable: false,
        next_operation_ids: [],
        field_errors: [],
      }),
    ],
    ["application/problem+json", "{"],
    ["application/problem+json", "{}"],
    ["text/html", "untyped"],
  ] as const) {
    const doc = Object.assign(new EventTarget(), { hidden: false });
    let requests = 0;
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async (path) => {
        requests++;
        return path === "/workbench/registration"
          ? new Response(body, {
              status: 404,
              headers: { "Content-Type": media },
            })
          : json(wire);
      },
      { stage: "O208", version: "fixture" },
    );
    let displayed = !!(await client.capabilities());
    let notices = 0;
    client.onAuthorityChange(() => {
      notices++;
      displayed = false;
      assert.equal(client.observation("arch_c01_4"), undefined);
    });
    let reportFailure!: (error: unknown) => void;
    const failure = new Promise<unknown>((resolve) => {
      reportFailure = resolve;
    });
    let polls = 0;
    const stop = poll(
      async (request) => {
        polls++;
        await client.registration(request);
        return { state: "unexpected", terminal: false, retryAfter: 0 };
      },
      () => assert.fail("scope lost"),
      reportFailure,
      doc,
    );
    try {
      const error = await failure;
      assert.ok(error instanceof ReadError);
      assert.equal(error.status, 404);
      assert.equal(
        error.problem?.code,
        body.includes("request_id") ? "absent" : undefined,
      );
      assert.equal(notices, 1);
      assert.equal(displayed, false);
      doc.dispatchEvent(new Event("visibilitychange"));
      t.mock.timers.tick(10000);
      await new Promise((resolve) => setImmediate(resolve));
      assert.equal(polls, 1);
      await assert.rejects(client.capabilities(), ReadError);
      assert.equal(requests, 2);
    } finally {
      stop();
    }
  }
});

test("an absent individual page preserves registration authority", async () => {
  const binding = { stage: "O208", version: "fixture" };
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async (path) =>
      path === "/workbench/registration"
        ? json({ ...binding, items: [], policy_epoch: "epoch" })
        : new Response(null, { status: 404 }),
    binding,
  );
  await client.registration();
  const initial = client.observation("registration");
  let notices = 0;
  client.onAuthorityChange(() => notices++);
  await assert.rejects(client.capabilities(), ReadError);
  assert.ok(initial);
  assert.equal(client.observation("registration"), initial);
  assert.equal(notices, 0);
  assert.equal((await client.registration()).policy_epoch, "epoch");
});

test("registration and capability pages agree on the Unicode scalar epoch limit", async () => {
  const binding = { stage: "O208", version: "fixture" };
  for (const n of [256, 257]) {
    const epoch = "😀".repeat(n);
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async (path) =>
        json(
          path === "/workbench/registration"
            ? { ...binding, policy_epoch: epoch, items: [] }
            : { ...wire, policy_epoch: epoch },
        ),
      binding,
    );
    for (const read of [
      () => client.registration(),
      () => client.capabilities(),
    ]) {
      if (n === 256) assert.equal((await read()).policy_epoch, epoch);
      else await assert.rejects(read(), ReadError);
    }
  }
});

test("list and bootstrap enforce their own streamed UTF-8 byte bounds and cancel excess bodies", async () => {
  const binding = { stage: "O208", version: "fixture" };
  const encoder = new TextEncoder();
  const limit = 1024 * 1024;
  for (const registration of [false, true]) {
    const page = registration
      ? { ...binding, items: [], policy_epoch: "😀" }
      : { ...wire, policy_epoch: "😀" };
    const maximum = registration ? 2 * limit : limit;
    const lengths = registration
      ? [limit, limit + 1, maximum, maximum + 1]
      : [limit, limit + 1];
    for (const length of lengths) {
      for (const declared of [undefined, "8"]) {
        const text = JSON.stringify(page);
        const encoded = encoder.encode(
          text + " ".repeat(length - encoder.encode(text).length),
        );
        const emojiByte = encoded.indexOf(0xf0);
        const chunks = [
          encoded.slice(0, emojiByte + 1),
          encoded.slice(emojiByte + 1, maximum),
          encoded.slice(maximum),
        ];
        let cancelled = false;
        const client = new WorkbenchClient(
          "scope",
          "csrf",
          async () => {
            const headers = new Headers({ "Content-Type": "application/json" });
            if (declared !== undefined) headers.set("Content-Length", declared);
            const stream = new ReadableStream<Uint8Array>(
              {
                pull(controller) {
                  const chunk = chunks.shift();
                  if (chunk) controller.enqueue(chunk);
                  else controller.close();
                },
                cancel() {
                  cancelled = true;
                },
              },
              { highWaterMark: 0 },
            );
            return new Response(stream, { headers });
          },
          binding,
        );
        const result = registration
          ? client.registration()
          : client.capabilities();
        if (length <= maximum) {
          assert.equal((await result).policy_epoch, page.policy_epoch);
          assert.equal(cancelled, false);
        } else {
          await assert.rejects(result, /response bound/);
          assert.equal(cancelled, true);
        }
      }
    }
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
        path === "/workbench/registration"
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
          : json(wire),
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
    const whileStalled = [displayed, notices, client.observation("arch_c01_4")];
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

test("invalid registration clears subscribed state and admits a subsequent valid read", async () => {
  const binding = { stage: "O208", version: "fixture" };
  const valid = { ...binding, policy_epoch: "current", items: [] };
  for (const corrupt of [
    { version: "changed" },
    { policy_epoch: "😀".repeat(257) },
  ]) {
    let value = valid;
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async () => json(value),
      binding,
    );
    let display: typeof valid | undefined = { ...valid, items: [] };
    await client.registration();
    let notices = 0;
    client.onAuthorityChange(() => {
      notices++;
      display = undefined;
    });
    value = { ...valid, ...corrupt };
    const reads = Promise.allSettled([
      client.registration(true),
      client.registration(),
    ]);
    for (const outcome of await reads)
      assert.ok(outcome.status === "rejected" && outcome.reason.status === 502);
    assert.equal(display, undefined);
    assert.equal(notices, 1);
    value = valid;
    assert.deepEqual(await client.registration(), valid);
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
        ? json({ ...binding, policy_epoch: "next", items: [] })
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

test("missing bootstrap binding retires prior observations once and permits a new capability read", async () => {
  const client = new WorkbenchClient("scope", "csrf", async () => json(wire));
  await client.capabilities();
  let notices = 0;
  client.onAuthorityChange(() => {
    notices++;
  });
  await assert.rejects(client.registration(), ReadError);
  await assert.rejects(client.registration(), ReadError);
  assert.equal(notices, 1);
  assert.equal(client.observation("arch_c01_4"), undefined);
  assert.deepEqual(await client.capabilities(), wire);
});

test("a subscriber reset supersedes even a typed diagnostic from invalid registration", async () => {
  const binding = { stage: "O208", version: "fixture" };
  const conflict = {
    type: "urn:enargeia:engine:error",
    status: 409,
    code: "conflict",
    detail: "Old read",
    request_id: "old",
    operation_id: null,
    retryable: false,
    next_operation_ids: [],
    field_errors: [],
  };
  let replacement = false;
  const client = new WorkbenchClient(
    "original",
    "csrf",
    async (path) =>
      path !== "/workbench/registration"
        ? json(wire)
        : replacement
          ? json({ ...binding, items: [], policy_epoch: "new" })
          : new Response(JSON.stringify(conflict), {
              status: 409,
              headers: { "Content-Type": "application/problem+json" },
            }),
    binding,
  );
  await client.capabilities();
  const unbind = client.onAuthorityChange(() => {
    unbind();
    replacement = true;
    client.reset("replacement", "new", binding);
  });
  await assert.rejects(
    client.registration(),
    (error: unknown) =>
      error instanceof ReadError &&
      error.status === 401 &&
      error.problem === undefined,
  );
  assert.equal((await client.registration()).policy_epoch, "new");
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
    await new Promise((resolve) => setImmediate(resolve));
    assert.equal(cancels, 1, when);
    assert.equal(stream.locked, false, when);
    assert.equal(notices, 1, when);
  }
});

function observeFailure(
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

function failureDetails(error: unknown) {
  assert.ok(error instanceof ReadError);
  return {
    status: error.status,
    retryAfter: error.retryAfter,
    problem: error.problem,
  };
}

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
      operation_id: "arch_c01_4",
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
        if (++calls !== 2) return json(page);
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
              "Content-Type": "application/problem+json",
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
    const doc = Object.assign(new EventTarget(), { hidden: false });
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
      if (path === "/workbench/registration")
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

test("a capability poll learns why its sibling retired the shared read scope", async () => {
  let attach!: () => void;
  const attached = new Promise<void>((resolve) => {
    attach = resolve;
  });
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async (path) =>
      path === "/workbench/registration"
        ? new Response(null, { status: 403, headers: { "Retry-After": "7" } })
        : new Response(
            new ReadableStream({ pull: attach }, { highWaterMark: 0 }),
            { headers: { "Content-Type": "application/json" } },
          ),
    { stage: "O208", version: "catalog" },
  );
  const doc = Object.assign(new EventTarget(), { hidden: false });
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
        return json({
          ...binding,
          policy_epoch: reads === 1 ? "old" : "replacement",
          items: [],
        });
      },
      binding,
    );
    const doc = Object.assign(new EventTarget(), { hidden: false });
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
      await new Promise((resolve) => setImmediate(resolve));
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

const dependencyProblem = {
  type: "urn:enargeia:engine:error",
  status: 503,
  code: "dependency_unavailable",
  detail: "Control is unavailable.",
  request_id: "fixture-request",
  operation_id: null,
  retryable: false,
  next_operation_ids: ["check_status"],
  field_errors: [{ pointer: "/selection", code: "unavailable" }],
};

function dependencyRefusal() {
  return new Response(JSON.stringify(dependencyProblem), {
    status: 503,
    headers: {
      "Content-Type": "application/problem+json",
      "Retry-After": "23",
    },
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
        const token = new Headers(init?.headers).get("X-CSRF-Token")!;
        calls.push(token);
        if (token === "second") return json(page);
        return initialStatus === 503
          ? dependencyRefusal()
          : json({ ...page, policy_epoch: "first" });
      },
      binding,
    );
    const doc = Object.assign(new EventTarget(), { hidden: false });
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
      await new Promise((resolve) => setImmediate(resolve));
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
      await new Promise((resolve) => setImmediate(resolve));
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
  const doc = Object.assign(new EventTarget(), { hidden: false });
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

test("a delayed source cannot hand a retired success to the projection", async () => {
  const binding = { stage: "O208", version: "fixture" };
  const page = { ...binding, items: [], policy_epoch: "first" };
  const client = new WorkbenchClient(
    "scope",
    "token",
    async () => json(page),
    binding,
  );
  const doc = Object.assign(new EventTarget(), { hidden: false });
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
    await new Promise((resolve) => setImmediate(resolve));
    assert.deepEqual(projected, []);
    assert.deepEqual(observed, [409]);
    assert.deepEqual(await client.registration(), page);
  } finally {
    stop();
    client.dispose();
  }
});

function barrier() {
  let resolve!: () => void;
  const promise = new Promise<void>((r) => {
    resolve = r;
  });
  return { promise, resolve };
}

const turn = () => new Promise<void>((resolve) => setImmediate(resolve));
const pollDocument = () => Object.assign(new EventTarget(), { hidden: false });
const pollBinding = { stage: "O208", version: "poll-fixture" };
const pollPage = (epoch: string) =>
  json({ ...pollBinding, policy_epoch: epoch, items: [] });
const summary = (page: { policy_epoch: string }) => ({
  state: page.policy_epoch,
  terminal: true,
  retryAfter: 0,
});

test("function and wrapped projections retain the request through every await", async () => {
  for (const wrapped of [false, true]) {
    for (const replace of [false, true]) {
      let calls = 0;
      const client = new WorkbenchClient(
        "scope",
        "token",
        async () => pollPage(String(++calls)),
        pollBinding,
      );
      const ready = barrier(),
        release = barrier();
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
              project: (w) => summary(w.page),
            }
          : async (request) => summary(await delayed(request)),
        (v) => events.push(v.state),
        (e) => events.push(failureDetails(e).status),
        pollDocument(),
      );
      try {
        await ready.promise;
        if (replace)
          assert.equal((await client.registration(true)).policy_epoch, "2");
        release.resolve();
        await turn();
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
    async () => pollPage("valid"),
    pollBinding,
  );
  const events: (string | number)[] = [];
  const stop = poll(
    async () => summary(await client.registration()),
    (v) => events.push(v.state),
    (e) => events.push(failureDetails(e).status),
    pollDocument(),
  );
  try {
    await turn();
    assert.deepEqual(events, [502]);
  } finally {
    stop();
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
      if (path === "/workbench/registration") return pollPage("one");
      return json({ ...wire, omission_codes: ["z", "a"] });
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

test("an ordinary failure that resumes after a successful read has no stale detail or backoff", async () => {
  for (const transport of [true, false]) {
    const started = barrier(),
      release = barrier();
    let calls = 0;
    const client = new WorkbenchClient(
      "scope",
      "token",
      async () => {
        if (++calls > 1) return pollPage("next");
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
        project: summary,
      },
      (v) => events.push(v),
      (e) => events.push(failureDetails(e)),
      pollDocument(),
    );
    try {
      await started.promise;
      if (transport) client.reset("replacement", "new", pollBinding);
      assert.equal((await client.registration(true)).policy_epoch, "next");
      release.resolve();
      await turn();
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
    pollPage("bound"),
  );
  const events: (number | string)[] = [];
  let next: ReturnType<typeof client.registration> | undefined;
  const stop = poll(
    { source: (request) => client.registration(request), project: summary },
    (v) => events.push(v.state),
    (e) => {
      events.push(failureDetails(e).status);
      client.reset("scope", "new", pollBinding);
      next = client.registration();
    },
    pollDocument(),
  );
  try {
    await turn();
    assert.equal((await next)?.policy_epoch, "bound");
    t.mock.timers.tick(2000);
    await turn();
    assert.deepEqual(events, [503, "bound"]);
  } finally {
    stop();
    client.dispose();
  }
});

test("observer mutation and reentrant visibility preserve the producer retry deadline", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const doc = pollDocument();
  const times: number[] = [];
  const stop = poll<Observation>(
    {
      standalone: async () => {
        times.push(Date.now());
        return { state: "running", terminal: false, retryAfter: 67000 };
      },
    },
    (value) => {
      value.terminal = true;
      value.retryAfter = 0;
      doc.dispatchEvent(new Event("visibilitychange"));
    },
    (error) => assert.fail(String(error)),
    doc,
  );
  try {
    await turn();
    t.mock.timers.tick(66999);
    await turn();
    assert.deepEqual(times, [1]);
    t.mock.timers.tick(1);
    await turn();
    assert.deepEqual(times, [1, 67001]);
  } finally {
    stop();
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
        : pollPage("fresh"),
    pollBinding,
  );
  const events: (string | number)[][] = [[], []];
  let next: ReturnType<typeof client.registration> | undefined;
  const stops = events.map((seen, i) =>
    poll(
      { source: (request) => client.registration(request), project: summary },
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
      pollDocument(),
    ),
  );
  try {
    await turn();
    assert.equal((await next)?.policy_epoch, "fresh");
    t.mock.timers.tick(2000);
    await turn();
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
      json(wire),
    );
    const ready = barrier(),
      release = barrier();
    const events: (string | number)[] = [];
    const stop = poll(
      async (request) => {
        const page = await client.capabilities({ cursor: "same" }, request);
        ready.resolve();
        await release.promise;
        return summary(page);
      },
      (value) => events.push(value.state),
      (error) => events.push(failureDetails(error).status),
      pollDocument(),
    );
    try {
      await ready.promise;
      assert.deepEqual(await client.capabilities({ cursor }), wire);
      release.resolve();
      await turn();
      assert.deepEqual(events, [cursor === "same" ? 409 : wire.policy_epoch]);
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
    async () => pollPage("current"),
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
    pollDocument(),
  );
  try {
    await turn();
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
    async () => pollPage("visible"),
    pollBinding,
  );
  const gate = barrier(),
    oldFinished = barrier();
  const doc = pollDocument(),
    seen: (number | string)[] = [];
  let calls = 0;
  const stop = poll(
    async (request) => {
      if (++calls === 1) {
        await gate.promise;
        try {
          return summary(await client.registration(request));
        } finally {
          oldFinished.resolve();
        }
      }
      return summary(await client.registration(request));
    },
    (value) => seen.push(value.state),
    (e) => seen.push(failureDetails(e).status),
    doc,
  );
  try {
    doc.dispatchEvent(new Event("visibilitychange"));
    await turn();
    gate.resolve();
    await oldFinished.promise;
    await turn();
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
    pollDocument(),
  );
  try {
    await turn();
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
  const doc = pollDocument(),
    events: (string | number)[] = [];
  const stop = poll(
    { source: (request) => client.capabilities({}, request), project: summary },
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
    replies[1]!(json({ ...wire, policy_epoch: "visible" }));
    replies[0]!(json(wire));
    await turn();
    assert.deepEqual(events, ["visible"]);
    assert.equal(client.observation("arch_c01_4")?.status, 200);
  } finally {
    stop();
    client.dispose();
  }
});

test("two resources in a visible projection share its fresh client generation", async () => {
  let calls = 0;
  const client = new WorkbenchClient("scope", "token", async () => {
    calls++;
    return json(wire);
  });
  const doc = pollDocument(),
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
    await turn();
    doc.dispatchEvent(new Event("visibilitychange"));
    await turn();
    assert.deepEqual(seen, ["11", "11"]);
    assert.equal(calls, 5);
  } finally {
    stop();
    client.dispose();
  }
});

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
      const attached = barrier(),
        release = barrier(),
        caught = barrier();
      let controller!: ReadableStreamDefaultController<Uint8Array>;
      let calls = 0,
        cancellations = 0,
        replacement = false;
      const client = new WorkbenchClient(
        "scope",
        "token",
        async (path) => {
          calls++;
          if (replacement) return pollPage("renewed");
          if (path !== "/workbench/registration") return json(wire);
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
      const doc = pollDocument();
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

test("one visible transition shares each current resource across asynchronous subscribers", async () => {
  const doc = pollDocument(),
    delayed = barrier(),
    projected = barrier();
  const calls: string[] = [],
    events: (string | number)[][] = [[], []];
  const client = new WorkbenchClient(
    "scope",
    "token",
    async (path) => {
      calls.push(String(path));
      return path === "/workbench/registration"
        ? pollPage(wire.policy_epoch)
        : json(wire);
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
    await turn();
    const event = new Event("visibilitychange");
    doc.hidden = true;
    doc.dispatchEvent(event);
    doc.hidden = false;
    doc.dispatchEvent(event);
    await turn();
    delayed.resolve();
    await turn();
    projected.resolve();
    await turn();
    assert.deepEqual(events, [
      ["11", "11"],
      ["11", "11"],
    ]);
    assert.equal(calls.length, 5);
    doc.dispatchEvent(event);
    await turn();
    assert.deepEqual(events, [
      ["11", "11", "11"],
      ["11", "11", "11"],
    ]);
    assert.equal(calls.length, 7);
    stops[0]!();
    doc.dispatchEvent(event);
    await turn();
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

test("direct and polling subscribers receive stable transport errors from one failed GET", async () => {
  const original = new TypeError("Network request failed", {
    cause: { route: ["registration"] },
  });
  const release = barrier(),
    doc = pollDocument();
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
        project: summary,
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
    await turn();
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

test("a shared visible refresh respects a peer's later deadline", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 100 });
  const doc = pollDocument(),
    calls: number[] = [],
    seen: number[][] = [[], []];
  const client = new WorkbenchClient(
    "scope",
    "token",
    async () => {
      calls.push(Date.now());
      return pollPage("current");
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
    await turn();
    doc.dispatchEvent(new Event("visibilitychange"));
    await turn();
    assert.deepEqual(seen, [[100, 100], [100]]);
    stops[0]!();
    doc.dispatchEvent(new Event("visibilitychange"));
    t.mock.timers.tick(7999);
    await turn();
    assert.deepEqual(calls, [100, 100]);
    t.mock.timers.tick(1);
    await turn();
    assert.deepEqual(calls, [100, 100, 8100]);
    assert.deepEqual(seen[1], [100, 8100]);
  } finally {
    stops.forEach((stop) => stop());
    client.dispose();
  }
});

test("a concurrent manual read supersedes an earlier visible result before projection", async () => {
  const doc = pollDocument(),
    ready = barrier(),
    finish = barrier();
  let calls = 0;
  const client = new WorkbenchClient(
    "scope",
    "token",
    async () => {
      calls++;
      return pollPage("current");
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
    await turn();
    doc.dispatchEvent(new Event("visibilitychange"));
    await ready.promise;
    assert.equal((await client.registration(true)).policy_epoch, "current");
    finish.resolve();
    await turn();
    assert.deepEqual(events, ["current", 409]);
    assert.equal(calls, 3);
  } finally {
    finish.resolve();
    stop();
    client.dispose();
  }
});

test("a settled source awaiting projection observes its sibling's current refusal", async () => {
  const ready = barrier(),
    finish = barrier();
  const client = new WorkbenchClient(
    "scope",
    "token",
    async (path) =>
      path === "/workbench/registration" ? dependencyRefusal() : json(wire),
    pollBinding,
  );
  const events: unknown[] = [];
  const stop = poll(
    {
      source: (request) => client.capabilities({}, request),
      project: async (page) => {
        ready.resolve();
        await finish.promise;
        return summary(page);
      },
    },
    (v) => events.push(v.state),
    (e) => events.push(failureDetails(e)),
    pollDocument(),
  );
  try {
    await ready.promise;
    await assert.rejects(client.registration(), ReadError);
    finish.resolve();
    await turn();
    assert.deepEqual(events, [
      { status: 503, problem: dependencyProblem, retryAfter: 23000 },
    ]);
  } finally {
    finish.resolve();
    stop();
    client.dispose();
  }
});

test("visibility keeps the Retry-After owned by a compound registration failure", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const doc = pollDocument(),
    events: number[] = [];
  const body = { ...dependencyProblem, status: 429, code: "capacity" };
  let registrations = 0;
  const client = new WorkbenchClient(
    "scope",
    "token",
    async (path) => {
      if (path !== "/workbench/registration") return json(wire);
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
      return summary(await client.registration(request));
    },
    assert.fail,
    (e) => events.push(failureDetails(e).status),
    doc,
  );
  try {
    await turn();
    doc.dispatchEvent(new Event("visibilitychange"));
    t.mock.timers.tick(6999);
    await turn();
    assert.deepEqual(events, [429]);
    assert.equal(registrations, 1);
    t.mock.timers.tick(1);
    await turn();
    assert.deepEqual(events, [429, 429]);
  } finally {
    stop();
    client.dispose();
  }
});

const capacityProblem = { ...dependencyProblem, status: 429, code: "capacity" };

function requestLimited() {
  return Response.json(capacityProblem, {
    status: 429,
    headers: {
      "Content-Type": "application/problem+json",
      "Retry-After": "19",
    },
  });
}

for (const change of [
  "same epoch",
  "new epoch",
  "new session",
  "first epoch",
] as const) {
  test(`registration Retry-After across a capability read: ${change}`, async (t) => {
    t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 100 });
    const doc = pollDocument(),
      calls: number[] = [],
      observed: string[] = [];
    let epoch = "original";
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async (path) => {
        if (path !== "/workbench/registration")
          return json({ ...wire, policy_epoch: epoch });
        calls.push(Date.now());
        return calls.length === 1 ? requestLimited() : pollPage(epoch);
      },
      pollBinding,
    );
    if (change !== "first epoch") await client.capabilities();
    const failures: ReturnType<typeof failureDetails>[] = [];
    const stop = poll(
      { source: (req) => client.registration(req), project: summary },
      (value) => observed.push(value.state),
      (error) => failures.push(failureDetails(error)),
      doc,
    );
    try {
      await turn();
      assert.deepEqual(failures, [
        { status: 429, retryAfter: 19000, problem: capacityProblem },
      ]);
      if (change === "new epoch") epoch = "replacement";
      if (change === "new session")
        client.reset("renewed", "new-token", pollBinding);
      assert.equal((await client.capabilities()).policy_epoch, epoch);
      doc.dispatchEvent(new Event("visibilitychange"));
      await turn();
      if (change === "same epoch" || change === "first epoch") {
        t.mock.timers.tick(18999);
        await turn();
        assert.deepEqual(
          calls,
          [100],
          "registration must wait for its server deadline",
        );
        t.mock.timers.tick(1);
        await turn();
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
    const doc = pollDocument(),
      calls: number[] = [],
      observed: number[] = [];
    let offline = false;
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async (path) => {
        if (path === "/workbench/registration") {
          if (offline) throw new TypeError("offline");
          return pollPage(wire.policy_epoch);
        }
        calls.push(Date.now());
        if (calls.length === 1 && status === 429) return requestLimited();
        return Response.json(wire, { headers: { "Retry-After": "19" } });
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
          retryAfter: client.observation("arch_c01_4")!.retryAfter,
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
      await turn();
      assert.deepEqual(observed, [19000]);
      offline = true;
      await assert.rejects(client.registration(), TypeError);
      offline = false;
      doc.dispatchEvent(new Event("visibilitychange"));
      await turn();
      assert.deepEqual(calls, [100], "a failed peer cannot release this wait");
      assert.equal(
        (await client.registration(true)).policy_epoch,
        wire.policy_epoch,
      );
      doc.dispatchEvent(new Event("visibilitychange"));
      t.mock.timers.tick(18999);
      await turn();
      assert.deepEqual(
        calls,
        [100],
        "an explicit registration refresh only replaces registration",
      );
      t.mock.timers.tick(1);
      await turn();
      assert.deepEqual(calls, [100, 19100]);
      assert.deepEqual(observed, [19000, 19000]);
    } finally {
      stop();
      client.dispose();
    }
  });
}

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
      return pollPage("current");
    },
    pollBinding,
  );
  const doc = pollDocument(),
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
    await turn();
    assert.deepEqual(labels, ["ready", "ready"]);
    assert.equal(calls, 1);
  } finally {
    stops.forEach((stop) => stop());
    client.dispose();
  }
});

const unexpected = (value: unknown): never => assert.fail(String(value));
const visibleAgain = (doc: EventTarget) =>
  doc.dispatchEvent(new Event("visibilitychange"));

function delayedResponse(body: unknown, seconds: number, status = 200) {
  return Response.json(body, {
    status,
    headers: {
      "Content-Type":
        status === 200 ? "application/json" : "application/problem+json",
      "Retry-After": String(seconds),
    },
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
        const reg = path === "/workbench/registration";
        calls.push([reg ? "registration" : "capability", Date.now()]);
        return reg === (successFirst === "registration")
          ? delayedResponse(
              reg ? { ...pollBinding, policy_epoch: "1", items: [] } : wire,
              37,
            )
          : delayedResponse(capacityProblem, 5, 429);
      },
      pollBinding,
    );
    const stop = poll(
      async (req) => {
        if (successFirst === "registration") {
          await client.registration(req);
          return summary(await client.capabilities({}, req));
        }
        await client.capabilities({}, req);
        return summary(await client.registration(req));
      },
      unexpected,
      (e) => failures.push(failureDetails(e)),
      pollDocument(),
    );
    try {
      await turn();
      const issue = { status: 429, retryAfter: 5000, problem: capacityProblem };
      assert.deepEqual(failures, [issue]);
      const first: [string, number][] = [
        [successFirst, 100],
        [successFirst === "registration" ? "capability" : "registration", 100],
      ];
      t.mock.timers.tick(5000);
      await turn();
      assert.deepEqual(calls, first);
      t.mock.timers.tick(31999);
      await turn();
      assert.deepEqual(calls, first);
      t.mock.timers.tick(1);
      await turn();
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
  const ready = barrier(),
    release = barrier(),
    doc = pollDocument();
  const calls: number[] = [],
    fresh: boolean[] = [],
    seen: number[] = [];
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async () => {
      calls.push(Date.now());
      return delayedResponse(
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
    visibleAgain(doc);
    await turn();
    assert.deepEqual(calls, [100]);
    t.mock.timers.tick(30000);
    release.resolve();
    await turn();
    assert.deepEqual(seen, [30100]);
    t.mock.timers.tick(999);
    await turn();
    assert.deepEqual(calls, [100]);
    t.mock.timers.tick(1);
    await turn();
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
  const doc = pollDocument(),
    late = barrier();
  const calls: [string, number][] = [],
    fresh: boolean[] = [];
  const failures: ReturnType<typeof failureDetails>[] = [];
  const client = new WorkbenchClient("scope", "csrf", async (path) => {
    const cursor = new URL(
      String(path),
      "https://fixture.invalid",
    ).searchParams.get("cursor");
    if (!cursor) return json(wire);
    calls.push([cursor, Date.now()]);
    if (cursor === "slow") {
      await late.promise;
      return delayedResponse(wire, 37);
    }
    return delayedResponse(capacityProblem, 5, 429);
  });
  await client.capabilities();
  const stop = poll(
    async (req) => {
      fresh.push(req.fresh);
      const [page] = await Promise.all(
        ["fast", "slow"].map((cursor) => client.capabilities({ cursor }, req)),
      );
      return summary(page!);
    },
    unexpected,
    (e) => failures.push(failureDetails(e)),
    doc,
  );
  try {
    await turn();
    assert.deepEqual(failures, [
      { status: 429, retryAfter: 5000, problem: capacityProblem },
    ]);
    visibleAgain(doc);
    t.mock.timers.tick(3000);
    late.resolve();
    await turn();
    t.mock.timers.tick(2000);
    await turn();
    const first = [
      ["fast", 100],
      ["slow", 100],
    ];
    assert.deepEqual(calls, first);
    t.mock.timers.tick(34999);
    await turn();
    assert.deepEqual(calls, first);
    t.mock.timers.tick(1);
    await turn();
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
    return delayedResponse(wire, calls.length === 1 ? 19 : 0);
  });
  const same = { cursor: "one", limit: 2 };
  await client.capabilities(same);
  const seen: number[] = [];
  const subscribe = (cursor: string) =>
    poll(
      {
        source: (req) => client.capabilities({ limit: 2, cursor }, req),
        project: summary,
      },
      (_, at) => seen.push(at),
      unexpected,
      pollDocument(),
    );
  const stops = [subscribe("one"), subscribe("two"), subscribe("one")];
  try {
    stops[2]!();
    await turn();
    assert.deepEqual(calls, [
      ["one", 100],
      ["two", 100],
    ]);
    t.mock.timers.tick(1100);
    await client.capabilities(same);
    t.mock.timers.tick(17899);
    await turn();
    assert.deepEqual(calls, [
      ["one", 100],
      ["two", 100],
      ["one", 1200],
    ]);
    t.mock.timers.tick(1);
    await turn();
    assert.deepEqual(calls.at(-1), ["one", 19100]);
    assert.deepEqual(seen, [100, 19100]);
  } finally {
    stops.forEach((stop) => stop());
    client.dispose();
  }
});

test("a stalled successful body may be superseded before its Retry-After is validated", async (t) => {
  t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 100 });
  const doc = pollDocument(),
    attached = barrier();
  const calls: number[] = [],
    seen: string[] = [];
  let cancelled = 0;
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async () => {
      calls.push(Date.now());
      if (calls.length > 1) return pollPage("current");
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
    { source: (req) => client.registration(req), project: summary },
    (value) => seen.push(value.state),
    unexpected,
    doc,
  );
  try {
    await attached.promise;
    t.mock.timers.tick(3000);
    visibleAgain(doc);
    await turn();
    assert.deepEqual(calls, [100, 3100]);
    assert.equal(cancelled, 1);
    assert.deepEqual(seen, ["current"]);
  } finally {
    stop();
    client.dispose();
  }
});

for (const absolute of [false, true]) {
  test(`a delayed 429 retains its own ${absolute ? "HTTP date" : "seconds"} across body and callback waits`, async (t) => {
    t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 1000 });
    const attached = barrier(),
      caught = barrier(),
      release = barrier();
    const doc = pollDocument(),
      calls: number[] = [],
      flags: boolean[] = [];
    const errors: ReturnType<typeof failureDetails>[] = [];
    let stream!: ReadableStreamDefaultController<Uint8Array>;
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async () => {
        calls.push(Date.now());
        if (calls.length > 1) return pollPage("one");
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
          return summary(await client.registration(req));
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
      visibleAgain(doc);
      await turn();
      assert.deepEqual(calls, [1000]);
      t.mock.timers.tick(6000);
      release.resolve();
      await turn();
      assert.deepEqual(errors, [
        { status: 429, retryAfter: 20000, problem: capacityProblem },
      ]);
      const deadline = absolute ? 21000 : 29000;
      t.mock.timers.tick(deadline - 15000 - 1);
      await turn();
      assert.deepEqual(calls, [1000]);
      t.mock.timers.tick(1);
      await turn();
      assert.deepEqual(calls, [1000, deadline]);
      assert.deepEqual(flags, [false, true]);
    } finally {
      release.resolve();
      stop();
      client.dispose();
    }
  });
}

test("a queued fresh registration resumes when its genuine epoch is replaced", async (t) => {
  t.mock.timers.enable({ apis: ["Date", "setTimeout"], now: 100 });
  const doc = pollDocument(),
    calls: number[] = [],
    fresh: boolean[] = [];
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async (path) => {
      if (path !== "/workbench/registration")
        return json({ ...wire, policy_epoch: "new" });
      calls.push(Date.now());
      return calls.length === 1
        ? delayedResponse(
            { ...pollBinding, items: [], policy_epoch: "old" },
            31,
          )
        : pollPage("new");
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
        ...summary(page),
        terminal: false,
      }),
    },
    () => {},
    unexpected,
    doc,
  );
  try {
    await turn();
    visibleAgain(doc);
    t.mock.timers.tick(3000);
    await turn();
    assert.deepEqual(calls, [100]);
    await client.capabilities();
    await turn();
    t.mock.timers.tick(1);
    await turn();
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
  const doc = pollDocument();
  const client = new WorkbenchClient("scope", "csrf", async () => {
    calls.push(Date.now());
    return delayedResponse(wire, calls.length === 1 ? 41 : 0);
  });
  await client.capabilities();
  const stop = poll(
    async (request) => {
      const page = await client.capabilities({}, request);
      completed.push(request.fresh);
      return summary(page);
    },
    () => {},
    unexpected,
    doc,
  );
  try {
    visibleAgain(doc);
    doc.hidden = true;
    doc.dispatchEvent(new Event("visibilitychange"));
    t.mock.timers.tick(30000);
    await turn();
    assert.deepEqual(calls, [100]);
    t.mock.timers.tick(11000);
    await turn();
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
  const doc = pollDocument();
  const client = new WorkbenchClient("scope", "csrf", async () => {
    calls.push(Date.now());
    return delayedResponse(wire, 31);
  });
  const stops = seen.map((events) =>
    poll(
      {
        source: (request) => client.capabilities({}, request),
        project: (page: { policy_epoch: string }) => ({
          ...summary(page),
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
    await turn();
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
    visibleAgain(doc);
    stagger.mock.restore();
    t.mock.timers.tick(31000);
    await turn();
    t.mock.timers.tick(1);
    await turn();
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
    const doc = pollDocument();
    const release = barrier();
    const starts = new Map<string, number[]>();
    const pending: AbortSignal[] = [];
    const client = new WorkbenchClient("scope", "csrf", async (url, init) => {
      const cursor = new URL(String(url), "http://localhost").searchParams.get(
        "cursor",
      );
      if (!cursor) return json(wire);
      const times = starts.get(cursor) ?? [];
      times.push(Date.now());
      starts.set(cursor, times);
      if (cursor === "A" && times.length > 1) {
        assert.ok(init?.signal);
        pending.push(init.signal);
        await release.promise;
      }
      const delay = times.length === 1 ? ({ B: 7, C: 11 }[cursor] ?? 0) : 0;
      return delayedResponse(wire, delay);
    });
    await client.capabilities();
    const cursors = ["A", "B", "B", "C"];
    const observed = cursors.map(() => [] as string[]);
    const stops = cursors.map((cursor, index) =>
      poll(
        async (request) => ({
          ...summary(await client.capabilities({ cursor }, request)),
          terminal: request.fresh,
        }),
        (v) => observed[index]!.push(v.state),
        (e) => observed[index]!.push(String(failureDetails(e).status)),
        doc,
      ),
    );
    try {
      await turn();
      visibleAgain(doc);
      await turn();
      t.mock.timers.tick(6999);
      await turn();
      assert.deepEqual(starts.get("B"), [1000]);
      t.mock.timers.tick(1);
      await turn();
      assert.deepEqual(starts.get("B"), [1000, 8000]);
      assert.deepEqual(
        pending.map((s) => s.aborted),
        [false],
        "B's due GET preserves A",
      );
      if (laterEvent) {
        visibleAgain(doc);
        assert.deepEqual(
          pending.map((s) => s.aborted),
          [true, false],
        );
      } else {
        release.resolve();
        await turn();
      }
      t.mock.timers.tick(3999);
      await turn();
      assert.deepEqual(starts.get("C"), [1000]);
      t.mock.timers.tick(1);
      await turn();
      assert.deepEqual(starts.get("C"), [1000, 12000]);
      assert.equal(pending.at(-1)?.aborted, false);
      release.resolve();
      await turn();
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
    const doc = pollDocument(),
      held = barrier();
    const calls: number[] = [],
      seen: number[][] = [[], []];
    const client = new WorkbenchClient("scope", "csrf", async () => {
      calls.push(Date.now());
      return delayedResponse(
        {
          ...wire,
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
            return summary(page);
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
      visibleAgain(doc);
      stagger.mock.restore();
      t.mock.timers.tick(6999);
      await turn();
      assert.deepEqual(calls, [1000]);
      t.mock.timers.tick(1);
      await turn();
      t.mock.timers.tick(1);
      await turn();
      assert.deepEqual(calls, [1000, 8000]);
      assert.equal(
        seen[1]!.length,
        1,
        "the peer receives the already projected result at its first wake",
      );
      assert.deepEqual(seen[0], []);
      held.resolve();
      await turn();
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
    const older = pollDocument(),
      newer = pollDocument();
    const bind = barrier(),
      body = barrier(),
      projection = barrier();
    let gets = 0;
    const signals: AbortSignal[] = [];
    const client = new WorkbenchClient("scope", "csrf", async (_, init) => {
      gets++;
      assert.ok(init?.signal);
      signals.push(init.signal);
      if (gets === 3 && phase === "pending") await body.promise;
      if (gets === 3 && phase === "projecting") return delayedResponse(wire, 7);
      return json(wire);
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
          return { ...summary(page), terminal: req.fresh };
        },
        (v) => seen[i]!.push(v.state),
        (e) => seen[i]!.push(failureDetails(e).status),
        doc,
      ),
    );
    try {
      await turn();
      visibleAgain(older);
      visibleAgain(newer);
      await turn();
      assert.equal(gets, 3);
      bind.resolve();
      await turn();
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
      await turn();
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
  const doc = pollDocument(),
    held = barrier();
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
        visibleAgain(doc);
        joined = client.capabilities();
      }
      if (signals.length >= 3) await held.promise;
      return json(wire);
    },
  );
  await client.capabilities();
  const stop = poll(
    async (req) => ({
      ...summary(await client.capabilities({}, req)),
      terminal: req.fresh,
    }),
    (v) => events.push(v.state),
    (e) => events.push(failureDetails(e).status),
    doc,
  );
  try {
    await turn();
    visibleAgain(doc);
    assert.deepEqual(
      signals.map((s) => s.aborted),
      [false, false, true, false],
    );
    assert.equal(client.capabilities(), joined);
    held.resolve();
    await joined;
    await turn();
    assert.deepEqual(events, ["1", "1"]);
  } finally {
    held.resolve();
    stop();
    client.dispose();
  }
});

test("only observers in the refused read generation inherit the terminal Problem", async () => {
  for (const refresh of [false, true]) {
    const held = barrier(),
      docs = [pollDocument(), pollDocument()];
    const seen: (string | ReturnType<typeof failureDetails>)[][] = [[], []];
    let refuse = false;
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async () => (refuse ? dependencyRefusal() : pollPage("current")),
      pollBinding,
    );
    await client.registration();
    const stops = docs.map((doc, i) =>
      poll(
        {
          source: (req) => client.registration(req),
          project: async (page) => {
            if (!i) await held.promise;
            return { ...summary(page), terminal: false };
          },
        },
        (v) => seen[i]!.push(v.state),
        (e) => seen[i]!.push(failureDetails(e)),
        doc,
      ),
    );
    try {
      await turn();
      refuse = true;
      if (refresh) visibleAgain(docs[1]!);
      else await assert.rejects(client.registration(), ReadError);
      await turn();
      held.resolve();
      await turn();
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

test("pending capability reads share exactly the same named parameters and values", async () => {
  const release = barrier();
  let gets = 0;
  const client = new WorkbenchClient("scope", "csrf", async () => {
    const id = ++gets;
    if (id > 1) await release.promise;
    return json({ ...wire, next_cursor: String(id) });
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

for (const phase of ["pending", "projecting"] as const) {
  for (const cursor of ["record", "other"] as const) {
    test(`visible capability read with reordered parameters: ${phase} peer, cursor ${cursor}`, async () => {
      const resume = pollDocument();
      const release = barrier();
      const signals: AbortSignal[] = [];
      const client = new WorkbenchClient("scope", "csrf", async (_, init) => {
        assert.ok(init?.signal);
        signals.push(init.signal);
        const id = signals.length;
        if (id === 2 && phase === "pending") await release.promise;
        return json({ ...wire, next_cursor: "page-" + id });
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
      await turn();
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
        pollDocument(),
      );
      try {
        await turn();
        visibleAgain(resume);
        await turn();
        const replaced = cursor === "record";
        assert.equal(signals.length, 3);
        assert.equal(signals[1]!.aborted, replaced && phase === "pending");
        assert.deepEqual(updated, ["page-1", "page-3"]);
        release.resolve();
        await turn();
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
    const doc = pollDocument(),
      directBody = barrier(),
      bindPeer = barrier(),
      projecting = barrier();
    const starts: number[] = [];
    const seen: number[][] = [[], []];
    const client = new WorkbenchClient("scope", "csrf", async () => {
      starts.push(Date.now());
      const id = starts.length;
      if (earlyDirect && id === 2) await directBody.promise;
      return delayedResponse({ ...wire, next_cursor: String(id) }, 7);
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
      visibleAgain(doc);
      await turn();
      t.mock.timers.tick(1000);
      const direct = earlyDirect
        ? client.capabilities({ limit: 2, cursor: "record" })
        : undefined;
      t.mock.timers.tick(5999);
      await turn();
      assert.deepEqual(starts, earlyDirect ? [100, 1100] : [100]);
      t.mock.timers.tick(1);
      await turn();
      const firstTwo = [100, earlyDirect ? 1100 : 7100];
      assert.deepEqual(starts, firstTwo);
      directBody.resolve();
      if (direct) assert.equal((await direct).next_cursor, "2");
      await turn();
      bindPeer.resolve();
      await turn();
      assert.deepEqual(
        seen,
        [[], [2]],
        "the peer joins the observed page immediately",
      );
      projecting.resolve();
      await turn();
      visibleAgain(doc);
      t.mock.timers.tick(6999);
      await turn();
      assert.deepEqual(starts, firstTwo);
      t.mock.timers.tick(1);
      await turn();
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
  const doc = pollDocument(),
    directBody = barrier();
  const starts: number[] = [],
    seen: string[] = [];
  const client = new WorkbenchClient("scope", "csrf", async () => {
    starts.push(Date.now());
    const id = starts.length;
    if (id === 2) await directBody.promise;
    return delayedResponse(
      { ...wire, next_cursor: String(id) },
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
    visibleAgain(doc);
    t.mock.timers.tick(1100);
    const direct = client.capabilities(original);
    await turn();
    directBody.resolve();
    assert.equal((await direct).next_cursor, "2");
    await turn();
    t.mock.timers.tick(17899);
    await turn();
    assert.deepEqual(
      seen,
      [],
      "the early direct GET belongs to its direct readers",
    );
    assert.deepEqual(starts, [100, 1200]);
    t.mock.timers.tick(1);
    await turn();
    assert.deepEqual(starts, [100, 1200, 19100]);
    assert.deepEqual(seen, ["3"]);
  } finally {
    directBody.resolve();
    stop();
    client.dispose();
  }
});
