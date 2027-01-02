import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The artifact lineage view of `/workbench/knowledge` (RES-C10), driven by
// keyboard by the signed-in owner against the browser server's lineage owner:
// the real reader and graph over assertions kept in memory, `last` resting on
// `middle` and that on `base`. Engineered evidence only, never runtime, source
// or human evidence.
const ARTIFACTS = "/v1/engine/artifacts";

type Server = Parameters<Parameters<typeof test>[2]>[0]["server"];
type Owner = Parameters<Parameters<typeof test>[2]>[0]["owner"];

const panel = (page: Page) =>
  page.getByRole("region", { name: "Artifact lineage", exact: true });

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

async function opened(server: Server, owner: Owner, empty = false) {
  const ids = await server.command({
    op: "connect_lineage",
    mailbox: owner.mailbox,
    password: owner.password,
    empty,
  });
  await owner.page.goto(server.origin + "/workbench/knowledge");
  return ids;
}

/** Ask the question the form was filled with, by keyboard. */
async function ask(page: Page, operation: string) {
  const view = panel(page);
  await press(page, operation);
  await view.getByLabel("Reason").fill("What does this change reach?");
  await view.getByLabel("Budget root").fill("fixture-root");
  await press(page, "Review the command");
  await expect(
    view.getByRole("region", { name: "Review the command" }),
  ).toContainText("admit-");
  await press(page, "Send exactly this command");
}

test("without the owner the view is blocked", async ({ owner, server }) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/knowledge");
  await expect(panel(page)).toContainText("the lineage owner is not connected");
  for (const path of [ARTIFACTS, `${ARTIFACTS}/x`, `${ARTIFACTS}/x/history`]) {
    const refused = await direct(page, server.origin, path);
    expect(refused.status(), path).toBe(503);
    expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  }
});

test("on first use the collection says that it holds nothing", async ({
  owner,
  server,
}) => {
  await opened(server, owner, true);
  const view = panel(owner.page);
  await expect(view).toContainText("No records");
  await expect(
    view.getByRole("button", { name: "Review the command" }),
  ).toBeDisabled();
  expect(await axeViolations(owner.page)).toEqual([]);
});

test("an artifact is opened, and its impact is asked for once and answered", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const { base } = await opened(server, owner);
  const view = panel(page);
  await press(page, `Open by ${base}`);
  await expect(
    view.getByRole("region", { name: "Selected record" }),
  ).toContainText("accepted (partial)");
  await expect(view).toContainText("assertion accepted");
  expect(await axeViolations(page)).toEqual([]);

  await ask(page, "res_c10_4");
  const receipt = view.getByRole("region", { name: "Command receipt" });
  await expect(receipt).toContainText("partial");
  const named = await receipt.textContent();
  expect(named).toContain("middle");
  expect(named).toContain("last");
  expect(await axeViolations(page)).toEqual([]);
  expect(page.url()).toBe(server.origin + "/workbench/knowledge");
});

test("a withdrawn artifact is neither asked about nor listed", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const { middle } = await opened(server, owner);
  const view = panel(page);
  await press(page, `Open by ${middle}`);
  await expect(view).toContainText("accepted (partial)");
  await server.command({
    op: "judge_assertion_use",
    assertion: "middle",
    answer: "denied",
  });
  await press(page, "res_c10_5");
  await view.getByLabel("Reason").fill("What does it rest on?");
  await view.getByLabel("Budget root").fill("fixture-root");
  await press(page, "Review the command");
  await expect(view.getByRole("alert").first()).toBeVisible();
  await page.reload();
  await expect(
    view.getByRole("button", { name: `Open by ${middle}` }),
  ).toHaveCount(0);
  await expect(view).not.toContainText('"middle"');
});

test("a lost answer is an unknown outcome that is looked up, never sent again", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const { base } = await opened(server, owner);
  const view = panel(page);
  await press(page, `Open by ${base}`);
  await server.command({ op: "lose_lineage_answer" });
  await ask(page, "res_c10_4");
  await expect(
    view.getByRole("region", { name: "Outcome unknown" }),
  ).toBeVisible();
  expect(await axeViolations(page)).toEqual([]);
});
