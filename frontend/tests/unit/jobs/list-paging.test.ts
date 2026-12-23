// A list position keeps the server's opaque cursors in the order they were
// read, counts the rows before the page, and recognises only the typed reset.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  FIRST_PAGE,
  current,
  isCursorReset,
  nextPage,
  pageWords,
  previousPage,
} from "../../../src/jobs/list-paging.ts";
import type { Problem } from "../../../src/wire.generated.ts";

test("pages move forward by the served cursor and back by the earlier one", () => {
  const second = nextPage(FIRST_PAGE, "opaque-1", 50);
  const third = nextPage(second, "opaque-2", 12);
  assert.deepEqual(current(second), { cursor: "opaque-1", before: 50 });
  assert.deepEqual(current(third), { cursor: "opaque-2", before: 62 });
  assert.deepEqual(previousPage(third), second);
  assert.deepEqual(previousPage(second), FIRST_PAGE);
  assert.deepEqual(previousPage(FIRST_PAGE), FIRST_PAGE);
  assert.equal(current(FIRST_PAGE).cursor, null);
});

test("a page states its rows and whether more follow, never a total", () => {
  const second = nextPage(FIRST_PAGE, "c", 50);
  assert.equal(
    pageWords(second, 13, false),
    "Page 2: rows 51 to 63; no further page.",
  );
  // A bounded page may be shorter than the page before it, or show nothing.
  assert.equal(
    pageWords(nextPage(second, "d", 7), 1, true),
    "Page 3: rows 58 to 58; more rows follow.",
  );
  assert.equal(
    pageWords(FIRST_PAGE, 0, false),
    "Page 1: no rows shown; no further page.",
  );
});

test("only the typed 410 is a reset", () => {
  const problem = (status: number, code: Problem["code"]): Problem => ({
    type: "urn:enargeia:engine:error",
    status,
    code,
    detail: "d",
    request_id: "r",
    operation_id: "arch_c11_1",
    retryable: false,
    next_operation_ids: ["arch_c11_1"],
    field_errors: [],
  });
  const refused = (status: number, code: Problem["code"]) =>
    isCursorReset({ kind: "refused", problem: problem(status, code) });
  assert.equal(refused(410, "expired"), true);
  assert.equal(refused(400, "invalid_request"), false);
  assert.equal(refused(404, "absent"), false);
  assert.equal(refused(410, "conflict"), false);
  assert.equal(
    isCursorReset({ kind: "transport", status: 410, code: "x" }),
    false,
  );
});
