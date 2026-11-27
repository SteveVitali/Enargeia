// The bounded graph view and its table equivalent. The graph is an outline of
// nodes by depth (no canvas, no drag, no animated layout); every node and
// relation is also a paged table row, and both select through the same
// handler, so keyboard table actions perform every graph action.
import { useState, type ReactNode } from "react";
import { edgeKey, type GraphEdge, type Neighbourhood } from "./bounds.ts";
import { PagedTable } from "./paged-table.tsx";

export function BoundedGraph({
  label,
  hood,
  depth,
  maxDepth,
  selected,
  onSelect,
  onExpand,
}: {
  label: string;
  hood: Neighbourhood;
  depth: number;
  maxDepth: number;
  selected?: string;
  onSelect: (id: string) => void;
  /** Requests one more level as a new bounded neighbourhood. */
  onExpand: () => void;
}) {
  const [relation, setRelation] = useState<string>();
  const nodes = new Map(hood.nodes.map((n) => [n.id, n]));
  const name = (id: string) => nodes.get(id)?.label ?? id;
  const byKey = new Map(hood.edges.map((e) => [edgeKey(e), e]));
  const outgoing = new Map<string, GraphEdge[]>();
  for (const e of hood.edges)
    outgoing.set(e.from, [...(outgoing.get(e.from) ?? []), e]);
  const select = (id: string) => (
    <button aria-pressed={selected === id} onClick={() => onSelect(id)}>
      Select {name(id)}
    </button>
  );
  // Each node's relations are listed once, under its first appearance; a
  // later appearance says where they are. The outline therefore renders each
  // node and each relation at most once (never once per path).
  const listed = new Set<string>();
  const branch = (id: string): ReactNode => {
    if (listed.has(id)) return null;
    listed.add(id);
    const out = outgoing.get(id) ?? [];
    return out.length ? (
      <ul>
        {out.map((e) => (
          <li key={edgeKey(e)}>
            {e.label}: {select(e.to)}
            {listed.has(e.to) && outgoing.has(e.to)
              ? " (its relations are listed above)"
              : branch(e.to)}
          </li>
        ))}
      </ul>
    ) : null;
  };
  return (
    <section className="graph" aria-label={label}>
      <p>
        {hood.nodes.length} nodes and {hood.edges.length} relations, depth{" "}
        {depth} of at most {maxDepth}. Layout carries no meaning.
      </p>
      {hood.omissions.length > 0 && (
        <div className="state state-partial" data-state="partial">
          <strong>Partial:</strong>
          <ul>
            {hood.omissions.map((o) => (
              <li key={o}>{o}</li>
            ))}
          </ul>
        </div>
      )}
      <button disabled={depth >= maxDepth} onClick={onExpand}>
        Expand one level
      </button>
      <ul className="outline" aria-label={label + " outline"}>
        {hood.nodes
          .filter((n) => n.depth === 0)
          .map((root) => (
            <li key={root.id}>
              {select(root.id)}
              {listed.has(root.id) && outgoing.has(root.id)
                ? " (its relations are listed above)"
                : branch(root.id)}
            </li>
          ))}
      </ul>
      <PagedTable
        caption={label + " nodes"}
        rows={hood.nodes}
        rowKey={(n) => n.id}
        rowLabel={(n) => n.label}
        actionText="Select"
        selected={selected}
        onSelect={onSelect}
        columns={[
          {
            key: "node",
            header: "Node",
            cell: (n) => <code>{n.label}</code>,
            sortText: (n) => n.label,
          },
          { key: "depth", header: "Depth", cell: (n) => String(n.depth) },
        ]}
      />
      <PagedTable
        caption={label + " relations"}
        rows={hood.edges}
        rowKey={edgeKey}
        rowLabel={(e) => name(e.to)}
        actionText="Select"
        selected={
          relation !== undefined && byKey.get(relation)?.to === selected
            ? relation
            : undefined
        }
        onSelect={(key) => {
          const edge = byKey.get(key);
          if (!edge) return;
          setRelation(key);
          onSelect(edge.to);
        }}
        columns={[
          {
            key: "from",
            header: "Source",
            cell: (e) => <code>{name(e.from)}</code>,
            sortText: (e) => name(e.from),
          },
          { key: "relation", header: "Relation", cell: (e) => e.label },
          {
            key: "to",
            header: "Target",
            cell: (e) => <code>{name(e.to)}</code>,
            sortText: (e) => name(e.to),
          },
        ]}
      />
    </section>
  );
}
