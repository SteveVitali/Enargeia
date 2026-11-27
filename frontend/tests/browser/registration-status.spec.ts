import { capabilityRead } from "../../src/wire.generated.ts";
import {
  JOURNEY_OWNERS,
  expect,
  test,
  type Owner,
} from "./support/fixtures.ts";
import { withReloadedRegistration } from "./support/registration.ts";
import { withPausedBody } from "./support/response-body/paused.ts";
import { withStreamedBody } from "./support/response-body/streamed.ts";

const CHECKED = "Current registration checked.";
const UNVERIFIED =
  "Current registration is unknown. The response could not be verified.";

/** Reload until the shell has rendered its reloaded document's registration. */
async function reloadRegistration({ page, endpoint }: Owner) {
  const { registration } = await withReloadedRegistration(page, endpoint, () =>
    page.reload(),
  );
  const banner = page.getByRole("status");
  await expect(banner).toBeVisible();
  await expect(banner).not.toHaveText("Checking current access…");
  return registration;
}

async function restore(owner: Owner) {
  await owner.enable();
  await owner.page.reload();
  await expect(owner.page.getByRole("status")).toHaveText(CHECKED);
}

// The former journey ran these checks for each of its four account journeys
// (ADR-101 §3).
for (const { journey, credential, start } of JOURNEY_OWNERS) {
  test.describe(journey, () => {
    test.use({ credential, startBrowser: start });

    test("the reloaded shell lists the operation its own registration read permits", async ({
      owner,
    }) => {
      const { page, endpoint, operation } = owner;
      // The reload must select the new document's GET (ADR-067).
      await owner.reads.quiesce();
      const { navigation: shell, registration } =
        await withReloadedRegistration(page, endpoint, () =>
          withPausedBody(page, page.url(), "navigation", () => page.reload()),
        );
      expect(registration.status()).toBe(200);
      await expect(page.getByRole("status")).toHaveText(CHECKED);
      await expect(
        page.getByRole("listitem").filter({
          hasText:
            operation.operation_id +
            " · Unavailable · " +
            operation.handler_owner,
        }),
      ).toBeVisible();
      expect(shell.response.headers()["cache-control"]).toContain("no-store");
      expect(shell.response.headers()["content-security-policy"]).not.toMatch(
        /unsafe-inline|unsafe-eval/,
      );
    });
  });
}

// Each step observes exactly the reloaded document's bootstrap GET (ADR-064).
// No other registration read may start meanwhile (ADR-067): the document open
// before each step is quiesced, and every document loaded during the test
// reports hidden, so its poll schedules no cadence read for 30 s.
test("registration presentation of empty, refused and malformed reads", async ({
  owner,
  server,
}) => {
  const { page, endpoint, reads } = owner;
  await server.command({ op: "hide_capabilities" });
  const hidden = await reads.hideNewDocuments();
  try {
    const banner = page.getByRole("status");
    await reads.quiesce();
    const empty = await withStreamedBody(
      page,
      endpoint,
      () => reloadRegistration(owner),
      "single-json-value",
    );
    expect(empty.response.status()).toBe(200);
    expect(JSON.parse(empty.bytes.toString("utf8")).items).toEqual([]);
    expect(await banner.innerText()).toBe(CHECKED);
    await expect(page.locator("time")).toBeVisible();
    const panel = page
      .getByRole("heading", { name: "Scoped operations" })
      .locator("..");
    expect(await panel.innerText()).toContain(
      "No operations are available in this registration.",
    );

    // Ask the actual middleware to reject this local GET before it reaches registration.
    await reads.quiesce();
    await page.route(endpoint, async (route) => {
      const refused = await route.fetch({
        headers: { ...route.request().headers(), Origin: "null" },
      });
      await route.fulfill({ response: refused });
    });
    const denied = await withStreamedBody(
      page,
      endpoint,
      () => reloadRegistration(owner),
      "single-json-value",
    );
    expect(denied.response.status()).toBe(403);
    expect(JSON.parse(denied.bytes.toString("utf8"))).toEqual({
      code: "origin_rejected",
    });
    expect(await banner.innerText()).toBe(UNVERIFIED);
    expect(await panel.innerText()).toContain(
      "Operation search requires current access.",
    );
    await page.unroute(endpoint);

    const dependency = {
      type: "urn:enargeia:engine:error",
      status: 503,
      code: "dependency_unavailable",
      detail: "fixture diagnostic",
      request_id: "req_fixture",
      operation_id: null,
      retryable: false,
      next_operation_ids: [],
      field_errors: [],
    };
    for (const [status, contentType, body, message] of [
      [403, "text/plain", "forbidden", UNVERIFIED],
      [403, "application/json", '{"code":"unrecognized"}', UNVERIFIED],
      [200, "application/json", "{}", UNVERIFIED],
      [200, "application/json", Buffer.from([34, 255, 34]), UNVERIFIED],
      [
        503,
        capabilityRead.problem,
        JSON.stringify({ ...dependency, code: "current_authority_unknown" }),
        "Current authority could not be verified: the current-control service is not connected.",
      ],
      [
        503,
        capabilityRead.problem,
        JSON.stringify(dependency),
        "A required registration service is unavailable.",
      ],
      [
        503,
        capabilityRead.problem,
        JSON.stringify({ ...dependency, extra: true }),
        UNVERIFIED,
      ],
    ] as const) {
      await reads.quiesce();
      await page.route(endpoint, (route) =>
        route.fulfill({ status, contentType, body }),
      );
      const response = await reloadRegistration(owner);
      expect(response.status()).toBe(status);
      expect(
        await banner.innerText(),
        `registration ${status} ${contentType}`,
      ).toBe(message);
      expect(await page.locator("time").count()).toBe(0);
      await expect(panel.getByRole("listitem")).toHaveCount(0);
      await page.unroute(endpoint);
    }
  } finally {
    await hidden.dispose();
  }
  await restore(owner);
});

test("a changed registration version or empty epoch is unknown until restored", async ({
  owner,
}) => {
  const { page, endpoint, permitted, operation } = owner;
  const search = page.getByRole("searchbox", {
    name: "Search permitted operations",
  });
  const pollNow = () =>
    page.evaluate(() => document.dispatchEvent(new Event("visibilitychange")));
  for (const change of [
    { version: "different-same-stage" },
    { policy_epoch: "" },
  ]) {
    await search.fill(operation.operation_id);
    const changed = { ...permitted, ...change };
    changed.items = permitted.items.map((row) => ({
      ...row,
      evidence: { ...row.evidence, version: changed.version },
    }));
    await page.route(endpoint, (request) => request.fulfill({ json: changed }));
    await pollNow();
    await expect(page.getByRole("status")).toContainText("unknown");
    await expect(
      page.getByText(operation.operation_id, { exact: false }),
    ).toHaveCount(0);
    await expect(page.locator("time")).toHaveCount(0);
    await expect(search).toHaveValue("");
    await page.unroute(endpoint);
    await pollNow();
    await expect(page.getByRole("status")).toHaveText(CHECKED);
  }
  await search.fill("previous epoch selection");
  await page.route(endpoint, (request) =>
    request.fulfill({
      json: { ...permitted, policy_epoch: "new-authorized-epoch" },
    }),
  );
  await pollNow();
  await expect(search).toHaveValue("");
  await expect(
    page.getByRole("listitem").filter({ hasText: operation.operation_id }),
  ).toBeVisible();
  await page.unroute(endpoint);
});

test("a no-referrer read and restricted registration are refused", async ({
  owner,
  server,
}) => {
  const { page, endpoint, operation, reads } = owner;
  // The reload must select the new document's GET (ADR-067).
  await reads.quiesce();
  const fallback = await page.addInitScript(() => {
    const send = window.fetch.bind(window);
    window.fetch = (input, init) =>
      send(input, { ...init, referrerPolicy: "no-referrer" });
  });
  const { registration: denied } = await withReloadedRegistration(
    page,
    endpoint,
    () => page.reload(),
  );
  expect(denied.status()).toBe(403);
  await expect(page.getByRole("status")).toContainText("same-origin referrer");
  await expect(page.locator("time")).toHaveCount(0);
  await expect(
    page.getByText(operation.operation_id, { exact: false }),
  ).toHaveCount(0);
  await fallback.dispose();
  await server.command({ op: "deny_registration" });
  const { registration: restricted } = await withReloadedRegistration(
    page,
    endpoint,
    () => page.reload(),
  );
  expect(restricted.status()).toBe(403);
  await expect(page.getByRole("status")).toHaveText(
    "Current access is restricted.",
  );
  await expect(page.getByRole("link", { name: "Sign in again" })).toHaveCount(
    0,
  );
  await restore(owner);
});

test("an expired registration is absent", async ({ owner, server }) => {
  const { page, endpoint, reads } = owner;
  await reads.quiesce();
  await server.command({ op: "expire_registration" });
  const before = reads.started;
  const result = await withStreamedBody(
    page,
    endpoint,
    async () => {
      const absent = page
        .waitForResponse((r) => r.url() === endpoint && r.status() === 404, {
          timeout: 15000,
        })
        .catch((cause: unknown) => {
          throw Error("No registration 404 followed the expiry refresh.", {
            cause,
          });
        });
      await reads.reveal();
      return absent;
    },
    "single-json-value",
  );
  expect(reads.started - before).toBe(1);
  expect(result.response.headers()["content-type"]).toBe(
    capabilityRead.problem,
  );
  expect(JSON.parse(result.bytes.toString("utf8")).code).toBe("absent");
  await expect(page.getByRole("status")).toHaveText(
    "Registration is inaccessible or absent.",
  );
  await expect(page.locator("time")).toHaveCount(0);
  await restore(owner);
});

test("a lost connection leaves the registration unknown", async ({ owner }) => {
  const { page, endpoint } = owner;
  await page.route(endpoint, (route) => route.abort("connectionfailed"));
  await page.evaluate(() =>
    document.dispatchEvent(new Event("visibilitychange")),
  );
  await expect(page.getByRole("status")).toHaveText(
    "Connection lost. Current registration is unknown.",
  );
  await page.unroute(endpoint);
  await page.reload();
  await expect(page.getByRole("status")).toHaveText(CHECKED);
});
