import { expect, test } from "./support/fixtures.ts";
import {
  JOBS_TIMEOUT,
  axeViolations,
  direct,
  directCommand,
  directJSON,
  latest,
  openJobs,
  overflowAt320,
  reviewAndSend,
  showMore,
} from "./support/jobs.ts";

// Origin rate state, stage capacity, the rate-policy proposal and the refused
// circuit action (the evidence layer is in support/jobs.ts; the origins and
// references are a fixture owner's).
test.describe.configure({ timeout: JOBS_TIMEOUT });

const CANARY = {
  schema_uri: "urn:test:plans",
  kind: "CanaryPlan",
  id: "canary-1",
  version: "1",
  digest: "d".repeat(64),
};
const EVIDENCE = {
  schema_uri: "urn:test:evidence",
  kind: "SourceLimit",
  id: "limit-1",
};
const RATE = "/v1/engine/origins/origin-a/rate-state";
type Action = { operation_id: string; prerequisite_refs: unknown[] };
const proposals = (body: { state: { actions: Action[] } }) =>
  body.state.actions.find((a) => a.operation_id === "c201_ui10_3")!
    .prerequisite_refs;

test("an origin's rate state is the API's own, and a proposal follows exactly the latest one", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner, { producers: true });
  await showMore(page);
  const capacity = view.getByRole("region", {
    name: "Stage capacity",
    exact: true,
  });
  const listed = await directJSON(
    page,
    server.origin,
    "/v1/engine/stage-capacity",
  );
  expect(listed.items).toHaveLength(2);
  await expect(
    capacity.getByRole("button", { name: /^Inspect origin / }),
  ).toHaveText(["Inspect origin origin-a", "Inspect origin origin-b"]);
  await capacity
    .getByRole("button", { name: "Inspect origin origin-a" })
    .click();
  const detail = view.getByRole("region", {
    name: "Origin origin-a",
    exact: true,
  });
  await expect(
    detail.getByRole("heading", { name: "Origin origin-a" }),
  ).toBeFocused();
  const api = await directJSON(page, server.origin, RATE);
  await expect(detail.locator("[data-field='policy']")).toContainText(
    api.document.policy_ref.digest,
  );
  await expect(detail.locator("[data-field='queue']")).toHaveText(
    String(api.document.queue_depth),
  );
  await expect(detail.locator("[data-field='workers']")).toHaveText("0");
  await expect(detail.locator("[data-field='remaining']")).toHaveText(
    "unknown",
  );
  await expect(detail.locator("[data-field='capacity']")).toHaveText("unknown");
  await expect(detail.locator("[data-field='etag']")).toHaveText(
    api.state.etag,
  );
  await expect(detail.locator("[data-state='unknown']")).toContainText(
    "remaining requests unknown",
  );

  const propose = detail.getByRole("group", { name: "Propose a rate policy" });
  await expect(propose.locator("[data-field='previous']")).toHaveText(
    "Latest proposal: none",
  );
  await propose.getByLabel("Reason").fill("Slow this origin down");
  await propose.getByLabel("Original root").fill("ledger-job-cash");
  await propose.getByLabel("Concurrent requests (1 to 32)").fill("33");
  await propose
    .getByRole("button", { name: "Review the rate policy proposal" })
    .click();
  const summary = propose.getByRole("alert");
  await expect(summary).toBeFocused();
  await expect(summary.getByRole("listitem")).toHaveCount(5);
  await propose.getByLabel("Concurrent requests (1 to 32)").fill("2");
  await propose.getByLabel("Requests in a window (1 to 10000)").fill("60");
  await propose.getByLabel("Window seconds (1 to 86400)").fill("60");
  await propose.getByLabel("Minimum delay in milliseconds").fill("500");
  await propose
    .getByLabel("Source limit evidence (JSON array of references)")
    .fill(JSON.stringify([EVIDENCE]));
  await propose
    .getByLabel("Canary plan (one JSON reference)")
    .fill(JSON.stringify({ ...CANARY, id: "canary-unknown" }));
  await reviewAndSend(page, propose, "Review the rate policy proposal");
  await expect(latest(page)).toContainText("(422 invalid_semantics)");
  expect(proposals(await directJSON(page, server.origin, RATE))).toEqual([]);
  await propose
    .getByLabel("Canary plan (one JSON reference)")
    .fill(JSON.stringify(CANARY));
  await reviewAndSend(page, propose, "Review the rate policy proposal");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toContainText("RatePolicyDraft");
  const [recorded] = proposals(await directJSON(page, server.origin, RATE)) as {
    id: string;
    version: string;
    digest: string;
  }[];
  await expect(propose.locator("[data-field='previous']")).toHaveText(
    `Latest proposal: RatePolicyDraft ${recorded!.id} version 1 digest ${recorded!.digest}`,
  );
  await expect(propose.getByLabel("Concurrent requests (1 to 32)")).toHaveValue(
    "",
  );
});

test("the circuit action is refused through the shared handler, and an unknown origin is absent", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner, { producers: true });
  await showMore(page);
  const capacity = view.getByRole("region", {
    name: "Stage capacity",
    exact: true,
  });
  await capacity.getByLabel("origin by ID").fill("origin-a");
  await page.keyboard.press("Enter");
  const detail = view.getByRole("region", {
    name: "Origin origin-a",
    exact: true,
  });
  await expect(detail.locator("[data-action='c201_ui10_4']")).toContainText(
    "unsupported (circuit transition undeclared)",
  );
  const circuit = detail.getByRole("group", { name: "Act on the circuit" });
  await circuit.getByLabel("Reason").fill("Show the refusal");
  await circuit.getByLabel("Original root").fill("ledger-job-cash");
  await reviewAndSend(page, circuit, "Review the circuit action");
  await expect(latest(page)).toContainText("(422 invalid_semantics)");
  const state = await directJSON(page, server.origin, RATE);
  const api = await directCommand(page, server.origin, {
    operation: "c201_ui10_4",
    path: "/v1/engine/circuit-actions",
    input: {
      target_ref: state.state.ref,
      checkpoint_ref: null,
      basis_refs: [],
    },
    root: "ledger-job-cash",
  });
  expect([api.status(), (await api.json()).code]).toEqual([
    422,
    "invalid_semantics",
  ]);
  await capacity.getByLabel("origin by ID").fill("origin-other");
  await page.keyboard.press("Enter");
  await expect(
    view.getByRole("region", { name: "Origin origin-other", exact: true }),
  ).toContainText("(404 absent)");
  // The frame filters to one exact origin.
  await capacity.getByLabel("origin ID", { exact: true }).fill("origin-b");
  await page.keyboard.press("Enter");
  await expect(
    capacity.getByRole("button", { name: /^Inspect origin / }),
  ).toHaveText(["Inspect origin origin-b"]);
  expect(await axeViolations(page)).toEqual([]);
  expect(await overflowAt320(page)).toBeLessThanOrEqual(0);
});

test("without an acquisition owner the rate state is a typed refusal and the frame unknown", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = await openJobs(server, owner);
  await showMore(page);
  const capacity = view.getByRole("region", {
    name: "Stage capacity",
    exact: true,
  });
  await expect(capacity.locator("[data-state='unknown']")).toContainText(
    "origin rate state unavailable",
  );
  await capacity.getByLabel("origin by ID").fill("origin-a");
  await page.keyboard.press("Enter");
  await expect(
    view
      .getByRole("region", { name: "Origin origin-a", exact: true })
      .locator("[data-state='blocked']"),
  ).toContainText("The service that owns this operation is not connected.");
  expect((await direct(page, server.origin, RATE)).status()).toBe(503);
});
