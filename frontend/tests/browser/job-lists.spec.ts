import { expect, test } from "./support/fixtures.ts";
import {
  JOBS_TIMEOUT,
  axeViolations,
  directJSON,
  jobsView,
  openJobs,
  overflowAt320,
  smallTargets,
} from "./support/jobs.ts";

// Paging beyond one page with the server's opaque cursors, the exact filter,
// opening by identifier and the list reset, by keyboard (the evidence layer is
// in support/jobs.ts).
test.describe.configure({ timeout: JOBS_TIMEOUT });

const JOBS = "/v1/engine/jobs";

test("a list beyond one page is read page by page by keyboard with the server's own cursor", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const asked: string[] = [];
  page.on("request", (r) => {
    const url = new URL(r.url());
    if (url.pathname === JOBS) asked.push(url.searchParams.get("cursor") ?? "");
  });
  const view = await openJobs(server, owner, { more: 60 }); // 63 jobs
  const list = view.getByRole("region", {
    name: "Jobs you can inspect",
    exact: true,
  });
  const line = list.locator("[data-field='page']");
  await expect(line).toHaveText("Page 1: rows 1 to 50; more rows follow.");
  const first = await directJSON(page, server.origin, JOBS);
  expect(first.items).toHaveLength(50);
  await list.getByRole("button", { name: "Read the next page" }).focus();
  await page.keyboard.press("Enter");
  await expect(line).toHaveText("Page 2: rows 51 to 63; no further page.");
  await expect(line).toBeFocused();
  // The cursor is sent back exactly as served; the same one reads the same page.
  const sent = asked.at(-1)!;
  expect(sent.split(".")).toHaveLength(5);
  const second = await directJSON(
    page,
    server.origin,
    `${JOBS}?cursor=${encodeURIComponent(sent)}`,
  );
  const ids = (p: { items: { spec: { job_id: string } }[] }) =>
    p.items.map((i) => i.spec.job_id);
  await expect(list.getByRole("button", { name: /^Inspect job / })).toHaveText(
    ids(second).map((id) => "Inspect job " + id),
  );
  expect(ids(first).filter((id) => ids(second).includes(id))).toEqual([]);
  expect(second.snapshot_ref).toEqual(first.snapshot_ref);
  // The last page has no next page; the first is read again from the last.
  await expect(
    list.getByRole("button", { name: "Read the next page" }),
  ).toBeDisabled();
  await list.getByRole("button", { name: "Read the previous page" }).focus();
  await page.keyboard.press("Enter");
  await expect(line).toHaveText("Page 1: rows 1 to 50; more rows follow.");
  await expect(line).toBeFocused();
  await expect(
    list.getByRole("button", { name: "Inspect job " + ids(first)[0]! }),
  ).toBeVisible();
  // The budgets page the same way.
  const roots = view.getByRole("region", { name: "Root budgets", exact: true });
  await roots.getByRole("button", { name: "Read the next page" }).click();
  await expect(roots.locator("[data-field='page']")).toHaveText(
    "Page 2: rows 51 to 62; no further page.",
  );
  // A read of the same page again takes no focus and keeps the page.
  const refresh = view.getByRole("button", {
    name: "Read jobs and budgets again",
  });
  await refresh.focus();
  await page.keyboard.press("Enter");
  await expect(roots.locator("[data-field='page']")).toContainText("Page 2");
  await expect(refresh).toBeFocused();
});

test("a list that changed since its first page is reset and read again from the start", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner, { more: 60 });
  const list = view.getByRole("region", {
    name: "Jobs you can inspect",
    exact: true,
  });
  const line = list.locator("[data-field='page']");
  await expect(line).toContainText("Page 1");
  await server.command({ op: "admit_jobs", count: 1 });
  await list.getByRole("button", { name: "Read the next page" }).focus();
  await page.keyboard.press("Enter");
  await expect(list.getByRole("alert")).toContainText(
    "The list changed since its first page: read it again from the start. (410 expired)",
  );
  await expect(list.getByRole("button", { name: /^Inspect job / })).toHaveCount(
    0,
  );
  await list
    .getByRole("button", { name: "Read the list again from the start" })
    .focus();
  await page.keyboard.press("Enter");
  await expect(line).toHaveText("Page 1: rows 1 to 50; more rows follow.");
  await expect(line).toBeFocused();
  await expect(list.getByRole("alert")).toHaveCount(0);
  await list.getByRole("button", { name: "Read the next page" }).click();
  await expect(line).toHaveText("Page 2: rows 51 to 64; no further page.");
});

test("a filter and an identifier are exact, reach beyond the first page and work by keyboard", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner, { more: 60 });
  const list = view.getByRole("region", {
    name: "Jobs you can inspect",
    exact: true,
  });
  const line = list.locator("[data-field='page']");
  await expect(line).toContainText("Page 1");
  // job-ready is on the second page; its identifier opens it directly.
  await expect(
    list.getByRole("button", { name: "Inspect job job-ready" }),
  ).toHaveCount(0);
  await list.getByLabel("job by ID").fill("job-ready");
  await page.keyboard.press("Enter");
  await expect(
    view.getByRole("heading", { name: "Job job-ready" }),
  ).toBeFocused();
  await expect(view.locator("[data-field='state']")).toContainText("ready");
  await list.getByLabel("job by ID").fill("job-nowhere");
  await page.keyboard.press("Enter");
  await expect(
    view.getByRole("region", { name: "Job job-nowhere", exact: true }),
  ).toContainText("(404 absent)");
  await expect(
    view.getByRole("heading", { name: "Job job-nowhere" }),
  ).toBeFocused();
  // The filter names one original root: its root job and its child.
  await list.getByLabel("original root of jobs").fill("ledger-job-ready");
  await page.keyboard.press("Enter");
  await expect(line).toHaveText(
    "Page 1: rows 1 to 2; no further page. Only original root of jobs ledger-job-ready.",
  );
  await expect(line).toBeFocused();
  await expect(list.getByRole("button", { name: /^Inspect job / })).toHaveText([
    "Inspect job job-child",
    "Inspect job job-ready",
  ]);
  const api = await directJSON(
    page,
    server.origin,
    JOBS + "?filter_ref=ledger-job-ready",
  );
  expect(
    api.items.map((i: { spec: { job_id: string } }) => i.spec.job_id),
  ).toEqual(["job-child", "job-ready"]);
  // Asking for the filter already shown moves nothing, so a later refresh does
  // not take the focus.
  await list.getByLabel("original root of jobs").press("Enter");
  const refresh = view.getByRole("button", {
    name: "Read jobs and budgets again",
  });
  await refresh.focus();
  const again = page.waitForResponse((r) =>
    r.url().endsWith(JOBS + "?filter_ref=ledger-job-ready"),
  );
  await page.keyboard.press("Enter");
  await again;
  await expect(list.getByRole("button", { name: /^Inspect job / })).toHaveCount(
    2,
  );
  await expect(list.locator("[data-state='loading']")).toHaveCount(0);
  await expect(refresh).toBeFocused();
  // A filter that names nothing is an empty frame, not an error.
  await list.getByLabel("original root of jobs").fill("ledger-none");
  await page.keyboard.press("Enter");
  await expect(list.locator("[data-state='empty']")).toContainText(
    "No records in the jobs you can inspect",
  );
  await list.getByRole("button", { name: "Clear the filter" }).click();
  await expect(line).toHaveText("Page 1: rows 1 to 50; more rows follow.");
  expect(await axeViolations(page)).toEqual([]);
  expect(await overflowAt320(page)).toBeLessThanOrEqual(0);
  expect(await smallTargets(page)).toEqual([]);
  // The alternative record view renders the same rows as lists.
  await list.getByRole("button", { name: "Record view" }).click();
  await expect(list.locator("dl.record")).toHaveCount(50);
  expect(await axeViolations(page)).toEqual([]);
  expect(await overflowAt320(page)).toBeLessThanOrEqual(0);
});

test("without an owner's rows the lists are empty in their frame", async ({
  owner,
  server,
}) => {
  const view = await openJobs(server, owner);
  await jobsView(owner.page)
    .getByRole("button", { name: "Show capacity, costs and work" })
    .click();
  const work = view.getByRole("region", { name: "Work items", exact: true });
  await expect(work.locator("[data-state='empty']")).toContainText(
    "No records in the work items you can inspect",
  );
  for (const name of ["Stage capacity", "Cost readouts"]) {
    const frame = view.getByRole("region", { name, exact: true });
    await expect(frame.locator("[data-state='unknown']")).toContainText(
      "unavailable",
    );
    await expect(frame.locator("[data-state='empty']")).toHaveCount(0);
  }
});

test("a response departing from its closed shape shows no row", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner);
  const list = view.getByRole("region", {
    name: "Jobs you can inspect",
    exact: true,
  });
  const rows = list.getByRole("button", { name: /^Inspect job / });
  await expect(rows).toHaveCount(3);
  const body = await directJSON(page, server.origin, JOBS);
  body.items[0].spec.priority = "high"; // a member the contract does not have
  await page.route(server.origin + JOBS, (route) =>
    route.fulfill({ json: body }),
  );
  await view
    .getByRole("button", { name: "Read jobs and budgets again" })
    .click();
  await expect(list.locator("[data-state='no_safe_answer']")).toBeVisible();
  await expect(rows).toHaveCount(0);
  await expect(list.locator("[data-state='empty']")).toHaveCount(0);
});
