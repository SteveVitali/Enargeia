import type {
  CDPSession,
  Frame,
  Page,
  Request,
  Response,
} from "@playwright/test";
import { openPageSession } from "../cdp.ts";

export type BodyKind = "fetch" | "navigation" | "submission";

/** The paused-request fields a strategy reads (`Fetch.requestPaused`). */
export type PausedRequest = {
  requestId: string;
  networkId?: string;
  request: { url: string };
  responseStatusCode?: number;
};

/** One body read from the browser for one Chromium network request. */
export type Capture = {
  id?: string;
  url: string;
  status?: number;
  headers?: Record<string, string>;
  result: Promise<Buffer | Error>;
};

/** How a strategy reads the selected response's bytes (streamed.ts, paused.ts). */
export type BodyStrategy = {
  /** The `Fetch.enable` stage at which an eligible request pauses. */
  stage: "Request" | "Response";
  /** Subscribe to the network events the strategy needs, before Network.enable. */
  listen(session: CDPSession): void;
  /** Read one eligible paused request and resume it, never blocking the handler. */
  paused(
    event: PausedRequest,
    session: CDPSession,
    log: (event: string) => void,
  ): Capture;
  /** Whether a selected request that did not finish may still be settled. */
  accepts(outcome: string): boolean;
  /**
   * The bytes of the selected capture, given its Playwright terminal outcome
   * (`finished` or `failed <errorText>`). `undefined` means the transfer did
   * not finish successfully; an Error is a capture failure.
   */
  settle(
    outcome: string,
    capture: Capture,
    bytes: Buffer | Error,
    log: (event: string) => void,
  ): Buffer | Error | undefined;
};

type Transfer = {
  id: number;
  terminal: Promise<string>;
  settle: (outcome: string) => void;
};

// Only for the finite shell, registration and form producers in the mounted
// fixtures (ADR-061). Whole-body interception changes delivery timing, so a
// strategy chooses how the body is read; the selected request, its terminal
// outcome and its unique provenance are decided here for both (ADR-062,
// ADR-063).
export async function observeResponseBody(
  page: Page,
  endpoint: string,
  kind: BodyKind,
  strategy: BodyStrategy,
  action: () => Promise<Response | null>,
) {
  const target = new URL(endpoint);
  const matches = (url: string) => {
    const candidate = new URL(url);
    return (
      candidate.origin === target.origin &&
      candidate.pathname === target.pathname
    );
  };
  const method = kind === "submission" ? "POST" : "GET";
  const resource = kind === "fetch" ? "Fetch" : "Document";
  const cdp = await openPageSession(page);
  const { session, frameId } = cdp;
  const requests = new Map<Request, Transfer>();
  const events: string[] = [];
  const log = (event: string) => void events.push(event);
  let document = 0;
  const onDocument = (frame: Frame) => {
    if (frame === page.mainFrame()) log(`document ${++document}`);
  };
  const onRequest = (request: Request) => {
    if (
      request.method() !== method ||
      request.resourceType() !== resource.toLowerCase() ||
      !matches(request.url()) ||
      request.frame() !== page.mainFrame()
    )
      return;
    let settle!: Transfer["settle"];
    const terminal = new Promise<string>((resolve) => {
      settle = resolve;
    });
    const id = requests.size + 1;
    requests.set(request, { id, terminal, settle });
    log(`request ${id} document ${document}`);
  };
  const onResponse = (response: Response) => {
    const item = requests.get(response.request());
    if (item) log(`response ${item.id} status ${response.status()}`);
  };
  const finish = (request: Request, outcome: string) => {
    const item = requests.get(request);
    if (item) {
      log(`request ${item.id} ${outcome}`);
      item.settle(outcome);
    }
  };
  const onFinished = (request: Request) => finish(request, "finished");
  const onFailed = (request: Request) =>
    finish(request, `failed ${request.failure()?.errorText ?? ""}`.trimEnd());
  let close!: (reason: string) => void;
  const stopped = new Promise<string>((resolve) => {
    close = resolve;
  });
  const onClosed = () => close("page closed");
  const onCrashed = () => close("page crashed");
  const untilStopped = <T>(operation: Promise<T>) =>
    Promise.race([
      operation,
      stopped.then((reason) => {
        throw Error(reason);
      }),
    ]);

  // Playwright identifies its request by object. Chromium identifies a body by
  // networkId. Join the two views only for a unique delivered response with the
  // selected full URL/status, never by request or capture order.
  const delivered: { id: string; url: string; status: number }[] = [];
  const captures: Capture[] = [];
  let failed = false;
  try {
    const methods = new Map<string, string>();
    session.on("Network.requestWillBeSent", (event) => {
      if (event.frameId === frameId && matches(event.request.url))
        methods.set(event.requestId, event.request.method);
    });
    session.on("Network.responseReceived", (event) => {
      if (
        event.frameId === frameId &&
        event.type === resource &&
        methods.get(event.requestId) === method &&
        matches(event.response.url)
      ) {
        delivered.push({
          id: event.requestId,
          url: event.response.url,
          status: event.response.status,
        });
        // A request-stage capture learns its status and headers here.
        for (const c of captures)
          if (c.id === event.requestId && c.status === undefined) {
            c.status = event.response.status;
            c.headers = event.response.headers;
          }
        log(`network ${event.requestId} status ${event.response.status}`);
      }
    });
    strategy.listen(session);
    session.on("Fetch.requestPaused", (event) => {
      const { request, requestId } = event;
      const eligible =
        event.frameId === frameId &&
        request.method === method &&
        matches(request.url) &&
        (event.responseStatusCode === undefined) ===
          (strategy.stage === "Request");
      if (!eligible) {
        // A prefix-pattern near miss is resumed without reading its body.
        void session
          .send("Fetch.continueRequest", { requestId })
          .catch(() => log("unmatched pause could not resume"));
        return;
      }
      captures.push(strategy.paused(event, session, log));
    });
    await session.send("Network.enable");
    await session.send("Fetch.enable", {
      patterns: [
        {
          urlPattern: target.origin + target.pathname + "*",
          requestStage: strategy.stage,
          resourceType: resource,
        },
      ],
    });
    page.on("framenavigated", onDocument);
    page.on("request", onRequest);
    page.on("response", onResponse);
    page.on("requestfinished", onFinished);
    page.on("requestfailed", onFailed);
    page.on("close", onClosed);
    page.on("crash", onCrashed);
    const response = await untilStopped(action());
    const selected = response && requests.get(response.request());
    if (!response || !selected)
      throw Error("Expected a response for the observed request.");
    log(`selected ${selected.id}`);
    const outcome = await untilStopped(selected.terminal);
    const unfinished = Error(
      `The observed response transfer did not finish successfully: request ${selected.id} ${outcome}.`,
    );
    // Only a streamed body may survive a cancellation, and only under its
    // caller's explicit single-value JSON contract (ADR-068, ADR-100).
    if (outcome !== "finished" && !strategy.accepts(outcome)) throw unfinished;

    await cdp.drain();
    const same = (url: string, status: number) =>
      url === response.url() && status === response.status();
    const headers = delivered.filter((r) => same(r.url, r.status));
    const peers = [...requests.keys()].filter((request) => {
      const other = request.existingResponse();
      return other && same(other.url(), other.status());
    });
    if (
      peers.length !== 1 ||
      peers[0] !== response.request() ||
      headers.length !== 1
    )
      throw Error(
        "Missing or ambiguous body provenance for the observed response.",
      );
    const bodies = captures.filter(
      (r) =>
        r.id === headers[0]!.id &&
        r.status !== undefined &&
        same(r.url, r.status),
    );
    if (bodies.length !== 1)
      throw Error(
        "Expected exactly one captured body for the observed response.",
      );
    const bytes = strategy.settle(
      outcome,
      bodies[0]!,
      await untilStopped(bodies[0]!.result),
      log,
    );
    if (bytes === undefined) throw unfinished;
    if (bytes instanceof Error) throw bytes;
    if (outcome !== "finished")
      log(`request ${selected.id} cancelled after a complete body`);
    return { response, bytes };
  } catch (cause) {
    failed = true;
    throw Error(
      `${cause instanceof Error ? cause.message : String(cause)} [${kind} ordering: ${events.join("; ")}]`,
      { cause },
    );
  } finally {
    page.off("framenavigated", onDocument);
    page.off("request", onRequest);
    page.off("response", onResponse);
    page.off("requestfinished", onFinished);
    page.off("requestfailed", onFailed);
    page.off("close", onClosed);
    page.off("crash", onCrashed);
    try {
      await cdp.detach();
    } catch (cause) {
      if (!failed) throw cause;
    }
  }
}
