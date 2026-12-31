import type { Page } from "@playwright/test";
import { expect, test } from "./support/fixtures.ts";

// Barrier impact (`arch_c16_4`) in `/workbench/operations`, by keyboard,
// against the operations owner over an in-memory control state with a semantic
// barrier. Engineered evidence only.
const impact = (page: Page) =>
  page.getByRole("region", { name: "Barrier impact", exact: true });

test("a barrier says what is owed, and its impact is the whole scope", async ({
  owner,
  server,
}) => {
  const { page, mailbox, password } = owner;
  await server.command({ op: "connect_operations", mailbox, password });
  await page.goto(server.origin + "/workbench/operations");
  const view = impact(page);
  const press = async (name: string) => {
    await view.getByRole("button", { name, exact: true }).focus();
    await page.keyboard.press("Enter");
  };
  await press("scope-a");
  await expect(view.getByRole("button", { name: /arch_c16_4/ })).toBeDisabled();
  const barriers = page.getByRole("region", { name: "Barriers and recovery" });
  await barriers.getByRole("button", { name: "Inspect scope scope-a" }).click();
  await expect(barriers.locator("[data-field='owed']")).toHaveText("not known");

  await server.command({ op: "contain_scope", scope: "scope-b" });
  await page.reload();
  await barriers.getByRole("button", { name: "Inspect scope scope-b" }).click();
  await expect(barriers.locator("[data-field='phase']")).toHaveText(
    "barrier_installed",
  );
  const owed = barriers.locator("[data-field='owed']");
  await expect(owed).toContainText("P01");
  await expect(owed).toContainText("P12");
  await expect(owed).not.toContainText("completed");

  await press("scope-b");
  await press("arch_c16_4");
  await view.getByLabel("Reason").fill("What must be held?");
  await view.getByLabel("Budget root").fill("operations-root");
  await press("Review the command");
  await press("Send exactly this command");
  const receipt = view.getByRole("region", { name: "Command receipt" });
  await expect(receipt).toContainText("partial");
  await expect(receipt).toContainText("consumer domains that answered");
});
