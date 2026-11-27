import type { Frame, Page, Request } from "@playwright/test";

// Arm before native reload so even an immediate bootstrap fetch is visible.
// Classify the request at its start: the outgoing document can still poll and
// finish a response while the main-frame navigation is pending.
// Precondition (ADR-067): the outgoing document has no registration read in
// flight or due. Under context routing Playwright can report an outgoing read
// that starts just before the commit after framenavigated; quiesce it first.
// Chromium's per-document loader ID then binds the selected read to the
// reloaded document, as checkPreviousDocumentRefusal does (ADR-068).
export async function withReloadedRegistration<T>(
  page: Page,
  endpoint: string,
  reload: () => Promise<T>,
) {
  const main = page.mainFrame();
  const network = await page.context().newCDPSession(page);
  const documents = new Set<string>();
  const reads: { document: string; request: string; status?: number }[] = [];
  let commits = 0;
  const navigated = (frame: Frame) => {
    if (frame === main) commits++;
  };
  // Both views list the main frame's registration GETs in Chromium's order.
  const observed: Request[] = [];
  const read = (request: Request) =>
    request.url() === endpoint &&
    request.method() === "GET" &&
    request.resourceType() === "fetch" &&
    request.frame() === main;
  const started = (request: Request) => {
    if (read(request)) observed.push(request);
  };
  const waiting = new AbortController();
  try {
    const { frameTree } = await network.send("Page.getFrameTree");
    const frameId = frameTree.frame.id;
    network.on("Network.requestWillBeSent", (event) => {
      if (event.frameId !== frameId) return;
      if (event.type === "Document") documents.add(event.loaderId);
      else if (
        event.type === "Fetch" &&
        event.request.method === "GET" &&
        event.request.url === endpoint
      )
        reads.push({ document: event.loaderId, request: event.requestId });
    });
    network.on("Network.responseReceived", (event) => {
      for (const r of reads)
        if (r.request === event.requestId) r.status = event.response.status;
    });
    await network.send("Network.enable");
    page.on("framenavigated", navigated);
    page.on("request", started);
    const [request, navigation] = await Promise.all([
      page.waitForRequest((r) => commits === 1 && read(r), {
        signal: waiting.signal,
      }),
      reload(),
    ]);
    const registration = await request.response();
    if (!registration || commits !== 1)
      throw Error(
        "Expected a registration response from the reloaded main document.",
      );
    // Drain previously sent events on this independent CDP connection.
    await network.send("Page.getFrameTree");
    const [reloaded] = documents;
    const bound = reads[observed.indexOf(request)];
    if (
      documents.size !== 1 ||
      !bound ||
      bound.document !== reloaded ||
      bound.status !== registration.status()
    )
      throw Error(
        "The selected registration read is not the reloaded document's own.",
      );
    return { navigation, registration };
  } finally {
    waiting.abort();
    page.off("framenavigated", navigated);
    page.off("request", started);
    await network.detach().catch(() => undefined);
  }
}
