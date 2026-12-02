import { expect, test } from "./support/fixtures.ts";
import {
  JOBS_TIMEOUT,
  axeViolations,
  directCommand,
  directJSON,
  latest,
  openJobs,
  overflowAt320,
  reviewAndSend,
  showMore,
  smallTargets,
} from "./support/jobs.ts";

// Work items with their separate columns and assignment, and the cost readouts
// (the evidence layer is in support/jobs.ts; the work, cash and owner rows are
// synthetic).
test.describe.configure({ timeout: JOBS_TIMEOUT });

const WORK = "/v1/engine/work-items";
const DUE = "2999-01-01T00:00:00Z";

async function item(
  page: Parameters<typeof directJSON>[0],
  origin: string,
  id: string,
) {
  const body = await directJSON(page, origin, `${WORK}?filter_ref=${id}`);
  return body.items[0];
}

test("each work column states its own evidence, and an assignment is recorded at the exact observation", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner, { producers: true });
  await showMore(page);
  const work = view.getByRole("region", { name: "Work items", exact: true });
  await expect(work.getByRole("columnheader")).toHaveText([
    "Work item",
    "Original age",
    "Actual origin",
    "Accountable owner",
    "Action",
    "Effects",
    "Active time",
    "Waiting",
    "Cash",
    "Next readout",
    "Handler",
    "Close control",
    "Action",
  ]);
  const done = work.getByRole("row", { name: /^work-done / });
  const ready = work.getByRole("row", { name: /^work-ready / });
  const cells = (row: typeof done) => row.getByRole("cell");
  // Column order after the row header: age, origin, owner, action, effects,
  // active, waiting, cash, readout, handler, close.
  await expect(cells(done).nth(0)).toContainText("since 2026-11-12T12:01:00Z");
  await expect(cells(done).nth(1)).toContainText("job id job-done");
  await expect(cells(done).nth(1)).toContainText(": available");
  await expect(cells(done).nth(2)).toHaveText("unowned: unassigned");
  await expect(cells(done).nth(5)).toHaveText(
    "20 s in 1 of 2 entries; unknown in 1 (not timed)",
  );
  await expect(cells(done).nth(6)).toHaveText(
    "18 min 0 s in ended waits; outcome open",
  );
  await expect(cells(done).nth(7)).toHaveText(
    "unavailable: no cash entry can be linked to this work",
  );
  await expect(cells(done).nth(8)).toHaveText("2026-11-12T13:00:00Z");
  await expect(cells(done).nth(9)).toHaveText("arch_c11_10");
  await expect(cells(done).nth(10)).toContainText("closing is allowed");
  // The other item's unknowns are its own.
  await expect(cells(ready).nth(4)).toContainText("(required, unresolved)");
  await expect(cells(ready).nth(5)).toHaveText(
    "unknown: no activity is recorded",
  );
  await expect(cells(ready).nth(6)).toHaveText("unknown: no wait is recorded");
  await expect(cells(ready).nth(10)).toContainText(
    "closing is not allowed (1 unresolved required effects)",
  );
  await expect(work.locator("[data-state='partial']")).toContainText(
    "wait outcome unrecorded",
  );

  await work.getByLabel("work item by ID").fill("work-ready");
  await page.keyboard.press("Enter");
  const detail = view.getByRole("region", {
    name: "Work item work-ready",
    exact: true,
  });
  await expect(
    detail.getByRole("heading", { name: "Work item work-ready" }),
  ).toBeFocused();
  const before = await item(page, server.origin, "work-ready");
  const [head] = before.evidence_refs;
  await expect(detail.locator("[data-field='observation']")).toHaveText(
    `J1.WorkItem work-ready version 0 digest ${head.digest}`,
  );
  const assign = detail.getByRole("group", { name: "Assign this work item" });
  await expect(assign).toContainText("Original root: ledger-job-ready");
  await assign.getByLabel("Reason").fill("Give it an owner");
  await assign.getByRole("button", { name: "Review the assignment" }).click();
  const summary = assign.getByRole("alert");
  await expect(summary).toBeFocused();
  await expect(summary.getByRole("listitem")).toHaveCount(2);
  await assign.getByLabel("Owner principal ID").fill("principal-nobody");
  await assign.getByLabel("Next due (date and time with zone)").fill(DUE);
  await reviewAndSend(page, assign, "Review the assignment");
  await expect(latest(page)).toContainText("(422 invalid_semantics)");
  await expect(assign.getByLabel("Owner principal ID")).toHaveValue(
    "principal-nobody",
  );
  await assign.getByLabel("Owner principal ID").fill("principal-work-owner");
  await reviewAndSend(page, assign, "Review the assignment");
  await expect(detail.locator("[data-field='owner']")).toHaveText(
    "principal-work-owner",
  );
  await expect(detail.locator("[data-field='work-status']")).toHaveText(
    "triaged (ASSIGNED)",
  );
  await expect(detail.locator("[data-field='next-readout']")).toHaveText(DUE);
  const after = await item(page, server.origin, "work-ready");
  expect(after.evidence_refs[0].version).toBe("1");
  expect(after.work.first_detected_at).toBe(before.work.first_detected_at);
  expect(after.unresolved_required_effects).toEqual(
    before.unresolved_required_effects,
  );
  await expect(detail.locator("[data-field='observation']")).toHaveText(
    `J1.WorkItem work-ready version 1 digest ${after.evidence_refs[0].digest}`,
  );
});

test("a completion needs the recorded receipt and a closed child; without them the work waits", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner, { producers: true });
  await showMore(page);
  await view
    .getByRole("button", { name: "Inspect work item work-done" })
    .click();
  const detail = view.getByRole("region", {
    name: "Work item work-done",
    exact: true,
  });
  const assign = detail.getByRole("group", { name: "Assign this work item" });
  const complete = async (reason: string) => {
    await assign.getByLabel("Owner principal ID").fill("principal-work-owner");
    await assign.getByLabel("Next due (date and time with zone)").fill(DUE);
    await assign
      .getByLabel("Disposition")
      .selectOption("completed_with_evidence");
    await assign.getByLabel("Reason").fill(reason);
  };
  await complete("No receipt is named");
  await reviewAndSend(page, assign, "Review the assignment");
  await expect(detail.locator("[data-field='work-status']")).toHaveText(
    "waiting (RECEIPT_UNRESOLVED)",
  );
  // The next draft does not start from the last one's disposition.
  await expect(assign.getByLabel("Disposition")).toHaveValue("assigned");
  // A child is named at its own current observation, found by its identifier
  // once that is submitted, not while it is typed.
  await complete("A child remains");
  const looked: string[] = [];
  page.on("request", (r) => {
    const only = new URL(r.url()).searchParams.get("filter_ref");
    if (only?.startsWith("work-r")) looked.push(only);
  });
  const child_id = assign.getByLabel("Remaining child work item ID");
  await child_id.pressSequentially("work-ready");
  await expect(child_id).toHaveValue("work-ready");
  expect(looked).toEqual([]);
  await child_id.press("Enter");
  const [child] = (await item(page, server.origin, "work-ready")).evidence_refs;
  await assign
    .getByRole("button", {
      name: `Name J1.WorkItem work-ready version 0 digest ${child.digest} as remaining`,
    })
    .click();
  await expect(assign.locator("[data-field='children']")).toContainText(
    "work-ready",
  );
  await reviewAndSend(page, assign, "Review the assignment");
  await expect(latest(page)).toContainText("(422 invalid_semantics)");
  await assign.getByRole("button", { name: "Name no remaining child" }).click();
  await expect(assign.locator("[data-field='children']")).toContainText(
    "none named",
  );
  await complete("Every effect has its receipt");
  const receipts = assign.getByRole("group", {
    name: "Receipts of job job-done",
  });
  // Only the recorded outcome is a receipt; the attempt's claim is not offered.
  await expect(receipts.getByRole("checkbox")).toHaveCount(1);
  await receipts.getByRole("checkbox", { name: /#outcome/ }).check();
  await reviewAndSend(page, assign, "Review the assignment");
  await expect(detail.locator("[data-field='work-status']")).toHaveText(
    "resolved (EFFECTS_EVIDENCED)",
  );
  const after = await item(page, server.origin, "work-done");
  expect(after.work.status).toBe("resolved");
  expect(await axeViolations(page)).toEqual([]);
  expect(await overflowAt320(page)).toBeLessThanOrEqual(0);
  expect(await smallTargets(page)).toEqual([]);
  expect(after.work.first_detected_at).toBe("2026-11-12T12:01:00Z");
});

test("a chosen disposition alone is a draft that another observation leaves in conflict", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner, { producers: true });
  await showMore(page);
  await view
    .getByRole("button", { name: "Inspect work item work-ready" })
    .click();
  const assign = view.getByRole("group", { name: "Assign this work item" });
  await assign.getByLabel("Disposition").selectOption("failed");
  const [head] = (await item(page, server.origin, "work-ready")).evidence_refs;
  const elsewhere = await directCommand(page, server.origin, {
    operation: "c201_ui16_7",
    path: "/v1/engine/work-assignments",
    input: {
      obligation_ref: head,
      owner_id: "principal-work-owner",
      next_due_at: DUE,
      disposition: "assigned",
      effect_receipt_refs: [],
      remaining_children: [],
    },
    root: "ledger-job-ready",
  });
  expect(elsewhere.status()).toBe(202);
  await view
    .getByRole("button", { name: "Read jobs and budgets again" })
    .click();
  await expect(assign.locator("[data-state='conflict']")).toContainText(
    "J1.WorkItem work-ready version 1",
  );
  await expect(assign.getByLabel("Disposition")).toHaveValue("failed");
  await expect(
    assign.getByRole("button", { name: "Review the assignment" }),
  ).toBeDisabled();
});

test("without the assignment permission the command is refused and the work unchanged", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner, { producers: true });
  await server.command({
    op: "revoke_jobs",
    permission: "engine.operations.assign",
  });
  await showMore(page);
  await view
    .getByRole("button", { name: "Inspect work item work-ready" })
    .click();
  const assign = view.getByRole("group", { name: "Assign this work item" });
  await assign.getByLabel("Owner principal ID").fill("principal-work-owner");
  await assign.getByLabel("Next due (date and time with zone)").fill(DUE);
  await assign.getByLabel("Reason").fill("Give it an owner");
  await assign.getByRole("button", { name: "Review the assignment" }).click();
  await expect(assign.getByRole("alert")).toContainText("(403 forbidden)");
  await expect(
    assign.getByRole("button", { name: "Send exactly this command" }),
  ).toHaveCount(0);
  const after = await item(page, server.origin, "work-ready");
  expect(after.evidence_refs[0].version).toBe("0");
});

test("a cost readout shows every line once, its subtotals per currency and what is unknown", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner, { producers: true });
  await showMore(page);
  const costs = view.getByRole("region", {
    name: "Cost readouts",
    exact: true,
  });
  await expect(costs.locator("[data-state='partial']")).toContainText(
    "reconciliation lookups not journaled",
  );
  await costs.getByLabel("cost readout by root ID").fill("ledger-job-done");
  await page.keyboard.press("Enter");
  const detail = view.getByRole("region", {
    name: "Cost readout of ledger-job-done",
    exact: true,
  });
  const api = await directJSON(
    page,
    server.origin,
    "/v1/engine/cost-readouts?filter_ref=ledger-job-done",
  );
  const [readout] = api.items;
  expect(readout.lines).toHaveLength(4); // one attempt, two entries, one payment
  await expect(detail.locator("[data-field='cost-root']")).toContainText(
    readout.root_refs[0].digest,
  );
  await expect(detail.locator("[data-field='subtotals']")).toHaveText(
    "12.34 USD",
  );
  await expect(detail.locator("[data-state='unknown']")).toContainText(
    "the whole cost is not known",
  );
  const lines = detail.getByRole("table", {
    name: /^Cost lines of ledger-job-done/,
  });
  for (const line of readout.lines)
    await expect(lines).toContainText(line.line_id);
  await expect(lines.getByRole("row", { name: /^cash-done / })).toContainText(
    "12.34 USD",
  );
  // An attempt's cash and times are unknown, never zero.
  const attempt = lines
    .getByRole("row", { name: new RegExp("^" + readout.lines[0].line_id) })
    .getByRole("cell");
  await expect(attempt.nth(2)).toHaveText("unknown"); // cash
  await expect(attempt.nth(3)).toHaveText("unknown"); // active seconds
  await expect(attempt.nth(4)).toHaveText("unknown"); // waiting seconds
  await expect(detail).toContainText(readout.allocation_policy_ref.id);
  expect(await axeViolations(page)).toEqual([]);
  expect(await overflowAt320(page)).toBeLessThanOrEqual(0);
});
