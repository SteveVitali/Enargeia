import type { Request, Route } from "@playwright/test";
import { openPageSession, recordFrameRequests } from "./support/cdp.ts";
import { expect, test, type Owner } from "./support/fixtures.ts";
import { withReloadedRegistration } from "./support/registration.ts";
import { withStreamedBody } from "./support/response-body/streamed.ts";

const CHECKED = "Current registration checked.";

async function restore(owner: Owner) {
  await owner.enable();
  await owner.page.reload();
  await expect(owner.page.getByRole("status")).toHaveText(CHECKED);
}

test("a held read does not publish across a visibility refresh", async ({
  owner,
}) => {
  const { page, endpoint, permitted, reads } = owner;
  const search = page.getByRole("searchbox", {
    name: "Search permitted operations",
  });
  // Hold one transport completion across a visibility notification. Only the
  // later physical fetch can publish the resumed observation.
  let started!: () => void, release!: () => void;
  const firstStarted = new Promise<void>((ok) => {
    started = ok;
  });
  const held = new Promise<void>((ok) => {
    release = ok;
  });
  let requests = 0;
  // A cadence read must not take the held or resumed reply (ADR-065).
  // The held read stops the cadence until the second refresh replaces it.
  await reads.quiesce();
  await page.route(endpoint, async (request) => {
    requests++;
    if (requests === 1) {
      started();
      await held;
      await request.abort().catch(() => undefined);
    } else {
      await request.fulfill({
        json: { ...permitted, policy_epoch: "resumed" },
      });
    }
  });
  try {
    await reads.reveal();
    await firstStarted;
    await search.fill("selection before visibility refresh");
    await page.evaluate(() =>
      document.dispatchEvent(new Event("visibilitychange")),
    );
    await expect.poll(() => requests).toBeGreaterThanOrEqual(2);
    await expect(page.getByRole("status")).toHaveText(CHECKED);
    await expect(search).toHaveValue("");
  } finally {
    release();
    await page.unroute(endpoint);
  }
});

test("a visible refresh after refusal headers waits for the refusal body", async ({
  owner,
  server,
}) => {
  const { page, endpoint, operation, reads } = owner;
  const search = page.getByRole("searchbox", {
    name: "Search permitted operations",
  });
  // A visible refresh can occur after refusal headers, before the body settles.
  const registrations: Request[] = [];
  const countRegistration = (request: Request) => {
    if (request.url() === endpoint) registrations.push(request);
  };
  // A cadence read must not take the stalled refusal before the refresh
  // below retires it (ADR-067). The first refresh is the reveal.
  await reads.quiesce();
  page.on("request", countRegistration);
  await search.fill(operation.operation_id);
  const refused = page.waitForResponse(
    (response) => response.url() === endpoint && response.status() === 503,
  );
  await server.command({ op: "stall_refusal" });
  const refresh = () =>
    page.evaluate(() => {
      if (document.hidden) throw Error("Expected visible document.");
      document.dispatchEvent(new Event("visibilitychange"));
    });
  await reads.reveal();
  await expect(page.getByRole("status")).toHaveText("Checking current access…");
  await expect(page.locator("time")).toHaveCount(0);
  await expect(search).toHaveValue("");
  await expect(
    page.getByText(operation.operation_id, { exact: false }),
  ).toHaveCount(0);
  const witnessed = await page.evaluateHandle(() => {
    const event = { visible: false, status: "" };
    document.addEventListener(
      "visibilitychange",
      () => {
        event.visible = !document.hidden;
        event.status =
          document.querySelector('[role="status"]')?.textContent ?? "";
      },
      { once: true },
    );
    return event;
  });
  await refresh();
  expect(await witnessed.jsonValue()).toEqual({
    visible: true,
    status: "Checking current access…",
  });
  await witnessed.dispose();
  // The server has sent the genuine headers and can finish its body only
  // after this pipe command. A released or disconnected peer fails here.
  expect((await server.command({ op: "release_refusal" })).pending).toBe(true);
  await expect(page.getByRole("status")).not.toHaveText(
    "Checking current access…",
    { timeout: 12000 },
  );
  const refusalMessage = await page.getByRole("status").innerText();
  page.off("request", countRegistration);
  const unavailable = await owner.direct();
  expect(unavailable.status()).toBe(503);
  expect((await unavailable.json()).code).toBe("current_authority_unknown");
  const firstRefusal = registrations.indexOf((await refused).request());
  expect(firstRefusal).toBeGreaterThanOrEqual(0);
  const refusalRequests = registrations.length - firstRefusal;
  expect(refusalRequests).toBe(1);
  expect(refusalMessage).toBe(
    "Current authority could not be verified: the current-control service is not connected.",
  );
  expect((await server.command({ op: "peer_closed" })).closed).toBe(false);
  registrations.length = 0;
  page.on("request", countRegistration);
  try {
    await refresh();
    await refresh();
    // Let the browser complete a real subsequent request before counting.
    expect(
      await page.evaluate(async () => {
        const response = await fetch("/workbench/assets/workbench.css", {
          cache: "no-store",
        });
        return response.ok && (await response.text()).length > 0;
      }),
    ).toBe(true);
    await expect(page.getByRole("status")).toHaveText(refusalMessage);
    expect(registrations).toHaveLength(0);
  } finally {
    page.off("request", countRegistration);
  }
  await restore(owner);
});

test("pagehide during a refusal notification closes the stalled read", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  // Run the real Shell pagehide cleanup within the refusal notification.
  await page.evaluate(() => {
    const original = EventTarget.prototype.dispatchEvent;
    EventTarget.prototype.dispatchEvent = function (event) {
      if (this.constructor === EventTarget && event.type === "change") {
        EventTarget.prototype.dispatchEvent = original;
        window.dispatchEvent(new PageTransitionEvent("pagehide"));
      }
      return original.call(this, event);
    };
  });
  await server.command({ op: "stall_refusal" });
  await page.evaluate(() =>
    document.dispatchEvent(new Event("visibilitychange")),
  );
  await expect(page.getByRole("status")).toContainText("Sign in again");
  await expect
    .poll(async () => (await server.command({ op: "peer_closed" })).closed)
    .toBe(true);
  await restore(owner);
});

// Retried once, and only this test (F-047, operator decision B74): on a hosted runner the awaited
// end of the outgoing document's refusal is now and then not seen, and the test then waits out its
// limit. Playwright reports such a pass as flaky. A wrong answer fails both times.
test.describe(() => {
  test.describe.configure({ retries: 1 });

  // Hold the native navigation until the outgoing, legitimately signed-in
  // document has finished a real registration poll. Only the incoming response
  // is replaced. Both editions render the same unverified state in the Shell.
  test("a previous document's refusal is not the reloaded document's response", async ({
    owner,
    server,
  }) => {
    const { page, endpoint, reads } = owner;
    await server.command({ op: "hide_capabilities" });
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
          // Every document of this test reports hidden (ADR-067), so this
          // document's only read during the navigation is this refresh.
          Reflect.deleteProperty(document, "hidden");
          document.dispatchEvent(new Event("visibilitychange"));
        });
    }, wakeURL);

    // Chromium's loader IDs independently identify the actual documents; each
    // request's own record names its document (ADR-100 §4).
    const cdp = await openPageSession(page);
    const records = recordFrameRequests(cdp);
    await cdp.session.send("Network.enable");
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
        // This request still uses the forwarded middleware route below.
        // Capture its terminal before allowing the new page.
        await finished;
        await page.route(
          endpoint,
          (r) => r.fulfill({ status: 200, json: {} }),
          {
            times: 1,
          },
        );
      }
      await route.continue();
    };
    await page.route(shell, slowReload, { times: 2 });
    const hidden = await reads.hideNewDocuments();
    const refresh = async () => {
      const { registration } = await withReloadedRegistration(
        page,
        endpoint,
        () => page.reload(),
      );
      const banner = page.getByRole("status");
      await expect(banner).toBeVisible();
      await expect(banner).not.toHaveText("Checking current access…");
      return registration;
    };
    try {
      // The first navigation loads the document that sends the wake fetch.
      await reads.quiesce();
      const empty = await withStreamedBody(
        page,
        endpoint,
        refresh,
        "single-json-value",
      );
      expect(empty.response.status()).toBe(200);
      expect(JSON.parse(empty.bytes.toString("utf8")).items).toEqual([]);
      expect(await page.getByRole("status").innerText()).toBe(CHECKED);
      await expect(page.locator("time")).toBeVisible();
      expect(
        await page
          .getByRole("heading", { name: "Scoped operations" })
          .locator("..")
          .innerText(),
      ).toContain("No operations are available in this registration.");
      // The second is held until that document's refusal has finished.
      await reads.quiesce();
      await page.route(endpoint, async (route) => {
        const refused = await route.fetch({
          headers: { ...route.request().headers(), Origin: "null" },
        });
        await route.fulfill({ response: refused });
      });
      const outcome = await withStreamedBody(
        page,
        endpoint,
        refresh,
        "single-json-value",
      )
        .then((denied) => {
          expect(denied.response.status()).toBe(403);
          return "denied comparison accepted";
        })
        .catch((error: unknown) => error);
      await cdp.drain();
      const all = [...records];
      const wakeRead = all.find(([, r]) => r.url === wakeURL);
      expect(wakeRead).toBeDefined();
      const previous = wakeRead![1].loaderId;
      // The document the held navigation requested after the wake was sent.
      const current = all
        .slice(all.indexOf(wakeRead!) + 1)
        .find(([, r]) => r.type === "Document")?.[1].loaderId;
      expect(previous).toBeTruthy();
      expect(current).toBeTruthy();
      expect(current).not.toBe(previous);
      const read = (document: string, status: number) =>
        all.find(
          ([, r]) =>
            r.type === "Fetch" &&
            r.url === endpoint &&
            r.loaderId === document &&
            r.status === status,
        );
      const oldRefusal = read(previous, 403);
      const newResponse = read(current!, 200);
      expect(oldRefusal).toBeDefined();
      expect(newResponse).toBeDefined();
      expect(newResponse![0]).not.toBe(oldRefusal![0]);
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
      await hidden.dispose();
      await script.dispose();
      await page.unroute(shell, slowReload);
      await page.unroute(endpoint);
      await page.unroute(wakeURL);
      await page.evaluate((url) => sessionStorage.removeItem(url), wakeURL);
      await cdp.detach();
    }
    await restore(owner);
  });
});
