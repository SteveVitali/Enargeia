import { expect, test, type Page, type Route } from "@playwright/test";
import { checkRegistrationPresentation } from "./registration-presentation.ts";
import type { RegistrationReads } from "./registration-quiescence.ts";

// Hold the native navigation until the outgoing, legitimately signed-in
// document has finished a real registration poll. Only the incoming response
// is replaced. Both editions render the same unverified state in the Shell.
export async function checkPreviousDocumentRefusal(
  page: Page,
  endpoint: string,
  tracker: RegistrationReads,
) {
  const shell = page.url();
  const wakeURL = new URL("/wake-old-registration-fixture", shell).href;
  let wake!: (route: Route) => void;
  const pendingWake = new Promise<Route>((resolve) => {
    wake = resolve;
  });
  await page.route(wakeURL, (route) => wake(route), { times: 1 });
  const script = await page.addInitScript((url) => {
    if (sessionStorage.getItem(url)) return;
    sessionStorage.setItem(url, "started");
    void fetch(url)
      .then((r) => r.text())
      .then(() => {
        // The presentation check reports its documents hidden (ADR-067), so
        // this document's only read during the navigation is this refresh.
        Reflect.deleteProperty(document, "hidden");
        document.dispatchEvent(new Event("visibilitychange"));
      });
  }, wakeURL);

  // Chromium's loader IDs independently identify the actual documents.
  const network = await page.context().newCDPSession(page);
  const documents: string[] = [];
  const reads: { document: string; request: string; status: number }[] = [];
  network.on(
    "Network.responseReceived",
    ({ type, loaderId, requestId, response }) => {
      if (type === "Document" && response.url === shell)
        documents.push(loaderId);
      if (type === "Fetch" && response.url === endpoint)
        reads.push({
          document: loaderId,
          request: requestId,
          status: response.status,
        });
    },
  );
  await network.send("Network.enable");
  let navigations = 0;
  const slowReload = async (route: Route) => {
    if (++navigations === 2) {
      const finished = page.waitForEvent(
        "requestfinished",
        (request) =>
          request.url() === endpoint &&
          request.resourceType() === "fetch" &&
          request.existingResponse()?.status() === 403 &&
          request.frame() === page.mainFrame(),
      );
      await (await pendingWake).fulfill({ body: "wake" });
      // This request still uses checkRegistrationPresentation's forwarded
      // middleware route. Capture its terminal before allowing the new page.
      await finished;
      await page.route(endpoint, (r) => r.fulfill({ status: 200, json: {} }), {
        times: 1,
      });
    }
    await route.continue();
  };
  await page.route(shell, slowReload, { times: 2 });
  try {
    const outcome = await checkRegistrationPresentation(
      page,
      endpoint,
      tracker,
    ).then(
      () => "presentation accepted",
      (error: unknown) => error,
    );
    await network.send("Page.getFrameTree");
    const [previous, current] = documents;
    expect(previous).toBeTruthy();
    expect(current).toBeTruthy();
    expect(current).not.toBe(previous);
    const oldRefusal = reads.find(
      (r) => r.document === previous && r.status === 403,
    );
    const newResponse = reads.find(
      (r) => r.document === current && r.status === 200,
    );
    expect(oldRefusal).toBeDefined();
    expect(newResponse).toBeDefined();
    expect(newResponse!.request).not.toBe(oldRefusal!.request);
    await test.info().attach("registration-reload", {
      contentType: "application/json",
      body: JSON.stringify({ oldRefusal, newResponse }),
    });
    expect(
      outcome,
      "the denied comparison must inspect the reloaded document's response",
    ).toMatchObject({
      matcherResult: { name: "toBe", expected: 403, actual: 200 },
    });
    await expect(page.getByRole("status")).toHaveText(
      "Current registration is unknown. The response could not be verified.",
    );
    await expect(
      page
        .getByRole("heading", { name: "Scoped operations" })
        .locator("..")
        .getByText("Operation search requires current access."),
    ).toBeVisible();
  } finally {
    await script.dispose();
    await page.unroute(shell, slowReload);
    await page.unroute(endpoint);
    await page.unroute(wakeURL);
    await page.evaluate((url) => sessionStorage.removeItem(url), wakeURL);
    await network.detach();
  }
}
