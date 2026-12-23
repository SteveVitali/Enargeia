import axe from "axe-core";
import type { Page } from "@playwright/test";
import { expect, type Owner } from "./fixtures.ts";
import type { WorkbenchServer } from "./workbench-server.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// Shared by the job, budget, origin, cost and work specs. Each drives the
// mounted `/workbench/operations` view as the signed-in owner against the
// browser server's job owner over the real execution kernel in a throwaway
// PostgreSQL installation (fixture witness, grants and producers: engineered
// and fixture evidence only). The same session's direct HTTP calls show the
// view and the API use one handler, principal, head, version, digest and root.

/** A test that starts a PostgreSQL server needs longer than the default. */
export const JOBS_TIMEOUT = 240_000;

export const jobsView = (page: Page) =>
  page.getByRole("region", { name: "Jobs and budgets" });

/** Connect the job owner (and every fixture producer) and open the view. */
export async function openJobs(
  server: WorkbenchServer,
  owner: Owner,
  options: { producers?: boolean; more?: number } = {},
) {
  await server.command({
    op: "connect_jobs",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  if (options.producers) await server.command({ op: "connect_job_producers" });
  if (options.more)
    await server.command({ op: "admit_jobs", count: options.more });
  await owner.page.goto(server.origin + "/workbench/operations");
  return jobsView(owner.page);
}

/** Show the origin, budget-root, cost and work views. */
export async function showMore(page: Page) {
  await jobsView(page)
    .getByRole("button", { name: "Show capacity, costs and work" })
    .click();
}

async function headers(page: Page, origin: string) {
  const token = await page
    .locator('meta[name="csrf-token"]')
    .getAttribute("content");
  return { Origin: origin, "X-CSRF-Token": token! };
}

/** One direct HTTP read with the page's own session. */
export async function direct(page: Page, origin: string, path: string) {
  return page
    .context()
    .request.get(origin + path, { headers: await headers(page, origin) });
}

export async function directJSON(page: Page, origin: string, path: string) {
  return (await direct(page, origin, path)).json();
}

/** One command sent directly over HTTP, as an API client of the same session. */
export async function directCommand(
  page: Page,
  origin: string,
  command: {
    operation: string;
    path: string;
    identifier?: string;
    input: unknown;
    root: string;
  },
) {
  const request = page.context().request;
  const shell = page.locator("#workbench");
  const tenant = await shell.getAttribute("data-tenant");
  const realm = await shell.getAttribute("data-command-realm");
  const purpose = await shell.getAttribute("data-jobs-purpose");
  const sent = { ...(await headers(page, origin)) };
  const target = {
    operation_id: command.operation,
    path_parameters: command.identifier
      ? [{ name: "id", value: command.identifier }]
      : [],
    realm,
    tenant_id: tenant,
    purpose,
  };
  const answered = await request.post(
    origin + "/v1/engine/command-preconditions",
    { headers: sent, data: target },
  );
  const precondition = await answered.json();
  if (answered.status() !== 200) return answered;
  return request.post(origin + command.path, {
    headers: {
      ...sent,
      "Idempotency-Key": crypto.randomUUID(),
      "If-Match": precondition.admission_etag,
    },
    data: {
      context: {
        reason: "Sent directly over HTTP",
        guard: {
          expected_policy_epoch: precondition.policy_epoch,
          expected_control_generation: precondition.control_generation,
          scope: {
            tenant_id: tenant,
            realm,
            purpose,
            source_refs: [],
            module_refs: [],
          },
          budget_root_id: command.root,
          authority_refs: [],
        },
        evidence_refs: [],
      },
      input: command.input,
    },
  });
}

/** Review a filled command form and send exactly it, by keyboard. */
export async function reviewAndSend(
  page: Page,
  form: ReturnType<Page["getByRole"]>,
  review: string,
) {
  // A record being read again submits nothing until it is current.
  const button = form.getByRole("button", { name: review, exact: true });
  await expect(button).toBeEnabled();
  await button.focus();
  await page.keyboard.press("Enter");
  await expect(
    form.getByRole("region", { name: "Review the command" }),
  ).toContainText("admit-");
  await form.getByRole("button", { name: "Send exactly this command" }).focus();
  await page.keyboard.press("Enter");
}

/** The receipt or refusal of the latest command this view sent. */
export const latest = (page: Page) =>
  jobsView(page).getByRole("region", { name: "Latest job command" });

export async function axeViolations(page: Page) {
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

/** How far the document is wider than a 320 px viewport. */
export async function overflowAt320(page: Page) {
  await page.setViewportSize({ width: 320, height: 800 });
  return page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
}

/** Controls of the view smaller than the 44 by 44 px target. */
export async function smallTargets(page: Page) {
  return page.evaluate(() =>
    [
      ...document.querySelectorAll(
        ".jobs button, .jobs input, .jobs select, .jobs textarea",
      ),
    ]
      .filter((el) => {
        const { width, height } = el.getBoundingClientRect();
        return width > 0 && (width < 44 || height < 44);
      })
      .map((el) => el.outerHTML.slice(0, 80)),
  );
}
