import type { Page } from "@playwright/test";
import { expect, test } from "./support/fixtures.ts";
import {
  JOBS_TIMEOUT,
  direct,
  directCommand,
  directJSON,
  jobsView,
  latest,
  openJobs,
  reviewAndSend,
} from "./support/jobs.ts";

// One job through the mounted view and the same session's direct HTTP: its
// whole record, the refused transitions, a lost answer, a stale head and a
// revoked permission (the evidence layer is in support/jobs.ts).
test.describe.configure({ timeout: JOBS_TIMEOUT });

const inspect = (page: Page, job: string) =>
  jobsView(page).getByRole("button", { name: `Inspect job ${job}` });
const form = (page: Page, label: string) =>
  jobsView(page).getByRole("group", { name: label, exact: true });
const job = (id: string) => "/v1/engine/jobs/" + id;

test("a job's specification, dependencies, attempts, effects and history are the API's own", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner);
  await inspect(page, "job-held").click();
  const heading = view.getByRole("heading", { name: "Job job-held" });
  await expect(heading).toBeFocused();
  const api = await directJSON(page, server.origin, job("job-held"));
  const { spec, operation } = api.document;
  await expect(view.locator("[data-field='head']")).toHaveText(
    `${api.state.ref.kind} job-held version ${api.state.ref.version} digest ${api.state.ref.digest}`,
  );
  const detail = view.getByRole("region", {
    name: "Job job-held",
    exact: true,
  });
  for (const value of [
    spec.payload_ref,
    spec.payload_digest,
    spec.contract_refs[0],
    spec.authority_ref,
    spec.budget_ledger_id,
    spec.lease_key,
    spec.created_at,
    spec.not_before,
    spec.deadline_at,
    spec.limits.adoption_ref,
    spec.limits.expires_at,
    operation.audit_ref.id,
    operation.failure.detail,
  ])
    await expect(detail).toContainText(value);
  await expect(detail.locator("[data-field='dependencies']")).toHaveText(
    "none",
  );
  await expect(detail.locator("[data-field='failure']")).toContainText(
    "503 outcome_unknown; next operations: arch_c11_8",
  );
  const attempts = await directJSON(
    page,
    server.origin,
    job("job-held") + "/attempts",
  );
  const [attempt] = attempts.items;
  const shown = view.getByRole("region", {
    name: "Attempts of job job-held",
    exact: true,
  });
  for (const value of [
    attempt.attempt_id,
    attempt.request_digest,
    attempt.budget_reservation_ref,
    "handoff unknown",
    "unknown effect",
    attempt.started_at,
  ])
    await expect(shown).toContainText(value);
  const effects = await directJSON(
    page,
    server.origin,
    job("job-held") + "/effects",
  );
  const listed = view.getByRole("region", {
    name: "Effects of the cancellation scope of job job-held",
    exact: true,
  });
  await expect(listed).toContainText(effects.items[0].effects[0].fingerprint);
  for (const ref of effects.items[0].effects[0].receipt_refs)
    await expect(listed).toContainText(ref.id);
  const history = await directJSON(
    page,
    server.origin,
    job("job-held") + "/history",
  );
  const journal = view.getByRole("region", {
    name: "History of job job-held",
    exact: true,
  });
  for (const entry of history.items) {
    await expect(journal).toContainText(entry.action);
    await expect(journal).toContainText(entry.after_ref.id);
  }
  // The original root opens from the dependencies, by keyboard.
  await view
    .getByRole("button", { name: "Open budget: ledger-job-held" })
    .focus();
  await page.keyboard.press("Enter");
  await expect(
    view.getByRole("heading", { name: "Root budget ledger-job-held" }),
  ).toBeFocused();
  await inspect(page, "job-child").click();
  await view.getByRole("button", { name: "Open parent: job-ready" }).click();
  await expect(
    view.getByRole("heading", { name: "Job job-ready" }),
  ).toBeFocused();
});

test("pause and resume are sent through the shared handler and show its typed refusal", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner);
  await inspect(page, "job-ready").click();
  const before = await directJSON(page, server.origin, job("job-ready"));
  // An edit discards a prepared review: what is shown is what is sent.
  const edited = form(page, "Pause");
  await edited.getByLabel("Reason").fill("First words");
  await edited.getByRole("button", { name: "Review: Pause" }).click();
  const prepared = edited.getByRole("region", { name: "Review the command" });
  await expect(prepared).toContainText("First words");
  await edited.getByLabel("Reason").fill("Other words");
  await expect(prepared).toHaveCount(0);
  for (const [label, operation, verb] of [
    ["Pause", "arch_c11_4", "pause"],
    ["Resume", "arch_c11_5", "resume"],
  ] as const) {
    const refused = form(page, label);
    await expect(refused.locator("[data-field='refused']")).toContainText(
      "g4 transition unapproved",
    );
    await refused.getByLabel("Reason").fill("Show the refusal");
    await reviewAndSend(page, refused, "Review: " + label);
    await expect(latest(page)).toContainText("(422 invalid_semantics)");
    const api = await directCommand(page, server.origin, {
      operation,
      path: `${job("job-ready")}/${verb}`,
      identifier: "job-ready",
      input: {
        target_ref: before.state.ref,
        checkpoint_ref: null,
        basis_refs: [],
      },
      root: "ledger-job-ready",
    });
    expect([api.status(), (await api.json()).code]).toEqual([
      422,
      "invalid_semantics",
    ]);
  }
  const after = await directJSON(page, server.origin, job("job-ready"));
  expect(after.state.ref).toEqual(before.state.ref);
  // An unadopted root: the dispatch is shown blocked by its budget owner, as the
  // same command is refused over HTTP.
  await expect(view.locator("[data-action='arch_c11_7']")).toContainText(
    "blocked (budget unadopted); safe owner: budget owner",
  );
  await expect(form(page, "Dispatch now (retry)")).toHaveCount(0);
  const retried = await directCommand(page, server.origin, {
    operation: "arch_c11_7",
    path: job("job-ready") + "/retry",
    identifier: "job-ready",
    input: {
      target_ref: before.state.ref,
      checkpoint_ref: null,
      basis_refs: [],
    },
    root: "ledger-job-ready",
  });
  expect([retried.status(), (await retried.json()).code]).toEqual([
    409,
    "conflict",
  ]);
  await expect(view.locator("[data-field='attempts']")).toHaveText("0 of 5");
});

test("a lost cancellation answer is an unknown outcome until its lookup finds it", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner);
  await inspect(page, "job-ready").click();
  let posted = 0;
  await page.route(server.origin + job("job-ready") + "/cancel", async (r) => {
    posted++;
    await r.fetch(); // the owner cancels; its answer is lost
    await r.abort("connectionreset");
  });
  const cancel = form(page, "Cancel the cancellation scope");
  await cancel.getByLabel("Reason").fill("Stop this work");
  await reviewAndSend(page, cancel, "Review: Cancel the cancellation scope");
  const unknown = view.getByRole("region", { name: "Outcome unknown" });
  await expect(unknown.locator("[data-state='outcome_unknown']")).toBeVisible();
  await expect(
    view.getByRole("heading", { name: "Latest command" }),
  ).toBeFocused();
  // Nothing else can be sent while the outcome is unknown.
  const reviews = view.getByRole("button", { name: /^Review: / });
  await expect(reviews).not.toHaveCount(0);
  await expect(reviews.and(page.locator(":enabled"))).toHaveCount(0);
  await unknown.getByRole("button", { name: "Look up the outcome" }).focus();
  await page.keyboard.press("Enter");
  const found = view.getByRole("region", { name: "Outcome lookup" });
  await expect(found).toContainText("Lookup: found");
  await expect(found).toContainText("ledger-job-ready");
  const after = await directJSON(page, server.origin, job("job-ready"));
  expect(after.document.spec.state).toBe("cancelled");
  expect(posted).toBe(1);
});

test("a head that moved after review is stale; the draft is kept and needs an explicit new base", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner);
  await inspect(page, "job-held").click();
  const cancel = form(page, "Cancel the cancellation scope");
  const review = "Review: Cancel the cancellation scope";
  await cancel.getByLabel("Reason").fill("Stop this work");
  await cancel.getByRole("button", { name: review }).click();
  await expect(
    cancel.getByRole("region", { name: "Review the command" }),
  ).toContainText("admit-");
  const base = await directJSON(page, server.origin, job("job-held"));
  const moved = await directCommand(page, server.origin, {
    operation: "arch_c11_8",
    path: job("job-held") + "/reconcile",
    identifier: "job-held",
    input: {
      target_ref: base.state.ref,
      checkpoint_ref: null,
      basis_refs: [],
    },
    root: "ledger-job-held",
  });
  expect(moved.status()).toBe(202);
  await cancel
    .getByRole("button", { name: "Send exactly this command" })
    .click();
  await expect(latest(page)).toContainText("(412 stale_version)");
  const now = await directJSON(page, server.origin, job("job-held"));
  const conflict = cancel.locator("[data-state='conflict']");
  await expect(conflict).toContainText(base.state.ref.digest);
  await expect(conflict).toContainText(now.state.ref.digest);
  await expect(cancel.getByLabel("Reason")).toHaveValue("Stop this work");
  await expect(cancel.getByRole("button", { name: review })).toBeDisabled();
  await cancel
    .getByRole("button", { name: "Use the current head as the base" })
    .click();
  await reviewAndSend(page, cancel, review);
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toContainText("cancelled");
  const done = await directJSON(page, server.origin, job("job-held"));
  expect(done.document.spec.state).toBe("cancelled");
});

test("a permission revoked after review refuses the command and keeps the draft unsendable", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await openJobs(server, owner);
  await inspect(page, "job-ready").click();
  const cancel = form(page, "Cancel the cancellation scope");
  await cancel.getByLabel("Reason").fill("Stop this work");
  await cancel
    .getByRole("button", { name: "Review: Cancel the cancellation scope" })
    .click();
  await expect(
    cancel.getByRole("region", { name: "Review the command" }),
  ).toContainText("admit-");
  await server.command({
    op: "revoke_jobs",
    permission: "engine.operations.cancel",
  });
  await cancel
    .getByRole("button", { name: "Send exactly this command" })
    .click();
  await expect(latest(page)).toContainText("(403 forbidden)");
  await expect(cancel.locator("[data-field='refused']")).toContainText(
    "Now disabled: permission denied",
  );
  await expect(cancel.getByLabel("Reason")).toHaveValue("Stop this work");
  await expect(
    cancel.getByRole("button", {
      name: "Review: Cancel the cancellation scope",
    }),
  ).toBeDisabled();
  const after = await directJSON(page, server.origin, job("job-ready"));
  expect(after.document.spec.state).toBe("ready");
  // A revoked read shows the refusal and removes every record.
  await server.command({
    op: "revoke_jobs",
    permission: "engine.operations.read",
  });
  await jobsView(page)
    .getByRole("button", { name: "Read jobs and budgets again" })
    .click();
  await expect(
    jobsView(page).getByRole("region", { name: "Job job-ready", exact: true }),
  ).toContainText("(403 forbidden)");
  await expect(jobsView(page).locator("[data-field='state']")).toHaveCount(0);
  expect((await direct(page, server.origin, job("job-ready"))).status()).toBe(
    403,
  );
});

test("a record read too long ago is stale and submits nothing until it is read again", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await server.command({
    op: "connect_jobs",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.clock.install();
  await page.goto(server.origin + "/workbench/operations");
  await inspect(page, "job-ready").click();
  const detail = jobsView(page).getByRole("region", {
    name: "Job job-ready",
    exact: true,
  });
  const cancel = form(page, "Cancel the cancellation scope");
  await cancel.getByLabel("Reason").fill("Stop this work");
  const review = cancel.getByRole("button", {
    name: "Review: Cancel the cancellation scope",
  });
  await expect(review).toBeEnabled();
  // A command prepared while the record was current is not sent from a stale one.
  await review.click();
  const send = cancel.getByRole("button", {
    name: "Send exactly this command",
  });
  await expect(send).toBeEnabled();
  await page.clock.fastForward(91_000);
  await expect(detail.locator("[data-state='stale']")).toContainText(
    "G4.JobSpec job-ready",
  );
  await expect(review).toBeDisabled();
  await expect(send).toBeDisabled();
  await detail.getByRole("button", { name: "Read the current state" }).click();
  await expect(detail.locator("[data-state='stale']")).toHaveCount(0);
  await expect(review).toBeEnabled();
  await expect(send).toBeEnabled();
  await expect(cancel.getByLabel("Reason")).toHaveValue("Stop this work");
});
