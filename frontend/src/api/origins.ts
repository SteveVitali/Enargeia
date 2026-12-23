// The closed wire of the origin rate state and stage capacity reads (E201
// `RateInspection`): what the acquisition owner reports of one network origin,
// with the queue and workers the kernel counted. An unreported remaining
// count, retry instant or capacity is null (unknown), never zero.
import { isRef, type Ref } from "../wire.generated.ts";
import {
  closed,
  count,
  instant,
  isInspected,
  isPage,
  nullable,
  positive,
  texts,
} from "./resources.ts";

export type RateInspection = {
  origin_ref: Ref;
  policy_ref: Ref;
  observed_at: string;
  requests_in_window: number;
  window_seconds: number;
  remaining_requests: number | null;
  retry_after: string | null;
  queue_depth: number;
  active_workers: number;
  capacity: number | null;
  unknown_codes: string[];
};
export const isRateInspection = closed<RateInspection>({
  origin_ref: isRef,
  policy_ref: isRef,
  observed_at: instant,
  requests_in_window: count,
  window_seconds: positive,
  remaining_requests: nullable(count),
  retry_after: nullable(instant),
  queue_depth: count,
  active_workers: count,
  capacity: nullable(count),
  unknown_codes: texts,
});
export const isRatePage = isPage(isRateInspection);
export const isRateState = isInspected(isRateInspection);
