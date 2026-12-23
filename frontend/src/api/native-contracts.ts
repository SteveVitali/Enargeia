// The closed wire of the C201-UI03 native schema and stream contract reads
// (E201 `Wire_c201_ui03_1`…`_3`, `_7`…`_9`, `_12`…`_14`: the C201
// `StreamContract` and `NativeSchemaRevision` documents and the E201
// `ConnectorDraft`) and of the capability probe plan's authoring read (the
// E201 `AuthoredDocument` of a `CapabilityProbeDraft`), with the routes of
// their commands. Each predicate accepts exactly the members its definition
// requires and nothing else, so a changed response is refused (a transport
// refusal), never half-shown.
import { isRef, type Ref } from "../wire.generated.ts";
import {
  anyText,
  evidences,
  id,
  isC201Ref,
  isEnvelope,
  isEvidence,
  type C201Ref,
  type Envelope,
  type EvidenceRef,
} from "./catalog.ts";
import {
  all,
  closed,
  flag,
  isInspected,
  isPage,
  isResourceState,
  isHistoryEntry,
  nullable,
  oneOf,
  positive,
  text,
  type ResourceState,
} from "./resources.ts";

export const CAPABILITY_NAMES = [
  "metadata_enumeration",
  "metadata_search",
  "bulk",
  "snapshot",
  "offset_paging",
  "keyset_paging",
  "opaque_paging",
  "delta",
  "updated_at",
  "conditional_get",
  "range_resume",
  "browser_recipe",
  "document_extraction",
  "ocr",
] as const;
export const CAPABILITY_STATUSES = [
  "documented_only",
  "observed",
  "qualified",
  "unsupported",
  "unknown",
  "withdrawn",
] as const;
const DRIFT = [
  "none",
  "optional_addition",
  "representation",
  "key",
  "meaning",
  "universe",
  "unknown",
] as const;
const KEY_ROLES = ["none", "candidate", "qualified"] as const;
export const PLATFORMS = [
  "catalog_api",
  "row_api",
  "bulk_file",
  "document",
  "html",
  "browser_recipe",
] as const;
export const PROBE_CLASSES = [
  "metadata_only",
  "admitted_bounded_sample",
] as const;
const VERDICTS = [
  "valid",
  "invalid",
  "partial",
  "unknown",
  "unavailable",
] as const;

export type Capability = {
  name: (typeof CAPABILITY_NAMES)[number];
  status: (typeof CAPABILITY_STATUSES)[number];
  deployment_ref: C201Ref;
  api_version: string | null;
  evidence_refs: EvidenceRef[];
  limitation: string;
  expires_at: string | null;
};
export type UseEvaluationRef = {
  contract_owner: "F1.UseEvaluation";
  id: string;
  evidence_locator: string;
};
export type StreamContract = {
  envelope: Envelope;
  ref: C201Ref;
  publisher_ref: C201Ref;
  system_ref: C201Ref;
  dataset_ref: C201Ref;
  distribution_refs: C201Ref[];
  service_refs: C201Ref[];
  native_namespace: string;
  source_epoch: string;
  grain_statement: string;
  universe_statement: string;
  schema_ref: C201Ref;
  projection_ref: C201Ref;
  connector_ref: C201Ref;
  parser_ref: C201Ref;
  key_selectors: string[];
  capabilities: Capability[];
  clock_semantics_refs: EvidenceRef[];
  deletion_semantics_refs: EvidenceRef[];
  policy_evaluation: UseEvaluationRef;
  budget_ref: C201Ref;
  retention_ref: C201Ref;
  allowed_claims: string[];
  owner_id: string;
};
export type NativeSchemaField = {
  selector: string;
  declared_type: string | null;
  observed_types: string[];
  units_claim: EvidenceRef | null;
  codebook_refs: EvidenceRef[];
  required_for_contract: boolean;
  key_role: (typeof KEY_ROLES)[number];
  missingness_states: string[];
};
export type NativeSchemaRevision = {
  envelope: Envelope;
  ref: C201Ref;
  stream_id: string;
  source_epoch: string;
  declared_schema_refs: EvidenceRef[];
  observation_refs: EvidenceRef[];
  fields: NativeSchemaField[];
  drift_class: (typeof DRIFT)[number];
  affected_contract_refs: C201Ref[];
};
export type ConnectorDraft = {
  name: string;
  version: string;
  implementation_ref: Ref;
  platform: (typeof PLATFORMS)[number];
  representation_mime_types: string[];
  schema_ref: Ref;
  parser_ref: Ref;
  claimed_capabilities: Capability[];
  origin_policy_ref: Ref;
  test_manifest_ref: Ref;
  max_response_bytes: number;
  max_page_count: number;
  expected_previous: Ref | null;
};
export type TestCase = {
  case_id: string;
  fixture_ref: Ref;
  expected_schema_ref: Ref;
  expected_verdict: (typeof VERDICTS)[number];
  expected_codes: string[];
};
export type CapabilityProbeDraft = {
  name: string;
  version: string;
  expected_previous: Ref | null;
  catalog_object_ref: Ref;
  connector_ref: Ref;
  claimed_capabilities: Capability[];
  test_manifest: { cases: TestCase[]; preserve_failures: true };
  max_requests: number;
  max_bytes: number;
  max_elapsed_ms: number;
  use_evaluation_ref: Ref;
  probe_class: (typeof PROBE_CLASSES)[number];
};
export type AuthoredProbe = {
  kind: "CapabilityProbeDraft";
  artifact_ref: Ref;
  body: CapabilityProbeDraft;
  created_at: string;
  author_id: string;
  previous_ref: Ref | null;
};

const short = (v: unknown) => text(v, 256);
const texts = (v: unknown) => all(v, anyText);
export const isCapability = closed<Capability>({
  name: oneOf(CAPABILITY_NAMES),
  status: oneOf(CAPABILITY_STATUSES),
  deployment_ref: isC201Ref,
  api_version: nullable(anyText),
  evidence_refs: evidences,
  limitation: anyText,
  expires_at: nullable((v): v is string => typeof v === "string"),
});
const isUseEvaluationRef = closed<UseEvaluationRef>({
  contract_owner: (v) => v === "F1.UseEvaluation",
  id,
  evidence_locator: anyText,
});
export const isStreamContract = closed<StreamContract>({
  envelope: isEnvelope,
  ref: isC201Ref,
  publisher_ref: isC201Ref,
  system_ref: isC201Ref,
  dataset_ref: isC201Ref,
  distribution_refs: (v) => all(v, isC201Ref),
  service_refs: (v) => all(v, isC201Ref),
  native_namespace: id,
  source_epoch: anyText,
  grain_statement: anyText,
  universe_statement: anyText,
  schema_ref: isC201Ref,
  projection_ref: isC201Ref,
  connector_ref: isC201Ref,
  parser_ref: isC201Ref,
  key_selectors: texts,
  capabilities: (v) => all(v, isCapability),
  clock_semantics_refs: evidences,
  deletion_semantics_refs: evidences,
  policy_evaluation: isUseEvaluationRef,
  budget_ref: isC201Ref,
  retention_ref: isC201Ref,
  allowed_claims: texts,
  owner_id: id,
});
const isField = closed<NativeSchemaField>({
  selector: anyText,
  declared_type: nullable(anyText),
  observed_types: texts,
  units_claim: nullable(isEvidence),
  codebook_refs: evidences,
  required_for_contract: flag,
  key_role: oneOf(KEY_ROLES),
  missingness_states: texts,
});
export const isNativeSchema = closed<NativeSchemaRevision>({
  envelope: isEnvelope,
  ref: isC201Ref,
  stream_id: id,
  source_epoch: anyText,
  declared_schema_refs: evidences,
  observation_refs: evidences,
  fields: (v) => all(v, isField),
  drift_class: oneOf(DRIFT),
  affected_contract_refs: (v) => all(v, isC201Ref),
});
export const isConnectorDraft = closed<ConnectorDraft>({
  name: short,
  version: short,
  implementation_ref: isRef,
  platform: oneOf(PLATFORMS),
  representation_mime_types: (v) => all(v, short),
  schema_ref: isRef,
  parser_ref: isRef,
  claimed_capabilities: (v) => all(v, isCapability),
  origin_policy_ref: isRef,
  test_manifest_ref: isRef,
  max_response_bytes: positive,
  max_page_count: positive,
  expected_previous: nullable(isRef),
});
const isCase = closed<TestCase>({
  case_id: short,
  fixture_ref: isRef,
  expected_schema_ref: isRef,
  expected_verdict: oneOf(VERDICTS),
  expected_codes: (v) => all(v, short),
});
const isManifest = closed<CapabilityProbeDraft["test_manifest"]>({
  cases: (v) => all(v, isCase),
  preserve_failures: (v) => v === true,
});
const isProbeDraft = closed<CapabilityProbeDraft>({
  name: short,
  version: short,
  expected_previous: nullable(isRef),
  catalog_object_ref: isRef,
  connector_ref: isRef,
  claimed_capabilities: (v) => all(v, isCapability),
  test_manifest: isManifest,
  max_requests: positive,
  max_bytes: positive,
  max_elapsed_ms: positive,
  use_evaluation_ref: isRef,
  probe_class: oneOf(PROBE_CLASSES),
});
const isAuthoredProbe = closed<AuthoredProbe>({
  kind: (v) => v === "CapabilityProbeDraft",
  artifact_ref: isRef,
  body: isProbeDraft,
  created_at: (v) => typeof v === "string",
  author_id: short,
  previous_ref: nullable(isRef),
});

export const isStreamPage = isPage(isStreamContract);
export const isStreamInspection = isInspected(isStreamContract);
export const isSchemaPage = isPage(isNativeSchema);
export const isSchemaInspection = isInspected(isNativeSchema);
export const isConnectorPage = isPage(isConnectorDraft);
export const isConnectorInspection = isInspected(isConnectorDraft);
export const isContractHistory = isPage(isHistoryEntry);
export function isProbeInspection(
  v: unknown,
): v is { state: ResourceState; document: AuthoredProbe } {
  return (
    typeof v === "object" &&
    v !== null &&
    Object.keys(v).length === 2 &&
    isResourceState((v as { state: unknown }).state) &&
    isAuthoredProbe((v as { document: unknown }).document)
  );
}

/** Each claimed capability's qualification now, read from the stream's state:
 * `null` when qualified for this exact stream, deployment and epoch, else why
 * not (documentation alone never enables a capability). */
export function qualificationOf(
  state: ResourceState,
  name: string,
): string | null {
  if (state.links.some((l) => l.rel === "qualified:" + name)) return null;
  const prefix = "capability_" + name + ":";
  const found = state.omissions.find((o) => o.startsWith(prefix));
  return found ? found.slice(prefix.length) : "not qualified";
}

const segment = encodeURIComponent;
export const contractRoutes = {
  streams: "/v1/engine/stream-contracts",
  stream: (streamId: string) =>
    "/v1/engine/stream-contracts/" + segment(streamId),
  streamHistory: (streamId: string) =>
    "/v1/engine/stream-contracts/" + segment(streamId) + "/history",
  reviseStream: (streamId: string) =>
    "/v1/engine/stream-contracts/" + segment(streamId) + "/revisions",
  retireStream: (streamId: string) =>
    "/v1/engine/stream-contracts/" + segment(streamId) + "/retire",
  schemas: "/v1/engine/native-schemas",
  schema: (schemaId: string) =>
    "/v1/engine/native-schemas/" + segment(schemaId),
  schemaHistory: (schemaId: string) =>
    "/v1/engine/native-schemas/" + segment(schemaId) + "/history",
  reviseSchema: (schemaId: string) =>
    "/v1/engine/native-schemas/" + segment(schemaId) + "/revisions",
  connectors: "/v1/engine/connector-profiles",
  connector: (connectorId: string) =>
    "/v1/engine/connector-profiles/" + segment(connectorId),
  connectorHistory: (connectorId: string) =>
    "/v1/engine/connector-profiles/" + segment(connectorId) + "/history",
  reviseConnector: (connectorId: string) =>
    "/v1/engine/connector-profiles/" + segment(connectorId) + "/revisions",
  probes: "/v1/engine/capability-probes",
  probe: (probeId: string) =>
    "/v1/engine/authoring-artifacts/" + segment(probeId),
} as const;
