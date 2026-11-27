// Read failures: the one error type every workbench read rejects with, and
// the copies that keep a shared rejection independent for each observer.
import type { Problem } from "../wire.generated.ts";

export type TransportRefusal = "fetch_metadata_required" | "csrf_rejected";

export class ReadError extends Error {
  readonly status: number;
  readonly retryAfter: number;
  readonly transportCode?: TransportRefusal;
  readonly #problem?: Problem;
  // Coalesced direct callers share one promise. Its typed arrays belong to
  // the caller inspecting them, never to another observer of that promise.
  get problem(): Problem | undefined {
    return this.#problem && structuredClone(this.#problem);
  }
  constructor(
    status: number,
    message: string,
    retryAfter = 0,
    problem?: Problem,
    transportCode?: TransportRefusal,
  ) {
    super(message);
    this.status = status;
    this.retryAfter = retryAfter;
    this.transportCode = transportCode;
    this.#problem = problem;
  }
}

export function copyFailure(error: unknown): unknown {
  if (error instanceof ReadError)
    return new ReadError(
      error.status,
      error.message,
      error.retryAfter,
      error.problem,
      error.transportCode,
    );
  if (
    error === null ||
    (typeof error !== "object" && typeof error !== "function")
  )
    return error;
  try {
    return structuredClone(error);
  } catch {
    return new Error(error instanceof Error ? error.message : "Read failed.");
  }
}

export function superseded(): ReadError {
  return new ReadError(409, "Read superseded. Refresh current access.");
}
