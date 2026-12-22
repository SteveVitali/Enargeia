import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The mounted `/workbench/catalog` discovery campaigns (C201-UI05) and
// metadata freshness (C201-UI07), driven by the signed-in owner against the
// browser server's in-process admission desk (a catalog object of the owner's
// tenant admitted for a metadata read on the server's clock), discovery
// registry over a synthetic in-memory portal and catalog, with injected
// fixture current control and grants; iteration attempts are run by the
// server's `run_discovery` op in place of the kernel's scheduler. Engineered
// evidence only, never runtime, source or human evidence. Each step's direct
// HTTP read with the same session shows the view and the API use one handler,
// version and state.
test.describe.configure({ timeout: 180_000 });
test.use({ actionTimeout: 15_000 });

const BUDGET = "catalog-root";
const PORTAL = "https://portal.example.test";
const panel = (page: Page) =>
  page.getByRole("region", { name: "Discovery campaigns" });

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
  await view.getByLabel("Discovery budget root").fill(BUDGET);
  await view.getByLabel("Discovery reason").fill("Synthetic discovery fixture");
  await view.getByRole("button", { name: label }).click();
  const review = view.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .click();
  const receipt = view.getByRole("region", { name: "Command receipt" });
  await expect(receipt).toBeVisible();
  return (await receipt.textContent()) ?? "";
}

const campaign = (
  seed: string,
  use: string,
  cell: Record<string, unknown>,
  ranking: Record<string, unknown>,
) => {
  const route = (origin: string) => ({
    kind: "RoutePolicy",
    id: origin,
    version: "1",
    digest: { algorithm: "sha256", hex: "a".repeat(64), subject: "contract" },
  });
  return JSON.stringify({
    envelope: {
      id: "client",
      schema_version: "client",
      recorded_at: new Date().toISOString(),
      producer_id: "client",
      retention_ref: {
        kind: "RetentionClass",
        id: "metadata-retention",
        version: "1",
        digest: {
          algorithm: "sha256",
          hex: "0".repeat(64),
          subject: "contract",
        },
      },
      input_refs: [],
    },
    ref: {
      kind: "DiscoveryCampaign",
      id: "client",
      version: "0",
      digest: {
        algorithm: "sha256",
        hex: "0".repeat(64),
        subject: "selected_projection",
      },
    },
    purpose: "Find NYC building-permit sources",
    workload_refs: [],
    coverage_cell_refs: [cell],
    seed_refs: [{ kind: "evidence_object", id: seed, locator_id: null }],
    allowed_route_refs: [route(PORTAL)],
    metadata_admission: {
      contract_owner: "F1.UseEvaluation",
      id: use,
      evidence_locator: "admission desk use review",
    },
    ranking_policy_ref: ranking,
    max_depth: 2,
    max_new_origins: 1,
    max_candidates: 10,
    // The browser client encodes safe integers only (the shared command fingerprint), so a
    // fractional share is an API client's (D-DISC02-5); here every expansion is exploration.
    exploration_share: 1,
    discovery_disabled: false,
    budget: {
      root_id: BUDGET,
      revision: "0",
      absolute_deadline: new Date(Date.now() + 30 * 86_400_000).toISOString(),
      // Each read reserves the source's whole byte bound (4096), so the byte limit admits 244.
      dimensions: ["requests", "attempts", "wire_bytes", "children"].map(
        (name) => ({
          name,
          limit: name === "wire_bytes" ? 1_000_000 : 100,
          spent: 0,
          reserved: 0,
          unit: "count",
          currency: null,
          unknown_expenditure: false,
        }),
      ),
      owner_id: "budget-owner",
      execution_enabled: true,
    },
    schedule_ref: null,
    state: "draft",
    stop_rule: "stop when the frontier is exhausted",
  });
};

test("without the discovery owner the view is blocked and every read refused", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/catalog");
  await expect(panel(page)).toContainText(
    "the discovery owner is not connected",
  );
  for (const path of [
    "/v1/engine/discovery-campaigns",
    "/v1/engine/discovery-campaigns/x/frontier",
    "/v1/engine/catalog/objects/x/freshness",
  ]) {
    const refused = await direct(page, server.origin, path);
    expect(refused.status(), path).toBe(503);
    expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  }
});

test("seed, campaign, iteration, frontier and freshness with view and API parity", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_discovery",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/catalog");
  const view = panel(page);
  await expect(view).toContainText("No records");
  expect(await axeViolations(page)).toEqual([]);

  // An admitted seed: the metadata use review the server recorded.
  await view.getByLabel("Seed locator").fill(PORTAL + "/catalog");
  await view.getByLabel("Coverage cell id").fill(String(seeded.cell.id));
  await view.getByLabel("Coverage cell version").fill(seeded.cell.version);
  await view.getByLabel("Coverage cell digest").fill(seeded.cell.digest.hex);
  await view.getByLabel("Metadata use evaluation").fill(seeded.use.id);
  await view.getByLabel("Why this seed").fill("the documented portal");
  const seedReceipt = await send(page, "Review the seed command");
  const seed = /discovery-seed-[0-9a-f]{24}/.exec(seedReceipt)?.[0];
  expect(seed).toBeTruthy();

  // A campaign from its closed C201 document; the server owns its state.
  await view
    .getByLabel("Campaign (C201 Campaign document)")
    .fill(campaign(seed!, seeded.use.id, seeded.cell, seeded.ranking_policy));
  await send(page, "Review the create campaign command");
  await page.reload();
  await view
    .getByRole("button", { name: "Find NYC building-permit sources" })
    .click();
  await expect(view.locator('[data-field="state"]')).toHaveText("ready");
  const listed = await direct(
    page,
    server.origin,
    "/v1/engine/discovery-campaigns",
  );
  const id = (await listed.json()).items[0].ref.id as string;
  const read = await (
    await direct(page, server.origin, "/v1/engine/discovery-campaigns/" + id)
  ).json();
  expect(read.state.lifecycle).toBe("ready");
  await expect(view.locator('[data-field="version"]')).toHaveText(
    read.document.ref.version,
  );

  // An iteration is admitted as a job; the server's scheduler stand-in runs it.
  await send(page, "Review: Start an iteration");
  await server.command({ op: "run_discovery" });
  await page.reload();
  await view
    .getByRole("button", { name: "Find NYC building-permit sources" })
    .click();
  const frontier = await (
    await direct(
      page,
      server.origin,
      "/v1/engine/discovery-campaigns/" + id + "/frontier",
    )
  ).json();
  const table = view.getByRole("table", { name: /^Frontier/ });
  await expect(table.locator("tbody tr")).toHaveCount(frontier.items.length);
  await expect(table).toContainText("route not allowed");
  await expect(table).toContainText("tier 2 (known enumeration)");
  await expect(view.locator('[data-field="state"]')).toHaveText("ready");
  await expect(
    view.getByRole("table", { name: "History" }).locator("tbody tr"),
  ).toHaveCount(3);

  // Metadata freshness of the seed's catalog object: separate clocks.
  await view.getByLabel("Catalog object").fill(seeded.seed_object);
  const fresh = await (
    await direct(
      page,
      server.origin,
      "/v1/engine/catalog/objects/" + seeded.seed_object + "/freshness",
    )
  ).json();
  await expect(view.locator('[data-field="freshness"]')).toHaveText(
    fresh.state.lifecycle,
  );
  await expect(view.getByRole("table", { name: "Field clocks" })).toContainText(
    "title",
  );
  expect(fresh.document.row_freshness_claim).toBe(false);
  expect(await axeViolations(page)).toEqual([]);
});
