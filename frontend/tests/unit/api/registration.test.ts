// The registration read: exact evidence fields, the server-declared binding (stage and version) and
// the epoch limit.
import assert from "node:assert/strict";
import { test } from "node:test";
import { capabilityRead } from "../../../src/wire.generated.ts";
import { ReadError, WorkbenchClient } from "../../../src/workbench-client.ts";
import {
  REGISTRATION_PATH,
  emptyCapabilityPage,
  jsonResponse,
} from "../client-fakes.ts";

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
        operation_id: capabilityRead.operation,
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

test("registration rejects historical stages and nonstring versions even on empty pages", async () => {
  for (const [stage, version] of [
    ["original", "fixture"],
    ["O208", { length: 1 }],
  ]) {
    const c = new WorkbenchClient(
      "a",
      "b",
      async () =>
        jsonResponse({ stage, version, policy_epoch: "1", items: [] }),
      { stage: "O208", version: "fixture" },
    );
    await assert.rejects(c.registration(), ReadError);
  }
});

test("registration binds empty and populated pages to the server declaration and epoch", async (t) => {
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
      await t.test(
        `${items.length ? "populated" : "empty"} page with changed ${Object.keys(change).join()}`,
        async () => {
          let data: unknown = page;
          const client = new WorkbenchClient(
            "actor",
            "csrf",
            async () => jsonResponse(data),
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
        },
      );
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
        ? jsonResponse(page)
        : new Promise<Response>((resolve) => {
            finish = resolve;
          }),
    first,
  );
  const pending = c.registration();
  c.reset("actor", "csrf", second);
  next = true;
  assert.deepEqual(await c.registration(), page);
  finish(jsonResponse({ ...page, version: first.version }));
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
        return jsonResponse({});
      },
      binding,
    );
    await assert.rejects(client.registration(), ReadError);
    assert.equal(calls, 0);
  }
});

test("registration keeps its declared binding until explicit reset", async () => {
  const original = { stage: "O208", version: "one" };
  let page = { ...original, policy_epoch: "e", items: [] };
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async () => jsonResponse(page),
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

test("registration and capability pages agree on the Unicode scalar epoch limit", async () => {
  const binding = { stage: "O208", version: "fixture" };
  for (const n of [256, 257]) {
    const epoch = "😀".repeat(n);
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async (path) =>
        jsonResponse(
          path === REGISTRATION_PATH
            ? { ...binding, policy_epoch: epoch, items: [] }
            : { ...emptyCapabilityPage, policy_epoch: epoch },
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
      async () => jsonResponse(value),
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
