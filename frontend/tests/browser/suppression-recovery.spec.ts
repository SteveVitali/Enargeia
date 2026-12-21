import axe from "axe-core";
import type { Locator, Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The mounted C201-UI17 suppression and recovery view under
// `/workbench/operations`, driven by the signed-in owner against the browser
// server's in-process F6 authority (seeded synthetic lineage, a proposed
// barrier B-1 and a queued run RUN-1; injected fixture current control and
// grants: engineered evidence only, never runtime, witness or human evidence).
// Each step's direct HTTP read with the same session shows that the view and
// the API reach one handler, principal and receipt.
test.describe.configure({ timeout: 180_000 });

const BUDGET = "containment-root";
const panel = (page: Page) =>
  page.getByRole("region", { name: "Suppression and recovery" });

async function direct(page: Page, origin: string, path: string) {
  const token = await page
    .locator('meta[name="csrf-token"]')
    .getAttribute("content");
  return page.context().request.get(origin + path, {
    headers: { Origin: origin, "X-CSRF-Token": token! },
  });
}

/** Review then send by keyboard: native buttons reached and pressed. */
async function reviewAndSend(form: Locator, review: string) {
  await form.getByRole("button", { name: review }).focus();
  await form.page().keyboard.press("Enter");
  const shown = form.getByRole("region", { name: "Review the command" });
  await expect(shown).toContainText("admit-");
  await shown
    .getByRole("button", { name: "Send exactly this command" })
    .focus();
  await form.page().keyboard.press("Enter");
}

async function receipt(page: Page) {
  const region = panel(page).getByRole("region", {
    name: "Latest containment command",
  });
  await expect(
    region.getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  return region;
}

test("without the provenance authority the view is blocked and every UI17 route refused", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/operations");
  await expect(panel(page)).toContainText(
    "Suppression and recovery are unavailable: the provenance authority is not connected.",
  );
  const refused = await direct(page, server.origin, "/v1/engine/recovery-runs");
  expect(refused.status()).toBe(503);
  expect(refused.headers()["content-type"]).toBe(commandWire.problem);
});

test("empty first use, plan, impact, containment and a moved head, with API parity", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await server.command({
    op: "connect_containment",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/operations");
  await expect(panel(page)).toContainText("No records in your recovery plans");

  // A new recovery plan from empty.
  const plan = panel(page).getByRole("group", { name: "New recovery plan" });
  const fields: [string, string][] = [
    ["Plan name", "rehearsed-restore"],
    ["Version", "1"],
    ["Deployment", "deployment-synthetic"],
    ["Backup ID", "backup-1"],
    ["Backup digest", "a".repeat(64)],
    ["Backup point (UTC, ISO 8601)", "2030-01-01T00:00:00Z"],
    ["Expected schema digest", "b".repeat(64)],
    ["Expected release digest", "c".repeat(64)],
    ["Old incarnation", "inc-1"],
    ["New incarnation", "inc-2"],
    ["Retention disposition ID", "RD-keep"],
    ["Retention disposition version", "1"],
    ["Retention disposition digest", "d".repeat(64)],
    ["Witness endpoint ID", "witness-1"],
    ["Original intent frontier ID", "frontier-1"],
    ["Required controls (comma-separated)", "current_barriers_applied"],
    ["Maximum elapsed time (ms)", "45000"],
    [
      "Scope references (Kind/ID, comma-separated, optional)",
      "ControlScope/scope-a",
    ],
    [
      "Negative canaries (Kind/ID, comma-separated, optional)",
      "Canary/withdrawn-body",
    ],
    ["Budget root", BUDGET],
    ["Reason", "Plan a synthetic restore"],
  ];
  for (const [label, value] of fields)
    await plan.getByLabel(label, { exact: true }).fill(value);
  const planSent = page.waitForRequest(
    (r) =>
      r.method() === "POST" && r.url().endsWith("/v1/engine/recovery-plans"),
  );
  await reviewAndSend(plan, "Review the recovery plan");
  // The view sends exactly what the operator entered: no filled-in digest,
  // witness, frontier, control, elapsed bound or reference list (ADR-133 §9).
  const planInput = ((await planSent).postDataJSON() as { input: unknown })
    .input as Record<string, unknown>;
  expect(planInput).toMatchObject({
    witness_endpoint_ref: { kind: "WitnessEndpoint", id: "witness-1" },
    original_frontier_ref: { kind: "IntentFrontier", id: "frontier-1" },
    required_controls: ["current_barriers_applied"],
    max_elapsed_ms: 45000,
    retention_disposition_ref: {
      id: "RD-keep",
      version: "1",
      digest: "d".repeat(64),
    },
    scope_refs: [{ kind: "ControlScope", id: "scope-a" }],
    negative_canary_refs: [{ kind: "Canary", id: "withdrawn-body" }],
    positive_canary_refs: [],
  });
  expect(JSON.stringify(planInput)).not.toContain("0".repeat(64));
  await receipt(page);
  await panel(page)
    .getByRole("button", { name: "Read recovery plans again" })
    .click();
  const table = panel(page).getByRole("table", {
    name: "Recovery plans and what a restore still lacks",
  });
  await expect(table).toContainText("rehearsed-restore");
  await expect(table).toContainText("restore manifest unavailable");
  await expect(table).toContainText("backup copy adapter missing");
  const api = await direct(page, server.origin, "/v1/engine/recovery-runs");
  expect(api.status()).toBe(200);
  const listed = (await api.json()) as {
    items: { plan: { name: string }; operation: { state: string } }[];
  };
  expect(listed.items.map((i) => i.plan.name)).toEqual(["rehearsed-restore"]);
  await expect(table.locator('[data-field="receipt-state"]')).toHaveText(
    listed.items[0]!.operation.state,
  );

  // Impact without a semantic impact owner: partial, never complete.
  const impact = panel(page).getByRole("group", {
    name: "Inspect lineage impact",
  });
  await impact.getByLabel("Root ID").fill("LM-A");
  await impact.getByLabel("Root version (optional)").fill("1");
  const review = impact.getByRole("button", {
    name: "Review the impact command",
  });
  await impact.getByLabel("Budget root").fill(BUDGET);
  await impact.getByLabel("Reason").fill("Inspect what depends on LM-A");
  // A version without its digest, or no knowledge cut: nothing to review.
  await expect(review).toBeDisabled();
  await impact
    .getByLabel("Root digest (with a version: 64 hex)")
    .fill("e".repeat(64));
  await expect(review).toBeDisabled();
  await impact.getByLabel("Knowledge cut ID").fill("cut-1");
  const impactSent = page.waitForRequest(
    (r) =>
      r.method() === "POST" && r.url().endsWith("/v1/engine/lineage-impact"),
  );
  await reviewAndSend(impact, "Review the impact command");
  const impactInput = ((await impactSent).postDataJSON() as { input: unknown })
    .input as Record<string, unknown>;
  expect(impactInput).toMatchObject({
    root_refs: [{ id: "LM-A", version: "1", digest: "e".repeat(64) }],
    cut_ref: { kind: "KnowledgeCut", id: "cut-1" },
  });
  await expect(await receipt(page)).toContainText("partial");

  // Install the proposed barrier at its inspected version.
  const contain = panel(page).getByRole("group", {
    name: "Contain: install a barrier or advance a run",
  });
  await contain.getByLabel("Target ID").fill("B-1");
  await contain
    .getByLabel("Inspected version (barrier version or run revision)")
    .fill("1");
  await contain.getByLabel("Inspected digest (64 hex)").fill("f".repeat(64));
  await contain
    .getByLabel("Control basis kind (optional)")
    .fill("ContainmentProbe");
  await contain.getByLabel("Control basis ID (optional)").fill("probe-1");
  await contain.getByLabel("Budget root").fill(BUDGET);
  await contain.getByLabel("Reason").fill("Contain resource R1");
  const containSent = page.waitForRequest(
    (r) =>
      r.method() === "POST" &&
      r.url().endsWith("/v1/engine/containment-commands"),
  );
  await reviewAndSend(contain, "Review the containment command");
  expect(
    ((await containSent).postDataJSON() as { input: unknown }).input,
  ).toEqual({
    target_ref: {
      schema_uri: "urn:enargeia:phase2:E201:contracts:1",
      kind: "ServingBarrier",
      id: "B-1",
    },
    checkpoint_ref: {
      schema_uri: "urn:enargeia:phase2:E201:contracts:1",
      kind: "ServingBarrier",
      id: "B-1",
      version: "1",
      digest: "f".repeat(64),
    },
    basis_refs: [
      {
        schema_uri: "urn:enargeia:phase2:E201:contracts:1",
        kind: "ContainmentProbe",
        id: "probe-1",
      },
    ],
  });
  const installed = await receipt(page);
  await expect(installed).toContainText("partial");
  await expect(installed).toContainText("B-1");

  // The same version again: the head moved, refused as a conflict; draft kept.
  await reviewAndSend(contain, "Review the containment command");
  const refusal = panel(page).getByRole("region", { name: "Command refused" });
  await expect(refusal).toContainText("Your draft is kept");
  await expect(contain.getByLabel("Target ID")).toHaveValue("B-1");

  // A run without layer consumers stays open: running, never completed.
  await contain
    .getByRole("combobox", { name: /^Target/ })
    .selectOption("PropagationRun");
  await contain.getByLabel("Target ID").fill("RUN-1");
  await contain
    .getByLabel("Inspected version (barrier version or run revision)")
    .fill("1");
  await reviewAndSend(contain, "Review the containment command");
  await expect(await receipt(page)).toContainText("running");

  await page.evaluate(axe.source);
  const violations = await page.evaluate(async () =>
    (
      await window.axe.run(document, {
        runOnly: {
          type: "tag",
          values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"],
        },
      })
    ).violations.map((v) => v.id),
  );
  expect(violations).toEqual([]);
  // 320 CSS-pixel reflow: no page-wide horizontal scroll.
  await page.setViewportSize({ width: 320, height: 800 });
  expect(
    await page.evaluate(
      () =>
        document.documentElement.scrollWidth <=
        document.documentElement.clientWidth,
    ),
  ).toBe(true);
});

test("a revoked control permission refuses containment before any review", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await server.command({
    op: "connect_containment",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/operations");
  await server.command({
    op: "revoke_containment",
    permission: "engine.operations.control",
  });
  const contain = panel(page).getByRole("group", {
    name: "Contain: install a barrier or advance a run",
  });
  await contain.getByLabel("Target ID").fill("B-1");
  await contain
    .getByLabel("Inspected version (barrier version or run revision)")
    .fill("1");
  await contain.getByLabel("Inspected digest (64 hex)").fill("f".repeat(64));
  await contain.getByLabel("Budget root").fill(BUDGET);
  await contain.getByLabel("Reason").fill("Contain resource R1");
  await contain
    .getByRole("button", { name: "Review the containment command" })
    .click();
  await expect(contain).toContainText(/not permit|forbidden|denied/i);
});
