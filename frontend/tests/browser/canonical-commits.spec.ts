import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The mounted `/workbench/operations` commits and dependencies (ARCH-C03),
// driven by the signed-in owner against the browser server's canonical commit
// owner over a throwaway PostgreSQL storage installation holding the D201
// two-scope starting state (scopes A and B, jobs at fence 1 under one root),
// with the trusted-handler subtype validator, the fixture witness and the
// fixture use gate. Engineered evidence only, never runtime, source or human
// evidence. Each step's direct HTTP read with the same session shows the view
// and the API use one handler.
test.describe.configure({ timeout: 240_000 });
test.use({ actionTimeout: 15_000 });

const panel = (page: Page) =>
  page.getByRole("region", { name: "Commits and dependencies" });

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

// Fill and send the commit by keyboard: each field is reached and typed into
// through its label, the review and send buttons are pressed with Enter.
async function send(page: Page, proposal: unknown, root: string) {
  const view = panel(page);
  await view
    .getByLabel("Input (closed E201 document)")
    .fill(JSON.stringify(proposal));
  await view.getByLabel("Budget root", { exact: true }).fill(root);
  await view
    .getByLabel("Reason", { exact: true })
    .fill("Synthetic canonical commit fixture");
  const reviewButton = view.getByRole("button", {
    name: "Review the command",
    exact: true,
  });
  await reviewButton.focus();
  await page.keyboard.press("Enter");
  const review = view.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .focus();
  await page.keyboard.press("Enter");
}

test("without the commit owner the view is blocked and every route refused", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/operations");
  await expect(panel(page)).toContainText(
    "the canonical commit owner is not connected",
  );
  for (const path of [
    "/v1/engine/commits",
    "/v1/engine/commits/G2",
    "/v1/engine/commits/G2/history",
    "/v1/engine/commits/G2/dependencies",
  ]) {
    const refused = await direct(page, server.origin, path);
    expect(refused.status(), path).toBe(503);
    expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  }
});

test("first use: an empty collection, then one atomic group with its history and dependencies", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_commits",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/operations");
  const view = panel(page);
  await expect(view).toContainText("No records");
  expect(await axeViolations(page)).toEqual([]);

  await send(page, seeded.proposal, seeded.root);
  const receipt = view.getByRole("region", { name: "Command receipt" });
  await expect(receipt).toContainText("CommitGroupReceipt");
  await expect(receipt).toContainText("receipt:G2");

  // The receipt by group identifier: accepted, its publication still owed.
  await view.getByLabel("Identifier", { exact: true }).fill("G2");
  const record = view.getByRole("region", { name: "Selected record" });
  await expect(record).toContainText("accepted (available)");
  await expect(view.getByRole("list", { name: "Omissions" })).toContainText(
    "publication owed",
  );
  await expect(record).toContainText('"outbox-G2-B"');
  await expect(view).toContainText("canonical change accepted");
  const listed = await (
    await direct(page, server.origin, "/v1/engine/commits/G2")
  ).json();
  expect(
    listed.document.members.map((m: { commit: unknown }) => m.commit),
  ).toEqual([
    { scope_id: "A", sequence: 2 },
    { scope_id: "B", sequence: 2 },
  ]);

  // The accepted lineage edges, read as a bounded page.
  await view
    .getByRole("combobox", { name: /^Part/ })
    .selectOption("dependencies");
  const part = view.getByRole("region", { name: "Listed records" });
  await expect(part).toContainText("fixture-assertion-1");
  expect(await axeViolations(page)).toEqual([]);
});

test("a head another writer moved refuses the commit and keeps the draft", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_commits",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/operations");
  const view = panel(page);
  await server.command({ op: "stale_commit_head" });
  await send(page, seeded.proposal, seeded.root);
  const refused = view.getByRole("region", { name: "Command refused" });
  await expect(refused).toContainText("Your draft is kept");
  await expect(view.getByLabel("Input (closed E201 document)")).not.toHaveValue(
    "",
  );
  const listed = await (
    await direct(page, server.origin, "/v1/engine/commits")
  ).json();
  expect(listed.items).toEqual([]);
});

test("a lost answer is an unknown outcome, never a second acceptance", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_commits",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/operations");
  const view = panel(page);
  await server.command({ op: "lose_commits_answer" });
  await send(page, seeded.proposal, seeded.root);
  const unknown = view.getByRole("region", { name: "Outcome unknown" });
  await expect(unknown).toBeVisible();
  // The exact lookup of the original command: still unknown (its namespace was
  // marked unknown), never a retry license.
  await unknown.getByRole("button", { name: "Look up the outcome" }).focus();
  await page.keyboard.press("Enter");
  await expect(unknown).toContainText("The outcome is unknown");
  const listed = await (
    await direct(page, server.origin, "/v1/engine/commits")
  ).json();
  expect(listed.items).toHaveLength(1); // the effect happened once
  expect(listed.items[0].group_id).toBe("G2");
});
