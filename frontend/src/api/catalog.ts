// The closed wire of the C201-UI01 catalog inventory and C201-UI04 source
// group reads (E201 `Wire_c201_ui01_1`…`_3`, `Wire_c201_ui04_1`…`_3`: the C201
// `CatalogObject` and `SourceGroup` documents) and the routes of their
// commands and of the shared review-decision command. Each predicate accepts
// exactly the members its C201 definition requires and nothing else, so a
// changed response is refused (a transport refusal), never half-shown.
import {
  all,
  closed,
  isHistoryEntry,
  isInspected,
  isPage,
  nullable,
  oneOf,
  sha256,
  text,
} from "./resources.ts";

export const OBJECT_KINDS = [
  "publisher",
  "publishing_system",
  "catalog",
  "catalog_entry",
  "dataset",
  "distribution",
  "data_service",
] as const;
const READINESS = [
  "discovered",
  "provenance_checked",
  "access_reviewed",
  "rights_reviewed",
  "sampled",
  "qualified",
  "retired",
] as const;
const HEALTH = [
  "unknown",
  "healthy",
  "degraded",
  "stale",
  "failed",
  "blocked",
] as const;
const SUBJECTS = [
  "original_bytes",
  "selected_projection",
  "extraction",
  "manifest",
  "schema",
  "contract",
  "safe_request_fingerprint",
] as const;
const EVIDENCE = [
  "policy_evidence",
  "metadata_observation",
  "source_observation",
  "evidence_object",
  "review_decision",
  "capability_observation",
] as const;

export type C201Digest = {
  algorithm: "sha256";
  hex: string;
  subject: (typeof SUBJECTS)[number];
};
export type C201Ref = {
  kind: string;
  id: string;
  version: string;
  digest: C201Digest;
};
export type EvidenceRef = {
  kind: (typeof EVIDENCE)[number];
  id: string;
  locator_id: string | null;
};
export type NativeIdentity = {
  namespace: string;
  epoch: string;
  literal: string;
  evidence_refs: EvidenceRef[];
};
export type Envelope = {
  id: string;
  schema_version: string;
  recorded_at: string;
  producer_id: string;
  retention_ref: C201Ref;
  input_refs: EvidenceRef[];
};
export type CatalogObject = {
  envelope: Envelope;
  ref: C201Ref;
  kind: (typeof OBJECT_KINDS)[number];
  names: string[];
  native_identities: NativeIdentity[];
  parent_refs: C201Ref[];
  authority_scope_claims: EvidenceRef[];
  metadata_observation_refs: EvidenceRef[];
  readiness: (typeof READINESS)[number];
  health: (typeof HEALTH)[number];
  expected_prior_ref: C201Ref | null;
};
export type SourceGroup = {
  envelope: Envelope;
  ref: C201Ref;
  purpose: string;
  selection_expression_ref: C201Ref | null;
  members: C201Ref[];
  resolved_at: string;
  membership_digest: C201Digest;
  authority_union: false;
};

export const id = (v: unknown): v is string => text(v, 512);
export const anyText = (v: unknown): v is string => text(v, Infinity);
const time = (v: unknown): v is string => typeof v === "string";
export const isDigest = closed<C201Digest>({
  algorithm: (v) => v === "sha256",
  hex: sha256,
  subject: oneOf(SUBJECTS),
});
export const isC201Ref = closed<C201Ref>({
  kind: anyText,
  id,
  version: anyText,
  digest: isDigest,
});
export const isEvidence = closed<EvidenceRef>({
  kind: oneOf(EVIDENCE),
  id,
  locator_id: nullable(id),
});
export const evidences = (v: unknown) => all(v, isEvidence);
const isNative = closed<NativeIdentity>({
  namespace: id,
  epoch: anyText,
  literal: anyText,
  evidence_refs: evidences,
});
export const isEnvelope = closed<Envelope>({
  id,
  schema_version: anyText,
  recorded_at: time,
  producer_id: id,
  retention_ref: isC201Ref,
  input_refs: evidences,
});
export const isCatalogObject = closed<CatalogObject>({
  envelope: isEnvelope,
  ref: isC201Ref,
  kind: oneOf(OBJECT_KINDS),
  names: (v) => all(v, anyText),
  native_identities: (v) => all(v, isNative),
  parent_refs: (v) => all(v, isC201Ref),
  authority_scope_claims: evidences,
  metadata_observation_refs: evidences,
  readiness: oneOf(READINESS),
  health: oneOf(HEALTH),
  expected_prior_ref: nullable(isC201Ref),
});
export const isSourceGroup = closed<SourceGroup>({
  envelope: isEnvelope,
  ref: isC201Ref,
  purpose: anyText,
  selection_expression_ref: nullable(isC201Ref),
  members: (v) => all(v, isC201Ref),
  resolved_at: time,
  membership_digest: isDigest,
  authority_union: (v) => v === false,
});

export const isCatalogPage = isPage(isCatalogObject);
export const isCatalogInspection = isInspected(isCatalogObject);
export const isGroupPage = isPage(isSourceGroup);
export const isGroupInspection = isInspected(isSourceGroup);
export const isCatalogHistory = isPage(isHistoryEntry);

const segment = encodeURIComponent;
export const catalogRoutes = {
  objects: "/v1/engine/catalog/objects",
  versions: (objectId: string) =>
    "/v1/engine/catalog/objects?limit=200&filter_ref=" + segment(objectId),
  object: (objectId: string) =>
    "/v1/engine/catalog/objects/" + segment(objectId),
  objectHistory: (objectId: string) =>
    "/v1/engine/catalog/objects/" + segment(objectId) + "/history",
  revise: (objectId: string) =>
    "/v1/engine/catalog/objects/" + segment(objectId) + "/revisions",
  retire: (objectId: string) =>
    "/v1/engine/catalog/objects/" + segment(objectId) + "/retire",
  groups: "/v1/engine/source-groups",
  group: (groupId: string) => "/v1/engine/source-groups/" + segment(groupId),
  groupHistory: (groupId: string) =>
    "/v1/engine/source-groups/" + segment(groupId) + "/history",
  reviseGroup: (groupId: string) =>
    "/v1/engine/source-groups/" + segment(groupId) + "/revisions",
  retireGroup: (groupId: string) =>
    "/v1/engine/source-groups/" + segment(groupId) + "/retire",
  resolve: (groupId: string) =>
    "/v1/engine/source-groups/" + segment(groupId) + "/resolve-members",
  reviewDecisions: "/v1/engine/semantic/review-decisions",
} as const;

// The C201-UI06 candidate triage and exact per-use admission routes. A
// candidate is a catalog object: its reads use the catalog predicates above.
export const admissionRoutes = {
  candidates: "/v1/engine/candidates",
  candidate: (candidateId: string) =>
    "/v1/engine/candidates/" + segment(candidateId),
  history: (candidateId: string) =>
    "/v1/engine/candidates/" + segment(candidateId) + "/history",
  triage: (candidateId: string) =>
    "/v1/engine/candidates/" + segment(candidateId) + "/triage",
  useEvaluations: "/v1/engine/use-evaluations",
  proposals: "/v1/engine/admission-proposals",
  activations: "/v1/engine/activation-commands",
} as const;
