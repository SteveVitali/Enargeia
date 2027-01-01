import axe from "axe-core";
import type { Page } from "@playwright/test";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The accepted content view of `/workbench/knowledge` (ARCH-C03, RES-C09),
// driven by keyboard by the signed-in owner against the browser server's content
// owner: the real reader over content kept in memory, `two` in two partitions
// and `many` in 201. Engineered evidence only, never runtime, source or human
// evidence.
type Server = Parameters<Parameters<typeof test>[2]>[0]["server"];
type Owner = Parameters<Parameters<typeof test>[2]>[0]["owner"];

const panel = (page: Page) =>
  page.getByRole("region", { name: "Accepted content", exact: true });
const record = (page: Page) =>
  panel(page).getByRole("region", { name: "Selected record" });

const part = (page: Page) =>
  panel(page).getByRole("combobox", { name: /^Part/ });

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

async function opened(server: Server, owner: Owner, commit: string) {
  await server.command({
    op: "connect_content",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await owner.page.goto(server.origin + "/workbench/knowledge");
  await find(owner.page, commit);
}

async function find(page: Page, commit: string) {
  await panel(page).getByLabel("Identifier").focus();
  await page.keyboard.type(commit);
}

test("without the owner the view is blocked", async ({ owner, server }) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/knowledge");
  await expect(panel(page)).toContainText("the content owner is not connected");
});

test("a commit, its partition and its exact bytes are opened by keyboard", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner, "two");
  await expect(record(page)).toContainText("accepted (available)");
  await expect(record(page)).toContainText("receipt:two");
  expect(await axeViolations(page)).toEqual([]);

  await press(page, "Open partition 2 of those shown");
  await expect(record(page)).toContainText('"p-1"');
  await expect(record(page)).toContainText('"second"');
  await press(page, "Read the exact bytes of this PartitionContent");
  await expect(record(page)).toContainText("exact_registered_body");
  await expect(record(page)).toContainText("partition_id");
  await expect(part(page)).toHaveValue(
    "content-pages?kind=PartitionContent&version=1",
  );
  expect(await axeViolations(page)).toEqual([]);
  await press(page, "Open the content of its commit");
  await expect(record(page)).toContainText("receipt:two");
  expect(page.url()).toBe(server.origin + "/workbench/knowledge");
});

test("partitions and bytes that follow are read only when asked for", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const asked: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("cursor=")) asked.push(r.url());
  });
  await opened(server, owner, "many");
  await expect(
    panel(page).getByRole("button", { name: /^Open partition / }),
  ).toHaveCount(200);
  expect(asked).toEqual([]);
  await press(page, "Show the partitions that follow");
  await expect(
    panel(page).getByRole("button", { name: /^Open partition / }),
  ).toHaveCount(1);
  expect(asked).toHaveLength(1);
  await press(page, "Read the exact bytes of this ContentManifest");
  await press(page, "Show the bytes that follow");
  await expect(record(page)).toContainText("65536");
  await expect(part(page)).toHaveValue(
    "content-pages?kind=ContentManifest&version=1",
  );
  expect(asked).toHaveLength(2);
});

test("another commit can be found after a later page", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner, "many");
  await press(page, "Show the partitions that follow");
  await expect(
    panel(page).getByRole("button", { name: /^Open partition / }),
  ).toHaveCount(1);
  const asked: string[] = [];
  page.on("request", (r) => asked.push(r.url()));
  await panel(page).getByLabel("Identifier").fill("two");
  await expect(record(page)).toContainText("receipt:two");
  expect(asked.filter((url) => url.includes("cursor="))).toEqual([]);
});

test("a later page, and one that is refused because the content changed, lead back to the start", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const partitions = panel(page).getByRole("button", {
    name: /^Open partition /,
  });
  const start = panel(page).getByRole("button", {
    name: "Show from the start",
    exact: true,
  });
  await opened(server, owner, "many");
  await expect(partitions).toHaveCount(200);
  await expect(start).toHaveCount(0);
  await press(page, "Show the partitions that follow");
  await expect(partitions).toHaveCount(1);
  expect(await axeViolations(page)).toEqual([]);
  await press(page, "Show from the start");
  await expect(partitions).toHaveCount(200);

  await server.command({ op: "spoil_content", partition: "q-0", how: "gone" });
  await press(page, "Show the partitions that follow");
  await expect(panel(page).getByRole("alert").first()).toBeVisible();
  await expect(record(page)).toHaveCount(0);
  await press(page, "Show from the start");
  await expect(partitions).toHaveCount(199);
  await expect(start).toHaveCount(0);
});

test("the bytes of an artifact are found by its kind, its identifier and its version", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner, "two");
  await panel(page).getByLabel("Collection").selectOption("artifacts");
  await panel(page).getByLabel("Identifier").fill("p-1");
  await part(page).selectOption(
    "content-pages?kind=PartitionContent&version=1",
  );
  await expect(record(page)).toContainText("exact_registered_body");
  await expect(record(page)).toContainText("partition_id");
});

test("the receipt of a commit is another owner's, and is asked for by its own read", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner, "two");
  const asked = page.waitForResponse((r) =>
    r.url().endsWith("/v1/engine/commits/two"),
  );
  await press(page, "Open the receipt of its commit");
  expect((await asked).status()).toBe(403); // another grant than this one
  await expect(record(page)).toHaveCount(0);
  await expect(panel(page).getByRole("alert").first()).toContainText(
    "does not permit this operation",
  );
});

test("what is gone, changed, withheld or never was has words of its own", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner, "two");
  const view = panel(page);
  await expect(record(page)).toBeVisible();
  const again = async () => {
    await page.reload();
    await find(page, "two");
  };
  await server.command({ op: "spoil_content", partition: "p-1", how: "gone" });
  await again();
  await expect(record(page)).toContainText("accepted (partial)");
  await expect(view.getByRole("list", { name: "Omissions" })).toContainText(
    "partitions missing",
  );
  await expect(
    view.getByRole("button", { name: /^Open partition / }),
  ).toHaveCount(1);
  expect(await axeViolations(page)).toEqual([]);

  await server.command({
    op: "spoil_content",
    partition: "p-0",
    how: "changed",
  });
  await again();
  await expect(view).toContainText(
    "cannot be shown to be exactly what was accepted",
  );
  await expect(record(page)).toHaveCount(0);

  await server.command({
    op: "judge_assertion_use",
    assertion: "first",
    answer: "denied",
  });
  await again();
  const withheld = await view.getByRole("alert").first().textContent();
  await expect(view).not.toContainText("exactly what was accepted");
  await page.reload();
  await find(page, "never");
  const never = view.getByRole("alert").first();
  await expect(never).toBeVisible();
  expect(await never.textContent()).toBe(withheld);
});

test("a lost connection is never shown as content that is not there", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.route("**/v1/engine/commits/**", (route) =>
    route.abort("connectionreset"),
  );
  await opened(server, owner, "two");
  await expect(record(page)).toHaveCount(0);
  await expect(panel(page)).toContainText(/unknown|no answer|could not/i);
  await expect(panel(page)).not.toContainText("is unavailable");
});

test("the view reflows at 320 px and at 200% text", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await opened(server, owner, "two");
  await press(page, "Read the exact bytes of this ContentManifest");
  await expect(record(page)).toContainText("exact_registered_body");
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
});
