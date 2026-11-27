// The common inspection library's public API: display states, bounds and the
// presentation components the workbench mounts, for the shell and for
// command panels that compose them. Modules under inspection/ import one
// another directly. `ReadStatus` (the input of `readDisplay`) is the client's
// type, re-exported so a consumer needs one import.
export type { ReadStatus } from "./workbench-client.ts";
export {
  STALE_AFTER_MS,
  ageText,
  observationState,
  readDisplay,
  stateLabels,
  stateText,
  type DisplayKind,
  type DisplayState,
  type Prerequisite,
} from "./inspection/display-state.ts";
export {
  GRAPH_LIMITS,
  PAGE_SIZE_DEFAULT,
  PAGE_SIZE_MAX,
  fieldChanges,
  neighbourhood,
  pageOf,
  type FieldChange,
  type GraphEdge,
  type GraphLimits,
  type GraphNode,
  type Neighbourhood,
  type Page,
} from "./inspection/bounds.ts";
export {
  ObligationPanel,
  ProgressLedger,
  StateNotice,
  type Duty,
  type Progress,
} from "./inspection/state-notice.tsx";
export {
  ActionMenu,
  EvidenceSummary,
  ResourceHeader,
  VersionDiff,
  evidenceWords,
  reasonText,
  type EvidenceAxis,
  type InspectableAction,
  type ResourceHeaderProps,
} from "./inspection/resource.tsx";
export { PagedTable, type Column } from "./inspection/paged-table.tsx";
export { BoundedGraph } from "./inspection/bounded-graph.tsx";
export { DraftForm, type DraftField } from "./inspection/draft-form.tsx";
export {
  CapabilityInspector,
  validCapabilityQuery,
  type Item,
  type Observed,
} from "./inspection/capability-inspector.tsx";
export {
  ActivityDrawer,
  COMMAND_STATUS_CAPABILITY,
} from "./inspection/activity-drawer.tsx";
