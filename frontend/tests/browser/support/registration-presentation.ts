import { expect, type Page } from "@playwright/test";
import type { RegistrationReads } from "./registration-quiescence.ts";
import { withReloadedRegistration } from "./reload-registration.ts";
import { withResponseBody } from "./response-body.ts";

// Each step observes exactly the reloaded document's bootstrap GET (ADR-064).
// No other registration read may start meanwhile (ADR-067). The document open
// before this check is quiesced. Every document loaded during it reports
// hidden, so its poll schedules no cadence read for 30 s after its bootstrap.
export async function checkRegistrationPresentation(
  page: Page,
  endpoint: string,
  reads: RegistrationReads,
) {
  const quiet = await page.addInitScript(() => {
    Object.defineProperty(document, "hidden", {
      configurable: true,
      get: () => true,
    });
  });
  try {
    await presentRegistration(page, endpoint, reads);
  } finally {
    await quiet.dispose();
  }
}

async function presentRegistration(
  page: Page,
  endpoint: string,
  reads: RegistrationReads,
) {
  const banner = page.getByRole("status");
  const refresh = async () => {
    const { registration } = await withReloadedRegistration(
      page,
      endpoint,
      () => page.reload(),
    );
    await expect(banner).toBeVisible();
    await expect(banner).not.toHaveText("Checking current access…");
    return registration;
  };

  await reads.quiesce();
  const empty = await withResponseBody(page, endpoint, "fetch", refresh);
  expect(empty.response.status()).toBe(200);
  expect(JSON.parse(empty.bytes.toString("utf8")).items).toEqual([]);
  expect(await banner.innerText()).toBe("Current registration checked.");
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
  const denied = await withResponseBody(page, endpoint, "fetch", refresh);
  expect(denied.response.status()).toBe(403);
  expect(JSON.parse(denied.bytes.toString("utf8"))).toEqual({
    code: "origin_rejected",
  });
  const unverified =
    "Current registration is unknown. The response could not be verified.";
  expect(await banner.innerText()).toBe(unverified);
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
    [403, "text/plain", "forbidden", unverified],
    [403, "application/json", '{"code":"unrecognized"}', unverified],
    [200, "application/json", "{}", unverified],
    [200, "application/json", Buffer.from([34, 255, 34]), unverified],
    [
      503,
      "application/problem+json",
      JSON.stringify({ ...dependency, code: "current_authority_unknown" }),
      "Current authority could not be verified: the current-control service is not connected.",
    ],
    [
      503,
      "application/problem+json",
      JSON.stringify(dependency),
      "A required registration service is unavailable.",
    ],
    [
      503,
      "application/problem+json",
      JSON.stringify({ ...dependency, extra: true }),
      unverified,
    ],
  ] as const) {
    await reads.quiesce();
    await page.route(endpoint, (route) =>
      route.fulfill({ status, contentType, body }),
    );
    const response = await refresh();
    expect(response.status()).toBe(status);
    expect(
      await banner.innerText(),
      `registration ${status} ${contentType}`,
    ).toBe(message);
    expect(await page.locator("time").count()).toBe(0);
    await expect(panel.getByRole("listitem")).toHaveCount(0);
    await page.unroute(endpoint);
  }
}
