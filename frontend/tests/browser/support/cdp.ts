import type { CDPSession, Page } from "@playwright/test";

/** An independent DevTools session on a page, bound to its main frame. */
export type PageSession = {
  session: CDPSession;
  /** The main frame's DevTools frame ID. */
  frameId: string;
  /** The loader ID of the main frame's current document. */
  loaderId(): Promise<string>;
  /**
   * Round-trip one command, so every event sent on this connection before it
   * has been delivered.
   */
  drain(): Promise<void>;
  detach(): Promise<void>;
};

/** One main-frame request as DevTools reported it, keyed by its request ID. */
export type NetworkRecord = {
  type?: string;
  method: string;
  url: string;
  /** The document that issued the request (Chromium's per-document loader ID). */
  loaderId: string;
  status?: number;
};

export async function openPageSession(page: Page): Promise<PageSession> {
  const session = await page.context().newCDPSession(page);
  const frame = async () => (await session.send("Page.getFrameTree")).frameTree;
  try {
    const { frame: main } = await frame();
    return {
      session,
      frameId: main.id,
      loaderId: async () => (await frame()).frame.loaderId,
      drain: async () => void (await frame()),
      detach: () => session.detach(),
    };
  } catch (cause) {
    await session.detach().catch(() => undefined);
    throw cause;
  }
}

/**
 * Record every main-frame request by its DevTools request ID: the issuing
 * document from `Network.requestWillBeSent`, the status from that same
 * request's `Network.responseReceived`. Records join by request ID only, never
 * by their position in either event stream (D-REPAIR01D-2 gap 4). The map
 * keeps first-sent order. Call before `Network.enable`.
 */
export function recordFrameRequests({ session, frameId }: PageSession) {
  const records = new Map<string, NetworkRecord>();
  session.on("Network.requestWillBeSent", (event) => {
    if (event.frameId !== frameId || records.has(event.requestId)) return;
    records.set(event.requestId, {
      type: event.type,
      method: event.request.method,
      url: event.request.url,
      loaderId: event.loaderId,
    });
  });
  session.on("Network.responseReceived", (event) => {
    const record = records.get(event.requestId);
    if (record) record.status = event.response.status;
  });
  return records;
}

/**
 * The request ID of the reloaded document's own read: the only record of
 * `endpoint` with `status` in the whole observation, issued by `reloaded`, the
 * one document requested meanwhile. Pure; throws when the binding is missing
 * or ambiguous (ADR-064, ADR-068, ADR-100 §4).
 */
export function bindReloadedRead(
  records: ReadonlyMap<string, NetworkRecord>,
  endpoint: string,
  status: number,
  reloaded: string,
) {
  const documents = [...records.values()].filter((r) => r.type === "Document");
  const reads = [...records].filter(
    ([, r]) =>
      r.type === "Fetch" &&
      r.method === "GET" &&
      r.url === endpoint &&
      r.status === status,
  );
  const [read] = reads;
  if (
    documents.length !== 1 ||
    documents[0]!.loaderId !== reloaded ||
    reads.length !== 1 ||
    read![1].loaderId !== reloaded
  )
    throw Error(
      "The selected registration read is not the reloaded document's own.",
    );
  return read![0];
}
