import axe from "axe-core";
import type { Page } from "@playwright/test";
import { commandWire } from "../../src/wire.generated.ts";
import { expect, test } from "./support/fixtures.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The mounted `/workbench/catalog` documents, pages, segments, extraction runs
// and locators (C201-UI12), driven by the signed-in owner against the browser
// server's in-process extraction registry over evidence a real acquisition run
// retained (a scripted ten-page scan; the OCR report is a fixture input: page 7
// missing, page 8 encrypted, the key 001O read with an uncalibrated score). The
// worker is the server's `execute_extraction` op; nothing contacts a source or
// an OCR service. Engineered evidence only, never runtime, source or human
// evidence. Each step's direct HTTP read with the same session shows the view
// and the API use one handler.
test.describe.configure({ timeout: 180_000 });
test.use({ actionTimeout: 15_000 });

const BUDGET = "catalog-root";
const panel = (page: Page) =>
  page.getByRole("region", { name: "Documents and extraction" });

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

test("without the extraction owner the view is blocked and every read refused", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.goto(server.origin + "/workbench/catalog");
  await expect(panel(page)).toContainText(
    "the extraction owner is not connected",
  );
  for (const path of [
    "/v1/engine/documents/x",
    "/v1/engine/documents/x/segments",
    "/v1/engine/locators/x/resolve",
  ]) {
    const refused = await direct(page, server.origin, path);
    expect(refused.status(), path).toBe(503);
    expect(refused.headers()["content-type"]).toBe(commandWire.problem);
  }
});

test("a document's pages, segments, extractions and locators read as the API answers", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  const seeded = await server.command({
    op: "connect_extraction",
    mailbox: owner.mailbox,
    password: owner.password,
  });
  await page.goto(server.origin + "/workbench/catalog");
  const view = panel(page);
  expect(await axeViolations(page)).toEqual([]);

  // The document: observed, its page set still unknown.
  await view.getByLabel("Identifier").fill(seeded.document);
  const record = view.getByRole("region", { name: "Selected record" });
  await expect(record).toContainText("observed (available)");
  await expect(view.getByRole("list", { name: "Omissions" })).toContainText(
    "page set unknown",
  );

  // Its pages keep unknown geometry; its segments keep the literal 001O.
  const part = view.getByRole("region", { name: "Listed records" });
  await view.getByLabel("Part").selectOption("pages");
  await expect(part).toContainText('"not_observed"');
  await expect(part).toContainText('"encrypted"');
  await view.getByLabel("Part").selectOption("segments");
  await expect(part).toContainText('"001O"');
  const segments = await (
    await direct(
      page,
      server.origin,
      `/v1/engine/documents/${seeded.document}/segments`,
    )
  ).json();
  expect(segments.items.map((s: { text: string }) => s.text)).toEqual([
    "001O",
    "001O",
  ]);
  expect(await axeViolations(page)).toEqual([]);

  // A new plan from its closed E201 request, citing the extract use review.
  await view.getByLabel("Operation").selectOption("c201_ui12_5");
  await view
    .getByLabel("Input (closed E201 document)")
    .fill(JSON.stringify(seeded.plan));
  await view
    .getByLabel("Authority references (E201 Ref array, optional)")
    .fill(JSON.stringify(seeded.authority));
  await view.getByLabel("Budget root").fill(BUDGET);
  await view.getByLabel("Reason").fill("Synthetic extraction fixture");
  await view
    .getByRole("button", { name: "Review the command", exact: true })
    .click();
  const review = view.getByRole("region", { name: "Review the command" });
  await expect(review).toContainText("admit-");
  await review
    .getByRole("button", { name: "Send exactly this command" })
    .click();
  const receipt = view.getByRole("region", { name: "Command receipt" });
  await expect(receipt).toContainText("ExtractionRun");

  // The planned version is listed before the worker runs, then the executed one.
  await view.getByLabel("Part").selectOption("extractions");
  await expect(part).toContainText('"planned"');
  await server.command({ op: "execute_extraction" });
  const listed = await (
    await direct(
      page,
      server.origin,
      `/v1/engine/documents/${seeded.document}/extractions`,
    )
  ).json();
  expect(listed.items.map((v: { status: string }) => v.status)).toEqual([
    "planned",
    "partial",
    "planned",
    "partial",
  ]);

  // Locators: the key's region is exact; the missing page has none.
  await view.getByLabel("Collection").selectOption("locators");
  await view.getByLabel("Identifier").fill(`${seeded.run}-segment-1-locator`);
  await expect(record).toContainText("exact (available)");
  await view.getByLabel("Identifier").fill(`${seeded.run}-page-7-locator`);
  await expect(record).toContainText("unavailable (unavailable)");
  await expect(view.getByRole("list", { name: "Omissions" })).toContainText(
    "page unlocated",
  );
  const resolved = await (
    await direct(
      page,
      server.origin,
      `/v1/engine/locators/${seeded.run}-page-7-locator/resolve`,
    )
  ).json();
  expect(resolved.document.resolution).toBe("unavailable");
});
