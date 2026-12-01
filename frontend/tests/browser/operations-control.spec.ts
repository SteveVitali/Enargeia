import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The mounted `/workbench/operations` barrier and recovery views, driven by
// the signed-in owner against the browser server's operations owner over an
// in-memory control state (injected fixture current control: engineered
// evidence only, never runtime, witness or human evidence). The same session's
// direct HTTP reads show the UI and the API use one handler, principal, scope,
// receipt and head.
test.describe.configure({ timeout: 120_000 });

const operations = (page: Page) =>
  page.getByRole("region", { name: "Barriers and recovery" });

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
    op: "connect_operations",
    mailbox: owner.mailbox,
    password: owner.password,
  });
}

/** Fill and send one control command for `scope-a` from the mounted form. */
async function sendControl(page: Page, server: Server) {
  const { ref } = await server.command({
    op: "prepare_control",
    scope: "scope-a",
    action: "restrict",
    available: false,
  });
  const form = operations(page).getByRole("group", {
    name: "Change current control",
  });
  await form.getByLabel("Control request ID").fill(ref.id);
  await form.getByLabel("Control request version").fill(ref.version);
  await form.getByLabel("Control request digest").fill(ref.digest);
  await form.getByLabel("Budget root").fill("operations-root");
  await form.getByLabel("Reason").fill("Contain scope a");
  // Keyboard: the review is a native button reached and pressed.
  await form
    .getByRole("button", { name: "Review the control command" })
    .focus();
  await page.keyboard.press("Enter");
  const review = form.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .click();
}

async function receiptId(page: Page) {
  const receipt = operations(page).getByRole("region", {
    name: "Command receipt",
  });
  await expect(receipt).toBeVisible();
  return (await receipt.getByRole("heading").textContent())!.replace(
    "Receipt ",
    "",
  );
}

test("without the controller the view is blocked and every operations route refuses", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/operations");
  await expect(operations(page)).toContainText(
    "the current-control controller is not connected",
  );
  await expect(operations(page).getByRole("button")).toHaveCount(0);
  for (const path of [
    "/v1/engine/barriers",
    "/v1/engine/recovery",
    "/v1/engine/barriers/scope-a",
  ]) {
    const refused = await direct(page, server.origin, path);
    expect(refused.status(), path).toBe(503);
    expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  }
});

test("a control command through the view and direct HTTP show one receipt, phase and history", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await connect(server, owner);
  await page.goto(server.origin + "/workbench/operations");
  const view = operations(page);
  await view.getByRole("button", { name: "Inspect scope scope-a" }).click();
  await expect(view.locator("[data-field='phase']")).toHaveText("available");
  await expect(view.locator("[data-field='generation']")).toHaveText("0");
  await expect(view.locator("[data-field='floor']")).toContainText(
    "No recovery floor",
  );
  await expect(view.locator("[data-action='arch_c16_4']")).toContainText(
    "unsupported (impact provider unavailable)",
  );
  await expect(view.getByText("this history")).toBeVisible();
  await sendControl(page, server);
  const operationId = await receiptId(page);
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toContainText("succeeded");
  await expect(view.locator("[data-field='phase']")).toHaveText("denied");
  await expect(view.locator("[data-field='generation']")).toHaveText("1");
  const row = view.getByRole("table").getByRole("row").nth(1);
  await expect(row).toContainText("restrict (completed)");
  await expect(row).toContainText(operationId);
  const receipt = await (
    await direct(
      page,
      server.origin,
      commandWire.routes.e201_ops_1.path.replace("{id}", operationId),
    )
  ).json();
  expect(receipt.state).toBe("succeeded");
  const inspected = await (
    await direct(page, server.origin, "/v1/engine/barriers/scope-a")
  ).json();
  expect(inspected.state.lifecycle).toBe("denied");
  expect(inspected.document.current_generation).toBe(1);
  const history = await (
    await direct(page, server.origin, "/v1/engine/barriers/scope-a/history")
  ).json();
  expect(history.items[0].operation_id).toBe(operationId);
  expect(await axeViolations(page)).toEqual([]);
});

test("a lost witness answer is outcome unknown, stays denied and blocks further control", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await connect(server, owner);
  await page.goto(server.origin + "/workbench/operations");
  const view = operations(page);
  await view.getByRole("button", { name: "Inspect scope scope-a" }).click();
  await server.command({ op: "lose_control_answer" });
  await sendControl(page, server);
  const operationId = await receiptId(page);
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toContainText("outcome_unknown");
  await expect(view.locator("[data-field='phase']")).toHaveText(
    "pending_unknown",
  );
  await expect(view.locator("[data-action='arch_c16_5']")).toContainText(
    "blocked (open intent)",
  );
  await expect(
    view.getByRole("group", { name: "Change current control" }),
  ).toHaveCount(0);
  await expect(view.locator("div[data-state='blocked']")).toContainText(
    "open intent",
  );
  const receipt = await (
    await direct(
      page,
      server.origin,
      commandWire.routes.e201_ops_1.path.replace("{id}", operationId),
    )
  ).json();
  expect(receipt.state).toBe("outcome_unknown");
  const inspected = await (
    await direct(page, server.origin, "/v1/engine/barriers/scope-a")
  ).json();
  expect(inspected.state.lifecycle).toBe("pending_unknown");
});

const DIGEST = "c".repeat(64);
const ref = (kind: string, id: string) => ({
  schema_uri: "urn:enargeia:phase2:E201:fixture-state:2",
  kind,
  id,
});
const draft = {
  name: "nightly",
  version: "1",
  expected_previous: null,
  plan: {
    name: "nightly plan",
    version: "1",
    expected_previous: null,
    deployment_id: "dep",
    backup_ref: ref("Backup", "b1"),
    backup_digest: DIGEST,
    backup_point: "2026-11-29T00:00:00Z",
    expected_schema_digest: DIGEST,
    expected_release_digest: DIGEST,
    old_incarnation: "inc-1",
    new_incarnation: "inc-2",
    // RB7 retires exactly the plan's scopes (ADR-116; the plan named none before).
    scope_refs: [
      ref("ControlScope", "scope-a"),
      ref("ControlScope", "scope-b"),
    ],
    network_isolation: true,
    witness_endpoint_ref: ref("Witness", "w1"),
    original_frontier_ref: ref("Frontier", "f1"),
    required_controls: ["deny"],
    retention_disposition_ref: ref("Retention", "r1"),
    negative_canary_refs: [],
    positive_canary_refs: [],
    max_elapsed_ms: 60000,
  },
  rehearsal_only: true,
  isolated_target_ref: ref("Target", "isolated"),
  failure_injections: ["stale_witness"],
  observe_metrics: ["lost_interval_ms"],
};

test("the actual scoped permission and a recovery rehearsal from empty to its decision", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await connect(server, owner);
  await server.command({ op: "revoke_control" });
  await page.goto(server.origin + "/workbench/operations");
  const view = operations(page);
  await view.getByRole("button", { name: "Inspect scope scope-b" }).click();
  await expect(view.locator("[data-action='arch_c16_5']")).toContainText(
    "disabled (permission denied)",
  );
  await expect(
    view.getByRole("group", { name: "Change current control" }),
  ).toHaveCount(0);
  await expect(view.getByText("the recovery rehearsals")).toBeVisible();
  const plan = view.getByRole("group", {
    name: "Propose a recovery rehearsal",
  });
  await plan
    .getByLabel("Rehearsal draft (JSON)")
    .fill('{"name": 1, "name": 2}');
  await plan.getByLabel("Budget root").fill("operations-root");
  await plan.getByLabel("Reason").fill("Rehearse the nightly recovery");
  await plan.getByRole("button", { name: "Review the proposal" }).click();
  await expect(plan.getByRole("alert")).toContainText("repeats a member name");
  await plan.getByLabel("Rehearsal draft (JSON)").fill(JSON.stringify(draft));
  await plan.getByRole("button", { name: "Review the proposal" }).click();
  await plan.getByRole("button", { name: "Send exactly this command" }).click();
  await receiptId(page);
  await view
    .getByRole("button", { name: "Inspect rehearsal nightly plan" })
    .click();
  await expect(view.locator("[data-field='recovery']")).toHaveText("proposed");
  await expect(view.locator("[data-action='arch_c15_5']")).toContainText(
    "blocked (restore readiness unavailable)",
  );
  await expect(view.getByRole("button", { name: /Cut over/ })).toHaveCount(0);
  const validate = view.getByRole("group", {
    name: "Validate the current version",
  });
  const decide = async () => {
    await validate.getByLabel("Budget root").fill("operations-root");
    await validate.getByLabel("Reason").fill("Read the recovery decision");
    await validate
      .getByRole("button", { name: "Review the validation" })
      .click();
    await validate
      .getByRole("button", { name: "Send exactly this command" })
      .click();
  };
  await decide();
  await expect(view.locator("[data-field='recovery']")).toHaveText(
    "validation blocked",
  );
  await expect(view.locator("[data-field='missing']")).toContainText(
    "recovery fence absent",
  );
  await server.command({ op: "fence_deployment" });
  await decide();
  await expect(view.locator("[data-field='recovery']")).toHaveText(
    "validated selective",
  );
  const listed = await (
    await direct(page, server.origin, "/v1/engine/recovery")
  ).json();
  expect(listed.items[0].missing_prerequisites).toContain("restore_readiness");
  expect(listed.items[0].operation.state).toBe("succeeded");
  expect(await axeViolations(page)).toEqual([]);
});

test("RB7 retirement and readmission is offered only under a reset-only decision, reviewed before it is sent, and says what it retired and readmitted", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await connect(server, owner);
  await page.goto(server.origin + "/workbench/operations");
  const view = operations(page);
  const plan = view.getByRole("group", {
    name: "Propose a recovery rehearsal",
  });
  await plan.getByLabel("Rehearsal draft (JSON)").fill(JSON.stringify(draft));
  await plan.getByLabel("Budget root").fill("operations-root");
  await plan.getByLabel("Reason").fill("Rehearse the nightly recovery");
  await plan.getByRole("button", { name: "Review the proposal" }).click();
  await plan.getByRole("button", { name: "Send exactly this command" }).click();
  await receiptId(page);
  await view
    .getByRole("button", { name: "Inspect rehearsal nightly plan" })
    .click();
  const readmit = view.getByRole("group", {
    name: "Retire every scope and readmit new scopes (RB7)",
  });
  await expect(readmit).toHaveCount(0); // no decision yet
  await server.command({ op: "reset_only_recovery" });
  const validate = view.getByRole("group", {
    name: "Validate the current version",
  });
  await validate.getByLabel("Budget root").fill("operations-root");
  await validate.getByLabel("Reason").fill("Read the recovery decision");
  await validate.getByRole("button", { name: "Review the validation" }).click();
  await validate
    .getByRole("button", { name: "Send exactly this command" })
    .click();
  await expect(view.locator("[data-field='recovery']")).toHaveText(
    "validated reset only",
  );
  await expect(view.locator("[data-action='arch_c15_5']")).toContainText(
    "available",
  );
  await expect(readmit).toContainText("inc-2");
  await expect(readmit.locator("[data-field='rb7-effect']")).toContainText(
    "(scope-a, scope-b) is retired for good",
  );
  await expect(readmit).toContainText("old history and replay are lost");
  await readmit.getByLabel("Budget root").fill("operations-root");
  await readmit.getByLabel("Reason").fill("Readmit from current authority");
  await readmit.getByRole("button", { name: "Review the readmission" }).click();
  await readmit
    .getByRole("button", { name: "Send exactly this command" })
    .click();
  await expect(view.locator("[data-field='recovery']")).toHaveText(
    "readmitted",
  );
  await expect(view.locator("[data-action='arch_c15_5']")).toContainText(
    "blocked (readmission completed)",
  );
  await expect(readmit).toHaveCount(0);
  const inspected = await (
    await direct(page, server.origin, "/v1/engine/recovery")
  ).json();
  expect(inspected.items[0].operation.operation_id).toBeTruthy();
  expect(inspected.items[0].operation.state).toBe("succeeded");
  const barriers = await (
    await direct(page, server.origin, "/v1/engine/barriers")
  ).json();
  // RB7 retired the plan's scopes and readmitted new ones: only those are barriers now.
  expect(barriers.items.map((i: { id: string }) => i.id)).toEqual([
    "scope-a.inc-2",
    "scope-b.inc-2",
  ]);
  await expect(view).toContainText(
    "reset and readmit: completed; retired scope-a, scope-b; readmitted scope-a.inc-2, scope-b.inc-2; old history and replay lost",
  );
  expect(await axeViolations(page)).toEqual([]);
});

test("the operations view reflows at 320 px with wide fonts and keeps 44 px targets", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await connect(server, owner);
  await page.goto(server.origin + "/workbench/operations");
  await operations(page)
    .getByRole("button", { name: "Inspect scope scope-a" })
    .click();
  await expect(operations(page).locator("[data-field='phase']")).toBeVisible();
  for (const [width, font, wide] of [
    [320, "100%", false],
    [720, "200%", false],
    [320, "100%", true],
    [720, "200%", true],
  ] as const) {
    await page.setViewportSize({ width, height: 900 });
    await page.evaluate(
      ([f, w]) => {
        document.documentElement.style.fontSize = f;
        const sheet = new CSSStyleSheet();
        if (w)
          sheet.replaceSync(
            '* { font-family: Verdana, "DejaVu Sans", sans-serif !important; letter-spacing: 0.02em !important; }',
          );
        document.adoptedStyleSheets = [sheet];
      },
      [font, wide] as const,
    );
    const conditions = `${width} px, ${font} text, ${wide ? "wide" : "platform"} fonts`;
    const measured = await page.evaluate(() => ({
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth,
      offenders: [...document.querySelectorAll(".operations *")]
        .filter((el) => el.getBoundingClientRect().right > innerWidth)
        .map((el) => el.tagName + ": " + el.textContent!.trim().slice(0, 40)),
      small: [
        ...document.querySelectorAll(
          ".operations button, .operations input, .operations textarea",
        ),
      ]
        .map((el) => el.getBoundingClientRect())
        .filter((r) => r.width > 0 && (r.width < 44 || r.height < 44)).length,
    }));
    expect(measured.offenders, conditions).toEqual([]);
    expect(measured.scrollWidth, conditions).toBeLessThanOrEqual(
      measured.innerWidth,
    );
    expect(measured.small, conditions).toBe(0);
  }
});
