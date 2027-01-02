import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The generation view of `/workbench/operations` and the release view of
// `/workbench/knowledge` (ARCH-C04, ARCH-C05), driven by keyboard by the signed-in
// owner against the browser server's owner over records in memory: nothing is
// validated or published here. Engineered evidence only, never runtime, source or
// human evidence.
type Server = Parameters<Parameters<typeof test>[2]>[0]["server"];
type Owner = Parameters<Parameters<typeof test>[2]>[0]["owner"];

const panel = (page: Page, name: string) =>
  page.getByRole("region", { name, exact: true });
const generations = (page: Page) => panel(page, "Generations");
const releases = (page: Page) => panel(page, "Releases");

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

type Panel = ReturnType<typeof panel>;

async function press(page: Page, view: Panel, name: string) {
  await view.getByRole("button", { name, exact: true }).focus();
  await page.keyboard.press("Enter");
}

async function opened(server: Server, owner: Owner) {
  await server.command({
    op: "connect_releases",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await owner.page.goto(server.origin + "/workbench/operations");
}

// Reviews the command that is filled in, and sends it.
async function send(page: Page, view: Panel) {
  await view
    .getByRole("textbox", { name: "Reason", exact: true })
    .fill("It is ready");
  await view.getByLabel("Budget root").fill("fixture-root");
  await press(page, view, "Review the command");
  await expect(
    view.getByRole("region", { name: "Review the command" }),
  ).toContainText("admit-");
  await press(page, view, "Send exactly this command");
}

async function nothingPublished(page: Page) {
  await expect(releases(page)).toContainText("this collection");
  await expect(releases(page)).not.toContainText("release-1");
}

const input = (view: Panel) => view.getByLabel("Input (closed E201 document)");

async function validate(page: Page, server: Server) {
  const view = generations(page);
  await view.getByLabel("Identifier", { exact: true }).fill("generation-1");
  await view.getByLabel("Operation").selectOption("arch_c04_4");
  // Before the first validation nothing is shown: the operator names it.
  await input(view).fill(
    JSON.stringify({
      target_ref: {
        schema_uri: "urn:enargeia:phase2:D201:contracts:1",
        kind: "GenerationManifest",
        id: "generation-1",
        version: null,
        digest: null,
      },
      checkpoint_ref: null,
      basis_refs: [],
    }),
  );
  await send(page, view);
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toContainText("validate recorded");
  await server.command({ op: "end_release_operation", code: "" });
}

async function publish(page: Page) {
  const view = generations(page);
  await press(page, view, "generation-1");
  await press(page, view, "arch_c04_5");
  const sent = JSON.parse(await input(view).inputValue()) as {
    review: Record<string, unknown>;
  };
  expect(sent.review.decision).toBeNull(); // the view approves nothing
  const cited = (kind: string) => ({
    schema_uri: "urn:enargeia:phase2:E201:contracts:1",
    kind,
    id: `synthetic-${kind}`,
    version: null,
    digest: null,
  });
  Object.assign(sent.review, {
    decision: "approve",
    rubric_ref: cited("Rubric"),
    impact_ref: cited("ImpactPreview"),
  });
  await input(view).fill(JSON.stringify(sent));
  await send(page, view);
}

test("without the owner both views are blocked", async ({ owner, server }) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/operations");
  await expect(generations(page)).toContainText(
    "the release owner is not connected",
  );
  await page.goto(server.origin + "/workbench/knowledge");
  await expect(releases(page)).toContainText(
    "the release owner is not connected",
  );
  const token = await page
    .locator('meta[name="csrf-token"]')
    .getAttribute("content");
  const refused = await page
    .context()
    .request.get(server.origin + "/v1/engine/serving-heads", {
      headers: { Origin: server.origin, "X-CSRF-Token": token! },
    });
  expect(refused.status()).toBe(503);
  expect(refused.headers()["content-type"]).toBe(commandWire.problem);
});

test("a generation is validated, published as it was shown, and then served", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = generations(page);
  await opened(server, owner);
  await validate(page, server);
  await page.reload();
  await press(page, view, "generation-1");
  const record = view.getByRole("region", { name: "Selected record" });
  await expect(record).toContainText("validated (available)");
  await publish(page);
  await expect(
    view.getByRole("region", { name: "Command receipt" }),
  ).toContainText("publish recorded");
  await page.goto(server.origin + "/workbench/knowledge");
  await nothingPublished(page); // it is only recorded

  await server.command({ op: "end_release_operation", code: "" });
  await page.reload();
  const published = releases(page);
  await published.getByLabel("Collection").selectOption("serving-heads");
  await press(page, published, "release-1");
  const release = published.getByRole("region", { name: "Selected record" });
  await expect(release).toContainText("serving, head revision 1 (available)");
  await expect(release).toContainText(
    "a published release was delivered to nobody",
  );
  await expect(published).toContainText("publish completed");
  expect(await axeViolations(page)).toEqual([]);
});

test("a publication that fails says so, and nothing is served", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const view = generations(page);
  await opened(server, owner);
  await validate(page, server);
  await page.reload();
  await server.command({ op: "lose_releases_answer" });
  await publish(page);
  await expect(
    view.getByRole("region", { name: "Outcome unknown" }),
  ).toBeVisible();
  await server.command({
    op: "end_release_operation",
    code: "release_content_held",
  });
  await page.reload();
  await press(page, view, "generation-1");
  // Why it failed can tell of a repair: the job's reader is told.
  await expect(view).toContainText("publish failed: refused");
  await expect(view).not.toContainText(/content.held/);
  expect(await axeViolations(page)).toEqual([]);
  await page.goto(server.origin + "/workbench/knowledge");
  await nothingPublished(page);
});

test("an open candidate reflows at 320 px and at 200% text", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner);
  await validate(page, server);
  await page.reload();
  await press(page, generations(page), "generation-1");
  await expect(generations(page)).toContainText("validated (available)");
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
