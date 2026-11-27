// The rendered components (static server markup): observed text is always
// text, never markup; the graph outline renders each node and relation once,
// so its size is bounded by the neighbourhood at the 200-node/500-edge caps;
// unknown reason codes and a missing module list render as stated states.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { FunctionComponent, ReactNode } from "react";
import type {
  GraphEdge,
  Neighbourhood,
} from "../../../src/inspection/bounds.ts";
import { components } from "../render-components.ts";

const c = await components();
function html<P extends object>(type: (props: P) => ReactNode, props: P) {
  return c.renderToStaticMarkup(
    c.createElement(type as FunctionComponent<P>, props),
  );
}

const IMG = '<img src=x onerror="alert(1)">';
const JS = "javascript:alert(1)";

/** No markup or script URL from observed values reached the output as markup. */
function assertInert(out: string) {
  assert.ok(!/<img|<script|onerror=/i.test(out.replace(/&lt;[^]*?&gt;/g, "")));
  assert.ok(!out.includes("<img"), out.slice(0, 400));
  assert.ok(!/(href|src)="javascript:/i.test(out));
  assert.ok(out.includes("&lt;img"));
}

test("observed values render as text in every component", () => {
  assertInert(
    html(c.ResourceHeader, {
      kind: IMG,
      id: IMG,
      version: IMG,
      status: IMG,
      authority: JS + IMG,
      omissions: IMG,
      observedAt: 0,
      now: 1000,
    }),
  );
  assertInert(
    html(c.EvidenceSummary, {
      caption: IMG,
      axes: [{ label: IMG, value: null }],
    }),
  );
  assertInert(
    html(c.VersionDiff, {
      before: { label: IMG, values: { [IMG]: JS } },
      after: { label: "after", values: { [IMG]: IMG } },
    }),
  );
  assertInert(
    html(c.StateNotice, {
      state: { kind: "blocked", reason: IMG, owner: JS },
    }),
  );
  assertInert(
    html(c.ActionMenu, {
      label: IMG,
      actions: [
        {
          operation_id: IMG,
          state: "unsupported",
          reason_code: IMG,
          owner: JS,
        },
      ],
    }),
  );
  const hood: Neighbourhood = {
    nodes: [
      { id: JS, label: IMG, depth: 0 },
      { id: IMG, label: JS, depth: 1 },
    ],
    edges: [{ from: JS, to: IMG, label: IMG }],
    omissions: [IMG],
  };
  assertInert(
    html(c.BoundedGraph, {
      label: IMG,
      hood,
      depth: 1,
      maxDepth: 3,
      onSelect: () => undefined,
      onExpand: () => undefined,
    }),
  );
});

test("a reason code naming an object property is an unknown code, not a crash", () => {
  for (const code of ["__proto__", "constructor", "toString", "hasOwnProperty"])
    assert.equal(c.reasonText(code), `reason ${code}`);
  assert.equal(
    c.reasonText("handler_unavailable"),
    "no handler is connected for this operation",
  );
  const out = html(c.ActionMenu, {
    label: "ops",
    actions: [
      {
        operation_id: "op",
        state: "blocked",
        reason_code: "__proto__",
        owner: "o",
      },
    ],
  });
  assert.ok(out.includes("reason __proto__"));
});

test("a disabled action names its reason through aria-describedby", () => {
  const out = html(c.ActionMenu, {
    label: "ops",
    actions: [
      { operation_id: "op", state: "available", reason_code: null, owner: "o" },
    ],
    onInvoke: () => undefined,
    disabledReason: "Wait for a current read.",
  });
  const described = /aria-describedby="([^"]+)"/.exec(out)?.[1];
  assert.ok(described, out);
  assert.ok(out.includes(`id="${described}"> Wait for a current read.</span>`));
});

/** Each node links to the next `fan` nodes: paths grow exponentially. */
function chain(
  nodes: number,
  fan: number,
): Neighbourhood & { edges: GraphEdge[] } {
  const edges: GraphEdge[] = [];
  for (let i = 0; i < nodes; i++)
    for (let k = 1; k <= fan && i + k < nodes; k++)
      edges.push({ from: `n${i}`, to: `n${i + k}`, label: "next" });
  return {
    nodes: Array.from({ length: nodes }, (_, i) => ({
      id: `n${i}`,
      label: `n${i}`,
      depth: Math.min(i, 3),
    })),
    edges,
    omissions: [],
  };
}

function outline(hood: Neighbourhood) {
  const start = performance.now();
  const out = html(c.BoundedGraph, {
    label: "G",
    hood,
    depth: 3,
    maxDepth: 3,
    onSelect: () => undefined,
    onExpand: () => undefined,
  });
  const ms = performance.now() - start;
  // The outline ends where the node table begins.
  const list = out.slice(
    out.indexOf('<ul class="outline"'),
    out.indexOf('<div class="paged">'),
  );
  return {
    out,
    ms,
    items: (list.match(/<li/g) ?? []).length,
    relations: (list.match(/next: <button/g) ?? []).length,
  };
}

test("the outline renders each node and relation once, bounded at the caps", () => {
  // 26 nodes, 49 relations: one outline entry per path would be ~200,000.
  const small = chain(26, 2);
  const one = outline(small);
  assert.ok(
    one.items <= small.nodes.length + small.edges.length,
    `${one.items} outline entries for ${small.edges.length} relations`,
  );
  assert.equal(one.relations, small.edges.length);
  assert.ok(one.out.length < 200_000, `${one.out.length} characters`);
  // At the caps: 200 nodes and 500 relations.
  const caps = chain(200, 3);
  caps.edges.splice(500);
  assert.equal(caps.edges.length, 500);
  const big = outline(caps);
  assert.ok(big.items <= 700, `${big.items} outline entries`);
  assert.equal(big.relations, 500);
  assert.ok(big.out.length < 2_000_000, `${big.out.length} characters`);
  assert.ok(big.ms < 2_000, `${big.ms} ms`);
});

test("a missing or malformed module list is an unknown state in the navigation", () => {
  const root = {
    dataset: { realm: "r", scope: "s" },
  } as unknown as HTMLElement;
  const client = {} as Parameters<typeof c.Shell>[0]["client"];
  const out = html(c.Shell, { root, client, modules: null });
  const nav = out.slice(
    out.indexOf('<nav aria-label="Workbench modules">'),
    out.indexOf("</nav>"),
  );
  assert.ok(
    nav.includes(
      "Unknown:</strong> Missing evidence: The workbench module list this page serves could not be read; reload this page.",
    ),
    nav,
  );
  const listed = html(c.Shell, {
    root,
    client,
    modules: [["catalog", "Catalog"]],
  });
  assert.ok(!listed.includes("module list this page serves"));
  assert.ok(listed.includes('href="/workbench/catalog"'));
});
