import axe from "axe-core";
import type { Browser, Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, newMailbox, newPassword, test } from "./support/fixtures.ts";
import type { AccountFlows } from "./support/account-flows.ts";
import type { WorkbenchServer } from "./support/workbench-server.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The mounted `/workbench/meaning` ONT-REG view and the `/workbench/operations`
// ARCH-C01 inventory, driven by the signed-in author, an independent reviewer
// and an independent operator who activates (separate accounts) against the browser server's in-process
// ontology registry (injected fixture current control and grants: engineered
// evidence only, never runtime, witness or human evidence). Each step's direct
// HTTP read with the same session shows the view and the API use one handler,
// principal, version, digest and transport head.
test.describe.configure({ timeout: 180_000 });

const BUDGET = "ontology-root";
const registry = (page: Page) =>
  page.getByRole("region", { name: "Ontology registry" });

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

/** A second signed-in account (the independent reviewer), connected. */
async function reviewer(
  browser: Browser,
  server: WorkbenchServer,
  flows: AccountFlows,
) {
  const context = await browser.newContext();
  const page = await context.newPage();
  const mailbox = newMailbox();
  const first = newPassword("ascii", "🌍");
  await flows.signUp(page, mailbox, first);
  await flows.verify(page, mailbox);
  const password = newPassword("ascii");
  await flows.setPassword(page, mailbox, password, "2");
  await flows.signIn(page, mailbox, password);
  await page
    .getByRole("link", { name: "Continue to workbench", exact: true })
    .click();
  await server.command({ op: "connect_ontology", mailbox, password });
  return { context, page };
}

/** Send the reviewed command in `form`: review, then send exactly it. */
async function reviewAndSend(page: Page, form: ReturnType<Page["getByRole"]>) {
  const review = form.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .click();
}

async function register(page: Page, moduleId: string, family: string) {
  const editor = registry(page).getByRole("group", {
    name: "Register a new module",
  });
  await editor.getByLabel("Module ID").fill(moduleId);
  await editor.getByLabel("New version").fill("1");
  await editor
    .getByRole("checkbox", { name: new RegExp(`^${family} `) })
    .check();
  await editor.getByRole("button", { name: "Add a type" }).click();
  await editor.getByLabel("Type ID").fill("record");
  await editor.getByLabel("Grain (identity policy)").fill("record");
  await editor
    .getByLabel("Definition")
    .first()
    .fill("A source-described record.");
  await editor.getByRole("button", { name: "Add a predicate" }).click();
  const predicate = editor.getByRole("group", { name: "Predicate 1" });
  await predicate.getByLabel("Predicate ID").fill("status");
  await predicate.getByLabel("Definition").fill("The record's coded status.");
  await predicate.getByLabel("Subject type").selectOption("record");
  await predicate.getByLabel("Value: literal type").selectOption("concept");
  await predicate.getByLabel("Cardinality").selectOption("one");
  await predicate.getByLabel("Temporal mode").selectOption("state_interval");
  await editor.getByLabel("Budget root").last().fill(BUDGET);
  await editor.getByLabel("Reason").last().fill("Register a synthetic module");
  // Keyboard: the review is a native button reached and pressed.
  await editor
    .getByRole("button", { name: "Review the registration command" })
    .focus();
  await page.keyboard.press("Enter");
  await reviewAndSend(page, editor);
  await expect(
    registry(page).getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
}

async function lifecycle(page: Page, label: string) {
  const form = registry(page).getByRole("group", { name: label, exact: true });
  await form.getByLabel("Budget root").fill(BUDGET);
  await form.getByLabel("Reason").fill(`${label} of the synthetic module`);
  await form
    .getByRole("button", { name: `Review the ${label.toLowerCase()} command` })
    .click();
  return form;
}

async function inspect(page: Page, origin: string, moduleId: string) {
  await page.goto(origin + "/workbench/meaning");
  await registry(page)
    .getByRole("button", { name: `Inspect module ${moduleId}` })
    .click();
  await expect(
    page.getByRole("heading", { name: `Module ${moduleId}` }),
  ).toBeVisible();
}

/** The view's lifecycle, digest and transport head equal the direct read's. */
async function sameAsApi(page: Page, origin: string, moduleId: string) {
  const answer = await direct(
    page,
    origin,
    "/v1/engine/ontology/modules/" + moduleId,
  );
  expect(answer.status()).toBe(200);
  const { state } = await answer.json();
  const detail = registry(page);
  await expect(detail.locator('[data-field="lifecycle"]')).toHaveText(
    state.lifecycle,
  );
  await expect(detail.locator('[data-field="digest"]')).toHaveText(
    state.ref.digest,
  );
  await expect(detail.locator('[data-field="etag"]')).toHaveText(state.etag);
  return state;
}

test("without the registry owner the view is blocked, the families shown, every route refused", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/meaning");
  await expect(registry(page)).toContainText(
    "The ontology registry is unavailable: its owner is not connected.",
  );
  const families = registry(page).getByRole("table", {
    name: "Ontology families (H1–H8)",
  });
  await expect(families.getByRole("row")).toHaveCount(9);
  await expect(families).toContainText("held: design only");
  const applications = registry(page).getByRole("table", {
    name: "Research applications (D1–D8; not ontology families)",
  });
  await expect(applications).toContainText(
    "cross-domain record and change service over every family",
  );
  for (const path of [
    "/v1/engine/ontology/modules",
    "/v1/engine/ontology/modules/permits",
    "/v1/engine/capabilities",
    "/v1/engine/components",
  ]) {
    const refused = await direct(page, server.origin, path);
    expect(refused.status(), path).toBe(503);
    expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  }
});

test("an author registers, a reviewer approves and an operator activates, with view and API parity", async ({
  owner,
  server,
  browser,
  accountFlows,
}) => {
  const { page } = owner;
  const other = await reviewer(browser, server, accountFlows);
  const third = await reviewer(browser, server, accountFlows);
  try {
    await page.goto(server.origin + "/workbench/meaning");
    await expect(registry(page)).toContainText(
      "No records in the registered modules",
    );
    await register(page, "permits", "H3");
    await inspect(page, server.origin, "permits");
    const draft = await sameAsApi(page, server.origin, "permits");
    expect(draft.lifecycle).toBe("draft");
    await expect(
      registry(page).locator('[data-field="classification"]'),
    ).toContainText("Initial");
    // The author may not review their own version: blocked, with its reason.
    await expect(
      registry(page).locator('[data-action="ont_reg_6"]'),
    ).toContainText("blocked (independent review required)");

    await inspect(other.page, server.origin, "permits");
    await sameAsApi(other.page, server.origin, "permits");
    const review = await lifecycle(other.page, "Review");
    await reviewAndSend(other.page, review);
    await expect(
      registry(other.page).getByRole("region", { name: "Command receipt" }),
    ).toBeVisible();
    await inspect(other.page, server.origin, "permits");
    expect(
      (await sameAsApi(other.page, server.origin, "permits")).lifecycle,
    ).toBe("reviewed");
    // The reviewer who approved may not also activate.
    await expect(
      registry(other.page).locator('[data-action="ont_reg_7"]'),
    ).toContainText("blocked (independent approval required)");
    await inspect(third.page, server.origin, "permits");
    const activation = await lifecycle(third.page, "Activation");
    await reviewAndSend(third.page, activation);
    await expect(
      registry(third.page).getByRole("region", { name: "Command receipt" }),
    ).toBeVisible();
    await inspect(other.page, server.origin, "permits");
    expect(
      (await sameAsApi(other.page, server.origin, "permits")).lifecycle,
    ).toBe("active");
    await expect(
      registry(other.page).locator('[data-field="active"]'),
    ).toHaveText("1");
    const history = registry(other.page).getByRole("table", {
      name: "History",
    });
    await expect(history).toContainText("review: approve");
    await expect(history).toContainText("activate");
    // The author sees the same state and head.
    await inspect(page, server.origin, "permits");
    await sameAsApi(page, server.origin, "permits");
    expect(await axeViolations(other.page)).toEqual([]);
  } finally {
    await other.context.close();
    await third.context.close();
  }
});

test("a held family, revoked rights and a changed policy epoch are refused visibly", async ({
  owner,
  server,
  browser,
  accountFlows,
}) => {
  const { page } = owner;
  const other = await reviewer(browser, server, accountFlows);
  const third = await reviewer(browser, server, accountFlows);
  try {
    await page.goto(server.origin + "/workbench/meaning");
    await register(page, "filings", "H8");
    await inspect(other.page, server.origin, "filings");
    const review = await lifecycle(other.page, "Review");
    await reviewAndSend(other.page, review);
    await expect(
      registry(other.page).getByRole("region", { name: "Command receipt" }),
    ).toBeVisible();
    await inspect(third.page, server.origin, "filings");
    await expect(
      registry(third.page).locator('[data-action="ont_reg_7"]'),
    ).toContainText("blocked (horizon held)");
    await expect(registry(third.page)).toContainText(
      "Activation: blocked (horizon held).",
    );
    await inspect(other.page, server.origin, "filings");

    // A command prepared before the policy epoch changes is refused as stale.
    const retire = await lifecycle(other.page, "Retirement");
    // The command is fixed (its precondition read) before the epoch moves.
    await expect(
      retire.getByRole("region", { name: "Review the command" }),
    ).toContainText("admit-");
    await server.command({ op: "advance_meaning_epoch" });
    await reviewAndSend(other.page, retire);
    await expect(
      registry(other.page).getByRole("region", { name: "Command refused" }),
    ).toContainText("412 stale_version");

    // Revoking the review permission disables the action at the next read.
    await server.command({
      op: "revoke_meaning",
      permission: "engine.meaning.retire",
    });
    await inspect(other.page, server.origin, "filings");
    await expect(
      registry(other.page).locator('[data-action="ont_reg_9"]'),
    ).toContainText("disabled (permission denied)");
  } finally {
    await other.context.close();
    await third.context.close();
  }
});

test("a lost answer is outcome unknown, looked up, never retried with a new key", async ({
  owner,
  server,
  browser,
  accountFlows,
}) => {
  const { page } = owner;
  const other = await reviewer(browser, server, accountFlows);
  try {
    await page.goto(server.origin + "/workbench/meaning");
    await server.command({ op: "lose_ontology_answer" });
    const editor = registry(page).getByRole("group", {
      name: "Register a new module",
    });
    await editor.getByLabel("Module ID").fill("organizations");
    await editor.getByLabel("New version").fill("1");
    await editor.getByRole("checkbox", { name: /^H1 / }).check();
    await editor.getByLabel("Budget root").last().fill(BUDGET);
    await editor.getByLabel("Reason").last().fill("Register organizations");
    await editor
      .getByRole("button", { name: "Review the registration command" })
      .click();
    await reviewAndSend(page, editor);
    const unknown = registry(page).getByRole("region", {
      name: "Outcome unknown",
    });
    await expect(unknown).toBeVisible();
    await unknown.getByRole("button", { name: "Look up the outcome" }).click();
    await expect(unknown).toContainText("unknown");
    await expect(
      unknown.getByRole("button", {
        name: "Resend exactly the original command",
      }),
    ).toHaveCount(0);
  } finally {
    await other.context.close();
  }
});

test("the inventory shows what this runtime serves, with component state and health", async ({
  owner,
  server,
  browser,
  accountFlows,
}) => {
  const { page } = owner;
  const other = await reviewer(browser, server, accountFlows);
  try {
    await page.goto(server.origin + "/workbench/operations");
    const inventory = page.getByRole("region", {
      name: "Capabilities and components",
    });
    const capabilities = await (
      await direct(page, server.origin, "/v1/engine/capabilities")
    ).json();
    const ont = capabilities.items.find(
      (c: { capability_id: string }) => c.capability_id === "ONT-REG",
    );
    expect(ont.feature_state).toBe("supported");
    await expect(
      inventory.locator('[data-capability="ONT-REG"] [data-field="feature"]'),
    ).toHaveText("supported");
    await inventory
      .getByRole("button", { name: "Inspect component serving" })
      .click();
    const component = await (
      await direct(page, server.origin, "/v1/engine/components/serving")
    ).json();
    await expect(
      inventory.locator('[data-field="component-state"]'),
    ).toHaveText(component.state.lifecycle);
    await expect(inventory.locator('[data-field="health"]')).toContainText(
      "synthetic: not a measurement",
    );
    expect(await axeViolations(page)).toEqual([]);
  } finally {
    await other.context.close();
  }
});
