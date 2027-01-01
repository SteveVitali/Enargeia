import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The index view of `/workbench/operations` (ARCH-C10), driven by keyboard by the
// signed-in owner against the browser server's owner over records in memory: no
// index is built here. Engineered evidence only, never runtime, source or human
// evidence.
const INDEXES = "/v1/engine/indexes";

type Server = Parameters<Parameters<typeof test>[2]>[0]["server"];
type Owner = Parameters<Parameters<typeof test>[2]>[0]["owner"];

const panel = (page: Page) =>
  page.getByRole("region", { name: "Indexes", exact: true });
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
  await server.command({
    op: "connect_indexes",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await owner.page.goto(server.origin + "/workbench/operations");
}

async function send(page: Page, operation: string) {
  const view = panel(page);
  await press(page, operation);
  await view
    .getByRole("textbox", { name: "Reason", exact: true })
    .fill("Is it still right?");
  await view.getByLabel("Budget root").fill("fixture-root");
  await press(page, "Review the command");
  await expect(
    view.getByRole("region", { name: "Review the command" }),
  ).toContainText("admit-");
  await press(page, "Send exactly this command");
}

test("without the owner the view is blocked", async ({ owner, server }) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/operations");
  await expect(panel(page)).toContainText("the index owner is not connected");
  const token = await page
    .locator('meta[name="csrf-token"]')
    .getAttribute("content");
  const refused = await page.context().request.get(server.origin + INDEXES, {
    headers: { Origin: server.origin, "X-CSRF-Token": token! },
  });
  expect(refused.status()).toBe(503);
  expect(refused.headers()["content-type"]).toBe(commandWire.problem);
});

test("a rebuild is a job, and the index is valid only when it is done", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = panel(page);
  await opened(server, owner);
  await press(page, "key");
  await expect(record(page)).toContainText("stale (available)");
  await expect(record(page)).toContainText("never built");
  await expect(
    view.getByRole("button", {
      name: "arch_c10_5 (generation absent)",
      exact: true,
    }),
  ).toBeDisabled();
  await send(page, "arch_c10_4");
  const receipt = view.getByRole("region", { name: "Command receipt" });
  await expect(receipt).toContainText("index rebuild recorded");
  await expect(receipt).toContainText("waiting");
  await press(page, "lineage");
  await expect(record(page)).toContainText("staging (available)");

  await server.command({ op: "end_index_operation", code: "" });
  await press(page, "key");
  await expect(record(page)).toContainText("valid (available)");
  await expect(record(page)).toContainText(
    "a valid index is no published release",
  );
  await expect(view).toContainText("rebuild completed");
  expect(await axeViolations(page)).toEqual([]);

  await press(page, "Show the components of its generation");
  const listed = view.getByRole("region", { name: "Listed records" });
  await expect(listed).toContainText("canonical_manifest");
  await expect(listed).toContainText("nobody, for it is optional");
  expect(await axeViolations(page)).toEqual([]);
});

test("an index that nobody can build says why and is offered nothing", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner);
  await press(page, "vector");
  await expect(record(page)).toContainText("disabled (unavailable)");
  await expect(record(page)).toContainText("no embedding model is registered");
  for (const operation of ["arch_c10_4", "arch_c10_5"])
    await expect(
      panel(page).getByRole("button", {
        name: `${operation} (index disabled)`,
        exact: true,
      }),
    ).toBeDisabled();
  expect(await axeViolations(page)).toEqual([]);
});

test("a rebuild whose answer was lost is unknown, and its history shows it", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner);
  await press(page, "key");
  await server.command({ op: "lose_indexes_answer" });
  await send(page, "arch_c10_4");
  await expect(
    panel(page).getByRole("region", { name: "Outcome unknown" }),
  ).toBeVisible();
  await server.command({
    op: "end_index_operation",
    code: "projection_incomplete",
  });
  await press(page, "lineage");
  await expect(record(page)).toContainText("failed (available)");
  // Why it failed can tell of the accepted assertions: the job's reader is told.
  await expect(panel(page)).toContainText("rebuild failed: refused");
  await expect(panel(page)).not.toContainText(/projection.incomplete/);
  expect(await axeViolations(page)).toEqual([]);
});

test("an open index reflows at 320 px and at 200% text", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner);
  await press(page, "vector");
  await expect(record(page)).toContainText("disabled (unavailable)");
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
