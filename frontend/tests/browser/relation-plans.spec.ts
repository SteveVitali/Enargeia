import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The relation plan view of `/workbench/knowledge` (RES-C07), driven by keyboard
// by the signed-in owner against the browser server's owner: the real planner
// over facts that a fixture states, with nobody connected who could apply a
// plan. Engineered evidence only, never runtime, source or human evidence.
const PLANS = "/v1/engine/relation-plans";

type Server = Parameters<Parameters<typeof test>[2]>[0]["server"];
type Owner = Parameters<Parameters<typeof test>[2]>[0]["owner"];

const panel = (page: Page) =>
  page.getByRole("region", { name: "Relation plans", exact: true });
const record = (page: Page) =>
  panel(page).getByRole("region", { name: "Selected record" });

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
  const plans = await server.command({
    op: "connect_relations",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await owner.page.goto(server.origin + "/workbench/knowledge");
  return plans;
}

test("without the owner the view is blocked", async ({ owner, server }) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/knowledge");
  await expect(panel(page)).toContainText(
    "the relation planner is not connected",
  );
  const token = await page
    .locator('meta[name="csrf-token"]')
    .getAttribute("content");
  const refused = await page.context().request.get(server.origin + PLANS, {
    headers: { Origin: server.origin, "X-CSRF-Token": token! },
  });
  expect(refused.status()).toBe(503);
  expect(refused.headers()["content-type"]).toBe(commandWire.problem);
});

test("a supported plan and an abstained one say what was decided and why", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const { supported, abstained } = await opened(server, owner);
  await expect(panel(page)).toContainText(
    "it never says that two subjects are the same",
  );
  await press(page, `Open by ${supported}`);
  await expect(record(page)).toContainText("supported (available)");
  await expect(record(page)).toContainText("key_equality");
  await expect(panel(page)).toContainText("apply not connected");
  expect(await axeViolations(page)).toEqual([]);

  await press(page, `Open by ${abstained}`);
  await expect(record(page)).toContainText("abstained (available)");
  await expect(panel(page)).toContainText("plan abstained");
  expect(await axeViolations(page)).toEqual([]);
});

test("each state says what it is, and no plan that can only be refused is offered", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const plans = await opened(server, owner);
  for (const [id, state, apply] of [
    [plans.candidate, "candidate", "plan candidate"],
    [plans.contradicted, "contradicted", "plan contradicted"],
    [plans.unknown, "outcome_unknown", "apply not connected"],
    [plans.applied, "applied", "plan applied"],
  ] as const) {
    await press(page, `Open by ${id}`);
    await expect(record(page)).toContainText(`${state} (available)`);
    await expect(
      panel(page).getByRole("button", {
        name: `res_c07_5 (${apply})`,
        exact: true,
      }),
    ).toBeDisabled();
    expect(await axeViolations(page)).toEqual([]);
  }
});

test("an open plan reflows at 320 px and at 200% text", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const { supported } = await opened(server, owner);
  await press(page, `Open by ${supported}`);
  await expect(record(page)).toContainText("supported (available)");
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
  await expect(record(page)).toContainText("key_equality");
  expect(await axeViolations(page)).toEqual([]);
});

test("a later plan about the same question takes the place of the open one", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const { supported } = await opened(server, owner);
  const view = panel(page);
  await press(page, `Open by ${supported}`);
  await expect(record(page)).toContainText("supported (available)");
  await press(page, "res_c07_4");
  await view
    .getByRole("textbox", { name: "Reason", exact: true })
    .fill("Is it still so?");
  await view.getByLabel("Budget root").fill("fixture-root");
  await press(page, "Review the command");
  await expect(
    view.getByRole("region", { name: "Review the command" }),
  ).toContainText("admit-");
  await press(page, "Send exactly this command");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toContainText("relation plan recorded as supported");
  await press(page, `Open by ${supported}`);
  await expect(record(page)).toContainText("superseded (available)");
  await expect(panel(page)).toContainText("plan superseded");
  expect(await axeViolations(page)).toEqual([]);
  expect(page.url()).toBe(server.origin + "/workbench/knowledge");
});
