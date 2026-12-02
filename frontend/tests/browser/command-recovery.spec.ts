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
  await expect(receipt).toContainText("No job");
  await expect(receipt).not.toContainText("job service");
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

/** Every command-panel element fits at 320 px / 200 % text, with platform
 * and wide fonts, and every control keeps a 44 px target. */
async function expectReflow(page: Page, state: string) {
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
    const conditions = `${state}: ${width} px, ${font} text, ${wide ? "wide" : "platform"} fonts`;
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
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.evaluate(() => {
    document.documentElement.style.fontSize = "";
    document.adoptedStyleSheets = [];
  });
}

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
  await expect(
    panel.getByRole("region", { name: "Command preview" }),
  ).toBeVisible();
  await expectReflow(page, "preview");
  await panel.getByRole("button", { name: "Submit this command" }).click();
  await expect(
    panel.getByRole("region", { name: "Command receipt" }),
  ).toBeVisible();
  await expectReflow(page, "receipt");
});

/** Make the authoring POST reach the server and lose its answer. */
async function loseCommandAnswers(page: Page, origin: string) {
  const sent: string[] = [];
  await page.route(
    origin + commandWire.routes.e201_authoring_create.path,
    async (route) => {
      sent.push(route.request().postData() ?? "");
      await route.fetch(); // the server admits the command; its answer is lost
      await route.abort("connectionreset");
    },
  );
  return sent;
}

test("a lost connection keeps the outcome-unknown command and its full lookup identity", async ({
  owner,
  server,
}) => {
  const { page, endpoint, reads } = owner;
  await server.command({
    op: "connect_commands",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/meaning");
  const sent = await loseCommandAnswers(page, server.origin);
  const panel = await fill(page);
  await panel
    .getByRole("button", { name: "Read the command precondition" })
    .click();
  const preview = panel.getByRole("region", { name: "Command preview" });
  const key = (await preview
    .locator("dt", { hasText: "Idempotency-Key" })
    .locator("+ dd")
    .textContent())!.trim();
  const fingerprint = (await preview
    .locator("dt", { hasText: "Request fingerprint" })
    .locator("+ dd")
    .textContent())!.trim();
  expect(fingerprint).toMatch(/^[a-f0-9]{64}$/);
  const principal = (await preview
    .locator("dt", { hasText: "Principal" })
    .locator("+ dd")
    .textContent())!.trim();
  expect(principal).not.toBe("");
  await preview.getByRole("button", { name: "Submit this command" }).click();
  const unknown = panel.getByRole("region", { name: "Outcome unknown" });
  await expect(unknown.locator("[data-state='outcome_unknown']")).toBeVisible();
  await expect(unknown).toContainText(key);
  await expect(unknown).toContainText(fingerprint);
  await expectReflow(page, "outcome unknown");
  // The reviewers' probe: one registration read fails (a lost connection)
  // and the visibility refresh reports it. The shell remounts the panel and
  // discards its draft, but the pending command and its identity stay.
  await reads.quiesce();
  await page.route(endpoint, (route) => route.abort("internetdisconnected"), {
    times: 1,
  });
  await reads.reveal();
  await expect(page.getByRole("status").first()).toHaveText(
    "Connection lost. Current registration is unknown.",
  );
  await expect(panel.getByLabel("Purpose")).toHaveValue("");
  await expect(unknown.locator("[data-state='outcome_unknown']")).toBeVisible();
  await expect(unknown).toContainText(key);
  await expect(unknown).toContainText(fingerprint);
  await expect(unknown).toContainText(principal);
  // The same principal looks it up and finds the original; nothing is resent.
  await unknown.getByRole("button", { name: "Look up the outcome" }).click();
  await expect(
    unknown.getByRole("region", { name: "Outcome lookup" }),
  ).toContainText("Lookup: found");
  expect(sent.length, "no automatic resend").toBe(1);
});

test("a session end discards the pending command: nothing of it is shown", async ({
  owner,
  server,
}) => {
  const { page, reads } = owner;
  await server.command({
    op: "connect_commands",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/meaning");
  await loseCommandAnswers(page, server.origin);
  const panel = await fill(page);
  await panel
    .getByRole("button", { name: "Read the command precondition" })
    .click();
  await panel.getByRole("button", { name: "Submit this command" }).click();
  const unknown = panel.getByRole("region", { name: "Outcome unknown" });
  await expect(unknown).toBeVisible();
  const key = (await unknown
    .locator("dt", { hasText: "Idempotency-Key" })
    .locator("+ dd")
    .textContent())!.trim();
  // The session ends from another context; the next read is refused.
  await reads.quiesce();
  await owner.resetPassword("3");
  await reads.reveal();
  await expect(page.getByRole("status").first()).toHaveText(
    "Session ended. Sign in again.",
  );
  await expect(unknown).toHaveCount(0);
  await expect(page.getByText(key)).toHaveCount(0);
});

test("the preview is the complete request: duplicate members are refused, an edit discards it, one submit sends once", async ({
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
  page.on("request", (request) => {
    if (
      request.method() === "POST" &&
      request.url() ===
        server.origin + commandWire.routes.e201_authoring_create.path
    )
      posted++;
  });
  const panel = await fill(page);
  const read = panel.getByRole("button", {
    name: "Read the command precondition",
  });
  // JSON.parse would keep the last "name"; the server refuses the body.
  await panel
    .getByLabel("Document body (JSON)")
    .fill('{"name": "a", "name": "b"}');
  await read.click();
  await expect(panel.getByRole("alert")).toContainText("repeats a member name");
  await expect(
    panel.getByRole("region", { name: "Command preview" }),
  ).toHaveCount(0);
  await panel.getByLabel("Document body (JSON)").fill('{"name": "fixture"}');
  await read.click();
  const preview = panel.getByRole("region", { name: "Command preview" });
  await expect(preview).toContainText(
    "POST " + commandWire.routes.e201_authoring_create.path,
  );
  await expect(preview).toContainText('"admit-');
  await expect(preview).toContainText(
    "Fixture authoring through the shared path",
  );
  await expect(preview).toContainText('"budget_root_id":"fixture-root"');
  await expect(preview).toContainText('"kind":"KnowledgeDefinition"');
  await expect(preview).toContainText('{"name":"fixture"}');
  // Editing the draft discards the preview: what was shown is no longer sent.
  await panel.getByLabel("Reason").fill("Another reason");
  await expect(preview).toHaveCount(0);
  await expect(panel).toContainText("its preview was discarded");
  await read.click();
  await expect(preview).toContainText("Another reason");
  const submit = preview.getByRole("button", { name: "Submit this command" });
  // Two clicks in one task: the second finds no submit control (the panel is
  // single flight), and the client sends one pending command at a time.
  await submit.evaluate((el: HTMLElement) => {
    el.click();
    el.click();
  });
  await expect(submit).toHaveCount(0);
  await expect(
    panel.getByRole("region", { name: "Command receipt" }),
  ).toContainText("succeeded");
  expect(posted, "one submit intent is one request").toBe(1);
});
