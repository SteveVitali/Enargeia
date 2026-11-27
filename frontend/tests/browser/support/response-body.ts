import type { Frame, Page, Request, Response } from "@playwright/test";

type Transfer = {
  id: number;
  terminal: Promise<string>;
  settle: (outcome: string) => void;
};

// Only for the finite shell, registration and form producers in the mounted
// fixtures. Whole-body interception changes delivery timing. A fetch body is
// therefore streamed from the renderer instead of paused (ADR-068): a paused
// fetch body can reach the page intact while Chromium reports ERR_ABORTED.
// Chromium can also cancel a finished fetch locally after the page has read
// every byte. Only such a cancellation of a complete JSON body is accepted.
export async function withResponseBody(
  page: Page,
  endpoint: string,
  kind: "fetch" | "navigation" | "submission",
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
  const session = await page.context().newCDPSession(page);
  const requests = new Map<Request, Transfer>();
  const events: string[] = [];
  let document = 0;
  const onDocument = (frame: Frame) => {
    if (frame === page.mainFrame()) events.push(`document ${++document}`);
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
    events.push(`request ${id} document ${document}`);
  };
  const onResponse = (response: Response) => {
    const item = requests.get(response.request());
    if (item) events.push(`response ${item.id} status ${response.status()}`);
  };
  const finish = (request: Request, outcome: string) => {
    const item = requests.get(request);
    if (item) {
      events.push(`request ${item.id} ${outcome}`);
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

  // Playwright identifies its request by object. Chromium identifies a paused
  // body by networkId. Join the two views only for a unique delivered response
  // with the selected full URL/status, never by request or capture order.
  const delivered: { id: string; url: string; status: number }[] = [];
  const captures: {
    id?: string;
    url: string;
    status?: number;
    headers?: Record<string, string>;
    result: Promise<Buffer | Error>;
  }[] = [];
  // Streamed requests that Chromium reported cancelled locally, not failed.
  const cancelled = new Set<string>();
  // A fetch body is streamed from the renderer as delivered (ADR-068).
  const streams = new Map<
    string,
    {
      buffered?: Buffer;
      chunks: Buffer[];
      settle: (result: Buffer | Error) => void;
    }
  >();
  let failed = false;
  try {
    const { frameTree } = await session.send("Page.getFrameTree");
    const frameId = frameTree.frame.id;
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
        if (streams.has(event.requestId))
          for (const c of captures)
            if (c.id === event.requestId) {
              c.status = event.response.status;
              c.headers = event.response.headers;
            }
        events.push(
          `network ${event.requestId} status ${event.response.status}`,
        );
      }
    });
    session.on("Network.dataReceived", ({ requestId, data }) => {
      if (data !== undefined)
        streams.get(requestId)?.chunks.push(Buffer.from(data, "base64"));
    });
    session.on("Network.loadingFinished", ({ requestId }) => {
      const stream = streams.get(requestId);
      stream?.settle(
        stream.buffered
          ? Buffer.concat([stream.buffered, ...stream.chunks])
          : Error("Body streaming was not enabled before the load finished."),
      );
    });
    session.on(
      "Network.loadingFailed",
      ({ requestId, errorText, canceled }) => {
        const stream = streams.get(requestId);
        if (stream?.buffered && canceled && errorText === "net::ERR_ABORTED") {
          // Every byte delivered before the cancellation; completeness is
          // judged below, only for the selected request.
          cancelled.add(requestId);
          stream.settle(Buffer.concat([stream.buffered, ...stream.chunks]));
        } else stream?.settle(Error(`Stream ended: ${errorText}`));
      },
    );
    session.on("Fetch.requestPaused", (event) => {
      const { request, requestId, networkId, responseStatusCode } = event;
      const atRequest = kind === "fetch";
      const eligible =
        event.frameId === frameId &&
        request.method === method &&
        matches(request.url) &&
        (responseStatusCode === undefined) === atRequest;
      const resume = () => session.send("Fetch.continueRequest", { requestId });
      if (eligible && atRequest) {
        // Ask the renderer's network agent to report every body chunk, then
        // let the request leave. The command is sent first on this session.
        // Its reply holds any bytes buffered before streaming began. Neither
        // send is awaited: a renderer command waits while a main-frame
        // navigation is pending, and that navigation may wait for this read.
        let settle!: (result: Buffer | Error) => void;
        const result = new Promise<Buffer | Error>((resolve) => {
          settle = resolve;
        });
        const id = networkId ?? "unidentified";
        const stream: {
          buffered?: Buffer;
          chunks: Buffer[];
          settle: typeof settle;
        } = { chunks: [], settle };
        if (networkId) streams.set(networkId, stream);
        const fail = (error: unknown) => {
          events.push(`capture ${id} failed`);
          settle(error instanceof Error ? error : Error(String(error)));
        };
        if (networkId)
          session
            .send("Network.streamResourceContent", { requestId: networkId })
            .then(({ bufferedData }) => {
              stream.buffered = Buffer.from(bufferedData, "base64");
            }, fail);
        else fail(Error("Expected a Network request ID."));
        void resume().catch(() =>
          events.push("streamed request could not resume"),
        );
        captures.push({ id: networkId, url: request.url, result });
        events.push(`streaming ${id}`);
        return;
      }
      // A prefix-pattern near miss is resumed without reading its body.
      const read = async () => {
        const body = await session.send("Fetch.getResponseBody", { requestId });
        if (!body.base64Encoded)
          throw Error("Expected binary response capture from Chromium.");
        return Buffer.from(body.body, "base64");
      };
      if (!eligible) {
        void resume().catch(() =>
          events.push("unmatched pause could not resume"),
        );
        return;
      }
      const result = read()
        .then(
          async (bytes) => {
            await resume();
            return bytes;
          },
          async (error) => {
            await resume().catch(() => events.push("resume also failed"));
            throw error;
          },
        )
        .catch((error: unknown) => {
          events.push(`capture ${networkId ?? "unidentified"} failed`);
          return error instanceof Error ? error : Error(String(error));
        });
      captures.push({
        id: networkId,
        url: request.url,
        status: responseStatusCode,
        result,
      });
      events.push(
        `paused ${networkId ?? "unidentified"} status ${responseStatusCode}`,
      );
    });
    await session.send("Network.enable");
    await session.send("Fetch.enable", {
      patterns: [
        {
          urlPattern: target.origin + target.pathname + "*",
          requestStage: kind === "fetch" ? "Request" : "Response",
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
    events.push(`selected ${selected.id}`);
    const outcome = await untilStopped(selected.terminal);
    const unfinished = Error(
      `The observed response transfer did not finish successfully: request ${selected.id} ${outcome}.`,
    );
    const cancellation =
      kind === "fetch" && outcome === "failed net::ERR_ABORTED";
    if (outcome !== "finished" && !cancellation) throw unfinished;

    // Drain previously sent events on our independent CDP connection.
    await session.send("Page.getFrameTree");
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
    const result = await untilStopped(bodies[0]!.result);
    if (cancellation) {
      // The page may read a whole body before Chromium cancels the finished
      // request locally (ADR-068). Accept only that cancellation, and only a
      // complete body: a strict prefix of a JSON object or array never
      // parses, and a declared length must match exactly.
      if (
        result instanceof Error ||
        !cancelled.has(headers[0]!.id) ||
        !completeJSON(result, bodies[0]!.headers ?? {})
      )
        throw unfinished;
      events.push(`request ${selected.id} cancelled after a complete body`);
    }
    if (result instanceof Error) throw result;
    return { response, bytes: result };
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
      await session.detach();
    } catch (cause) {
      if (!failed) throw cause;
    }
  }
}

function completeJSON(bytes: Buffer, headers: Record<string, string>) {
  const header = (name: string) =>
    Object.entries(headers).find(([key]) => key.toLowerCase() === name)?.[1];
  const media = header("content-type")?.split(";")[0]?.trim().toLowerCase();
  const encoding = header("content-encoding")?.trim().toLowerCase();
  const length = header("content-length");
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
