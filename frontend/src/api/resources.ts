// The E201 read shapes every owner's reads share: the module ResourceState
// (with its links and actions), HistoryEntry, the bounded page and an
// inspection ({state, document}). Each predicate accepts exactly the members
// the definition requires and nothing else, so a changed response is refused
// (a transport refusal), never half-shown.
import {
  isActionAvailability,
  isRef,
  type ActionAvailability,
  type Ref,
} from "../wire.generated.ts";

export function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null && !Array.isArray(v);
}
export function exact(
  v: unknown,
  keys: readonly string[],
): v is Record<string, unknown> {
  return (
    isObject(v) &&
    Object.keys(v).length === keys.length &&
    keys.every((k) => k in v)
  );
}
export const text = (v: unknown, max = 256): v is string =>
  typeof v === "string" && [...v].length >= 1 && [...v].length <= max;
export const count = (v: unknown): v is number =>
  typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
export const all = <T>(
  v: unknown,
  is: (x: unknown) => x is T,
  max = 1000,
): v is T[] => Array.isArray(v) && v.length <= max && v.every(is);
export const texts = (v: unknown): v is string[] =>
  all(v, (x): x is string => text(x));
const INSTANT = /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d)$/;
/** A zoned date-time. */
export const instant = (v: unknown): v is string =>
  typeof v === "string" && INSTANT.test(v) && !Number.isNaN(Date.parse(v));
export const sha256 = (v: unknown): v is string =>
  typeof v === "string" && /^[a-f0-9]{64}$/.test(v);
export const flag = (v: unknown): v is boolean => typeof v === "boolean";
export const positive = (v: unknown): v is number => count(v) && v >= 1;
export const nullable =
  <T>(is: (v: unknown) => v is T) =>
  (v: unknown): v is T | null =>
    v === null || is(v);
export const oneOf =
  <const V extends readonly string[]>(values: V) =>
  (v: unknown): v is V[number] =>
    values.includes(v as string);
/** A closed record: exactly the members of `shape`, each of its own kind. */
export const closed =
  <T extends object>(shape: {
    readonly [K in keyof T]-?: (v: unknown) => boolean;
  }) =>
  (v: unknown): v is T =>
    exact(v, Object.keys(shape)) &&
    Object.entries(shape).every(([name, is]) =>
      (is as (x: unknown) => boolean)(v[name]),
    );

/**
 * The path of one page of a list. A cursor is opaque: it is sent back exactly
 * as the server gave it, never built, read or kept past its frame.
 */
export function listPath(
  path: string,
  query: { readonly cursor?: string | null; readonly filter?: string },
): string {
  const parameters = new URLSearchParams();
  if (query.filter) parameters.set("filter_ref", query.filter);
  if (query.cursor) parameters.set("cursor", query.cursor);
  const text = parameters.toString();
  return text ? path + "?" + text : path;
}

export type Link = { rel: string; operation_id: string; resource_id: string };
export type ResourceState = {
  ref: Ref;
  etag: string;
  lifecycle: string;
  observed_at: string;
  policy_epoch: string;
  availability: "available" | "partial" | "unavailable" | "restricted";
  omissions: string[];
  actions: ActionAvailability[];
  links: Link[];
};
function isLink(v: unknown): v is Link {
  return (
    exact(v, ["rel", "operation_id", "resource_id"]) &&
    text(v.rel) &&
    text(v.operation_id) &&
    text(v.resource_id)
  );
}
export function isResourceState(v: unknown): v is ResourceState {
  return (
    exact(v, [
      "ref",
      "etag",
      "lifecycle",
      "observed_at",
      "policy_epoch",
      "availability",
      "omissions",
      "actions",
      "links",
    ]) &&
    isRef(v.ref) &&
    text(v.etag) &&
    text(v.lifecycle) &&
    text(v.observed_at) &&
    text(v.policy_epoch) &&
    ["available", "partial", "unavailable", "restricted"].includes(
      v.availability as string,
    ) &&
    texts(v.omissions) &&
    all(v.actions, isActionAvailability) &&
    all(v.links, isLink)
  );
}

export type HistoryEntry = {
  sequence: number;
  at: string;
  actor_display: string;
  action: string;
  before_ref: Ref | null;
  after_ref: Ref | null;
  operation_id: string;
  evidence_refs: Ref[];
  outstanding_obligation_refs: Ref[];
};
export function isHistoryEntry(v: unknown): v is HistoryEntry {
  return (
    exact(v, [
      "sequence",
      "at",
      "actor_display",
      "action",
      "before_ref",
      "after_ref",
      "operation_id",
      "evidence_refs",
      "outstanding_obligation_refs",
    ]) &&
    count(v.sequence) &&
    text(v.at) &&
    text(v.actor_display) &&
    text(v.action) &&
    (v.before_ref === null || isRef(v.before_ref)) &&
    (v.after_ref === null || isRef(v.after_ref)) &&
    text(v.operation_id) &&
    all(v.evidence_refs, isRef, Infinity) &&
    all(v.outstanding_obligation_refs, isRef, Infinity)
  );
}

export type Page<T> = {
  items: T[];
  next_cursor: string | null;
  snapshot_ref: Ref;
  completeness: "complete_in_frame" | "partial" | "unknown";
  omission_codes: string[];
  policy_epoch: string;
};
export function isPage<T>(is: (x: unknown) => x is T) {
  return (v: unknown): v is Page<T> =>
    exact(v, [
      "items",
      "next_cursor",
      "snapshot_ref",
      "completeness",
      "omission_codes",
      "policy_epoch",
    ]) &&
    all(v.items, is, 200) &&
    (v.next_cursor === null || text(v.next_cursor)) &&
    isRef(v.snapshot_ref) &&
    ["complete_in_frame", "partial", "unknown"].includes(
      v.completeness as string,
    ) &&
    texts(v.omission_codes) &&
    text(v.policy_epoch);
}
export type Inspected<T> = { state: ResourceState; document: T };
export function isInspected<T>(is: (x: unknown) => x is T) {
  return (v: unknown): v is Inspected<T> =>
    exact(v, ["state", "document"]) &&
    isResourceState(v.state) &&
    is(v.document);
}
