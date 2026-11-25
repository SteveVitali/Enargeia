import { expect, type Page, type Request } from "@playwright/test";

// A finite body capture needs one registration response per URL and status
// (ADR-063). A visible cadence read already in flight when a test dispatches a
// fresh visibility refresh is retired by the client, which cancels its body and
// starts the read it consumes (ADR-065). Install this tracker when the page is
// created, so every main-frame registration GET it might wait for is counted.
export function trackRegistrationReads(page: Page, endpoint: string) {
  const pending = new Set<Request>();
  let started = 0;
  const matches = (request: Request) =>
    request.url() === endpoint &&
    request.method() === "GET" &&
    request.resourceType() === "fetch" &&
    request.frame() === page.mainFrame();
  page.on("request", (request) => {
    if (matches(request)) {
      started++;
      pending.add(request);
    }
  });
  const settled = (request: Request) => pending.delete(request);
  page.on("requestfinished", settled);
  page.on("requestfailed", settled);
  // A replaced document's reads cannot report any more. The workbench makes no
  // same-document navigation, so every main-frame commit replaces the document.
  page.on("framenavigated", (frame) => {
    if (frame === page.mainFrame()) pending.clear();
  });
  return {
    get started() {
      return started;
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
      await expect
        .poll(() => pending.size, {
          message: "registration reads settle while the document is hidden",
        })
        .toBe(0);
    },
    // Restore the browser's own visibility and request one fresh refresh.
    async reveal() {
      await page.evaluate(() => {
        if (!Object.hasOwn(document, "hidden"))
          throw Error("Expected a quiesced document.");
        Reflect.deleteProperty(document, "hidden");
        if (document.hidden) throw Error("Expected visible document.");
        document.dispatchEvent(new Event("visibilitychange"));
      });
    },
  };
}

export type RegistrationReads = ReturnType<typeof trackRegistrationReads>;
