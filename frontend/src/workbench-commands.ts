// The command panels' public API: the shell mounts these; modules under
// commands/ import one another directly.
export {
  AuthoringPanel,
  CommandIdentity,
  PendingView,
  RecoveryPanel,
  type CommandScope,
} from "./commands/command-panel.tsx";
export {
  LookupResultView,
  ReceiptPanel,
  RefusalNotice,
} from "./commands/receipt.tsx";
export {
  CommandReview,
  History,
  PageNotice,
  ReadNotice,
  prepare,
  useRead,
  type Read,
} from "./commands/owned-resource.tsx";
export { ACQUISITION_RECORDS } from "./catalog/acquisition-records.ts";
export { EXTRACTION_RECORDS } from "./catalog/extraction-records.ts";
export { NATIVE_ACCEPTANCE_RECORDS } from "./catalog/native-acceptance-records.ts";
export { CommitsPanel } from "./operations/commits-panel.tsx";
export { SourceRecordsPanel } from "./knowledge/source-records-panel.tsx";
export { LoadedRecordPanel } from "./catalog/loaded-record-panel.tsx";
export { AdmissionPanel } from "./catalog/admission-panel.tsx";
export { CatalogPanel } from "./catalog/catalog-panel.tsx";
export { DiscoveryPanel } from "./catalog/discovery-panel.tsx";
export { NativeContractsPanel } from "./catalog/native-contracts-panel.tsx";
export { ReviewDecisionPanel } from "./catalog/review-decision-panel.tsx";
export { RecordPanel, type RecordConfig } from "./catalog/record-panel.tsx";
export { ContainmentPanel } from "./containment/containment-panel.tsx";
export { InventoryPanel } from "./inventory/inventory-panel.tsx";
export { JobsPanel } from "./jobs/jobs-panel.tsx";
export { OntologyPanel } from "./ontology/ontology-panel.tsx";
export { OperationsPanel } from "./operations/operations-panel.tsx";
