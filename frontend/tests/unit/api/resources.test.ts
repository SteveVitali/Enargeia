// The list path carries a filter and the server's opaque cursor, exactly.
import assert from "node:assert/strict";
import { test } from "node:test";
import { listPath } from "../../../src/api/resources.ts";

test("a list path sends a filter and a cursor back exactly, and nothing else", () => {
  assert.equal(listPath("/v1/engine/jobs", {}), "/v1/engine/jobs");
  assert.equal(
    listPath("/v1/engine/jobs", { cursor: null, filter: "" }),
    "/v1/engine/jobs",
  );
  const cursor = "50.0.a+b/c=.&filter_ref=x";
  const sent = new URL("http://h" + listPath("/p", { cursor, filter: "a b" }));
  assert.equal(sent.searchParams.get("cursor"), cursor);
  assert.deepEqual(sent.searchParams.getAll("filter_ref"), ["a b"]);
});
