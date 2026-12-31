import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The assertion reconciliation view of `/workbench/knowledge` (RES-C08), driven
// by keyboard by the signed-in owner against the browser server's reconciliation
// owner: the real reader and judgement over two assertions kept in memory, which
// state two values of one question. Engineered evidence only, never runtime,
// source or human evidence.
const RECONCILIATIONS = "/v1/engine/assertion-reconciliations";
const TITLE = "Assertion reconciliation";

const panel = (page: Page) =>
  page.getByRole("region", { name: TITLE, exact: true });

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

async function press(page: Page, name: string) {
  await panel(page).getByRole("button", { name, exact: true }).focus();
  await page.keyboard.press("Enter");
}

test("without the owner the view is blocked", async ({ owner, server }) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/knowledge");
  await expect(panel(page)).toContainText(
    "the reconciliation owner is not connected",
  );
  for (const path of [
    RECONCILIATIONS,
    `${RECONCILIATIONS}/x`,
    `${RECONCILIATIONS}/x/history`,
    "/v1/engine/assertions/x/reconciliation",
  ]) {
    const refused = await direct(page, server.origin, path);
    expect(refused.status(), path).toBe(503);
    expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  }
});

test("a listed conflict is opened by an assertion, then by itself with its history", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const { question } = await server.command({
    op: "connect_reconciliation",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/knowledge");
  const view = panel(page);
  await expect(view).toContainText("values_differ: only one value can hold");
  expect(await axeViolations(page)).toEqual([]);

  await press(page, "Open by final");
  const record = view.getByRole("region", { name: "Selected record" });
  await expect(record).toContainText("conflict (available)");
  await expect(record).toContainText('"id":"issued"');
  // the same words are under every answer, whatever it holds
  await expect(view.getByRole("list", { name: "Omissions" })).toContainText(
    "only what this reader may be told",
  );
  await expect(view.getByLabel("Identifier", { exact: true })).toHaveValue(
    "final",
  );
  await press(page, `Open ${question} with its history`);
  await expect(view.getByLabel("Identifier", { exact: true })).toHaveValue(
    question,
  );
  await expect(record).toContainText("conflict (available)");
  await expect(view).toContainText("support attached");
  await expect(view).toContainText("the canonical transaction");
  expect(await axeViolations(page)).toEqual([]);
  // The view offers no command, and says nothing of what it shows elsewhere.
  await expect(view.getByRole("group", { name: "Command" })).toHaveCount(0);
  expect(page.url()).toBe(server.origin + "/workbench/knowledge");
  expect(await page.title()).not.toContain(question);
});

test("a withheld side leaves an answer that says it is not whole and not what is missing", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await server.command({
    op: "connect_reconciliation",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await server.command({
    op: "judge_assertion_use",
    assertion: "final",
    answer: "denied",
  });
  await page.goto(server.origin + "/workbench/knowledge");
  const view = panel(page);
  await press(page, "Open by issued");
  const record = view.getByRole("region", { name: "Selected record" });
  await expect(record).toContainText("unavailable (partial)");
  await expect(view.getByRole("list", { name: "Omissions" })).toContainText(
    "evidence unavailable",
  );
  await expect(view).not.toContainText('"final"');
  expect(await axeViolations(page)).toEqual([]);

  await server.command({
    op: "judge_assertion_use",
    assertion: "issued",
    answer: "unknown",
  });
  await page.reload();
  await expect(view).toContainText("current use unknown");
  await expect(
    view.getByRole("button", { name: "Open by issued" }),
  ).toHaveCount(0);
});

test("a filter finds by subject, and one that finds nothing says so", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await server.command({
    op: "connect_reconciliation",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/knowledge");
  const view = panel(page);
  const find = view.getByLabel("Find by the identifier of a subject");
  await find.fill("source-record-permit-0007");
  await page.keyboard.press("Enter");
  await expect(view).toContainText("only what was found for");
  await expect(
    view.getByRole("button", { name: "Open by final" }),
  ).toBeVisible();
  await find.fill("never-was");
  await page.keyboard.press("Enter");
  await expect(view).toContainText("No records");
});
