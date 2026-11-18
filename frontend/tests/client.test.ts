import assert from "node:assert/strict";
import { test } from "node:test";
import {
  poll,
  pollDelay,
  ReadError,
  retryDelay,
  strictJSON,
  WorkbenchClient,
} from "../src/client.ts";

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
    async () => ({
      state: "active",
      terminal,
      retryAfter: ++reads === 1 ? 45000 : 0,
    }),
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
    async () => {
      reads++;
      throw new ReadError(503, "unavailable");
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
    async () => {
      reads++;
      return { state, terminal: false, retryAfter: 0 };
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
    const c = new WorkbenchClient("a", "b", async () =>
      json({ stage, version, policy_epoch: "1", items: [] }),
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
        "../../docs/design/engine-phase2/E201-journeys.json",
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
