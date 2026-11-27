import type { Page, Response } from "@playwright/test";
import {
  observeResponseBody,
  type BodyStrategy,
  type Capture,
} from "./observe.ts";

/**
 * The caller's statement about the producer, needed before a locally
 * cancelled fetch can pass: its whole body is exactly one JSON object or array
 * (ADR-100 §1). Without it, any cancellation fails the transfer check.
 */
export type BodyContract = "single-json-value";

/**
 * How the selected request's DevTools stream ended. `streaming` records
 * whether the stream command's reply (its buffered bytes) had arrived by then.
 */
export type StreamEnd = { streaming: boolean } & (
  | { kind: "finished" }
  | { kind: "failed"; errorText: string; canceled: boolean }
);

/** One streamed body as DevTools delivered it. */
export type StreamRecord = {
  /** Bytes buffered before streaming began (`Network.streamResourceContent`). */
  buffered?: Buffer;
  /** Each later `Network.dataReceived` chunk, in order. */
  chunks: Buffer[];
  end?: StreamEnd;
};

const header = (headers: Record<string, string>, name: string) =>
  Object.entries(headers).find(([key]) => key.toLowerCase() === name)?.[1];

/**
 * The declared byte length of an identity-coded body, or `undefined` when the
 * response declares none (close-delimited or chunked) or is content-coded
 * (the stream then carries decoded bytes).
 */
export function declaredLength(headers: Record<string, string>) {
  const encoding = header(headers, "content-encoding")?.trim().toLowerCase();
  if (encoding !== undefined && encoding !== "identity") return undefined;
  return header(headers, "content-length")?.trim();
}

/**
 * The bytes of a stream that DevTools reported finished, cross-checked against
 * the response's declared length (D-REPAIR01D-2 gap 5). Pure.
 */
export function finishedStreamBody(
  stream: StreamRecord,
  headers: Record<string, string>,
): Buffer | Error {
  if (stream.end?.kind !== "finished")
    return Error(
      stream.end
        ? `Stream ended: ${stream.end.errorText}`
        : "The stream reported no end.",
    );
  if (!stream.end.streaming || !stream.buffered)
    return Error("Body streaming was not enabled before the load finished.");
  const bytes = Buffer.concat([stream.buffered, ...stream.chunks]);
  const length = declaredLength(headers);
  if (length !== undefined && length !== String(bytes.length))
    return Error(
      `Captured ${bytes.length} streamed bytes, but the response declares Content-Length ${length}.`,
    );
  return bytes;
}

/**
 * The bytes of a selected fetch that Chromium cancelled locally after the page
 * read its body, or `undefined` when the cancellation cannot be accepted
 * (ADR-068, narrowed by ADR-100). Pure. Every condition is required:
 * the caller's single-value JSON contract; this stream's own
 * `loadingFailed` with `canceled: true` and `net::ERR_ABORTED`, after
 * streaming began; and a complete JSON body (`completeJSON`).
 */
export function cancelledStreamBody(
  stream: StreamRecord,
  headers: Record<string, string>,
  contract: BodyContract | undefined,
): Buffer | undefined {
  if (contract !== "single-json-value") return undefined;
  const end = stream.end;
  if (end?.kind !== "failed") return undefined;
  if (!end.canceled || end.errorText !== "net::ERR_ABORTED") return undefined;
  if (!end.streaming || !stream.buffered) return undefined;
  const bytes = Buffer.concat([stream.buffered, ...stream.chunks]);
  return completeJSON(bytes, headers) ? bytes : undefined;
}

/**
 * Whether `bytes` are a whole JSON response body: a JSON media type, no
 * content coding, a declared length (if any) equal to the byte count, strict
 * UTF-8, and one JSON object or array. A strict prefix of an object or array
 * never parses; a bare scalar could be a prefix of a longer one.
 */
export function completeJSON(bytes: Buffer, headers: Record<string, string>) {
  const media = header(headers, "content-type")
    ?.split(";")[0]
    ?.trim()
    .toLowerCase();
  const encoding = header(headers, "content-encoding")?.trim().toLowerCase();
  const length = header(headers, "content-length");
  if (
    !media ||
    !(media === "application/json" || media.endsWith("+json")) ||
    (encoding !== undefined && encoding !== "identity") ||
    (length !== undefined && length.trim() !== String(bytes.length))
  )
    return false;
  try {
    const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
    const value: unknown = JSON.parse(text);
    return typeof value === "object" && value !== null;
  } catch {
    return false;
  }
}

/**
 * The streamed capture strategy (ADR-068): the request pauses only at its
 * request stage and is never paused at its response, since a paused fetch
 * body can reach the page intact while Chromium reports ERR_ABORTED. Its
 * `settle` is the only caller of `finishedStreamBody` and
 * `cancelledStreamBody`; exported so a fake capture can exercise that wiring
 * (ADR-101 §1).
 */
export function streamedStrategy(contract?: BodyContract): BodyStrategy {
  const streams = new Map<string, StreamRecord & { done: () => void }>();
  const strategy: BodyStrategy = {
    stage: "Request",
    listen(session) {
      session.on("Network.dataReceived", ({ requestId, data }) => {
        if (data !== undefined)
          streams.get(requestId)?.chunks.push(Buffer.from(data, "base64"));
      });
      session.on("Network.loadingFinished", ({ requestId }) => {
        const stream = streams.get(requestId);
        if (stream && !stream.end) {
          stream.end = {
            kind: "finished",
            streaming: stream.buffered !== undefined,
          };
          stream.done();
        }
      });
      session.on(
        "Network.loadingFailed",
        ({ requestId, errorText, canceled }) => {
          const stream = streams.get(requestId);
          if (stream && !stream.end) {
            stream.end = {
              kind: "failed",
              errorText,
              canceled: canceled === true,
              streaming: stream.buffered !== undefined,
            };
            stream.done();
          }
        },
      );
    },
    paused({ requestId, networkId, request }, session, log) {
      // Ask the renderer's network agent to report every body chunk, then let
      // the request leave. The command is sent first on this session. Its
      // reply holds any bytes buffered before streaming began. Neither send is
      // awaited: a renderer command waits while a main-frame navigation is
      // pending, and that navigation may wait for this read.
      let done!: () => void;
      const ended = new Promise<void>((resolve) => {
        done = resolve;
      });
      let fail!: (error: Error) => void;
      const failure = new Promise<Error>((resolve) => {
        fail = resolve;
      });
      const id = networkId ?? "unidentified";
      const stream: StreamRecord & { done: () => void } = { chunks: [], done };
      const failed = (error: unknown) => {
        log(`capture ${id} failed`);
        fail(error instanceof Error ? error : Error(String(error)));
      };
      if (networkId) {
        streams.set(networkId, stream);
        session
          .send("Network.streamResourceContent", { requestId: networkId })
          .then(({ bufferedData }) => {
            stream.buffered = Buffer.from(bufferedData, "base64");
          }, failed);
      } else failed(Error("Expected a Network request ID."));
      void session
        .send("Fetch.continueRequest", { requestId })
        .catch(() => log("streamed request could not resume"));
      log(`streaming ${id}`);
      const capture: Capture & { stream: StreamRecord } = {
        id: networkId,
        url: request.url,
        stream,
        // The record is complete once its stream ends; a failed stream
        // command ends the capture with its error.
        result: Promise.race([ended.then(() => Buffer.alloc(0)), failure]),
      };
      return capture;
    },
    // Every other failure fails at once, before provenance, as before
    // ADR-068; whether this one is accepted is cancelledStreamBody's decision.
    accepts: (outcome) => outcome === "failed net::ERR_ABORTED",
    settle(outcome, capture, settled) {
      if (settled instanceof Error)
        return outcome === "finished" ? settled : undefined;
      const { stream } = capture as Capture & { stream: StreamRecord };
      const headers = capture.headers ?? {};
      return outcome === "finished"
        ? finishedStreamBody(stream, headers)
        : cancelledStreamBody(stream, headers, contract);
    },
  };
  return strategy;
}

/**
 * The finite fetch response the action returns, with the bytes the renderer
 * streamed to the page (ADR-068), read by `streamedStrategy`.
 */
export function withStreamedBody(
  page: Page,
  endpoint: string,
  action: () => Promise<Response | null>,
  contract?: BodyContract,
) {
  return observeResponseBody(
    page,
    endpoint,
    "fetch",
    streamedStrategy(contract),
    action,
  );
}
