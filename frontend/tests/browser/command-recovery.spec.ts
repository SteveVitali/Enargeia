import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The shared command path mounted in the shell, driven by the signed-in owner
// against the browser server's fixture command provider and fixture kind
// owner (injected current control: engineered evidence only, never runtime,
// budget, job or human evidence). The same session's direct HTTP requests
// show the UI and the API use one handler, principal, scope and version.
test.describe.configure({ timeout: 120_000 });

const PURPOSE = "workbench fixture authoring";
const authoring = (page: Page) =>
  page.getByRole("region", { name: "Author a library document" });

async function direct(
  page: Page,
  origin: string,
  path: string,
  body?: unknown,
) {
  const token = await page
    .locator('meta[name="csrf-token"]')
    .getAttribute("content");
  const headers = { Origin: origin, "X-CSRF-Token": token! };
  const request = page.context().request;
  return body === undefined
    ? request.get(origin + path, { headers })
    : request.post(origin + path, { headers, data: body });
}

async function fill(page: Page) {
  const panel = authoring(page);
  await panel.getByLabel("Purpose").fill(PURPOSE);
  await panel
    .getByLabel("Reason")
    .fill("Fixture authoring through the shared path");
  await panel.getByLabel("Budget root").fill("fixture-root");
  await panel.getByLabel("Document body (JSON)").fill('{"name": "fixture"}');
  return panel;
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

test("without a command service the panels are blocked and the direct route refuses", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  for (const module of ["meaning", "operations"]) {
    await page.goto(server.origin + "/workbench/" + module);
    const blocked = page.locator(".command-panel [data-state='blocked']");
    await expect(blocked).toContainText("the command service is not connected");
    await expect(page.locator(".command-panel button")).toHaveCount(0);
  }
  const refused = await direct(
    page,
    server.origin,
    commandWire.routes.e201_precondition_read.path,
    {
      operation_id: "e201_authoring_create",
      path_parameters: [],
      realm: "synthetic",
      tenant_id: "t",
      purpose: PURPOSE,
    },
  );
  expect(refused.status()).toBe(503);
  expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  expect((await refused.json()).code).toBe("current_authority_unknown");
});

test("authoring through the panel and direct HTTP read the same receipt", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await server.command({
    op: "connect_commands",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/meaning");
  const panel = await fill(page);
  // Keyboard: the precondition read is a native button reached and pressed.
  await panel
    .getByRole("button", { name: "Read the command precondition" })
    .focus();
  await page.keyboard.press("Enter");
  const preview = panel.getByRole("region", { name: "Command preview" });
  await expect(preview).toContainText('"admit-');
  await expect(preview).toContainText("fixture-epoch / 1");
  await preview.getByRole("button", { name: "Submit this command" }).click();
  const receipt = panel.getByRole("region", { name: "Command receipt" });
  await expect(receipt).toContainText("succeeded");
  await expect(receipt).toContainText(
    "No job: the job service is not connected.",
  );
  await expect(receipt).toContainText("fixture-root");
  const heading = (await receipt.getByRole("heading").textContent())!;
  const operationId = heading.replace("Receipt ", "");
  const read = await direct(
    page,
    server.origin,
    commandWire.routes.e201_ops_1.path.replace("{id}", operationId),
  );
  expect(read.status()).toBe(200);
  const body = await read.json();
  expect(body.operation_id).toBe(operationId);
  expect(body.state).toBe("succeeded");
  expect(read.headers()["cache-control"]).toBe("no-store, private");
  expect(await axeViolations(page)).toEqual([]);
});

test("a lost response is outcome unknown and the lookup finds the original", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await server.command({
    op: "connect_commands",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/meaning");
  let posted = 0;
  await page.route(
    server.origin + commandWire.routes.e201_authoring_create.path,
    async (route) => {
      posted++;
      await route.fetch(); // the server admits the command; its answer is lost
      await route.abort("connectionreset");
    },
  );
  const panel = await fill(page);
  await panel
    .getByRole("button", { name: "Read the command precondition" })
    .click();
  await panel.getByRole("button", { name: "Submit this command" }).click();
  const unknown = panel.getByRole("region", { name: "Outcome unknown" });
  await expect(unknown.locator("[data-state='outcome_unknown']")).toBeVisible();
  // A lookup that itself fails keeps the outcome unknown and the lookup available.
  let lookups = 0;
  await page.route(
    server.origin + commandWire.routes.e201_ops_2.path,
    async (route) => {
      if (lookups++ === 0) await route.abort("connectionreset");
      else await route.continue();
    },
  );
  await unknown.getByRole("button", { name: "Look up the outcome" }).click();
  await expect(unknown.locator("[data-state='no_safe_answer']")).toBeVisible();
  await expect(
    panel.getByRole("button", { name: /Read the command precondition/ }),
  ).toBeVisible();
  await unknown.getByRole("button", { name: "Look up the outcome" }).click();
  const lookup = unknown.getByRole("region", { name: "Outcome lookup" });
  await expect(lookup).toContainText("Lookup: found");
  await expect(
    lookup.getByRole("region", { name: "Command receipt" }),
  ).toContainText("succeeded");
  await expect(unknown.getByRole("button", { name: /Resend/ })).toHaveCount(0);
  expect(posted, "no automatic resend").toBe(1);
});

test("the command panels reflow at 320 px with wide fonts and keep 44 px targets", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await server.command({
    op: "connect_commands",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/meaning");
  const panel = await fill(page);
  await panel
    .getByRole("button", { name: "Read the command precondition" })
    .click();
  await panel.getByRole("button", { name: "Submit this command" }).click();
  await expect(
    panel.getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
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
      offenders: [...document.querySelectorAll(".command-panel *")]
        .filter((el) => el.getBoundingClientRect().right > innerWidth)
        .map((el) => el.tagName + ": " + el.textContent!.trim().slice(0, 40)),
      small: [
        ...document.querySelectorAll(
          ".command-panel button, .command-panel input, .command-panel select",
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
