import { expect, type Frame, type Page, type Request } from "@playwright/test";
import {
  bindReloadedRead,
  openPageSession,
  recordFrameRequests,
} from "./cdp.ts";

/** Whether `request` is a registration GET fetch of `page`'s main frame. */
export const isRegistrationRead =
  (page: Page, endpoint: string) => (request: Request) =>
    request.url() === endpoint &&
    request.method() === "GET" &&
    request.resourceType() === "fetch" &&
    request.frame() === page.mainFrame();

/**
 * The registration GETs a tracker still waits for. A main-frame commit
 * replaces the document, whose reads can no longer report: the workbench makes
 * no same-document navigation (ADR-068). Pure.
 */
export class PendingReads<T> {
  #pending = new Set<T>();
  #started = 0;
  get started() {
    return this.#started;
  }
  get size() {
    return this.#pending.size;
  }
  start(read: T) {
    this.#started++;
    this.#pending.add(read);
  }
  settle(read: T) {
    this.#pending.delete(read);
  }
  commit() {
    this.#pending.clear();
  }
}

/**
 * Whether the current document reports `hidden`, as an explicit state
 * machine (ADR-065, ADR-067). `shown`: the browser's own visibility applies.
 * `hidden`: `document.hidden` is shadowed to true, so the poll's next cadence
 * read is at least 30 s away. A commit starts the new document `shown`, or
 * `hidden` while new documents are hidden from their start. Pure.
 */
export class DocumentVisibility {
  #state: "shown" | "hidden" = "shown";
  #hideNew = false;
  get state() {
    return this.#state;
  }
  quiesce() {
    this.#state = "hidden";
  }
  reveal() {
    if (this.#state !== "hidden") throw Error("Expected a quiesced document.");
    this.#state = "shown";
  }
  commit() {
    this.#state = this.#hideNew ? "hidden" : "shown";
  }
  hideNewDocuments(active: boolean) {
    this.#hideNew = active;
  }
}

// A finite body capture needs one registration response per URL and status
// (ADR-063). A visible cadence read already in flight when a test dispatches a
// fresh visibility refresh is retired by the client, which cancels its body and
// starts the read it consumes (ADR-065). Install this tracker when the page is
// created, so every main-frame registration GET it might wait for is counted.
export function trackRegistrationReads(page: Page, endpoint: string) {
  const reads = new PendingReads<Request>();
  const visibility = new DocumentVisibility();
  const matches = isRegistrationRead(page, endpoint);
  page.on("request", (request) => {
    if (matches(request)) reads.start(request);
  });
  const settled = (request: Request) => reads.settle(request);
  page.on("requestfinished", settled);
  page.on("requestfailed", settled);
  page.on("framenavigated", (frame) => {
    if (frame === page.mainFrame()) {
      reads.commit();
      visibility.commit();
    }
  });
  return {
    get started() {
      return reads.started;
    },
    get visibility() {
      return visibility.state;
    },
    // Arm before the action that should start the next registration GET.
    nextRequest(message: string, timeout = 15000) {
      return page
        .waitForRequest(matches, { timeout })
        .catch((cause: unknown) => {
          throw Error(message, { cause });
        });
    },
    // Report the current document hidden, so the poll's next cadence read is
    // at least 30 s away, then let every started registration read settle.
    async quiesce() {
      await page.evaluate(() => {
        Object.defineProperty(document, "hidden", {
          configurable: true,
          get: () => true,
        });
        document.dispatchEvent(new Event("visibilitychange"));
      });
      visibility.quiesce();
      await expect
        .poll(() => reads.size, {
          message: "registration reads settle while the document is hidden",
        })
        .toBe(0);
    },
    // Restore the browser's own visibility and request one fresh refresh.
    async reveal() {
      visibility.reveal();
      await page.evaluate(() => {
        if (!Object.hasOwn(document, "hidden"))
          throw Error("Expected a quiesced document.");
        Reflect.deleteProperty(document, "hidden");
        if (document.hidden) throw Error("Expected visible document.");
        document.dispatchEvent(new Event("visibilitychange"));
      });
    },
    /**
     * Report every document loaded until disposal hidden from its start: it
     * still sends its bootstrap GET, and schedules no cadence read for 30 s
     * (ADR-067).
     */
    async hideNewDocuments() {
      const script = await page.addInitScript(() => {
        Object.defineProperty(document, "hidden", {
          configurable: true,
          get: () => true,
        });
      });
      visibility.hideNewDocuments(true);
      return {
        dispose: async () => {
          visibility.hideNewDocuments(false);
          await script.dispose();
        },
      };
    },
  };
}

export type RegistrationReads = ReturnType<typeof trackRegistrationReads>;

// Arm before native reload so even an immediate bootstrap fetch is visible.
// Classify the request at its start: the outgoing document can still poll and
// finish a response while the main-frame navigation is pending.
// Precondition (ADR-067): the outgoing document has no registration read in
// flight or due. Under context routing Playwright can report an outgoing read
// that starts just before the commit after framenavigated; quiesce it first.
// Chromium's per-document loader ID then binds the selected read to the
// reloaded document, joined by request ID (ADR-068, ADR-100 §4).
export async function withReloadedRegistration<T>(
  page: Page,
  endpoint: string,
  reload: () => Promise<T>,
) {
  const main = page.mainFrame();
  const cdp = await openPageSession(page);
  let commits = 0;
  const navigated = (frame: Frame) => {
    if (frame === main) commits++;
  };
  const observed: Request[] = [];
  const read = isRegistrationRead(page, endpoint);
  const started = (request: Request) => {
    if (read(request)) observed.push(request);
  };
  const waiting = new AbortController();
  try {
    const records = recordFrameRequests(cdp);
    await cdp.session.send("Network.enable");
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
    await cdp.drain();
    // The selected read is the only one with its status in both views, so the
    // DevTools record bound to the reloaded document is the same exchange.
    const peers = observed.filter(
      (r) => r.existingResponse()?.status() === registration.status(),
    );
    if (peers.length !== 1 || peers[0] !== request)
      throw Error(
        "The selected registration read is not the reloaded document's own.",
      );
    bindReloadedRead(
      records,
      endpoint,
      registration.status(),
      await cdp.loaderId(),
    );
    return { navigation, registration };
  } finally {
    waiting.abort();
    page.off("framenavigated", navigated);
    page.off("request", started);
    await cdp.detach().catch(() => undefined);
  }
}
