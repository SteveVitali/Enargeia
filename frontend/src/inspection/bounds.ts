// The rendering bounds of inspection views (E201 §§5, 7): paged tables and
// bounded graph neighbourhoods. Pure functions; a producer may impose stricter
// limits than these, never looser ones.

/** Rows a table renders per page by default, and at most. */
export const PAGE_SIZE_DEFAULT = 50;
export const PAGE_SIZE_MAX = 200;

export type Page<T> = {
  readonly rows: readonly T[];
  /** 1-based index of the first and last row shown; 0 and 0 when none. */
  readonly first: number;
  readonly last: number;
  readonly total: number;
  readonly size: number;
  readonly start: number;
};

/** The page of `rows` from `start` with at most `size` (≤ 200) rows. */
export function pageOf<T>(
  rows: readonly T[],
  start: number,
  size: number = PAGE_SIZE_DEFAULT,
): Page<T> {
  const bounded = Math.min(
    PAGE_SIZE_MAX,
    Math.max(1, Math.floor(size) || PAGE_SIZE_DEFAULT),
  );
  const lastStart = Math.max(
    0,
    Math.floor((rows.length - 1) / bounded) * bounded,
  );
  const from = Math.min(Math.max(0, Math.floor(start) || 0), lastStart);
  const shown = rows.slice(from, from + bounded);
  return {
    rows: shown,
    first: shown.length ? from + 1 : 0,
    last: from + shown.length,
    total: rows.length,
    size: bounded,
    start: from,
  };
}

export type GraphLimits = {
  readonly depth: number;
  readonly roots: number;
  readonly nodes: number;
  readonly edges: number;
};

/** The largest neighbourhood one graph request may return. */
export const GRAPH_LIMITS: GraphLimits = {
  depth: 3,
  roots: 20,
  nodes: 200,
  edges: 500,
};

export type GraphNode = {
  readonly id: string;
  readonly label: string;
  readonly depth: number;
};
export type GraphEdge = {
  readonly from: string;
  readonly to: string;
  readonly label: string;
};

/** A bounded neighbourhood and what the bounds left out. */
export type Neighbourhood = {
  readonly nodes: readonly GraphNode[];
  readonly edges: readonly GraphEdge[];
  /** Nodes reached but not expanded, and why; empty when nothing was cut. */
  readonly omissions: readonly string[];
};

/**
 * The breadth-first neighbourhood of `roots` up to the requested depth, cut at
 * the stricter of `limits` and GRAPH_LIMITS. Each cut is reported; nothing is
 * expanded beyond a bound and no edge names an omitted node.
 */
export function neighbourhood(
  roots: readonly { id: string; label: string }[],
  adjacent: (
    id: string,
  ) => readonly { id: string; label: string; edge: string }[],
  requested: Partial<GraphLimits> = {},
): Neighbourhood {
  const limits = {} as Record<keyof GraphLimits, number>;
  for (const key of Object.keys(GRAPH_LIMITS) as (keyof GraphLimits)[])
    limits[key] = Math.max(
      0,
      Math.min(GRAPH_LIMITS[key], requested[key] ?? GRAPH_LIMITS[key]),
    );
  const omissions: string[] = [];
  if (roots.length > limits.roots)
    omissions.push(
      `${roots.length - limits.roots} of ${roots.length} roots omitted: at most ${limits.roots} roots per request.`,
    );
  const nodes = new Map<string, GraphNode>();
  const edges: GraphEdge[] = [];
  let frontier: GraphNode[] = [];
  // Distinct omitted nodes; a relation is cut once however often reached.
  const cutNodes = new Set<string>();
  const seen = new Set<string>();
  let cutEdges = 0;
  for (const root of roots.slice(0, limits.roots)) {
    if (nodes.has(root.id)) continue;
    if (nodes.size >= limits.nodes) {
      cutNodes.add(root.id);
      continue;
    }
    const node = { id: root.id, label: root.label, depth: 0 };
    nodes.set(root.id, node);
    frontier.push(node);
  }
  for (let depth = 1; depth <= limits.depth && frontier.length; depth++) {
    const next: GraphNode[] = [];
    for (const node of frontier)
      for (const near of adjacent(node.id)) {
        if (!nodes.has(near.id)) {
          if (nodes.size >= limits.nodes) {
            cutNodes.add(near.id);
            continue;
          }
          const added = { id: near.id, label: near.label, depth };
          nodes.set(near.id, added);
          next.push(added);
        }
        // The same relation reached from its other end is not a new edge.
        const pair = [node.id, near.id].sort().join("\u0000") + near.edge;
        if (seen.has(pair)) continue;
        seen.add(pair);
        if (edges.length >= limits.edges) {
          cutEdges++;
          continue;
        }
        edges.push({ from: node.id, to: near.id, label: near.edge });
      }
    frontier = next;
  }
  if (cutNodes.size)
    omissions.push(
      `${cutNodes.size} neighbours not shown: at most ${limits.nodes} nodes per request.`,
    );
  if (cutEdges)
    omissions.push(
      `${cutEdges} relations not shown: at most ${limits.edges} edges per request.`,
    );
  // Only nodes with a neighbour not already shown were left unexpanded.
  const unexpanded = frontier.filter((n) =>
    adjacent(n.id).some((near) => !nodes.has(near.id)),
  ).length;
  if (unexpanded && limits.depth < GRAPH_LIMITS.depth)
    omissions.push(
      `${unexpanded} nodes at depth ${limits.depth} are not expanded; expand one more level to request them.`,
    );
  else if (unexpanded)
    omissions.push(
      `${unexpanded} nodes at depth ${limits.depth} are not expanded: at most ${GRAPH_LIMITS.depth} levels per request.`,
    );
  return { nodes: [...nodes.values()], edges, omissions };
}

/** One field's change between two observed versions. */
export type FieldChange = {
  readonly field: string;
  readonly change: "added" | "removed" | "changed";
  readonly before?: string;
  readonly after?: string;
};

/**
 * The field-level difference of two flat observed records. Values are compared
 * by their text; unchanged fields are not listed.
 */
export function fieldChanges(
  before: Readonly<Record<string, string>>,
  after: Readonly<Record<string, string>>,
): FieldChange[] {
  const fields = [...new Set([...Object.keys(before), ...Object.keys(after)])];
  const changes: FieldChange[] = [];
  for (const field of fields.sort()) {
    const was = Object.hasOwn(before, field) ? before[field] : undefined;
    const now = Object.hasOwn(after, field) ? after[field] : undefined;
    if (was === now) continue;
    if (was === undefined) changes.push({ field, change: "added", after: now });
    else if (now === undefined)
      changes.push({ field, change: "removed", before: was });
    else changes.push({ field, change: "changed", before: was, after: now });
  }
  return changes;
}
