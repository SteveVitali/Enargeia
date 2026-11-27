import type { Page, Response } from "@playwright/test";
import { observeResponseBody, type BodyStrategy } from "./observe.ts";

/**
 * The finite navigation or form-submission response the action returns, with
 * the bytes Chromium held at its response stage (ADR-061). The response pauses
 * at headers, its whole body is read, then it resumes. Only a request that
 * then emits `requestfinished` yields its bytes (ADR-062).
 */
export function withPausedBody(
  page: Page,
  endpoint: string,
  kind: "navigation" | "submission",
  action: () => Promise<Response | null>,
) {
  const strategy: BodyStrategy = {
    stage: "Response",
    listen() {},
    paused(
      { requestId, networkId, request, responseStatusCode },
      session,
      log,
    ) {
      const resume = () => session.send("Fetch.continueRequest", { requestId });
      const read = async () => {
        const body = await session.send("Fetch.getResponseBody", { requestId });
        if (!body.base64Encoded)
          throw Error("Expected binary response capture from Chromium.");
        return Buffer.from(body.body, "base64");
      };
      const result = read()
        .then(
          async (bytes) => {
            await resume();
            return bytes;
          },
          async (error) => {
            await resume().catch(() => log("resume also failed"));
            throw error;
          },
        )
        .catch((error: unknown) => {
          log(`capture ${networkId ?? "unidentified"} failed`);
          return error instanceof Error ? error : Error(String(error));
        });
      log(`paused ${networkId ?? "unidentified"} status ${responseStatusCode}`);
      return {
        id: networkId,
        url: request.url,
        status: responseStatusCode,
        result,
      };
    },
    // A paused body counts only for a request that then finished (ADR-062).
    accepts: () => false,
    settle: (_outcome, _capture, bytes) => bytes,
  };
  return observeResponseBody(page, endpoint, kind, strategy, action);
}
