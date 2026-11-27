import { randomUUID } from "node:crypto";
import { enterPassword } from "./support/account-flows.ts";
import { expect, test } from "./support/fixtures.ts";
import { MODULES, ROUTES, modulePage } from "./support/routes.ts";

test("script-free navigation consumes the same server-held session", async ({
  browser,
  owner,
  server,
}) => {
  const passive = await browser.newContext({
    javaScriptEnabled: false,
    storageState: await owner.context.storageState(),
  });
  try {
    const fallback = await passive.newPage();
    for (const name of MODULES) {
      await fallback.goto(server.origin + modulePage(name));
      await expect(
        fallback
          .getByRole("navigation", { name: "Workbench modules" })
          .getByRole("link"),
      ).toHaveCount(6);
    }
  } finally {
    await passive.close();
  }
});

test("a script-free holder can submit an ordinary single-line signup password", async ({
  browser,
  server,
}) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  try {
    const page = await context.newPage();
    await page.goto(server.origin + ROUTES.signup);
    await page.getByLabel("Email").fill(randomUUID() + "@example.invalid");
    await enterPassword(page, "Password", randomUUID());
    await expect(page.locator("#password-help")).toContainText(
      "single-line entry",
    );
    await page.getByRole("button", { name: "Create your account" }).click();
    await expect(page.getByRole("status")).toHaveAttribute(
      "data-state",
      "accepted",
    );
  } finally {
    await context.close();
  }
});
