// The mounted capability inspection: the common inspection components applied
// to the one registration the shell's client observes. It reads nothing on its
// own, holds no cache and offers no action the registration does not list.
import { useEffect, useRef, useState } from "react";
import type { ReadStatus, Registration } from "../workbench-client.ts";
import { neighbourhood } from "./bounds.ts";
import { BoundedGraph } from "./bounded-graph.tsx";
import { observationState, readDisplay } from "./display-state.ts";
import { DraftForm } from "./draft-form.tsx";
import { PagedTable } from "./paged-table.tsx";
import {
  ActionMenu,
  EvidenceSummary,
  ResourceHeader,
  VersionDiff,
  evidenceWords,
} from "./resource.tsx";
import {
  ObligationPanel,
  ProgressLedger,
  StateNotice,
} from "./state-notice.tsx";

export type Item = Registration["items"][number];

/** One registration observation as the shell received it. */
export type Observed = {
  readonly items: readonly Item[];
  readonly epoch: string;
  readonly at: number;
  /** 1 for the first observation under the current authority, +1 per change. */
  readonly revision: number;
};

const AXES = [
  ["designed", "Designed"],
  ["implemented", "Implemented"],
  ["bound", "Bound"],
  ["fixture_tested", "Fixture-tested"],
  ["runtime_verified", "Runtime-verified"],
  ["quality_demonstrated", "Quality-demonstrated"],
] as const;

const owners = (item: Item) =>
  [...new Set(item.operations.map((op) => op.handler_owner))].join(", ");

/** The flat observed record of an item that version differences compare. */
function observedFields(item: Item, epoch: string): Record<string, string> {
  const fields: Record<string, string> = { policy_epoch: epoch };
  for (const [key, label] of AXES)
    fields["evidence: " + label] = evidenceWords(item.evidence[key]);
  for (const op of item.operations)
    fields["operation: " + op.operation_id] =
      `${op.state} (${op.reason_code}), owner ${op.handler_owner}`;
  return fields;
}

/** Capability IDs: letters, digits and hyphens, as the registration names them. */
export function validCapabilityQuery(value: string): string | null {
  if (value.length > 64) return "Use at most 64 characters.";
  if (!/^[A-Za-z0-9-]*$/.test(value))
    return "Use only letters, digits and hyphens.";
  return null;
}

export function CapabilityInspector({
  current,
  previous,
  status,
  module,
  focusHeading = false,
}: {
  current?: Observed;
  previous?: Observed;
  status: ReadStatus;
  module?: { key: string; label: string };
  /** Focus the panel heading on mount (focus was inside a discarded panel). */
  focusHeading?: boolean;
}) {
  const [now, setNow] = useState(() => Date.now());
  const [selected, setSelected] = useState<string>();
  const [query, setQuery] = useState("");
  const [graphDepth, setGraphDepth] = useState(1);
  const [graphNode, setGraphNode] = useState<string>();
  const [showGraph, setShowGraph] = useState(false);
  const [showChanges, setShowChanges] = useState(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const title = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (focusHeading) title.current?.focus();
  }, [focusHeading]);
  useEffect(() => {
    const tick = setInterval(() => setNow(Date.now()), 5000);
    return () => clearInterval(tick);
  }, []);
  const read = readDisplay(status);
  const frame = module
    ? `the ${module.label} module of the current registration`
    : "the current registration";
  if (read.kind !== "current" || !current)
    return (
      <section
        id="inspection"
        className="panel"
        aria-labelledby="inspection-title"
      >
        <h2 id="inspection-title" tabIndex={-1} ref={title}>
          Capability inspection
        </h2>
        <StateNotice state={read} />
      </section>
    );
  const state = observationState(
    current.at,
    `${current.epoch}, observation ${current.revision}`,
    now,
  );
  const stale = state.kind === "stale";
  const inModule = current.items.filter(
    (item) => !module || item.ui_route === "/workbench/" + module.key,
  );
  const rows = inModule.filter((item) =>
    item.capability_id.toLowerCase().includes(query.toLowerCase()),
  );
  const open = (id: string) => {
    setSelected(id);
    requestAnimationFrame(() => heading.current?.focus());
  };
  const item = rows.find((row) => row.capability_id === selected);
  const before = previous?.items.find((row) => row.capability_id === selected);
  const hood = showGraph
    ? neighbourhood(
        inModule.map((i) => ({
          id: "cap:" + i.capability_id,
          label: i.capability_id,
        })),
        (id) => {
          if (id.startsWith("cap:")) {
            const cap = inModule.find((i) => "cap:" + i.capability_id === id);
            return (cap?.operations ?? []).map((op) => ({
              id: "op:" + op.operation_id,
              label: op.operation_id,
              edge: "operation",
            }));
          }
          if (id.startsWith("op:")) {
            const op = inModule
              .flatMap((i) => i.operations)
              .find((o) => "op:" + o.operation_id === id);
            return op
              ? [
                  {
                    id: "owner:" + op.handler_owner,
                    label: op.handler_owner,
                    edge: "handler owner",
                  },
                ]
              : [];
          }
          return [];
        },
        { depth: graphDepth },
      )
    : undefined;
  return (
    <section
      id="inspection"
      className="panel"
      aria-labelledby="inspection-title"
    >
      <h2 id="inspection-title" tabIndex={-1} ref={title}>
        Capability inspection
      </h2>
      {/* Announced once, when the held observation becomes stale. The shell's
          status line stays the page's one status role. */}
      <p aria-live="polite" className="transition">
        {stale ? "The registration observation is stale." : ""}
      </p>
      <StateNotice state={state} />
      <ProgressLedger
        label="Capabilities in this view"
        progress={{
          completed: inModule.length,
          total: null,
          unit: "capabilities with permitted operations are disclosed",
        }}
      />
      <DraftForm
        legend="Filter capabilities"
        base={"observation " + current.revision}
        applyText="Apply filter"
        disabledReason={
          stale ? "Wait for a current read before applying." : undefined
        }
        fields={[
          {
            name: "capability",
            label: "Capability ID contains",
            hint: "Letters, digits and hyphens; leave empty for all.",
            validate: validCapabilityQuery,
          },
        ]}
        onApply={(values) => setQuery(values.capability ?? "")}
      />
      {inModule.length === 0 ? (
        <>
          <StateNotice state={{ kind: "empty", frame }} />
          <p>
            Capabilities appear here when the current registration lists a
            permitted operation for them.
          </p>
        </>
      ) : (
        <>
          {rows.length === 0 ? (
            <StateNotice
              state={{ kind: "empty", frame: `${frame} matching “${query}”` }}
            />
          ) : (
            <PagedTable
              caption={module ? module.label + " capabilities" : "Capabilities"}
              rows={rows}
              rowKey={(row) => row.capability_id}
              rowLabel={(row) => row.capability_id}
              selected={selected}
              onSelect={open}
              columns={[
                {
                  key: "capability",
                  header: "Capability",
                  cell: (row) => <code>{row.capability_id}</code>,
                  sortText: (row) => row.capability_id,
                },
                {
                  key: "operations",
                  header: "Permitted operations",
                  cell: (row) => `${row.operations.length}, none available`,
                },
                {
                  key: "implemented",
                  header: "Implemented",
                  cell: (row) => evidenceWords(row.evidence.implemented),
                },
                {
                  key: "route",
                  header: "Module route",
                  cell: (row) => <code>{row.ui_route}</code>,
                  sortText: (row) => row.ui_route,
                },
              ]}
            />
          )}
          {selected && !item && (
            <StateNotice
              state={{
                kind: "no_safe_answer",
                reason: `Capability ${selected} is not in the current view.`,
              }}
            />
          )}
          {item && (
            <article
              className="detail"
              aria-label={"Capability " + item.capability_id}
            >
              <ResourceHeader
                kind="Capability"
                id={item.capability_id}
                version={item.evidence.version}
                status={`${evidenceWords(item.evidence.designed) === "Yes" ? "Designed" : "Not designed"} (stage ${item.evidence.stage}); no operation handler is connected`}
                observedAt={current.at}
                now={now}
                headingRef={heading}
                authority={`current grant, policy epoch ${current.epoch}`}
                omissions="Contrary evidence, stored history, receipts and effects are not part of the registration."
              />
              <EvidenceSummary
                caption={"Evidence recorded for " + item.capability_id}
                axes={AXES.map(([key, label]) => ({
                  label,
                  value: item.evidence[key],
                }))}
              />
              {/* The registration records evidence, not duties: the panel lists
                  the evidence not recorded as done and states no duty or owner
                  the registration does not name. */}
              <ObligationPanel
                heading="Evidence not yet recorded as done"
                duties={AXES.filter(([key]) => item.evidence[key] !== true).map(
                  ([key, label]) => ({
                    duty: label,
                    state:
                      evidenceWords(item.evidence[key]) === "No"
                        ? "recorded as not done"
                        : "not recorded",
                    owner: `not named by the registration (its operations' handler owners: ${owners(item)})`,
                  }),
                )}
              />
              <h4>Operations</h4>
              <ActionMenu
                label={"Operations of " + item.capability_id}
                disabledReason={stale ? "Wait for a current read." : undefined}
                actions={item.operations.map((op) => ({
                  operation_id: op.operation_id,
                  state: op.state,
                  reason_code: op.reason_code,
                  owner: op.handler_owner,
                }))}
              />
              <button
                aria-expanded={showChanges}
                onClick={() => setShowChanges(!showChanges)}
              >
                Observed changes
              </button>
              {showChanges &&
                (before && previous ? (
                  <VersionDiff
                    before={{
                      label: "the earlier observation",
                      values: observedFields(before, previous.epoch),
                    }}
                    after={{
                      label: "the current observation",
                      values: observedFields(item, current.epoch),
                    }}
                  />
                ) : (
                  <StateNotice
                    state={{
                      kind: "unknown",
                      missing:
                        "An earlier observation of this capability in this session; stored history is not available because no history handler is connected.",
                    }}
                  />
                ))}
            </article>
          )}
          <button
            aria-expanded={showGraph}
            onClick={() => setShowGraph(!showGraph)}
          >
            Relations graph
          </button>
          {hood && (
            <>
              <BoundedGraph
                label={(module ? module.label : "Registration") + " graph"}
                hood={hood}
                depth={graphDepth}
                maxDepth={3}
                selected={graphNode}
                onSelect={(id) => {
                  setGraphNode(id);
                  if (id.startsWith("cap:")) open(id.slice(4));
                }}
                onExpand={() => setGraphDepth(Math.min(3, graphDepth + 1))}
              />
            </>
          )}
        </>
      )}
    </section>
  );
}
