import type { Page } from "@playwright/test";
import { expect, test } from "./support/fixtures.ts";
import {
  JOBS_TIMEOUT,
  directJSON,
  jobsView,
  latest,
  reviewAndSend,
} from "./support/jobs.ts";

// A held job whose original root has no attempt and no request left
// (operator decision B70, ADR-128): cancel and reconcile are offered and sent
// through the mounted view, the lookup is charged past the limit, and the
// root shows its overspend. Fixture witness, grants and budget owner:
// engineered and fixture evidence only.
test.describe.configure({ timeout: JOBS_TIMEOUT });

const form = (page: Page, label: string) =>
  jobsView(page).getByRole("group", { name: label, exact: true });
const job = "/v1/engine/jobs/job-spent";

test("under an exhausted root a held job is cancelled and reconciled; the overspend is shown", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await server.command({
    op: "connect_jobs",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await server.command({ op: "hold_exhausted_job" });
  await page.goto(server.origin + "/workbench/operations");
  const view = jobsView(page);
  await view.getByRole("button", { name: "Inspect job job-spent" }).click();
  await expect(view.locator("[data-field='attempts']")).toHaveText("1 of 1");
  for (const operation of ["arch_c11_6", "arch_c11_8"])
    await expect(view.locator(`[data-action='${operation}']`)).toHaveAttribute(
      "data-state",
      "available",
    );
  await expect(view.locator("[data-field='failure']")).toContainText(
    "charged past its limit",
  );
  await expect(view.locator("[data-field='overspent']")).toHaveCount(0);

  const cancel = form(page, "Cancel the cancellation scope");
  await cancel.getByLabel("Reason").fill("Stop the spent job");
  await reviewAndSend(page, cancel, "Review: Cancel the cancellation scope");
  await expect(latest(page)).toContainText("ledger-job-spent");
  await expect(view.locator("[data-action='arch_c11_6']")).toContainText(
    "already cancelled",
  );

  const reconcile = form(page, "Reconcile the unknown effect");
  await reconcile.getByLabel("Reason").fill("Owner lookup past the limit");
  await reviewAndSend(page, reconcile, "Review: Reconcile the unknown effect");
  await expect(latest(page)).toContainText("cancelled");
  const api = await directJSON(page, server.origin, job);
  expect(api.document.spec.state).toBe("cancelled");
  const { budget } = api.document;
  expect([budget.approved_limits.requests, budget.spent.requests]).toEqual([
    1, 2,
  ]);
  await expect(view.locator("[data-field='overspent']")).toHaveText(
    /^Overspent: past its approved limits by 1 requests/,
  );
  await expect(
    view.locator("[data-dimension='requests'] [data-field='past-limit']"),
  ).toHaveText("1");
});
