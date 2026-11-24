import type { Frame, Page } from "@playwright/test";

// Arm before native reload so even an immediate bootstrap fetch is visible.
// Classify the request at its start: the outgoing document can still poll and
// finish a response while the main-frame navigation is pending.
export async function withReloadedRegistration<T>(
  page: Page,
  endpoint: string,
  reload: () => Promise<T>,
) {
  const main = page.mainFrame();
  let commits = 0;
  const navigated = (frame: Frame) => {
    if (frame === main) commits++;
  };
  const waiting = new AbortController();
  page.on("framenavigated", navigated);
  try {
    const [request, navigation] = await Promise.all([
      page.waitForRequest(
        (r) =>
          commits === 1 &&
          r.url() === endpoint &&
          r.method() === "GET" &&
          r.resourceType() === "fetch" &&
          r.frame() === main,
        { signal: waiting.signal },
      ),
      reload(),
    ]);
    const registration = await request.response();
    if (!registration || commits !== 1)
      throw Error(
        "Expected a registration response from the reloaded main document.",
      );
    return { navigation, registration };
  } finally {
    waiting.abort();
    page.off("framenavigated", navigated);
  }
}
