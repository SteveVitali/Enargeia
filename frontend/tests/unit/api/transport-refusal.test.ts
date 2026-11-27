import assert from "node:assert/strict";
import test from "node:test";
import { ReadError, WorkbenchClient } from "../../../src/workbench-client.ts";

// The closed refusal codes are the security middleware's browser-transport JSON 403s (FUND03).
test("only the closed security JSON 403 codes supply browser or session guidance", async () => {
  for (const [status, media, body, code] of [
    [
      403,
      "application/json",
      '{"code":"fetch_metadata_required"}',
      "fetch_metadata_required",
    ],
    [403, "application/json", '{"code":"csrf_rejected"}', "csrf_rejected"],
    [403, "application/json", "null", undefined],
    [403, "application/json", '{"code":"origin_rejected"}', undefined],
    [
      403,
      "application/json",
      '{"code":"csrf_rejected","detail":"private"}',
      undefined,
    ],
    [
      403,
      "application/json",
      '{"code":"csrf_rejected","code":"csrf_rejected"}',
      undefined,
    ],
    [403, "application/problem+json", '{"code":"csrf_rejected"}', undefined],
    [403, "text/plain", '{"code":"fetch_metadata_required"}', undefined],
    [503, "application/json", '{"code":"fetch_metadata_required"}', undefined],
  ] as const) {
    const client = new WorkbenchClient(
      "scope",
      "csrf",
      async () =>
        new Response(body, {
          status,
          headers: { "Content-Type": media, "Retry-After": "2" },
        }),
      { stage: "O208", version: "fixture" },
    );
    await assert.rejects(client.registration(), (error: unknown) => {
      assert.ok(error instanceof ReadError);
      assert.equal(error.status, status);
      assert.equal(error.problem, undefined);
      assert.equal(error.retryAfter, 2000);
      assert.equal(error.transportCode, code);
      assert.ok(!error.message.includes("private"));
      return true;
    });
    client.dispose();
  }
});
