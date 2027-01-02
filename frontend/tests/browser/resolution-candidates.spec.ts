import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The candidate run view of `/workbench/knowledge` (RES-C02), driven by keyboard
// by the signed-in owner against the browser server's owner over runs in memory:
// no entity is registered here and no search runs. Engineered evidence only, never
// runtime, source or human evidence.
const CANDIDATES = "/v1/engine/resolution-candidates";

type Server = Parameters<Parameters<typeof test>[2]>[0]["server"];
type Owner = Parameters<Parameters<typeof test>[2]>[0]["owner"];

const panel = (page: Page) =>
  page.getByRole("region", { name: "Resolution candidates", exact: true });
const record = (page: Page) =>
  panel(page).getByRole("region", { name: "Selected record" });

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

async function press(page: Page, name: string) {
  await panel(page).getByRole("button", { name, exact: true }).focus();
  await page.keyboard.press("Enter");
}

async function opened(server: Server, owner: Owner) {
  await server.command({
    op: "connect_candidates",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await owner.page.goto(server.origin + "/workbench/knowledge");
}

const ref = (kind: string) => ({
  kind,
  id: "one",
  version: "1",
  digest: "a".repeat(64),
});

// The closed task of the fixture, as its caller keeps it to send it again.
const TASK = {
  contract_type: "ResolutionTask",
  task_id: "task-1",
  effect_key: "effect-task-1",
  base_snapshot: [{ scope_id: "A", sequence: 2 }],
  relation: { id: "same_identity", version: "1" },
  eligible_population_manifest: ref("EligiblePopulation"),
  valid_scope: {
    shape: "state_interval",
    lower: null,
    upper: null,
    lower_state: "unbounded",
    upper_state: "unbounded",
    bounds: "[)",
    uncertainty_reason: null,
  },
  policy_ref: ref("ResolutionPolicy"),
  feature_program_ref: { ...ref("FeatureProgram"), schema_version: "1" },
  blocking_policy_ref: ref("BlockingPolicy"),
  limits: {
    binding_ref: ref("LimitBinding"),
    max_input_records: 1000,
    max_output_assertions: 0,
    max_candidate_pairs: 1000,
    max_group_members: 0,
    max_group_pair_checks: 0,
    max_dependency_nodes: 0,
    max_dependency_edges: 0,
    max_bytes: 1000000,
    max_elapsed_ms: 600000,
    max_review_tasks: 0,
    max_review_seconds: 0,
    expires_at: "2099-01-01T00:00:00Z",
  },
  root_budget_id: "fixture-root",
};

test("without the owner the view is blocked", async ({ owner, server }) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/knowledge");
  await expect(panel(page)).toContainText(
    "the candidate owner is not connected",
  );
  const token = await page
    .locator('meta[name="csrf-token"]')
    .getAttribute("content");
  const refused = await page.context().request.get(server.origin + CANDIDATES, {
    headers: { Origin: server.origin, "X-CSRF-Token": token! },
  });
  expect(refused.status()).toBe(503);
  expect(refused.headers()["content-type"]).toBe(commandWire.problem);
});

test("a run says what it found, what it left and that nothing is a match", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner);
  await press(page, "candidate-run-1");
  await expect(record(page)).toContainText("ready (available)");
  await expect(record(page)).toContainText("partitions are not searched yet");

  await server.command({ op: "end_candidate_run", rows: null });
  await page.reload();
  await press(page, "candidate-run-1");
  const shown = record(page);
  await expect(shown).toContainText("incomplete_search (available)");
  await expect(shown).toContainText("permit-a");
  await expect(shown).toContainText("a candidate is no match");
  await expect(shown).toContainText("eligible entities: 3, eligible pairs: 3");
  await expect(shown).toContainText(
    "pass near is unavailable: no rule that normalizes a geometry is registered",
  );
  await expect(
    shown.getByText("pass near, partition all", { exact: true }),
  ).toBeVisible();
  await expect(shown).toContainText('"unsearched_pair_count":"unknown"');
  await expect(panel(page)).toContainText("the run ended: incomplete_search");
  expect(await axeViolations(page)).toEqual([]);
});

test("the same task continues a search that stopped", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = panel(page);
  await opened(server, owner);
  await server.command({ op: "end_candidate_run", rows: 1 });
  await press(page, "candidate-run-1");
  await expect(record(page)).toContainText("deferred_budget (available)");
  await expect(record(page)).toContainText(
    "partitions are left and the same task may continue them",
  );
  await press(page, "res_c02_5");
  const input = view.getByLabel("Input (closed E201 document)");
  await expect(input).toHaveValue(/"contract_type":"ResolutionTask"/);
  await input.fill(JSON.stringify(TASK));
  await view
    .getByRole("textbox", { name: "Reason", exact: true })
    .fill("Go on with what was left");
  await view.getByLabel("Budget root").fill("fixture-root");
  await press(page, "Review the command");
  await expect(
    view.getByRole("region", { name: "Review the command" }),
  ).toContainText("admit-");
  await press(page, "Send exactly this command");
  const receipt = view.getByRole("region", { name: "Command receipt" });
  await expect(receipt).toContainText("run 2 of the task recorded");
  await expect(receipt).toContainText("waiting");
  await press(page, "candidate-run-2");
  await expect(view).toContainText(
    "the search was continued: run 2 of its task",
  );
  expect(await axeViolations(page)).toEqual([]);
});

test("an open run reflows at 320 px and at 200% text", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner);
  await server.command({ op: "end_candidate_run", rows: null });
  await press(page, "candidate-run-1");
  await expect(record(page)).toContainText("incomplete_search (available)");
  const fits = () =>
    page.evaluate(
      () =>
        document.documentElement.scrollWidth <=
        document.documentElement.clientWidth,
    );
  await page.setViewportSize({ width: 320, height: 800 });
  expect(await fits()).toBe(true);
  await page.setViewportSize({ width: 720, height: 800 });
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "200%";
  });
  expect(await fits()).toBe(true);
  expect(await axeViolations(page)).toEqual([]);
});
