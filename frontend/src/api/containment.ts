// The fixed E201 routes of the C201-UI17 suppression and recovery operations.
// The recovery-runs read answers E201 `RecoveryInspection` pages, the shape the
// recovery predicate of ./operations.ts accepts (manifest and readiness stay
// `null` until the restore owner exists; anything else fails closed).
export const containmentRoutes = {
  impact: "/v1/engine/lineage-impact",
  runs: "/v1/engine/recovery-runs",
  contain: "/v1/engine/containment-commands",
  plan: "/v1/engine/recovery-plans",
} as const;
