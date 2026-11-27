// WorkbenchClient requests, capability-page decoding and refusal mapping: what a GET sends, which
// bodies become a typed Problem and which refusals end the read scope.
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
  emptyCapabilityPage,
  jsonResponse,
  nextMacrotask,
  visibleDocument,
} from "../client-fakes.ts";

test("registered GET supplies only same-origin credentials and browser-controlled proof", async () => {
  const c = new WorkbenchClient(
    "session/fixture",
    "masked",
    async (path, init) => {
      assert.equal(
        path,
        `${capabilityRead.path}?limit=200&cursor=c&filter_ref=ref`,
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
      return jsonResponse(emptyCapabilityPage);
    },
  );
  assert.deepEqual(
    await c.capabilities({ limit: 200, cursor: "c", filter_ref: "ref" }),
    emptyCapabilityPage,
  );
  for (const limit of [0, 201, 1.5])
    assert.throws(() => c.capabilities({ limit }), ReadError);
  assert.throws(() => c.capabilities({ cursor: "" }), ReadError);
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
  release(jsonResponse(emptyCapabilityPage));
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

test("typed refusal stops polling and preserves the safe Problem", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const doc = visibleDocument();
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
  try {
    await Promise.resolve();
    doc.dispatchEvent(new Event("visibilitychange"));
    t.mock.timers.tick(90000);
    assert.equal(reads, 1);
    assert.equal(failures.length, 1);
  } finally {
    stop();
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

// The examples are capability_discovery_examples of the design's E201-journeys.json.
test("the design's capability-discovery examples and their nested negatives use the typed GET", async () => {
  const { readFileSync } = await import("node:fs");
  const original = JSON.parse(
    readFileSync(
      new URL(
        "../../../../docs/design/engine-phase2/E201-journeys.json",
        import.meta.url,
      ),
      "utf8",
    ),
  );
  const examples = original.capability_discovery_examples;
  const fixture = { ...emptyCapabilityPage, items: examples };
  let value: unknown = fixture;
  const c = new WorkbenchClient("scoped", "masked", async () =>
    jsonResponse(value),
  );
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

test("only declared Problem media exposes an error body, preserving refusal status", async (t) => {
  for (const status of [409, 401, 403, 503]) {
    for (const media of ["application/json", "application/problem+json"]) {
      await t.test(`HTTP ${status} as ${media}`, async () => {
        let calls = 0;
        const problem = {
          type: "urn:enargeia:engine:error",
          status,
          code: "conflict",
          detail: "safe",
          request_id: "fixture",
          operation_id: capabilityRead.operation,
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
      });
    }
  }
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
    await t.test(
      `${media} body ${body.includes("request_id") ? "with a typed Problem" : JSON.stringify(body)}`,
      async () => {
        const doc = visibleDocument();
        let requests = 0;
        const client = new WorkbenchClient(
          "scope",
          "csrf",
          async (path) => {
            requests++;
            return path === REGISTRATION_PATH
              ? new Response(body, {
                  status: 404,
                  headers: { "Content-Type": media },
                })
              : jsonResponse(emptyCapabilityPage);
          },
          { stage: "O208", version: "fixture" },
        );
        let displayed = !!(await client.capabilities());
        let notices = 0;
        client.onAuthorityChange(() => {
          notices++;
          displayed = false;
          assert.equal(client.observation(capabilityRead.operation), undefined);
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
          await nextMacrotask();
          assert.equal(polls, 1);
          await assert.rejects(client.capabilities(), ReadError);
          assert.equal(requests, 2);
        } finally {
          stop();
        }
      },
    );
  }
});

test("an absent individual page preserves registration authority", async () => {
  const binding = { stage: "O208", version: "fixture" };
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async (path) =>
      path === REGISTRATION_PATH
        ? jsonResponse({ ...binding, items: [], policy_epoch: "epoch" })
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
