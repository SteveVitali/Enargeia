// Strict, bounded decoding of read responses: duplicate members, lone surrogates, numbers, UTF-8
// and the streamed byte bounds.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  ReadError,
  strictJSON,
  WorkbenchClient,
} from "../../../src/workbench-client.ts";
import { emptyCapabilityPage, jsonResponse } from "../client-fakes.ts";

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
    { ...emptyCapabilityPage, private: true },
    { ...emptyCapabilityPage, completeness: "ok" },
    { ...emptyCapabilityPage, snapshot_ref: { kind: "test" } },
  ]) {
    const c = new WorkbenchClient("a", "b", async () => jsonResponse(obj));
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

test("read rejects invalid UTF-8, oversize payloads and wrong successful status", async () => {
  for (const response of [
    new Response(new Uint8Array([34, 255, 34]), {
      headers: { "Content-Type": "application/json" },
    }),
    new Response(" ".repeat(2 * 1024 * 1024 + 1), {
      headers: { "Content-Type": "application/json" },
    }),
    new Response(JSON.stringify(emptyCapabilityPage), {
      status: 202,
      headers: { "Content-Type": "application/json" },
    }),
  ]) {
    const c = new WorkbenchClient("a", "b", async () => response);
    await assert.rejects(c.capabilities());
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

test("list and bootstrap enforce their own streamed UTF-8 byte bounds and cancel excess bodies", async (t) => {
  const binding = { stage: "O208", version: "fixture" };
  const encoder = new TextEncoder();
  const limit = 1024 * 1024;
  for (const registration of [false, true]) {
    const page = registration
      ? { ...binding, items: [], policy_epoch: "😀" }
      : { ...emptyCapabilityPage, policy_epoch: "😀" };
    const maximum = registration ? 2 * limit : limit;
    const lengths = registration
      ? [limit, limit + 1, maximum, maximum + 1]
      : [limit, limit + 1];
    for (const length of lengths) {
      for (const declared of [undefined, "8"]) {
        await t.test(
          `${registration ? "registration" : "capability list"} of ${length} bytes, Content-Length ${declared ?? "absent"}`,
          async () => {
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
                const headers = new Headers({
                  "Content-Type": "application/json",
                });
                if (declared !== undefined)
                  headers.set("Content-Length", declared);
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
          },
        );
      }
    }
  }
});
