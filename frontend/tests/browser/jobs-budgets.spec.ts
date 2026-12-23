import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The mounted `/workbench/operations` job and original-root budget view,
// driven by the signed-in owner against the browser server's job owner over
// the real execution kernel in a throwaway PostgreSQL installation (fixture
// witness, grants and budget owner: engineered and fixture evidence only,
// never staging, runtime or human evidence). The same session's direct HTTP
// reads show the UI and the API use one handler, principal, head and root.
test.describe.configure({ timeout: 240_000 });

const jobs = (page: Page) =>
  page.getByRole("region", { name: "Jobs and budgets" });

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

type Server = Parameters<Parameters<typeof test>[2]>[0]["server"];
type Owner = Parameters<Parameters<typeof test>[2]>[0]["owner"];

async function connect(server: Server, owner: Owner) {
  await server.command({
    op: "connect_jobs",
    mailbox: owner.mailbox,
    password: owner.password,
  });
}

/** Review and send one job command from its mounted form, by keyboard. */
async function sendJobCommand(page: Page, label: string, reason: string) {
  const form = jobs(page).getByRole("group", { name: label });
  await form.getByLabel("Reason").fill(reason);
  await form.getByRole("button", { name: "Review: " + label }).focus();
  await page.keyboard.press("Enter");
  const review = form.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .focus();
  await page.keyboard.press("Enter");
}

test("without the job owner the view is blocked and every job route refuses", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/operations");
  await expect(jobs(page)).toContainText("the job owner is not connected");
  await expect(jobs(page).getByRole("button")).toHaveCount(0);
  for (const path of [
    "/v1/engine/jobs",
    "/v1/engine/budgets",
    "/v1/engine/budget-roots/ledger-x",
    "/v1/engine/stage-capacity",
  ]) {
    const refused = await direct(page, server.origin, path);
    expect(refused.status(), path).toBe(503);
    expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  }
});

test("a held effect is reconciled through the view; the API shows the same head and root", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await connect(server, owner);
  await page.goto(server.origin + "/workbench/operations");
  const view = jobs(page);
  await expect(
    view.getByRole("table", { name: "Jobs you can inspect" }),
  ).toContainText("job-held");
  await view.getByRole("button", { name: "Inspect job job-held" }).click();
  await expect(view.locator("[data-field='state']")).toHaveText(
    "reconciliation_hold (shown as outcome_unknown)",
  );
  await expect(view.locator("[data-field='effect']")).toContainText("unknown");
  await expect(view.locator("[data-field='certainty']")).toContainText(
    "unresolved reservations kept whole",
  );
  const shown = await view.locator("[data-field='etag']").textContent();
  const api = await (
    await direct(page, server.origin, "/v1/engine/jobs/job-held")
  ).json();
  expect(api.state.etag).toBe(shown);
  expect(api.document.operation.budget_root_id).toBe("ledger-job-held");
  expect(api.document.budget.unknown_reservations).toHaveLength(1);

  await sendJobCommand(page, "Reconcile the unknown effect", "Owner lookup");
  const receipt = view.getByRole("region", { name: "Command receipt" });
  await expect(receipt).toBeVisible();
  await expect(receipt).toContainText("ledger-job-held");
  const after = await (
    await direct(page, server.origin, "/v1/engine/jobs/job-held")
  ).json();
  expect(["ready", "retry_wait"]).toContain(after.document.spec.state);
  expect(after.document.budget.unknown_reservations).toEqual([]);
  expect(after.document.budget.spent.attempts).toBe(1);
  expect(after.document.budget.spent.requests).toBe(2);
  const history = await (
    await direct(page, server.origin, "/v1/engine/jobs/job-held/history")
  ).json();
  expect(history.items.map((h: { action: string }) => h.action)).toContain(
    "attempt 1 finished: handoff unknown (unknown_effect)",
  );
});

test("cancel stops the whole cancellation scope; pause and resume are unsupported", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await connect(server, owner);
  await page.goto(server.origin + "/workbench/operations");
  const view = jobs(page);
  await view.getByRole("button", { name: "Inspect job job-ready" }).click();
  await expect(view.locator("[data-action='arch_c11_4']")).toContainText(
    "unsupported (g4 transition unapproved)",
  );
  await expect(view.locator("[data-action='arch_c11_5']")).toContainText(
    "unsupported",
  );
  await sendJobCommand(page, "Cancel the cancellation scope", "Stop this work");
  const receipt = view.getByRole("region", { name: "Command receipt" });
  await expect(receipt).toContainText("cancelled");
  const child = await (
    await direct(page, server.origin, "/v1/engine/jobs/job-child")
  ).json();
  expect(child.document.spec.state).toBe("cancelled");
  const root = await (
    await direct(page, server.origin, "/v1/engine/jobs/job-ready")
  ).json();
  expect(root.document.spec.state).toBe("cancelled");
  expect(root.document.budget.spent.child_jobs).toBe(1);
});

test("a revoked permission disables its action; budgets are read-only and frames unknown", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await connect(server, owner);
  await server.command({
    op: "revoke_jobs",
    permission: "engine.operations.cancel",
  });
  await page.goto(server.origin + "/workbench/operations");
  const view = jobs(page);
  await view.getByRole("button", { name: "Inspect job job-ready" }).click();
  await expect(view.locator("[data-action='arch_c11_6']")).toContainText(
    "disabled (permission denied)",
  );
  await expect(
    view.getByRole("group", { name: "Cancel the cancellation scope" }),
  ).toHaveCount(0);
  await view
    .getByRole("button", { name: "Inspect root budget ledger-job-held" })
    .click();
  await expect(view.locator("[data-action='arch_c12_5']")).toContainText(
    "blocked (budget owner unappointed)",
  );
  await view
    .getByRole("button", { name: "Show capacity, costs and work" })
    .click();
  for (const frame of ["Stage capacity", "Cost readouts"]) {
    await expect(view.getByRole("region", { name: frame })).toContainText(
      "unavailable",
    );
  }
  // The work read is served: no item exists, so its declared frame is empty.
  await expect(view.getByRole("region", { name: "Work items" })).toContainText(
    "No records in the work items you can inspect",
  );
  expect(await axeViolations(page)).toEqual([]);
  await page.setViewportSize({ width: 320, height: 800 });
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
});
