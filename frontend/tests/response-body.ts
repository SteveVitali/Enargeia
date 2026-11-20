import type { Page, Request, Response } from "@playwright/test";

// Chromium may discard a completed response before Playwright asks for its
// body. Read just the finite response under assertion, before resuming it.
export async function withResponseBody(
  page: Page,
  endpoint: string,
  kind: "fetch" | "navigation" | "submission",
  action: () => Promise<Response | null>,
) {
  const target = new URL(endpoint);
  const method = kind === "submission" ? "POST" : "GET";
  const session = await page.context().newCDPSession(page);
  const requests = new Set<Request>();
  let complete!: (request: Request | null) => void;
  const terminal = new Promise<Request | null>((resolve) => {
    complete = resolve;
  });
  const onFinished = (request: Request) => {
    if (requests.has(request)) complete(request);
  };
  const onFailed = (request: Request) => {
    if (requests.has(request)) complete(null);
  };
  const onClosed = () => complete(null);
  const resourceType = kind === "fetch" ? "fetch" : "document";
  const onRequest = (request: Request) => {
    const url = new URL(request.url());
    if (
      request.method() === method &&
      request.resourceType() === resourceType &&
      request.frame() === page.mainFrame() &&
      url.origin === target.origin &&
      url.pathname === target.pathname
    )
      requests.add(request);
  };
  const received: { url: string; status: number; bytes: Buffer }[] = [];
  let captureError: unknown;
  try {
    const { frameTree } = await session.send("Page.getFrameTree");
    session.on("Fetch.requestPaused", async (event) => {
      const { request, requestId, responseStatusCode } = event;
      try {
        const url = new URL(request.url);
        if (
          event.frameId === frameTree.frame.id &&
          request.method === method &&
          url.origin === target.origin &&
          url.pathname === target.pathname &&
          responseStatusCode !== undefined
        ) {
          const body = await session.send("Fetch.getResponseBody", {
            requestId,
          });
          if (!body.base64Encoded)
            throw Error("Expected binary response capture from Chromium.");
          received.push({
            url: request.url,
            status: responseStatusCode,
            bytes: Buffer.from(body.body, "base64"),
          });
        }
      } catch (error) {
        captureError = error;
      } finally {
        await session
          .send("Fetch.continueRequest", { requestId })
          .catch((error) => {
            captureError = error;
          });
      }
    });
    await session.send("Fetch.enable", {
      patterns: [
        {
          urlPattern: target.origin + target.pathname + "*",
          requestStage: "Response",
          resourceType: kind === "fetch" ? "Fetch" : "Document",
        },
      ],
    });
    page.on("request", onRequest);
    page.on("requestfinished", onFinished);
    page.on("requestfailed", onFailed);
    page.on("close", onClosed);
    page.on("crash", onClosed);
    const response = await action();
    if (captureError) throw captureError;
    if (!response || !requests.has(response.request()))
      throw Error("Expected a response for the observed request.");
    // Response-stage capture can retain a parseable prefix of a failed transfer.
    if ((await terminal) !== response.request())
      throw Error(
        "The observed response transfer did not finish successfully.",
      );
    if (captureError) throw captureError;
    const [captured] = received;
    if (
      !captured ||
      received.length !== 1 ||
      requests.size !== 1 ||
      response.url() !== captured.url ||
      response.status() !== captured.status
    )
      throw Error(
        "Expected exactly one captured body for the observed response.",
      );
    return { response, bytes: captured.bytes };
  } finally {
    page.off("request", onRequest);
    page.off("requestfinished", onFinished);
    page.off("requestfailed", onFailed);
    page.off("close", onClosed);
    page.off("crash", onClosed);
    await session.detach();
  }
}
