import assert from "node:assert/strict";
import { test } from "node:test";
import { capabilityRead } from "../../../src/wire.generated.ts";
import { ReadError, WorkbenchClient } from "../../../src/workbench-client.ts";

const binding = { stage: "O208", version: "fixture" };
const page = { ...binding, policy_epoch: "current", items: [] };

test("reset releases a refused body between fetch completion and reader attachment", async () => {
  let deliver!: (response: Response) => void;
  const headers = new Promise<Response>((resolve) => {
    deliver = resolve;
  });
  let classified = false,
    pulls = 0,
    cancels = 0;
  const stream = new ReadableStream(
    {
      pull() {
        pulls++;
      },
      cancel() {
        cancels++;
      },
    },
    { highWaterMark: 0 },
  );
  class Refusal extends Response {
    override get status() {
      classified = true;
      return super.status;
    }
  }
  let sends = 0;
  const client = new WorkbenchClient(
    "fixture",
    "token",
    () => (++sends === 1 ? headers : Promise.resolve(Response.json(page))),
    binding,
  );
  const result = assert.rejects(client.registration(), ReadError);
  deliver(
    new Refusal(stream, {
      status: 503,
      headers: { "Content-Type": capabilityRead.problem },
    }),
  );
  // Fetch's await resumes first. Its query result has not reached the outer reader yet.
  await Promise.resolve();
  assert.equal(classified, true, "refusal headers reached the query");
  assert.equal(stream.locked, false);
  client.reset("replacement", "token", binding);
  assert.equal(cancels, 1, "unattached response disposed during reset");
  assert.equal(pulls, 0);
  await result;
  assert.deepEqual(await client.registration(), page);
  client.close();
});

test("an unexpected successful response releases its unread body", async () => {
  for (const [status, media] of [
    [200, "text/plain"],
    [201, "application/json"],
  ] as const) {
    let cancels = 0,
      pulls = 0;
    const stream = new ReadableStream(
      {
        pull() {
          pulls++;
        },
        cancel() {
          cancels++;
        },
      },
      { highWaterMark: 0 },
    );
    const client = new WorkbenchClient(
      "fixture",
      "token",
      async () =>
        new Response(stream, { status, headers: { "Content-Type": media } }),
      binding,
    );
    await assert.rejects(
      client.registration(),
      (error: unknown) =>
        error instanceof ReadError &&
        error.status === 502 &&
        error.message === "Unexpected read response.",
    );
    assert.equal(cancels, 1, "unexpected response disposed");
    assert.equal(pulls, 0);
    assert.equal(stream.locked, false);
    client.close();
  }
});
