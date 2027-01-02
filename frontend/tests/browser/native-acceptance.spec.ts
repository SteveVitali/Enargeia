import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The mounted `/workbench/catalog` coverage and native acceptance view
// (C201-UI13), driven by the signed-in owner against the browser server's
// in-process native intake over two staged intakes of finished fixture runs (a
// complete comparable frame, and a frame whose one key was read twice with two
// statuses). Each proposal is a kernel child job of the run's budget root in a
// throwaway PostgreSQL installation; the server's `decide_native_acceptance`
// op is the one scheduler. Nothing contacts a source. Engineered evidence only,
// never runtime, source or human evidence. Each step's direct HTTP read with
// the same session shows the view and the API use one handler.
test.describe.configure({ timeout: 180_000 });
test.use({ actionTimeout: 15_000 });

const panel = (page: Page) =>
  page.getByRole("region", { name: "Coverage and native acceptance" });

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

async function propose(
  page: Page,
  input: Record<string, unknown>,
  root: string,
) {
  const view = panel(page);
  await view.getByLabel("Operation").selectOption("c201_ui13_7");
  await view
    .getByLabel("Input (closed E201 document)")
    .fill(JSON.stringify(input));
  await view.getByLabel("Budget root").fill(root);
  await view
    .getByLabel("Reason", { exact: true })
    .fill("Synthetic native acceptance fixture");
  await view
    .getByRole("button", { name: "Review the command", exact: true })
    .click();
  const review = view.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .click();
}

test("without the native acceptance owner the view is blocked and every read refused", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/catalog");
  await expect(panel(page)).toContainText(
    "the native acceptance owner is not connected",
  );
  for (const path of [
    "/v1/engine/coverage",
    "/v1/engine/acceptance-decisions/x/history",
    "/v1/engine/native-batches/x",
  ]) {
    const refused = await direct(page, server.origin, path);
    expect(refused.status(), path).toBe(503);
    expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  }
});

test("a proposal is decided by its job and its decision, history and batch read back", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_native_acceptance",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/catalog");
  const view = panel(page);
  expect(await axeViolations(page)).toEqual([]);

  // No decision yet: the decision list is an empty frame.
  await view.getByLabel("Collection").selectOption("acceptance-decisions");
  await expect(view).toContainText("No records");

  // The complete frame's coverage offers the proposal; the batch is not stored.
  await view.getByLabel("Collection").selectOption("coverage");
  await view.getByLabel("Identifier").fill(seeded.complete.coverage);
  const record = view.getByRole("region", { name: "Selected record" });
  await expect(
    record.getByRole("button", { name: "c201_ui13_7" }),
  ).toBeEnabled();
  const missing = await direct(
    page,
    server.origin,
    `/v1/engine/native-batches/${seeded.complete.batch}`,
  );
  expect(missing.status()).toBe(404);
  await propose(page, seeded.complete.input, seeded.root);
  const receipt = view.getByRole("region", { name: "Command receipt" });
  await expect(receipt).toContainText("waiting");

  // The scheduler decides it: accept_comparable, and the batch is stored.
  expect(
    (await server.command({ op: "decide_native_acceptance" })).decided,
  ).toBe(1);
  await view.getByLabel("Collection").selectOption("acceptance-decisions");
  await view.getByLabel("Identifier").fill(seeded.complete.decision);
  await expect(record).toContainText("accept_comparable");
  const history = await (
    await direct(
      page,
      server.origin,
      `/v1/engine/coverage/${seeded.complete.coverage}/history`,
    )
  ).json();
  expect(history.items.map((e: { action: string }) => e.action)).toEqual([
    "assessed",
    "decided:accept_comparable",
  ]);
  await view.getByLabel("Collection").selectOption("native-batches");
  await view.getByLabel("Identifier").fill(seeded.complete.batch);
  await expect(record).toContainText('"complete_in_frame"');
  await expect(record).toContainText('"store"');
  expect(await axeViolations(page)).toEqual([]);

  // A conflicting frame's proposal that expected no head is stale: its job
  // refuses it, nothing is written and the proposal is offered again.
  await view.getByLabel("Collection").selectOption("coverage");
  await view.getByLabel("Identifier").fill(seeded.conflicting.coverage);
  await expect(view.getByRole("list", { name: "Omissions" })).toContainText(
    "blocked:comparable frame",
  );
  await propose(page, seeded.conflicting.input, seeded.root);
  await expect(receipt).toContainText(seeded.conflicting.batch);
  expect(
    (await server.command({ op: "decide_native_acceptance" })).decided,
  ).toBe(1);
  const stale = await direct(
    page,
    server.origin,
    `/v1/engine/acceptance-decisions/${seeded.conflicting.decision}`,
  );
  expect(stale.status()).toBe(404);
  await view.getByLabel("Identifier").fill("");
  await view.getByLabel("Identifier").fill(seeded.conflicting.coverage);
  await expect(
    record.getByRole("button", { name: "c201_ui13_7" }),
  ).toBeEnabled();

  // Named against the current head, it is accepted as positive observations
  // only: the batch reads partial, never complete in its frame.
  const head = {
    schema_uri:
      "urn:enargeia:phase2:c201:candidate:1#/$defs/NativeAcceptedBatchV2",
    kind: "NativeAcceptedBatchV2",
    id: seeded.complete.batch,
  };
  await propose(
    page,
    { ...seeded.conflicting.input, expected_native_head_ref: head },
    seeded.root,
  );
  await expect(receipt).toContainText(seeded.conflicting.batch);
  expect(
    (await server.command({ op: "decide_native_acceptance" })).decided,
  ).toBe(1);
  await view.getByLabel("Collection").selectOption("native-batches");
  await view.getByLabel("Identifier").fill(seeded.conflicting.batch);
  await expect(record).toContainText("(partial)");
  await expect(view.getByRole("list", { name: "Omissions" })).toContainText(
    "positive observation only",
  );
});

test("a lost answer is outcome unknown and is never resent as new", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_native_acceptance",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await server.command({ op: "lose_native_acceptance_answer" });
  await page.goto(server.origin + "/workbench/catalog");
  const view = panel(page);
  await propose(page, seeded.complete.input, seeded.root);
  const unknown = view.getByRole("region", { name: "Outcome unknown" });
  await expect(unknown).toBeVisible();
  await unknown.getByRole("button", { name: "Look up the outcome" }).click();
  await expect(unknown).toContainText("unknown");
  await expect(
    unknown.getByRole("button", {
      name: "Resend exactly the original command",
    }),
  ).toHaveCount(0);
});
