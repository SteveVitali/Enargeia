import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The mounted `/workbench/catalog` native schemas and stream contracts
// (C201-UI03), driven by the signed-in owner against the browser server's
// in-process admission world (catalog objects of the owner's tenant, a
// dataset admitted for recurring acquisition) and native-contract registry,
// with injected fixture current control and grants. The probe executor's
// observation is the server's `observe_capability` op; nothing contacts a
// source. Engineered evidence only, never runtime, source or human evidence.
// Each step's direct HTTP read with the same session shows the view and the
// API use one handler, version and state.
test.describe.configure({ timeout: 180_000 });
test.use({ actionTimeout: 15_000 });

const BUDGET = "catalog-root";
const STREAM_DOCUMENT = "Stream contract (C201 StreamContract document)";
const panel = (page: Page) =>
  page.getByRole("region", { name: "Native schemas and stream contracts" });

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

/** Review and send one command; the receipt's text. */
async function send(page: Page, label: string) {
  const view = panel(page);
  await view.getByLabel("Native contract budget root").fill(BUDGET);
  await view
    .getByLabel("Native contract reason")
    .fill("Synthetic native contract fixture");
  await view.getByRole("button", { name: label }).click();
  const review = view.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .click();
}

test("without the native contract owner the view is blocked and every read refused", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/catalog");
  await expect(panel(page)).toContainText(
    "the native contract owner is not connected",
  );
  for (const path of [
    "/v1/engine/stream-contracts",
    "/v1/engine/native-schemas/x",
    "/v1/engine/connector-profiles/x/history",
  ]) {
    const refused = await direct(page, server.origin, path);
    expect(refused.status(), path).toBe(503);
    expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  }
});

test("a stream is enabled only once qualified for its exact stream, deployment and epoch", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_native_contracts",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/catalog");
  const view = panel(page);
  await expect(
    view.getByRole("region", { name: "Stream contracts" }),
  ).toContainText("No records");
  expect(await axeViolations(page)).toEqual([]);

  // A stream contract from its closed C201 document, its connector bound, its
  // capability documentation only: recorded, shown, never enabled.
  await view.getByLabel(STREAM_DOCUMENT).fill(JSON.stringify(seeded.stream));
  await send(page, "Review the create stream contract command");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  await page.reload();
  await view
    .getByRole("button", { name: "permits-portal/building-permits" })
    .click();
  const listed = await (
    await direct(page, server.origin, "/v1/engine/stream-contracts")
  ).json();
  const id = listed.items[0].ref.id as string;
  const read = await (
    await direct(page, server.origin, "/v1/engine/stream-contracts/" + id)
  ).json();
  expect(read.state.availability).toBe("partial");
  await expect(view.locator('[data-field="version"]')).toHaveText("1");
  await expect(view.locator('[data-field="schema"]')).toContainText("unbound");
  await expect(
    view.locator('[data-capability="bulk"] [data-field="enabled"]'),
  ).toHaveText("not enabled: capability documented only");

  // The probe executor's actual observation, then a revision binding the
  // recorded native schema and claiming the capability with that evidence.
  const observed = await server.command({ op: "observe_capability" });
  const revised = {
    ...read.document,
    schema_ref: observed.schema_ref,
    key_selectors: ["PERMIT_NUM"],
    capabilities: [observed.capability],
  };
  await view.getByLabel(STREAM_DOCUMENT).fill(JSON.stringify(revised));
  await send(page, "Review the revise stream contract command");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  await page.reload();
  await view
    .getByRole("button", { name: "permits-portal/building-permits" })
    .click();
  await expect(view.locator('[data-field="version"]')).toHaveText("2");
  await expect(
    view.locator('[data-capability="bulk"] [data-field="enabled"]'),
  ).toHaveText("qualified for this stream, deployment and epoch");
  const qualified = await (
    await direct(page, server.origin, "/v1/engine/stream-contracts/" + id)
  ).json();
  expect(qualified.state.omissions).toEqual([]);
  await expect(
    view.getByRole("table", { name: "History" }).locator("tbody tr"),
  ).toHaveCount(2);

  // The native schema as the source states it: unresolved meaning stays.
  const schemaId = observed.schema_ref.id as string;
  await view.getByRole("button", { name: new RegExp("^" + schemaId) }).click();
  await expect(view.locator('[data-field="declared-type"]').first()).toHaveText(
    "not declared by the source",
  );

  // The connector profile and a probe plan: claims and plans grant nothing.
  await view
    .getByLabel("Connector profile identifier")
    .fill(seeded.connector.id);
  await expect(view.locator('[data-field="claims"]')).toHaveText(
    "bulk documented only",
  );
  await view
    .getByLabel("Capability probe plan (E201 CapabilityProbeDraft document)")
    .fill(JSON.stringify(seeded.probe));
  await send(page, "Review the capability probe plan command");
  const receipt = view.getByRole("region", { name: "Command receipt" });
  await expect(receipt).toContainText("probe-");
  const probe = /probe-[0-9a-f]{24}/.exec((await receipt.textContent()) ?? "");
  await view.getByLabel("Capability probe plan identifier").fill(probe![0]);
  await expect(view.locator('[data-field="probe-state"]')).toHaveText(
    "planned (probe not executed)",
  );
  expect(await axeViolations(page)).toEqual([]);
});

test("a lost answer is outcome unknown and never resent as new", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_native_contracts",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await server.command({ op: "lose_native_contracts_answer" });
  await page.goto(server.origin + "/workbench/catalog");
  const view = panel(page);
  await view.getByLabel(STREAM_DOCUMENT).fill(JSON.stringify(seeded.stream));
  await send(page, "Review the create stream contract command");
  const unknown = view.getByRole("region", { name: "Outcome unknown" });
  await expect(unknown).toBeVisible();
  await unknown.getByRole("button", { name: "Look up the outcome" }).click();
  await expect(unknown).toContainText("unknown");
  await expect(
    unknown.getByRole("button", {
      name: "Resend exactly the original command",
    }),
  ).toHaveCount(0);
  const listed = await (
    await direct(page, server.origin, "/v1/engine/stream-contracts")
  ).json();
  expect(listed.items).toHaveLength(1); // the effect happened once
});

test("a changed epoch, a stale head and revoked rights are refused visibly", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_native_contracts",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/catalog");
  const view = panel(page);
  await view.getByLabel(STREAM_DOCUMENT).fill(JSON.stringify(seeded.stream));
  await send(page, "Review the create stream contract command");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  await page.reload();
  await view
    .getByRole("button", { name: "permits-portal/building-permits" })
    .click();
  await view
    .getByRole("button", { name: "Load the selected stream's current version" })
    .click();

  // A preview prepared before the policy epoch changed is stale (412).
  await view.getByLabel("Native contract budget root").fill(BUDGET);
  await view.getByLabel("Native contract reason").fill("Stale preview");
  await view
    .getByRole("button", { name: "Review the revise stream contract command" })
    .click();
  const review = view.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await server.command({ op: "advance_catalog_epoch" });
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .click();
  await expect(
    view.getByRole("region", { name: "Command refused" }),
  ).toContainText("412 stale_version");

  // The loaded version is the head; once revised, the same body conflicts (409).
  await page.reload();
  await view
    .getByRole("button", { name: "permits-portal/building-permits" })
    .click();
  await view
    .getByRole("button", { name: "Load the selected stream's current version" })
    .click();
  const loaded = await view.getByLabel(STREAM_DOCUMENT).inputValue();
  await send(page, "Review the revise stream contract command");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  await view.getByLabel(STREAM_DOCUMENT).fill(loaded);
  await send(page, "Review the revise stream contract command");
  await expect(
    view.getByRole("region", { name: "Command refused" }),
  ).toContainText("409 conflict");

  await server.command({
    op: "revoke_catalog",
    permission: "engine.catalog.retire",
  });
  await page.reload();
  await view
    .getByRole("button", { name: "permits-portal/building-permits" })
    .click();
  await expect(view.locator('[data-action="c201_ui03_6"]')).toContainText(
    "disabled (permission denied)",
  );
});

test("a retirement sends only the operator's basis, of an E201 kind", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_native_contracts",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/catalog");
  const view = panel(page);
  await view.getByLabel(STREAM_DOCUMENT).fill(JSON.stringify(seeded.stream));
  await send(page, "Review the create stream contract command");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  await page.reload();
  await view
    .getByRole("button", { name: "permits-portal/building-permits" })
    .click();
  await view.getByLabel("Native contract budget root").fill(BUDGET);
  await view.getByLabel("Native contract reason").fill("Retire the fixture");
  const retire = view.getByRole("button", {
    name: "Review: Retire the stream contract",
  });
  // No basis entered: nothing can be reviewed or sent.
  await expect(retire).toBeDisabled();
  await view
    .getByLabel("Retirement basis kind")
    .selectOption("DispositionRequest");
  await expect(retire).toBeDisabled();
  await view.getByLabel("Retirement basis ID").fill("disposition-7");
  const posted = page.waitForRequest(
    (r) => r.method() === "POST" && r.url().endsWith("/retire"),
  );
  await retire.click();
  const review = view.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .click();
  const body = (await posted).postDataJSON() as {
    input: { basis_refs: unknown[] };
  };
  expect(body.input.basis_refs).toEqual([
    {
      schema_uri:
        "urn:enargeia:phase2:E201:contracts:1#/$defs/DispositionRequest",
      kind: "DispositionRequest",
      id: "disposition-7",
    },
  ]);
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  const listed = await (
    await direct(page, server.origin, "/v1/engine/stream-contracts")
  ).json();
  const id = listed.items[0].ref.id as string;
  const read = await (
    await direct(page, server.origin, "/v1/engine/stream-contracts/" + id)
  ).json();
  expect(read.state.lifecycle).toBe("retired");
});
