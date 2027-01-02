import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The repair view of `/workbench/knowledge` (RES-C09 and RES-C14), driven by
// keyboard by the signed-in owner against the browser server's owner over repairs in
// memory: nothing is really withheld, deleted or restored here. Engineered evidence
// only, never runtime, source or human evidence.
const RUNS = "/v1/engine/repair-runs";
const BARRIER = {
  schema_uri: "urn:enargeia:schema:F6:1.0.0",
  kind: "ServingBarrier",
  id: "barrier-1",
  version: "1",
  digest: "b".repeat(64),
};
const P03 = "Open obligation P03: disposition-P03";

type Server = Parameters<Parameters<typeof test>[2]>[0]["server"];
type Owner = Parameters<Parameters<typeof test>[2]>[0]["owner"];
type Json = Record<string, unknown>;

const panel = (page: Page) =>
  page.getByRole("region", { name: "Repairs", exact: true });
const record = (page: Page) =>
  panel(page).getByRole("region", { name: "Selected record" });
const input = (page: Page) =>
  panel(page).getByLabel("Input (closed E201 document)");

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

async function press(page: Page, name: string) {
  await panel(page).getByRole("button", { name, exact: true }).focus();
  await page.keyboard.press("Enter");
}

async function opened(server: Server, owner: Owner) {
  const { principal } = await server.command({
    op: "connect_repairs",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await owner.page.goto(server.origin + "/workbench/knowledge");
  await press(owner.page, "repair-1");
  return principal;
}

// The form of `operation` for the record that is open, with what only the operator
// can say, reviewed and sent once.
async function send(page: Page, operation: string, said: Json) {
  await press(page, operation);
  const given = JSON.parse(await input(page).inputValue()) as Json;
  await input(page).fill(JSON.stringify({ ...given, ...said }));
  await panel(page)
    .getByRole("textbox", { name: "Reason", exact: true })
    .fill("Isolated synthetic repair");
  await panel(page).getByLabel("Budget root").fill("fixture-root");
  await press(page, "Review the command");
  await expect(
    panel(page).getByRole("region", { name: "Review the command" }),
  ).toContainText("admit-");
  await press(page, "Send exactly this command");
  return panel(page).getByRole("region", { name: "Command receipt" });
}

test("without the owner the view is blocked", async ({ owner, server }) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/knowledge");
  await expect(panel(page)).toContainText("the repair owner is not connected");
  const token = await page
    .locator('meta[name="csrf-token"]')
    .getAttribute("content");
  const refused = await page.context().request.get(server.origin + RUNS, {
    headers: { Origin: server.origin, "X-CSRF-Token": token! },
  });
  expect(refused.status()).toBe(503);
  expect(refused.headers()["content-type"]).toBe(commandWire.problem);
});

test("a repair that was only asked for is taken up, and its history has both steps", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner);
  const shown = record(page);
  await expect(shown).toContainText("requested (available)");
  await expect(shown).toContainText("still owed: 12 of 12");
  // no transition of a repair is a pause
  await expect(
    shown.getByRole("button", {
      name: "res_c09_5 (g4 transition unapproved)",
    }),
  ).toBeDisabled();
  const receipt = await send(page, "res_c09_6", { basis_refs: [BARRIER] });
  await expect(receipt).toContainText("succeeded");
  await expect(shown).toContainText("contained (available)");
  await panel(page).getByLabel("Part").selectOption("history");
  const steps = panel(page).getByRole("region", { name: "Listed records" });
  await expect(steps).toContainText('"requested"');
  await expect(steps).toContainText('"contained"');
  expect(await axeViolations(page)).toEqual([]);
});

test("an obligation is opened from its run and given to somebody", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const principal = await opened(server, owner);
  await press(page, P03);
  const shown = record(page);
  await expect(shown).toContainText("pending (available)");
  const receipt = await send(page, "res_c14_5", {
    owner_id: principal,
    next_due_at: "2099-01-01T00:00:00Z",
  });
  await expect(receipt).toContainText("succeeded");
  await expect(shown).toContainText("its owner is you");
  // what the records keep of a person is not who the person is
  await expect(shown).not.toContainText(principal);
  await press(page, "Open repair-1 with its history");
  await expect(shown).toContainText("still owed: 12 of 12");
  expect(await axeViolations(page)).toEqual([]);
});

test("an obligation is found in the list of all repairs and opened from it", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner);
  await panel(page).getByLabel("Collection").selectOption("repair-obligations");
  const list = panel(page).getByRole("listitem").filter({ hasText: '"P03"' });
  await expect(list).toHaveCount(1);
  await list.getByRole("button", { name: /^Open by / }).focus();
  await page.keyboard.press("Enter");
  const shown = record(page);
  await expect(shown).toContainText("pending (available)");
  await expect(shown).toContainText("disposition-P03");
  expect(await axeViolations(page)).toEqual([]);
});

test("an open repair reflows at 320 px and at 200% text", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner);
  await expect(record(page)).toContainText("requested (available)");
  const fits = () =>
    page.evaluate(
      () =>
        document.documentElement.scrollWidth <=
        document.documentElement.clientWidth,
    );
  await page.setViewportSize({ width: 320, height: 800 });
  expect(await fits()).toBe(true);
  await page.setViewportSize({ width: 720, height: 800 });
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
  });
  expect(await fits()).toBe(true);
  expect(await axeViolations(page)).toEqual([]);
});
