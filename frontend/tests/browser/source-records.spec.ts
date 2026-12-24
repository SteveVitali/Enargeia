import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The mounted `/workbench/knowledge` source-record drawer (ARCH-C09
// e201_native_handle_read), driven by the signed-in owner against the browser
// server's native handle owner over a throwaway PostgreSQL row-security
// installation where the D201 native trace's two V2 handles were registered
// through the library (fixture witness and use gate). Engineered evidence only,
// never runtime, source or human evidence. Each step's direct HTTP read with
// the same session shows the drawer and the API use one handler.
test.describe.configure({ timeout: 240_000 });
test.use({ actionTimeout: 15_000 });

const PERMIT = "source-record-permit-0007";
const panel = (page: Page) =>
  page.getByRole("region", { name: "Source records" });

async function direct(page: Page, origin: string, path: string) {
  const token = await page
    .locator('meta[name="csrf-token"]')
    .getAttribute("content");
  return page.context().request.get(origin + path, {
    headers: { Origin: origin, "X-CSRF-Token": token! },
  });
}

async function axeViolations(page: Page) {
  await page.evaluate(axe.source);
  return page.evaluate(async () =>
    (
      await window.axe.run(document, {
        runOnly: {
          type: "tag",
          values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"],
        },
      })
    ).violations.map((v) => v.id),
  );
}

// Reach the identifier field by keyboard and type the record's identifier.
async function lookUp(page: Page, identifier: string) {
  const field = panel(page).getByLabel("Identifier", { exact: true });
  await field.focus();
  await page.keyboard.type(identifier);
}

test("without the native handle owner the drawer is blocked and the read refused", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/knowledge");
  await expect(panel(page)).toContainText(
    "the native handle owner is not connected",
  );
  const refused = await direct(
    page,
    server.origin,
    "/v1/engine/source-records/" + PERMIT,
  );
  expect(refused.status()).toBe(503);
  expect(refused.headers()["content-type"]).toBe(commandWire.problem);
});

test("first use: an unregistered identifier is absent, a registered handle reads as native identity only", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_native_handles",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  expect(seeded.handles).toEqual([PERMIT, "source-record-licence-L001"]);
  await page.goto(server.origin + "/workbench/knowledge");
  const view = panel(page);
  await expect(view).not.toContainText("Command");
  expect(await axeViolations(page)).toEqual([]);

  await lookUp(page, "no-such-record");
  await expect(view).toContainText("unavailable");
  const absent = await direct(
    page,
    server.origin,
    "/v1/engine/source-records/no-such-record",
  );
  expect(absent.status()).toBe(404);

  await view.getByLabel("Identifier", { exact: true }).fill("");
  await lookUp(page, PERMIT);
  const record = view.getByRole("region", { name: "Selected record" });
  await expect(record).toContainText("registered (available)");
  await expect(record).toContainText('"native_identity_only"');
  await expect(record).toContainText('{"scope_id":"A","sequence":1}');
  const read = await (
    await direct(page, server.origin, "/v1/engine/source-records/" + PERMIT)
  ).json();
  expect(read.document.created_commit).toEqual({ scope_id: "A", sequence: 1 });
  expect(read.state.links).toEqual([
    { rel: "registration", operation_id: "arch_c03_2", resource_id: "G1" },
  ]);
  expect(await axeViolations(page)).toEqual([]);
});

test("a revoked read permission refuses the drawer and the API alike", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await server.command({
    op: "connect_native_handles",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/knowledge");
  await server.command({
    op: "revoke_catalog",
    permission: "engine.knowledge.read",
  });
  await lookUp(page, PERMIT);
  const view = panel(page);
  await expect(view).not.toContainText("registered (available)");
  await expect(
    view.getByRole("region", { name: "Selected record" }),
  ).toHaveCount(0);
  const refused = await direct(
    page,
    server.origin,
    "/v1/engine/source-records/" + PERMIT,
  );
  expect(refused.status()).toBe(403);
});
