// Rendering bounds: pages of at most 200 rows (50 by default) and graph
// neighbourhoods cut at 3 levels, 20 roots, 200 nodes and 500 edges, each cut
// reported and no edge naming an omitted node.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  GRAPH_LIMITS,
  PAGE_SIZE_DEFAULT,
  PAGE_SIZE_MAX,
  fieldChanges,
  neighbourhood,
  pageOf,
} from "../../../src/inspection/bounds.ts";

const rows = Array.from({ length: 451 }, (_, i) => i);

test("a page holds 50 rows by default and never more than 200", () => {
  assert.equal(PAGE_SIZE_DEFAULT, 50);
  assert.equal(PAGE_SIZE_MAX, 200);
  const first = pageOf(rows, 0);
  assert.deepEqual(
    [first.first, first.last, first.total, first.rows.length],
    [1, 50, 451, 50],
  );
  for (const size of [201, 10_000, Infinity])
    assert.equal(pageOf(rows, 0, size).rows.length, 200);
  assert.equal(pageOf(rows, 0, 0).rows.length, 50);
  assert.equal(pageOf(rows, 0, -3).rows.length, 1);
});

test("a start beyond the end shows the last page; a start inside a page keeps it", () => {
  const last = pageOf(rows, 10_000, 200);
  assert.deepEqual([last.first, last.last, last.start], [401, 451, 400]);
  assert.deepEqual(pageOf(rows, 75, 50).rows[0], 75);
  const none = pageOf([], 3);
  assert.deepEqual(
    [none.first, none.last, none.total, none.rows.length],
    [0, 0, 0, 0],
  );
});

const star =
  (n: number, prefix = "n") =>
  (id: string) =>
    id.split("/").length > 4
      ? []
      : Array.from({ length: n }, (_, i) => ({
          id: `${id}/${prefix}${i}`,
          label: `${prefix}${i}`,
          edge: "rel",
        }));
const roots = (n: number) =>
  Array.from({ length: n }, (_, i) => ({ id: `r${i}`, label: `r${i}` }));

test("a neighbourhood keeps at most 20 roots and reports the rest", () => {
  const hood = neighbourhood(roots(23), () => [], {});
  assert.equal(hood.nodes.length, 20);
  assert.deepEqual(hood.omissions, [
    "3 of 23 roots omitted: at most 20 roots per request.",
  ]);
});

test("node and edge bounds cut the expansion, are reported, and no edge names an omitted node", () => {
  const hood = neighbourhood(roots(20), star(30), { depth: 3 });
  assert.equal(hood.nodes.length, GRAPH_LIMITS.nodes);
  assert.ok(hood.edges.length <= GRAPH_LIMITS.edges);
  const ids = new Set(hood.nodes.map((n) => n.id));
  for (const e of hood.edges) assert.ok(ids.has(e.from) && ids.has(e.to));
  assert.ok(
    hood.omissions.some((o) => o.endsWith("at most 200 nodes per request.")),
  );
  const dense = neighbourhood(
    roots(2),
    (id) =>
      id.startsWith("r")
        ? Array.from({ length: 99 }, (_, i) => ({
            id: `x${i}`,
            label: "x",
            edge: "e",
          }))
        : Array.from({ length: 99 }, (_, i) => ({
            id: `x${i}`,
            label: "x",
            edge: "e",
          })),
    { depth: 2 },
  );
  assert.equal(dense.edges.length, 500);
  assert.ok(
    dense.omissions.some((o) => o.endsWith("at most 500 edges per request.")),
  );
});

test("depth is bounded by the request and by 3; unexpanded nodes are reported", () => {
  const one = neighbourhood(roots(1), star(2), { depth: 1 });
  assert.equal(Math.max(...one.nodes.map((n) => n.depth)), 1);
  assert.deepEqual(one.omissions, [
    "2 nodes at depth 1 are not expanded; expand one more level to request them.",
  ]);
  const deep = neighbourhood(roots(1), star(1), { depth: 99 });
  assert.equal(Math.max(...deep.nodes.map((n) => n.depth)), 3);
  assert.deepEqual(deep.omissions, [
    "1 nodes at depth 3 are not expanded: at most 3 levels per request.",
  ]);
});

test("a producer's stricter limits apply; looser ones do not", () => {
  const strict = neighbourhood(roots(10), star(10), {
    roots: 2,
    nodes: 5,
    edges: 3,
  });
  assert.equal(strict.nodes.length, 5);
  assert.equal(strict.edges.length, 3);
  const loose = neighbourhood(roots(30), () => [], { roots: 1000 });
  assert.equal(loose.nodes.length, 20);
});

test("field changes list added, removed and changed fields only", () => {
  assert.deepEqual(
    fieldChanges({ a: "1", b: "2", c: "3" }, { b: "2", c: "4", d: "5" }),
    [
      { field: "a", change: "removed", before: "1" },
      { field: "c", change: "changed", before: "3", after: "4" },
      { field: "d", change: "added", after: "5" },
    ],
  );
  assert.deepEqual(fieldChanges({ x: "" }, { x: "" }), []);
  assert.deepEqual(fieldChanges({}, { constructor: "x" }), [
    { field: "constructor", change: "added", after: "x" },
  ]);
});

test("a node reached many times past the bound is one omission; a relation seen from both ends is one edge", () => {
  // Every root links to the same 300 shared neighbours.
  const shared = Array.from({ length: 300 }, (_, i) => ({
    id: `s${i}`,
    label: "s",
    edge: "e",
  }));
  const hood = neighbourhood(
    roots(5),
    (id) => (id.startsWith("r") ? shared : []),
    { depth: 1 },
  );
  assert.equal(hood.nodes.length, 200);
  assert.ok(
    hood.omissions.includes(
      "105 neighbours not shown: at most 200 nodes per request.",
    ),
  );
  // Symmetric adjacency: a—b—c as a path; leaves are not reported as unexpanded.
  const path: Record<string, string[]> = { a: ["b"], b: ["a", "c"], c: ["b"] };
  const line = neighbourhood([{ id: "a", label: "a" }], (id) =>
    (path[id] ?? []).map((n) => ({ id: n, label: n, edge: "next" })),
  );
  assert.deepEqual(
    line.edges.map((e) => `${e.from}-${e.to}`),
    ["a-b", "b-c"],
  );
  assert.deepEqual(line.omissions, []);
});
