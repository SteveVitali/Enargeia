import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The normalization preview of `/workbench/knowledge` (RES-C01) and the
// semantic execution of `/workbench/meaning` (SEM-C05), driven by keyboard by
// the signed-in owner against the browser server's normalization owner: the
// real kernel over the review journey's fixture chain, native records, claimed
// job and facts, its run records in memory. Engineered evidence only, never
// runtime, source or human evidence.
const RUNS = "/v1/engine/normalizations";
const RUN = "d202-normalize-AB";
const VIEWS = "**/workbench/assets/record-views.js";
const PANEL = "**/workbench/assets/record-panel.js";
const PREVIEW = { module: "knowledge", title: "Normalization preview" };
const EXECUTION = { module: "meaning", title: "Semantic execution" };

const panel = (page: Page, { title }: { title: string }) =>
  page.getByRole("region", { name: title, exact: true });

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

// Fill the command, review it and send it, each button by its focus and Enter.
async function send(
  page: Page,
  where: { title: string },
  input: unknown,
  root: string,
) {
  const view = panel(page, where);
  await view
    .getByLabel("Input (closed E201 document)")
    .fill(JSON.stringify(input));
  await view.getByLabel("Budget root", { exact: true }).fill(root);
  await view
    .getByLabel("Reason", { exact: true })
    .fill("Synthetic normalization fixture");
  await view
    .getByRole("button", { name: "Review the command", exact: true })
    .focus();
  await page.keyboard.press("Enter");
  const review = view.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .focus();
  await page.keyboard.press("Enter");
}

for (const where of [PREVIEW, EXECUTION])
  test(`without the owner the ${where.module} view is blocked`, async ({
    owner,
    server,
  }) => {
    const { page } = owner;
    await page.goto(`${server.origin}/workbench/${where.module}`);
    await expect(panel(page, where)).toContainText(
      "the normalization owner is not connected",
    );
    for (const path of [RUNS, `${RUNS}/${RUN}`, `${RUNS}/${RUN}/history`]) {
      const refused = await direct(page, server.origin, path);
      expect(refused.status(), path).toBe(503);
      expect(refused.headers()["content-type"]).toBe(commandWire.problem);
    }
  });

test("the other view served with this one still opens in its module", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/meaning");
  await expect(
    page.getByRole("region", { name: "Semantic packets", exact: true }),
  ).toContainText("the semantic intake owner is not connected");
});

const script = (body: string) => ({ contentType: "text/javascript", body });
for (const [how, asset, answer] of [
  ["its asset is not served", VIEWS, null],
  ["its asset does not hold the view", VIEWS, script("export default {};")],
  ["its asset exports nothing", VIEWS, script("export const other = 1;")],
  ["the component of all views is not served", PANEL, null],
  ["the component is not there", PANEL, script("export const other = 1;")],
] as const)
  test(`while it loads a view says so under its own heading, and when ${how} that it is missing`, async ({
    owner,
    server,
  }) => {
    const { page } = owner;
    let go = () => {};
    const asked = new Promise<void>((resolve) => (go = resolve));
    await page.route(asset, async (route) => {
      await asked;
      await (answer ? route.fulfill(answer) : route.abort());
    });
    await page.goto(server.origin + "/workbench/knowledge");
    const view = panel(page, PREVIEW);
    await expect(view).toContainText("Loading");
    await expect(view).toHaveAttribute("aria-busy", "true");
    await expect(
      view.getByRole("heading", { name: PREVIEW.title, exact: true }),
    ).toBeVisible();
    go();
    await expect(view).toContainText(
      "This view could not be loaded; reload this page.",
    );
    await expect(view).toHaveAttribute("aria-busy", "false");
    expect(await axeViolations(page)).toEqual([]);
  });

test("first use: an empty collection, a preview, then the execution of the same request", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_normalization",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/knowledge");
  const view = panel(page, PREVIEW);
  await expect(view).toContainText("No records");
  expect(await axeViolations(page)).toEqual([]);

  await send(page, PREVIEW, seeded.input, seeded.root);
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toContainText(RUN);
  await view.getByRole("button", { name: RUN, exact: true }).focus();
  await page.keyboard.press("Enter");
  const record = view.getByRole("region", { name: "Selected record" });
  await expect(record).toContainText("previewed (partial)");
  await expect(record).toContainText('"status":"partial"');
  await expect(view.getByRole("list", { name: "Omissions" })).toContainText(
    "abstentions",
  );
  await expect(view).toContainText("normalization previewed");
  expect(await axeViolations(page)).toEqual([]);
  const [previewed] = (
    await (await direct(page, server.origin, `${RUNS}/${RUN}/history`)).json()
  ).items;
  await view
    .getByLabel("Find a run or one exact result")
    .fill(previewed.after_ref.digest);
  await page.keyboard.press("Enter");
  await expect(view).toContainText(
    "may be a preview and says nothing of its run",
  );

  await page.goto(server.origin + "/workbench/meaning");
  const execution = panel(page, EXECUTION);
  await send(page, EXECUTION, seeded.input, seeded.root);
  await expect(
    execution.getByRole("region", { name: "Command receipt" }),
  ).toContainText(RUN);
  await execution.getByRole("button", { name: RUN, exact: true }).focus();
  await page.keyboard.press("Enter");
  await expect(
    execution.getByRole("region", { name: "Selected record" }),
  ).toContainText("executed (partial)");
  expect(await axeViolations(page)).toEqual([]);

  // The exact result a preview left is found by its digest, and shown whole.
  // The list is asked once, when the operator submits, and not at each key.
  const asked: string[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (url.pathname === RUNS) asked.push(url.search);
  });
  const { digest } = previewed.after_ref;
  const find = execution.getByLabel("Find a run or one exact result");
  await find.pressSequentially(digest);
  await expect(find).toHaveValue(digest);
  expect(asked).toEqual([]);
  await page.keyboard.press("Enter");
  await expect(execution.getByRole("listitem").first()).toContainText(
    "NormalizeResult",
  );
  await expect(execution).toContainText(`only what was found for ${digest}`);
  await expect(execution).toContainText(
    "may be a preview and says nothing of its run",
  );
  expect(asked).toEqual([`?filter_ref=${digest}`]);
  expect(await axeViolations(page)).toEqual([]);
  await find.fill("0".repeat(64));
  await execution.getByRole("button", { name: "Find", exact: true }).focus();
  await page.keyboard.press("Enter");
  await expect(execution).toContainText("No records");

  // The view and the API are one handler.
  const history = await (
    await direct(page, server.origin, `${RUNS}/${RUN}/history`)
  ).json();
  expect(
    history.items.map((e: { operation_id: string }) => e.operation_id),
  ).toEqual(["res_c01_5", "e201_semantic_execute"]);
  // Neither the address nor the title says what was read or for whom.
  expect(page.url()).toBe(server.origin + "/workbench/meaning");
  expect(await page.title()).not.toContain(RUN);
});

test("a request that is not the admitted one is refused and the draft is kept", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_normalization",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/knowledge");
  const view = panel(page, PREVIEW);
  await send(
    page,
    PREVIEW,
    { ...seeded.input, run_id: "another" },
    seeded.root,
  );
  const refused = view.getByRole("region", { name: "Command refused" });
  await expect(refused).toContainText("fingerprint_differs");
  await expect(view.getByLabel("Input (closed E201 document)")).not.toHaveValue(
    "",
  );
  await expect(view).toContainText("No records");
});

test("a withdrawn use empties the view, and an unknown one never looks empty", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_normalization",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/knowledge");
  const view = panel(page, PREVIEW);
  await send(page, PREVIEW, seeded.input, seeded.root);
  await expect(
    view.getByRole("button", { name: RUN, exact: true }),
  ).toBeVisible();

  await server.command({ op: "judge_normalization_use", answer: "denied" });
  await page.reload();
  await expect(view).toContainText("No records");
  await view.getByLabel("Identifier", { exact: true }).fill(RUN);
  await expect(
    view.getByRole("region", { name: "Selected record" }),
  ).toHaveCount(0);

  await server.command({ op: "judge_normalization_use", answer: "unknown" });
  await page.reload();
  await expect(view).toContainText("current use unknown");
  await expect(view).not.toContainText("No records");
  await expect(
    view.getByRole("button", { name: RUN, exact: true }),
  ).toHaveCount(0);
});

test("a lost answer is an unknown outcome until the same request settles it, never a second execution", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_normalization",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/meaning");
  const view = panel(page, EXECUTION);
  await server.command({ op: "lose_normalization_answer" });
  await send(page, EXECUTION, seeded.input, seeded.root);
  const unknown = view.getByRole("region", { name: "Outcome unknown" });
  await expect(unknown).toBeVisible();
  await unknown.getByRole("button", { name: "Look up the outcome" }).focus();
  await page.keyboard.press("Enter");
  await expect(unknown).toContainText("The outcome is unknown");
  // The draft is kept: the same request, sent as a new command, is served the
  // run that was recorded, and its receipt is the settled answer.
  await unknown
    .getByRole("button", { name: /^Set this command aside/ })
    .focus();
  await page.keyboard.press("Enter");
  await view
    .getByRole("button", { name: "Review the command", exact: true })
    .focus();
  await page.keyboard.press("Enter");
  await view.getByRole("button", { name: "Send exactly this command" }).focus();
  await page.keyboard.press("Enter");
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toContainText(RUN);
  await expect(unknown).toHaveCount(0);
  await expect(
    view.getByRole("button", { name: RUN, exact: true }),
  ).toBeVisible();
  const history = await (
    await direct(page, server.origin, `${RUNS}/${RUN}/history`)
  ).json();
  expect(history.items).toHaveLength(1); // the effect happened once
});
