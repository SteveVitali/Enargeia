import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The mounted `/workbench/catalog` refresh schedules (C201-UI08), acquisition
// runs (C201-UI09) and evidence (C201-UI11), driven by the signed-in owner
// against the browser server's in-process qualified stream (a scripted
// two-page fixture source behind SEC01's fixture resolver, dialer and TLS), the
// refresh and run registries and the fixture kernel bridge. The one scheduler
// is the server's `run_acquisition` op; nothing contacts a source. Engineered
// evidence only, never runtime, source or human evidence. Each step's direct
// HTTP read with the same session shows the view and the API use one handler.
test.describe.configure({ timeout: 180_000 });
test.use({ actionTimeout: 15_000 });

const BUDGET = "catalog-root";
const panel = (page: Page) =>
  page.getByRole("region", { name: "Refresh and acquisition" });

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

/** Review and send the panel's current command. */
async function send(page: Page) {
  const view = panel(page);
  await view.getByLabel("Budget root").fill(BUDGET);
  await view.getByLabel("Reason").fill("Synthetic refresh fixture");
  await view
    .getByRole("button", { name: "Review the command", exact: true })
    .click();
  const review = view.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .click();
}

test("without the acquisition owner the view is blocked and every read refused", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/catalog");
  await expect(panel(page)).toContainText(
    "the acquisition owner is not connected",
  );
  for (const path of [
    "/v1/engine/refresh-schedules",
    "/v1/engine/runs/x/checkpoints",
    "/v1/engine/evidence/x/availability",
  ]) {
    const refused = await direct(page, server.origin, path);
    expect(refused.status(), path).toBe(503);
    expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  }
});

test("a schedule's run is read through its checkpoints and the API answers the same", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_acquisition",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/catalog");
  const view = panel(page);
  await expect(view).toContainText("No records");
  expect(await axeViolations(page)).toEqual([]);

  // A schedule from its closed E201 draft.
  await view.getByLabel("Operation").selectOption("c201_ui08_4");
  await view
    .getByLabel("Input (closed E201 document)")
    .fill(JSON.stringify(seeded.schedule));
  await send(page);
  const receipt = view.getByRole("region", { name: "Command receipt" });
  await expect(receipt).toContainText("RefreshSchedule");
  const schedule = /refresh-schedule-[0-9a-f]{24}/.exec(
    (await receipt.textContent()) ?? "",
  )![0];
  await view.getByLabel("Identifier").fill(schedule);
  await expect(
    view.getByRole("region", { name: "Selected record" }),
  ).toContainText("active");
  await expect(view.getByRole("list", { name: "Omissions" })).toContainText(
    "never succeeded",
  );

  // Run now from the record's own action: its input is the exact head.
  await view.getByRole("button", { name: "c201_ui08_8" }).click();
  await send(page);
  await expect(receipt).toContainText("job-");
  await server.command({ op: "run_acquisition" });

  await view.getByLabel("Collection").selectOption("runs");
  const run = view.getByRole("button", { name: /^acquisition-run-/ });
  await run.click();
  const record = view.getByRole("region", { name: "Selected record" });
  await expect(record).toContainText("staged (available)");
  await expect(record).toContainText("absence:not seen during sweep");
  const runId = (await run.textContent())!;
  const read = await (
    await direct(page, server.origin, "/v1/engine/runs/" + runId)
  ).json();
  expect(read.state.lifecycle).toBe("staged");

  await view.getByLabel("Part").selectOption("checkpoints");
  await expect(record).toContainText('"page:2"');
  const checkpoint = await (
    await direct(page, server.origin, `/v1/engine/runs/${runId}/checkpoints`)
  ).json();
  expect(checkpoint.document.last_durable_unit).toBe("page:2");
  await expect(view.getByRole("table", { name: "History" })).toContainText(
    "run staged",
  );

  await view.getByLabel("Collection").selectOption("evidence");
  await view
    .getByRole("button", { name: /^evidence-/ })
    .first()
    .click();
  await expect(record).toContainText("original_response_bytes");
  expect(await axeViolations(page)).toEqual([]);
});

test("an entered identifier is one path segment of every read", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await server.command({
    op: "connect_acquisition",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/catalog");
  const view = panel(page);
  await expect(view).toContainText("No records");
  const paths: string[] = [];
  page.on("request", (r) => paths.push(new URL(r.url()).pathname));
  const encoded = page.waitForRequest((r) =>
    r.url().endsWith("/v1/engine/refresh-schedules/a%2F..%2Fb%3Fc%3Dd"),
  );
  await view.getByLabel("Identifier").fill("a/../b?c=d");
  await encoded;
  // never another path of the caller's own session
  expect(paths.filter((p) => p.includes("/a/") || p.endsWith("/b"))).toEqual(
    [],
  );
});

test("a lost answer is shown as an unknown outcome, never replayed as new", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_acquisition",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/catalog");
  const view = panel(page);
  await view.getByLabel("Operation").selectOption("c201_ui08_4");
  await view
    .getByLabel("Input (closed E201 document)")
    .fill(JSON.stringify(seeded.schedule));
  await send(page);
  const receipt = view.getByRole("region", { name: "Command receipt" });
  const schedule = /refresh-schedule-[0-9a-f]{24}/.exec(
    (await receipt.textContent()) ?? "",
  )![0];
  await view.getByLabel("Identifier").fill(schedule);
  await view.getByRole("button", { name: "c201_ui08_8" }).click();
  await server.command({ op: "lose_acquisition_answer" });
  await send(page);
  await expect(
    view.getByRole("region", { name: "Outcome unknown" }),
  ).toBeVisible();
  const runs = await (
    await direct(page, server.origin, "/v1/engine/runs")
  ).json();
  expect(runs.items).toHaveLength(1); // the effect happened once
});
