// The workbench client's public API: the read client, the poll loop and the
// wire types they deliver. The shell and the unit tests import from here; the
// modules under api/ and polling/ import one another directly.
export { WorkbenchClient, type ReadObservation } from "./api/client.ts";
export { ReadError } from "./api/errors.ts";
export { refusalStatus, type ReadStatus } from "./api/read-status.ts";
export { strictJSON } from "./api/json.ts";
export type { Evidence, Registration } from "./api/registration.ts";
export { poll, pollDelay, type Observation } from "./polling/poll.ts";
export type { PollRequest } from "./polling/pool.ts";
export { retryDelay } from "./polling/schedule.ts";
export {
  CommandClient,
  retryPermitted,
  type LookupOutcome,
  type PendingCommand,
  type PreparedCommand,
  type Refusal,
  type SubmitOutcome,
} from "./api/commands.ts";
export {
  commandFingerprint,
  commandPreimage,
  FingerprintError,
  type CommandJson,
} from "./api/fingerprint.ts";
export { containmentRoutes } from "./api/containment.ts";
export {
  isBarrierInspection,
  isBarrierPage,
  isHistoryPage,
  isRecoveryInspection,
  isRecoveryPage,
  operationsRoutes,
  type Barrier,
  type HistoryEntry,
  type Inspected,
  type Page,
  type Recovery,
  type ResourceState,
} from "./api/operations.ts";
export {
  BUDGET_DIMENSIONS,
  isAttemptPage,
  isBudget,
  isBudgetPage,
  isJob,
  isJobHistoryPage,
  isJobInspection,
  isJobPage,
  jobRoutes,
  type Attempt,
  type BudgetLedger,
  type Dimension,
  type JobInspection,
  type Limits,
} from "./api/jobs.ts";
export { listPath, type Link } from "./api/resources.ts";
export {
  ACQUISITION_COMMANDS,
  ACQUISITION_FAMILIES,
  isAcquisitionHistory,
  isAcquisitionInspection,
  isAcquisitionPage,
  type AcquisitionFamily,
  type AcquisitionInspection,
  type AcquisitionPage,
} from "./api/acquisition.ts";
export { EXTRACTION_COMMANDS, EXTRACTION_FAMILIES } from "./api/extraction.ts";
export { COMMIT_COMMANDS, COMMIT_FAMILIES } from "./api/commits.ts";
export { NATIVE_HANDLE_FAMILIES } from "./api/native-handles.ts";
export {
  NATIVE_ACCEPTANCE_COMMANDS,
  NATIVE_ACCEPTANCE_FAMILIES,
  NATIVE_ACCEPTANCE_LISTED,
} from "./api/native-acceptance.ts";
export { isRatePage, isRateState, type RateInspection } from "./api/origins.ts";
export { isCostPage, type CostReadout } from "./api/cost-readouts.ts";
export {
  OBJECT_KINDS,
  admissionRoutes,
  catalogRoutes,
  isCatalogHistory,
  isCatalogInspection,
  isCatalogObject,
  isCatalogPage,
  isGroupInspection,
  isGroupPage,
  isSourceGroup,
  type C201Ref,
  type CatalogObject,
  type SourceGroup,
} from "./api/catalog.ts";
export {
  CAMPAIGN_STATES,
  SEED_KINDS,
  discoveryRoutes,
  isCampaignHistory,
  isCampaignInspection,
  isCampaignPage,
  isFreshnessInspection,
  isFrontierPage,
  type Campaign,
  type FrontierEntry,
  type MetadataObservation,
} from "./api/discovery.ts";
export {
  CAPABILITY_NAMES,
  CAPABILITY_STATUSES,
  contractRoutes,
  isConnectorInspection,
  isConnectorPage,
  isContractHistory,
  isProbeInspection,
  isSchemaInspection,
  isSchemaPage,
  isStreamInspection,
  isStreamPage,
  qualificationOf,
  type Capability,
  type ConnectorDraft,
  type NativeSchemaRevision,
  type StreamContract,
} from "./api/native-contracts.ts";
export {
  isWorkPage,
  type OriginRef,
  type WorkInspection,
} from "./api/work-items.ts";
export {
  HORIZON_IDS,
  inventoryRoutes,
  isCapabilityPage,
  isComponentInspection,
  isComponentPage,
  isHealthInspection,
  isOntologyHistory,
  isOntologyInspection,
  isOntologyPage,
  isOntologyVersion,
  ontologyRoutes,
  type Component,
  type MetricObservation,
  type OntologyVersion,
  type PredicateSignature,
  type TypeSignature,
} from "./api/ontology.ts";
