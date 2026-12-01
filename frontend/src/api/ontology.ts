// The closed wire of the ONT-REG module registry reads (E201 `Wire_ont_reg_1`…
// `_3`, `OntologyVersion`) and of the ARCH-C01 inventory reads
// (`Wire_arch_c01_1`…`_5`: D201 `Component`, G5 `MetricObservation`, and the
// generated `CapabilityDescriptor` page). Each predicate accepts exactly the
// members its definition requires and nothing else, so a changed response is
// refused (a transport refusal), never half-shown.
import { isRef, isWire_arch_c01_4, type Ref } from "../wire.generated.ts";
import {
  all,
  count,
  exact,
  isHistoryEntry,
  isInspected,
  isPage,
  text,
} from "./resources.ts";

export const HORIZON_IDS = [
  "H1",
  "H2",
  "H3",
  "H4",
  "H5",
  "H6",
  "H7",
  "H8",
] as const;

export type TypeSignature = {
  type_id: string;
  definition: string;
  parent_type_refs: Ref[];
  identity_policy_ref: Ref;
};
export type PredicateSignature = {
  predicate_id: string;
  definition: string;
  subject_type_ref: Ref;
  object_type_ref: Ref | null;
  literal_type: string | null;
  cardinality: "one" | "many";
  temporal_policy_ref: Ref;
  evidence_requirement_ref: Ref;
};
export type OntologyVersion = {
  module_id: string;
  version: string;
  parent_ref: Ref | null;
  horizon_ids: string[];
  type_signatures: TypeSignature[];
  predicate_signatures: PredicateSignature[];
  dependency_refs: Ref[];
  compatibility_plan_ref: Ref;
};

function isTypeSignature(v: unknown): v is TypeSignature {
  return (
    exact(v, [
      "type_id",
      "definition",
      "parent_type_refs",
      "identity_policy_ref",
    ]) &&
    text(v.type_id) &&
    text(v.definition, 4096) &&
    all(v.parent_type_refs, isRef) &&
    isRef(v.identity_policy_ref)
  );
}
function isPredicateSignature(v: unknown): v is PredicateSignature {
  return (
    exact(v, [
      "predicate_id",
      "definition",
      "subject_type_ref",
      "object_type_ref",
      "literal_type",
      "cardinality",
      "temporal_policy_ref",
      "evidence_requirement_ref",
    ]) &&
    text(v.predicate_id) &&
    text(v.definition, 4096) &&
    isRef(v.subject_type_ref) &&
    (v.object_type_ref === null || isRef(v.object_type_ref)) &&
    (v.literal_type === null || text(v.literal_type)) &&
    (v.cardinality === "one" || v.cardinality === "many") &&
    isRef(v.temporal_policy_ref) &&
    isRef(v.evidence_requirement_ref)
  );
}
export function isOntologyVersion(v: unknown): v is OntologyVersion {
  return (
    exact(v, [
      "module_id",
      "version",
      "parent_ref",
      "horizon_ids",
      "type_signatures",
      "predicate_signatures",
      "dependency_refs",
      "compatibility_plan_ref",
    ]) &&
    text(v.module_id) &&
    text(v.version) &&
    (v.parent_ref === null || isRef(v.parent_ref)) &&
    all(
      v.horizon_ids,
      (h): h is string => (HORIZON_IDS as readonly unknown[]).includes(h),
      8,
    ) &&
    (v.horizon_ids as unknown[]).length > 0 &&
    all(v.type_signatures, isTypeSignature, Infinity) &&
    all(v.predicate_signatures, isPredicateSignature, Infinity) &&
    all(v.dependency_refs, isRef, Infinity) &&
    isRef(v.compatibility_plan_ref)
  );
}

export const isOntologyPage = isPage(isOntologyVersion);
export const isOntologyInspection = isInspected(isOntologyVersion);
export const isOntologyHistory = isPage(isHistoryEntry);

export type Component = {
  component_id: string;
  kind: string;
  required: boolean;
  snapshot_id: string;
  schema_ref: Record<string, unknown>;
  digest: string;
  safe_locator_ref: string;
  validation_receipt: Record<string, unknown>;
};
const versionRef = (v: unknown): v is Record<string, unknown> =>
  exact(v, ["kind", "id", "version", "digest"]) &&
  text(v.kind, 512) &&
  text(v.id, 512) &&
  text(v.version, 512) &&
  typeof v.digest === "string" &&
  /^[a-f0-9]{64}$/.test(v.digest);
export function isComponent(v: unknown): v is Component {
  return (
    exact(v, [
      "component_id",
      "kind",
      "required",
      "snapshot_id",
      "schema_ref",
      "digest",
      "safe_locator_ref",
      "validation_receipt",
    ]) &&
    text(v.component_id, 512) &&
    text(v.kind) &&
    typeof v.required === "boolean" &&
    text(v.snapshot_id, 512) &&
    versionRef(v.schema_ref) &&
    typeof v.digest === "string" &&
    /^[a-f0-9]{64}$/.test(v.digest) &&
    text(v.safe_locator_ref, 512) &&
    versionRef(v.validation_receipt)
  );
}
export type MetricObservation = Record<string, unknown> & {
  metric: string;
  status: "measured" | "synthetic" | "unknown";
  scope: string;
};
export function isMetricObservation(v: unknown): v is MetricObservation {
  return (
    exact(v, [
      "metric",
      "window_start",
      "window_end",
      "eligible",
      "success",
      "failed",
      "unknown",
      "excluded_invalid",
      "p50",
      "p95",
      "unit",
      "clock_basis",
      "scope",
      "status",
    ]) &&
    text(v.metric, Infinity) &&
    text(v.window_start) &&
    text(v.window_end) &&
    count(v.eligible) &&
    count(v.success) &&
    count(v.failed) &&
    count(v.unknown) &&
    count(v.excluded_invalid) &&
    (v.p50 === null || typeof v.p50 === "number") &&
    (v.p95 === null || typeof v.p95 === "number") &&
    text(v.unit, Infinity) &&
    text(v.clock_basis, Infinity) &&
    text(v.scope, Infinity) &&
    ["measured", "synthetic", "unknown"].includes(v.status as string)
  );
}

export const isComponentPage = isPage(isComponent);
export const isComponentInspection = isInspected(isComponent);
export const isHealthInspection = isInspected(isMetricObservation);
export const isCapabilityPage = isWire_arch_c01_4;

const segment = encodeURIComponent;
/** The fixed E201 routes of the ONT-REG and ARCH-C01 reads and commands. */
export const ontologyRoutes = {
  modules: "/v1/engine/ontology/modules",
  versions: (moduleId: string) =>
    "/v1/engine/ontology/modules?limit=200&filter_ref=" + segment(moduleId),
  module: (id: string) => "/v1/engine/ontology/modules/" + segment(id),
  history: (id: string) =>
    "/v1/engine/ontology/modules/" + segment(id) + "/history",
  revisions: (id: string) =>
    "/v1/engine/ontology/modules/" + segment(id) + "/revisions",
  review: (id: string) =>
    "/v1/engine/ontology/modules/" + segment(id) + "/review",
  activate: (id: string) =>
    "/v1/engine/ontology/modules/" + segment(id) + "/activate",
  suspend: (id: string) =>
    "/v1/engine/ontology/modules/" + segment(id) + "/suspend",
  retire: (id: string) =>
    "/v1/engine/ontology/modules/" + segment(id) + "/retire",
} as const;
export const inventoryRoutes = {
  capabilities: "/v1/engine/capabilities",
  components: "/v1/engine/components",
  component: (id: string) => "/v1/engine/components/" + segment(id),
  history: (id: string) => "/v1/engine/components/" + segment(id) + "/history",
  health: (id: string) => "/v1/engine/components/" + segment(id) + "/health",
} as const;
