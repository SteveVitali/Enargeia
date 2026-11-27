// The local registration bootstrap: its wire shape and the check that a body
// is exactly the registration of the catalog binding the shell was served with.
// The server names each item's maturity record `Evidence` as well.
import { capabilityRead } from "../wire.generated.ts";
import { isObject, type Immutable } from "./json.ts";

export type Evidence = {
  version: string;
  capability_id: string;
  stage: string;
  designed: boolean;
  implemented: boolean | null;
  bound: boolean | null;
  fixture_tested: boolean | null;
  runtime_verified: boolean | null;
  quality_demonstrated: boolean | null;
};
export type Registration = Immutable<{
  version: string;
  stage: string;
  policy_epoch: string;
  items: {
    capability_id: string;
    ui_route: string;
    operations: {
      operation_id: string;
      handler_owner: string;
      state: "unsupported";
      reason_code: "handler_unavailable";
    }[];
    evidence: Evidence;
  }[];
}>;
function isEvidence(
  v: unknown,
  cap: unknown,
  stage: unknown,
  version: unknown,
): v is Evidence {
  if (
    !isObject(v) ||
    Object.keys(v).length !== 9 ||
    v.version !== version ||
    v.capability_id !== cap ||
    v.stage !== stage ||
    typeof v.designed !== "boolean"
  )
    return false;
  return [
    "implemented",
    "bound",
    "fixture_tested",
    "runtime_verified",
    "quality_demonstrated",
  ].every((k) => v[k] === null || typeof v[k] === "boolean");
}
export type CatalogBinding = Readonly<Pick<Registration, "stage" | "version">>;

export function isRegistration(
  v: unknown,
  binding: CatalogBinding,
): v is Registration {
  return (
    isObject(v) &&
    Object.keys(v).length === 4 &&
    v.version === binding.version &&
    v.stage === binding.stage &&
    typeof v.policy_epoch === "string" &&
    v.policy_epoch.length >= capabilityRead.policyEpoch.minLength &&
    [...v.policy_epoch].length <= capabilityRead.policyEpoch.maxLength &&
    Array.isArray(v.items) &&
    v.items.every(
      (row: unknown) =>
        isObject(row) &&
        Object.keys(row).length === 4 &&
        isEvidence(row.evidence, row.capability_id, v.stage, v.version) &&
        typeof row.capability_id === "string" &&
        typeof row.ui_route === "string" &&
        Array.isArray(row.operations) &&
        row.operations.every(
          (op: unknown) =>
            isObject(op) &&
            Object.keys(op).length === 4 &&
            typeof op.operation_id === "string" &&
            typeof op.handler_owner === "string" &&
            op.state === "unsupported" &&
            op.reason_code === "handler_unavailable",
        ),
    )
  );
}
