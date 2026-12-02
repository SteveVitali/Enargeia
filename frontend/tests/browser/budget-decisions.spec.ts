import { expect, test } from "./support/fixtures.ts";
import {
  JOBS_TIMEOUT,
  axeViolations,
  directCommand,
  directJSON,
  jobsView,
  latest,
  openJobs,
  overflowAt320,
  reviewAndSend,
  showMore,
} from "./support/jobs.ts";

// Original-root budgets through both operation families: a decision restates
// the approved limits (cash included) at the served head and revision; nothing
// raises or resets a root (the evidence layer is in support/jobs.ts; the
// appointment, gate and reviews are fixtures, never a human decision).
test.describe.configure({ timeout: JOBS_TIMEOUT });

const DIMENSIONS = 13;
type Action = {
  operation_id: string;
  prerequisite_refs: { version: string; digest: string }[];
};
const served = (body: { state: { actions: Action[] } }, operation: string) =>
  body.state.actions.find((a) => a.operation_id === operation)!
    .prerequisite_refs;

test("a decision and then a revision are recorded from the view at the served revision", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner, { producers: true });
  const path = "/v1/engine/budgets/ledger-job-cash";
  const before = await directJSON(page, server.origin, path);
  await view
    .getByRole("button", { name: "Inspect root budget ledger-job-cash" })
    .click();
  const detail = view.getByRole("region", {
    name: "Root budget ledger-job-cash",
    exact: true,
  });
  await expect(detail.locator("[data-field='head']")).toContainText(
    before.state.ref.digest,
  );
  await expect(
    detail.locator("[data-dimension='cash_minor_units']"),
  ).toContainText("500 USD");
  const decide = detail.getByRole("group", {
    name: "Record a budget decision",
  });
  await expect(decide.locator("[data-field='revision']")).toHaveText(
    "Expected decision revision: none",
  );
  // A malformed reference is named in a focused summary that links to its field.
  await decide.getByLabel("Reason").fill("Restate the approved limits");
  await decide.getByLabel("Review references (JSON array)").fill('[{"id": 1}]');
  await decide
    .getByRole("button", { name: "Review the budget decision" })
    .click();
  const summary = decide.getByRole("alert");
  await expect(summary).toBeFocused();
  await expect(summary).toContainText("not a JSON array of exact references");
  await summary.getByRole("link", { name: "Review references" }).click();
  await expect(
    decide.getByLabel("Review references (JSON array)"),
  ).toBeFocused();
  await decide.getByLabel("Review references (JSON array)").fill("[]");
  let body = "";
  await page.route(
    server.origin + "/v1/engine/budget-decisions",
    async (route) => {
      body = route.request().postData() ?? "";
      await route.continue();
    },
  );
  await reviewAndSend(page, decide, "Review the budget decision");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toContainText("ledger-job-cash");
  const { input, context } = JSON.parse(body);
  expect(input.root_ref).toEqual(before.state.ref);
  expect(input.limits).toHaveLength(DIMENSIONS + 1);
  expect(input.limits.at(-1)).toEqual({
    dimension: "cash_minor_units",
    new_limit: 500,
    unit: "minor_currency",
    currency: "USD",
  });
  expect(context.guard.budget_root_id).toBe("ledger-job-cash");
  await expect(decide.locator("[data-field='revision']")).toHaveText(
    "Expected decision revision: 0",
  );
  const after = await directJSON(page, server.origin, path);
  expect(after.document).toEqual(before.document); // nothing raised or reset
  expect(served(after, "arch_c12_5")[0]!.version).toBe("0");
  // The other family reads the same root and records the next revision.
  await showMore(page);
  await view
    .getByRole("button", { name: "Inspect budget root ledger-job-cash" })
    .click();
  const root = view.getByRole("region", {
    name: "Budget root ledger-job-cash",
    exact: true,
  });
  const revise = root.getByRole("group", { name: "Record a budget revision" });
  await expect(revise.locator("[data-field='revision']")).toHaveText(
    "Expected decision revision: 0",
  );
  await revise.getByLabel("Reason").fill("Restate them again");
  await reviewAndSend(page, revise, "Review the budget revision");
  await expect(revise.locator("[data-field='revision']")).toHaveText(
    "Expected decision revision: 1",
  );
  const roots = await directJSON(
    page,
    server.origin,
    "/v1/engine/budget-roots/ledger-job-cash",
  );
  expect(served(roots, "c201_ui16_6")[0]!.version).toBe("1");
  expect(roots.state.ref).toEqual(after.state.ref);
  // Both histories and the ledger show the recorded decisions and their limits.
  for (const region of [detail, root])
    await expect(region).toContainText("J1.BudgetDecision revision 1 recorded");
  await expect(
    detail.getByRole("region", {
      name: "Ledger of root budget ledger-job-cash",
      exact: true,
    }),
  ).toContainText("ledger snapshots not retained");
  // The adopted root now dispatches a due job from the view.
  await view.getByRole("button", { name: "Inspect job job-cash" }).click();
  const retry = view.getByRole("group", { name: "Dispatch now (retry)" });
  await retry.getByLabel("Reason").fill("Dispatch it");
  await reviewAndSend(page, retry, "Review: Dispatch now (retry)");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toContainText("job-cash");
});

test("a decision made elsewhere makes the draft stale, and unset cash blocks any decision", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner, { producers: true });
  const path = "/v1/engine/budgets/ledger-job-cash";
  await view
    .getByRole("button", { name: "Inspect root budget ledger-job-cash" })
    .click();
  const detail = view.getByRole("region", {
    name: "Root budget ledger-job-cash",
    exact: true,
  });
  const decide = detail.getByRole("group", {
    name: "Record a budget decision",
  });
  const review = decide.getByRole("button", {
    name: "Review the budget decision",
  });
  await decide.getByLabel("Reason").fill("Restate the approved limits");
  await review.click();
  await expect(
    decide.getByRole("region", { name: "Review the command" }),
  ).toContainText("admit-");
  const read = await directJSON(page, server.origin, path);
  const limits = read.document.approved_limits;
  const elsewhere = await directCommand(page, server.origin, {
    operation: "arch_c12_5",
    path: "/v1/engine/budget-decisions",
    input: {
      root_ref: read.state.ref,
      expected_revision: "none",
      limits: [
        ...Object.keys(read.document.spent)
          .filter((d) => d !== "cash_minor_units")
          .map((dimension) => ({
            dimension,
            new_limit: limits[dimension],
            unit: "count",
            currency: null,
          })),
        {
          dimension: "cash_minor_units",
          new_limit: 500,
          unit: "minor_currency",
          currency: "USD",
        },
      ],
      expires_at: limits.expires_at,
      review_refs: [],
      preserve_spent_and_reserved: true,
    },
    root: "ledger-job-cash",
  });
  expect(elsewhere.status()).toBe(202);
  await decide
    .getByRole("button", { name: "Send exactly this command" })
    .click();
  await expect(latest(page)).toContainText("(412 stale_version)");
  await expect(latest(page)).toContainText("Your draft is kept");
  await expect(decide.getByLabel("Reason")).toHaveValue(
    "Restate the approved limits",
  );
  // The other decision did not move the ledger's head, but the draft was begun
  // before it: nothing supersedes it until it is explicitly taken as the base.
  await expect(decide.locator("[data-field='revision']")).toHaveText(
    "Expected decision revision: 0",
  );
  const conflict = decide.locator("[data-state='conflict']");
  await expect(conflict).toContainText("no decision");
  await expect(conflict).toContainText(
    "J1.BudgetDecision ledger-job-cash version 0",
  );
  await expect(review).toBeDisabled();
  await expect(
    decide.getByRole("button", { name: "Send exactly this command" }),
  ).toHaveCount(0);
  await decide
    .getByRole("button", { name: "Use the current head as the base" })
    .click();
  await expect(conflict).toHaveCount(0);
  const expiry = decide.getByLabel("Decision expires");
  await expiry.fill(
    new Date(Date.parse(limits.expires_at) - 3_600_000).toISOString(),
  );
  await reviewAndSend(page, decide, "Review the budget decision");
  await expect(decide.locator("[data-field='revision']")).toHaveText(
    "Expected decision revision: 1",
  );
  // An admitted decision's expiry is not the next draft's default.
  await expect(expiry).toHaveValue(limits.expires_at);
  // A root with no approved cash cannot be decided: the block names its owner.
  await jobsView(page)
    .getByRole("button", { name: "Inspect root budget ledger-job-ready" })
    .click();
  const unset = view.getByRole("region", {
    name: "Root budget ledger-job-ready",
    exact: true,
  });
  await expect(unset.locator("div[data-state='blocked']")).toContainText(
    "Record a budget decision: cash unset. Safe prerequisite owner: budget owner.",
  );
  await expect(
    unset.getByRole("group", { name: "Record a budget decision" }),
  ).toHaveCount(0);
  await expect(
    unset.locator("[data-dimension='cash_minor_units']"),
  ).toContainText("no paid use authorized");
  expect(await axeViolations(page)).toEqual([]);
  expect(await overflowAt320(page)).toBeLessThanOrEqual(0);
});
