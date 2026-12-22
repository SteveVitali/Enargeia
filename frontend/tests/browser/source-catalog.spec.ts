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

// The mounted `/workbench/catalog` source catalog (C201-UI01 catalog inventory
// and C201-UI04 source groups) and the `/workbench/meaning` shared review
// decision form, driven by the signed-in owner and an independent reviewer
// (separate accounts) against the browser server's in-process catalog and
// review owner (injected fixture current control and grants: engineered
// evidence only, never runtime, source or human evidence). Each step's direct
// HTTP read with the same session shows the view and the API use one handler,
// version, digest and transport head.
test.describe.configure({ timeout: 180_000 });

const BUDGET = "catalog-root";
const panel = (page: Page) =>
  page.getByRole("region", { name: "Source catalog" });
const reviews = (page: Page) =>
  page.getByRole("region", { name: "Review decisions" });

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

async function connect(
  owner: {
    mailbox: string;
    password: string;
  },
  server: WorkbenchServer,
) {
  await server.command({
    op: "connect_catalog",
    mailbox: owner.mailbox,
    password: owner.password,
  });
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
  await flows.signUp(page, mailbox, newPassword("ascii", "🌍"));
  await flows.verify(page, mailbox);
  const password = newPassword("ascii");
  await flows.setPassword(page, mailbox, password, "2");
  await flows.signIn(page, mailbox, password);
  await page
    .getByRole("link", { name: "Continue to workbench", exact: true })
    .click();
  await connect({ mailbox, password }, server);
  return { context, page };
}

async function retention(form: ReturnType<Page["getByRole"]>) {
  await form.getByLabel("Retention class ID").fill("catalog-metadata");
  await form.getByLabel("Retention class version").fill("1");
  await form
    .getByLabel("Retention class digest (SHA-256)")
    .fill("e".repeat(64));
}

async function send(
  page: Page,
  form: ReturnType<Page["getByRole"]>,
  label: string,
) {
  await form.getByLabel("Budget root").fill(BUDGET);
  await form.getByLabel("Reason").fill("Synthetic catalog fixture");
  await form.getByRole("button", { name: label }).click();
  const review = form.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .click();
}

async function record(page: Page, kind: string, names: string) {
  const form = panel(page).getByRole("group", {
    name: "Record a catalog object",
  });
  await form.getByLabel("Kind").selectOption(kind);
  await form.getByLabel("Names (one per line)").fill(names);
  await retention(form);
  await send(page, form, "Review the record command");
  await expect(
    panel(page).getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
}

/** The view's readiness, digest and transport head equal the direct read's. */
async function sameAsApi(page: Page, origin: string, id: string) {
  const answer = await direct(page, origin, "/v1/engine/catalog/objects/" + id);
  expect(answer.status()).toBe(200);
  const { state, document } = await answer.json();
  const detail = panel(page);
  await expect(detail.locator('[data-field="lifecycle"]')).toHaveText(
    state.lifecycle,
  );
  await expect(detail.locator('[data-field="digest"]')).toHaveText(
    document.ref.digest.hex,
  );
  await expect(detail.locator('[data-field="etag"]')).toHaveText(state.etag);
  return { state, document };
}

async function objectIds(page: Page, origin: string): Promise<string[]> {
  const listed = await (
    await direct(page, origin, "/v1/engine/catalog/objects")
  ).json();
  return listed.items.map((o: { ref: { id: string } }) => o.ref.id);
}

test("without the catalog owner both views are blocked and every route refused", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/catalog");
  await expect(panel(page)).toContainText(
    "The source catalog is unavailable: its owner is not connected.",
  );
  await page.goto(server.origin + "/workbench/meaning");
  await expect(reviews(page)).toContainText(
    "the review-decision owner is not connected",
  );
  for (const path of [
    "/v1/engine/catalog/objects",
    "/v1/engine/catalog/objects/x",
    "/v1/engine/source-groups",
  ]) {
    const refused = await direct(page, server.origin, path);
    expect(refused.status(), path).toBe(503);
    expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  }
});

test("equal names stay two objects; revise, history and retire with view and API parity", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await connect(owner, server);
  await page.goto(server.origin + "/workbench/catalog");
  await expect(panel(page)).toContainText(
    "No records in the catalog inventory",
  );
  await record(page, "distribution", "Permits CSV");
  await page.goto(server.origin + "/workbench/catalog");
  await record(page, "distribution", "Permits CSV");
  const ids = await objectIds(page, server.origin);
  expect(new Set(ids).size).toBe(2);
  await page.goto(server.origin + "/workbench/catalog");
  const inventory = panel(page).getByRole("table", {
    name: "Catalog inventory (each row its own identity)",
  });
  await expect(inventory.getByRole("row")).toHaveCount(3);
  await panel(page)
    .getByRole("button", { name: `Inspect ${ids[0]}` })
    .click();
  const first = await sameAsApi(page, server.origin, ids[0]!);
  expect(first.state.lifecycle).toBe("discovered");

  const revise = panel(page).getByRole("group", { name: "Revise the names" });
  await revise
    .getByLabel("Names (one per line)")
    .fill("Permits CSV\nhttps://data.example.invalid/permits.csv");
  await send(page, revise, "Review the revision command");
  await expect(
    panel(page).getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  await panel(page)
    .getByRole("button", { name: "Read current state again" })
    .click();
  const second = await sameAsApi(page, server.origin, ids[0]!);
  expect(second.document.ref.version).toBe("2");
  await expect(
    panel(page).getByRole("table", { name: "History" }),
  ).toContainText("revise");
  await expect(
    panel(page).getByRole("table", {
      name: "Changes from version 1 to version 2",
    }),
  ).toContainText("names");

  const retire = panel(page).getByRole("group", { name: "Retirement" });
  await retire.getByLabel("Basis (decision or disposition ID)").fill("disp-1");
  await send(page, retire, "Review the retirement command");
  await expect(
    panel(page).getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  await panel(page)
    .getByRole("button", { name: "Read current state again" })
    .click();
  const retired = await sameAsApi(page, server.origin, ids[0]!);
  expect(retired.state.lifecycle).toBe("retired");
  await expect(
    panel(page).locator('[data-action="c201_ui01_6"]'),
  ).toContainText("blocked (record retired)");
  expect(await axeViolations(page)).toEqual([]);
});

test("a native identity carries the epoch the operator entered, never one the view invents", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await connect(owner, server);
  await page.goto(server.origin + "/workbench/catalog");
  const form = panel(page).getByRole("group", {
    name: "Record a catalog object",
  });
  await form.getByLabel("Kind").selectOption("dataset");
  await form.getByLabel("Names (one per line)").fill("Permits");
  await retention(form);
  await form.getByLabel("Native identifier namespace").fill("portal");
  await form.getByLabel("Native identifier", { exact: true }).fill("abcd-1234");
  await form.getByLabel("Budget root").fill(BUDGET);
  await form.getByLabel("Reason").fill("Synthetic catalog fixture");
  // Without the source's epoch the identity is incomplete: nothing is sent.
  await expect(
    form.getByRole("button", { name: "Review the record command" }),
  ).toBeDisabled();
  await form
    .getByLabel("Native identifier epoch (as the source states it)")
    .fill("2019-rev");
  await send(page, form, "Review the record command");
  await expect(
    panel(page).getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  const [id] = await objectIds(page, server.origin);
  const answer = await direct(
    page,
    server.origin,
    "/v1/engine/catalog/objects/" + id,
  );
  const { document } = await answer.json();
  expect(document.native_identities).toEqual([
    {
      namespace: "portal",
      epoch: "2019-rev",
      literal: "abcd-1234",
      evidence_refs: [],
    },
  ]);
});

test("a group freezes exact members, reports a superseded member and grants nothing", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await connect(owner, server);
  await page.goto(server.origin + "/workbench/catalog");
  await record(page, "distribution", "Annual file");
  await page.goto(server.origin + "/workbench/catalog");
  await record(page, "data_service", "Permit API");
  await page.goto(server.origin + "/workbench/catalog");
  const form = panel(page).getByRole("group", {
    name: "Freeze a new source group",
  });
  await form.getByLabel("Group purpose").fill("permit refresh");
  await retention(form);
  for (const box of await form.getByRole("checkbox").all()) await box.check();
  await send(page, form, "Review the group command");
  await expect(
    panel(page).getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  await page.goto(server.origin + "/workbench/catalog");
  await panel(page)
    .getByRole("button", { name: /^Inspect group / })
    .click();
  await expect(panel(page).locator('[data-field="lifecycle"]')).toHaveText(
    "frozen",
  );
  await expect(panel(page)).toContainText(
    "none: each member keeps its own use policy",
  );
  // Revise one member: the frozen group keeps its old version.
  const [member] = await objectIds(page, server.origin);
  await panel(page)
    .getByRole("button", { name: `Inspect ${member}` })
    .click();
  await send(
    page,
    panel(page).getByRole("group", { name: "Revise the names" }),
    "Review the revision command",
  );
  await expect(
    panel(page).getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  await page.goto(server.origin + "/workbench/catalog");
  await panel(page)
    .getByRole("button", { name: /^Inspect group / })
    .click();
  await send(
    page,
    panel(page).getByRole("group", { name: "Member resolution" }),
    "Review the member resolution command",
  );
  await expect(
    panel(page).getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  await panel(page)
    .getByRole("button", { name: "Read current state again" })
    .click();
  await expect(panel(page).locator(`[data-member="${member}"]`)).toHaveText(
    "superseded",
  );
  await expect(panel(page)).toContainText("member superseded");
  const groups = await (
    await direct(page, server.origin, "/v1/engine/source-groups")
  ).json();
  expect(groups.items[0].authority_union).toBe(false);
});

test("revoked rights, a changed epoch and a lost answer are refused visibly", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await connect(owner, server);
  await page.goto(server.origin + "/workbench/catalog");
  await record(page, "dataset", "Inspections");
  const [id] = await objectIds(page, server.origin);
  await page.goto(server.origin + "/workbench/catalog");
  await panel(page)
    .getByRole("button", { name: `Inspect ${id}` })
    .click();
  const revise = panel(page).getByRole("group", { name: "Revise the names" });
  await revise.getByLabel("Budget root").fill(BUDGET);
  await revise.getByLabel("Reason").fill("Stale preview");
  await revise
    .getByRole("button", { name: "Review the revision command" })
    .click();
  await expect(
    revise.getByRole("region", { name: "Review the command" }),
  ).toContainText("admit-");
  await server.command({ op: "advance_catalog_epoch" });
  await revise
    .getByRole("button", { name: "Send exactly this command" })
    .click();
  await expect(
    panel(page).getByRole("region", { name: "Command refused" }),
  ).toContainText("412 stale_version");

  await server.command({
    op: "revoke_catalog",
    permission: "engine.catalog.retire",
  });
  await page.goto(server.origin + "/workbench/catalog");
  await panel(page)
    .getByRole("button", { name: `Inspect ${id}` })
    .click();
  await expect(
    panel(page).locator('[data-action="c201_ui01_6"]'),
  ).toContainText("disabled (permission denied)");

  await server.command({ op: "lose_catalog_answer" });
  await page.goto(server.origin + "/workbench/catalog");
  const form = panel(page).getByRole("group", {
    name: "Record a catalog object",
  });
  await form.getByLabel("Names (one per line)").fill("Lost answer");
  await retention(form);
  await send(page, form, "Review the record command");
  const unknown = panel(page).getByRole("region", { name: "Outcome unknown" });
  await expect(unknown).toBeVisible();
  await unknown.getByRole("button", { name: "Look up the outcome" }).click();
  await expect(unknown).toContainText("unknown");
  await expect(
    unknown.getByRole("button", {
      name: "Resend exactly the original command",
    }),
  ).toHaveCount(0);
});

test("an independent reviewer records a decision; the author's own review is refused", async ({
  owner,
  server,
  browser,
  accountFlows,
}) => {
  const { page } = owner;
  await connect(owner, server);
  const other = await reviewer(browser, server, accountFlows);
  try {
    const cited = await server.command({
      op: "add_review_candidate",
      id: "profile-1",
    });
    const fill = async (target: Page) => {
      await target.goto(server.origin + "/workbench/meaning");
      const form = reviews(target).getByRole("group", {
        name: "Record a review decision",
      });
      for (const [legend, ref] of [
        ["Candidate", cited.candidate],
        ["Rubric", cited.rubric],
        ["Readout", cited.readout],
        ["Impact", cited.impact],
      ] as const)
        for (const field of ["schema_uri", "kind", "id", "version", "digest"])
          await form
            .getByLabel(`${legend}: ${field.replace("_", " ")}`)
            .fill(ref[field]!);
      await send(target, form, "Review the decision command");
    };
    await fill(page);
    await expect(
      reviews(page).getByRole("region", { name: "Command refused" }),
    ).toContainText("403");
    await fill(other.page);
    const receipt = reviews(other.page).getByRole("region", {
      name: "Command receipt",
    });
    await expect(receipt).toContainText("SemanticReviewDecision");
    expect(await axeViolations(other.page)).toEqual([]);
  } finally {
    await other.context.close();
  }
});
