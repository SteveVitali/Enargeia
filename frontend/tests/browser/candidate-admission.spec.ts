import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The mounted `/workbench/catalog` candidate triage and exact per-use
// admission (C201-UI06), driven by the signed-in owner against the browser
// server's in-process catalog, fixture policy registry (R1 at
// provenance_checked; the owner appointed source assessor and accountable
// operator) and admission desk, with injected fixture current control and
// grants: engineered evidence only, never runtime, source or human evidence.
// Each step's direct HTTP read with the same session shows the view and the
// API use one handler, version, digest and transport head.
test.describe.configure({ timeout: 180_000 });
test.use({ actionTimeout: 15_000 });

const BUDGET = "catalog-root";
const panel = (page: Page) =>
  page.getByRole("region", { name: "Candidate admission" });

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

/** The view's readiness, health, head and per-use rows equal the direct read's. */
async function sameAsApi(page: Page, origin: string, id: string) {
  const answer = await direct(page, origin, "/v1/engine/candidates/" + id);
  expect(answer.status()).toBe(200);
  const { state, document } = await answer.json();
  const view = panel(page);
  await expect(view.locator('[data-axis="readiness"]')).toHaveText(
    state.lifecycle,
  );
  await expect(view.locator('[data-axis="health"]')).toHaveText(
    document.health,
  );
  await expect(view.locator('[data-axis="etag"]')).toHaveText(state.etag);
  return state as {
    lifecycle: string;
    links: { rel: string; resource_id: string }[];
  };
}

async function open(page: Page, origin: string, id: string) {
  await page.goto(origin + "/workbench/catalog");
  await panel(page).getByRole("button", { name: "Building permits" }).click();
  await expect(panel(page).locator('[data-axis="etag"]')).toBeVisible();
  return sameAsApi(page, origin, id);
}

async function send(page: Page, label: string) {
  const view = panel(page);
  await view.getByLabel("Budget root").fill(BUDGET);
  await view.getByLabel("Reason").fill("Synthetic admission fixture");
  await view.getByRole("button", { name: label }).click();
  const review = view.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .click();
}

const scope = (resource: { id: string; version: string }) =>
  JSON.stringify({
    resource_versions: [{ id: resource.id, version: resource.version }],
    field_policy_versions: [{ id: "FP-id", version: "1" }],
    actors: ["svc-api"],
    act: "acquire_recurring",
    purpose: "reference-sync",
    channels: ["internal_research"],
    recipients: ["tenant-a"],
    source_jurisdictions: ["US-NY"],
    actor_nexus: { value: "US", unknown_owner: null },
    recipient_jurisdictions: [{ value: "US", unknown_owner: null }],
    processors: [{ value: "first-party", unknown_owner: null }],
    storage_locations: [{ value: "us-east", unknown_owner: null }],
    valid_from: new Date(Date.now() - 3_600_000).toISOString(),
    valid_until: null,
  });

test("without the admission owner the view is blocked and every read refused", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/catalog");
  await expect(panel(page)).toContainText(
    "the admission owner is not connected",
  );
  for (const path of ["/v1/engine/candidates", "/v1/engine/candidates/x"]) {
    const refused = await direct(page, server.origin, path);
    expect(refused.status(), path).toBe(503);
    expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  }
});

test("triage, use review and proposal keep the four axes apart, with view and API parity", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_admission",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  let state = await open(page, server.origin, seeded.candidate);
  expect(state.lifecycle).toBe("discovered");
  const view = panel(page);
  await expect(view.locator('[data-axis="health"]')).toHaveText("unknown");
  await expect(view.locator('[data-axis="availability"]')).toContainText(
    "rows not acquired",
  );
  expect(await axeViolations(page)).toEqual([]);

  // Triage: approve citing the exact F1 resource; readiness takes one step.
  const resource = view.getByRole("group", {
    name: "Cited F1 source resource",
  });
  await resource
    .getByLabel("Cited F1 source resource: id")
    .fill(seeded.resource.id);
  await resource
    .getByLabel("Cited F1 source resource: version")
    .fill(seeded.resource.version);
  await resource
    .getByLabel("Cited F1 source resource: digest")
    .fill(seeded.resource.digest);
  await send(page, "Review the triage command");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  state = await open(page, server.origin, seeded.candidate);
  expect(state.lifecycle).toBe("provenance_checked");
  await expect(view.locator('[data-axis="health"]')).toHaveText("unknown");
  await expect(
    view.getByRole("table", { name: "Per-use admission" }),
  ).toContainText("provenance_checked");
  const epoch = state.links.find((l) => l.rel === "f1_policy_epoch")!;
  await expect(view.locator('[data-axis="f1-epoch"]')).toHaveText(
    epoch.resource_id,
  );

  // A use review of an act no decision admits records its exact refusal.
  await view
    .getByLabel("Use scope (F1 UseScope document)")
    .fill(scope(seeded.resource));
  await view.getByLabel("Instrument identifier").fill("terms-of-use");
  const lineage = view.getByRole("group", { name: "Input lineage" });
  await lineage.getByLabel("Input lineage: id").fill("LM-R1");
  await lineage.getByLabel("Input lineage: version").fill("1");
  await lineage.getByLabel("Input lineage: digest").fill("0".repeat(64));
  await view.getByLabel("Policy epoch you read").fill(epoch.resource_id);
  await send(page, "Review the use review command");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  state = await open(page, server.origin, seeded.candidate);
  expect(state.links.map((l) => l.rel)).toContain(
    "use_review:acquire_recurring:deny",
  );
  await expect(
    view.getByRole("table", { name: "Per-use admission" }),
  ).toContainText("acquire_recurring deny");

  // A proposal is a draft: recorded, the readiness and lifecycle unchanged.
  for (const field of ["id", "version", "digest"] as const)
    await view
      .getByLabel(`Cited F1 source resource: ${field}`)
      .fill(seeded.resource[field]);
  await view
    .getByLabel("Use scope (F1 UseScope document)")
    .fill(scope(seeded.resource));
  await view.getByLabel("Proposal name").fill("R1 recurring acquisition");
  await view.getByLabel("Review owner").fill(seeded.principal);
  await send(page, "Review the proposal command");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  state = await open(page, server.origin, seeded.candidate);
  expect(state.lifecycle).toBe("provenance_checked");
  await expect(
    view.getByRole("table", { name: "Per-use admission" }),
  ).toContainText("Admission proposal");
  const history = view.getByRole("table", { name: "History" });
  await expect(history).toContainText("triage_approve");
  await expect(history).toContainText("use_review_deny");
  await expect(history).toContainText("proposal");
  const api = await (
    await direct(
      page,
      server.origin,
      `/v1/engine/candidates/${seeded.candidate}/history`,
    )
  ).json();
  await expect(history.getByRole("row")).toHaveCount(api.items.length + 1);

  // An activation by the proposal's own author is refused (self review; a
  // non-author tenant grant is refused for platform scope, D-OPS03-10, in the
  // route tests): the refusal is shown and the candidate's readiness stays.
  const proposalRow = api.items.find(
    (e: { action: string }) => e.action === "proposal",
  );
  const authored = await (
    await direct(
      page,
      server.origin,
      "/v1/engine/authoring-artifacts/" + proposalRow.after_ref.id,
    )
  ).json();
  const artifact = authored.document.artifact_ref;
  const decide = view.getByRole("group", { name: "Proposal" });
  await decide.getByLabel("Proposal: id").fill(artifact.id);
  await decide.getByLabel("Proposal: version").fill(artifact.version);
  await decide.getByLabel("Proposal: digest").fill(artifact.digest);
  await send(page, "Review the activation command");
  await expect(
    view.getByRole("region", { name: "Command refused" }),
  ).toContainText("403");
  state = await open(page, server.origin, seeded.candidate);
  expect(state.lifecycle).toBe("provenance_checked");
});

test("stale, denied and outcome-unknown commands are shown, never retried as new", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_admission",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await open(page, server.origin, seeded.candidate);
  const view = panel(page);

  // Stale: the admission was prepared before the policy epoch moved.
  const cite = async () => {
    const resource = view.getByRole("group", {
      name: "Cited F1 source resource",
    });
    for (const field of ["id", "version", "digest"] as const)
      await resource
        .getByLabel(`Cited F1 source resource: ${field}`)
        .fill(seeded.resource[field]);
  };
  await cite();
  await view.getByLabel("Budget root").fill(BUDGET);
  await view.getByLabel("Reason").fill("Synthetic admission fixture");
  await view.getByRole("button", { name: "Review the triage command" }).click();
  const review = view.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await server.command({ op: "advance_catalog_epoch" });
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .click();
  await expect(
    view.getByRole("region", { name: "Command refused" }),
  ).toContainText("412 stale_version");
  // Read again, the same triage is admitted and binds the resource.
  const fresh = await open(page, server.origin, seeded.candidate);
  expect(fresh.lifecycle).toBe("discovered");
  await cite();
  await send(page, "Review the triage command");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  const triaged = await open(page, server.origin, seeded.candidate);
  expect(triaged.lifecycle).toBe("provenance_checked");
  const epoch = triaged.links.find((l) => l.rel === "f1_policy_epoch")!;

  // Denied: without the triage permission the action is disabled.
  await server.command({
    op: "revoke_catalog",
    permission: "engine.catalog.triage",
  });
  await open(page, server.origin, seeded.candidate);
  await expect(view.locator('[data-action="c201_ui06_4"]')).toContainText(
    "disabled (permission denied)",
  );

  // Outcome unknown: the desk applied the review but its answer was lost.
  await server.command({ op: "lose_admission_answer" });
  await open(page, server.origin, seeded.candidate);
  await view
    .getByLabel("Use scope (F1 UseScope document)")
    .fill(scope(seeded.resource));
  await view.getByLabel("Instrument identifier").fill("terms-of-use");
  const lineage = view.getByRole("group", { name: "Input lineage" });
  await lineage.getByLabel("Input lineage: id").fill("LM-R1");
  await lineage.getByLabel("Input lineage: version").fill("1");
  await lineage.getByLabel("Input lineage: digest").fill("0".repeat(64));
  await view.getByLabel("Policy epoch you read").fill(epoch.resource_id);
  await send(page, "Review the use review command");
  const unknown = view.getByRole("region", { name: "Outcome unknown" });
  await expect(unknown).toBeVisible();
  await unknown.getByRole("button", { name: "Look up the outcome" }).click();
  await expect(unknown).toContainText("unknown");
});
