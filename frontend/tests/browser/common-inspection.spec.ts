import axe from "axe-core";
import { gzipSync } from "node:zlib";
import type { Locator, Page } from "@playwright/test";
import { expect, test } from "./support/fixtures.ts";
import { withPausedBody } from "./support/response-body/paused.ts";
import { ROUTES } from "./support/routes.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The common inspection components mounted in the shell, driven through the
// fixture registration the owner reads (injected positive current control:
// engineered evidence only, never runtime or human evidence).
// Each test signs up a fresh owner first; the widened registration renders
// every catalog capability.
test.describe.configure({ timeout: 120_000 });

const inspection = (page: Page) =>
  page.getByRole("region", { name: "Capability inspection", exact: true });
const poll = { timeout: 15_000 };

async function overview(page: Page, origin: string) {
  await page.goto(origin + "/workbench");
  await expect(page.getByRole("status")).toHaveText(
    "Current registration checked.",
  );
}

/** Each enabled control in `scope` is at least 44 × 44 CSS pixels. */
async function smallTargets(scope: Locator) {
  return scope.evaluate((root) =>
    [...root.querySelectorAll("button, select, input, summary")]
      .map(
        (el) =>
          [
            el.textContent?.trim().slice(0, 40),
            el.getBoundingClientRect(),
          ] as const,
      )
      .filter(([, r]) => r.width > 0 && (r.width < 44 || r.height < 44))
      .map(([name]) => name),
  );
}

/**
 * The page's horizontal overflow and what causes it: every element and every
 * run of text (a text node's own boxes, which an element's box can hide)
 * whose right edge passes the viewport, outside the labelled scroll regions
 * that hold wide data.
 */
async function pageOverflow(page: Page) {
  return page.evaluate(() => {
    const offenders: string[] = [];
    const name = (el: Element) =>
      `${el.tagName.toLowerCase()}${el.className ? "." + String(el.className).replace(/ /g, ".") : ""}`;
    for (const el of document.querySelectorAll("body *")) {
      if (el.closest(".scroll")) continue;
      const right = el.getBoundingClientRect().right;
      if (right > innerWidth)
        offenders.push(
          `${name(el)} right ${right.toFixed(1)}: ${el.textContent!.trim().slice(0, 40)}`,
        );
    }
    const walker = document.createTreeWalker(
      document.body,
      NodeFilter.SHOW_TEXT,
    );
    for (let text = walker.nextNode(); text; text = walker.nextNode()) {
      const parent = text.parentElement!;
      if (parent.closest(".scroll") || !text.textContent!.trim()) continue;
      const range = document.createRange();
      range.selectNodeContents(text);
      for (const box of range.getClientRects())
        if (box.width > 0 && box.right > innerWidth) {
          offenders.push(
            `text in ${name(parent)} right ${box.right.toFixed(1)}: ${text.textContent!.trim().slice(0, 40)}`,
          );
          break;
        }
    }
    return {
      scrollWidth: document.documentElement.scrollWidth,
      innerWidth,
      offenders,
    };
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
    ).violations.map(
      (v) => `${v.id}: ${v.nodes.map((n) => n.target).join(" ")}`,
    ),
  );
}

test("the overview inspects each permitted capability by keyboard, equal to the direct read", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await overview(page, server.origin);
  const body = (await (await owner.direct()).json()) as {
    version: string;
    policy_epoch: string;
    items: { capability_id: string }[];
  };
  const panel = inspection(page);
  const caption = panel.locator("caption");
  await expect(caption).toHaveText(
    `Capabilities · Rows 1–${body.items.length} of ${body.items.length}`,
  );
  // Parity: the same principal, scope and version through the UI and HTTP.
  const shown = await panel.locator("tbody th[scope=row]").allTextContents();
  expect(shown.sort()).toEqual(body.items.map((i) => i.capability_id).sort());
  // The shell's status line is the one live region for read transitions; the
  // inspection adds only its page range, which changes on paging.
  await expect(
    panel.locator("[aria-live], [role=status], [role=alert]"),
  ).toHaveCount(1);
  const inspect = panel.getByRole("button", { name: "Inspect ARCH-C01" });
  await inspect.focus();
  await page.keyboard.press("Enter");
  const heading = panel.getByRole("heading", { name: "Capability ARCH-C01" });
  await expect(heading).toBeFocused();
  await expect(inspect).toHaveAttribute("aria-pressed", "true");
  // A focused pressed button shows the 3 px focus ring (E201 §7, WCAG 2.4.7)
  // and keeps a pressed cue that is not its outline.
  await page.keyboard.press("Shift+Tab");
  await inspect.focus();
  expect(
    await inspect.evaluate((el) => {
      const style = getComputedStyle(el);
      return [
        el.matches(":focus-visible"),
        style.outlineWidth,
        style.outlineStyle,
        style.outlineOffset,
        style.textDecorationLine,
      ];
    }),
  ).toEqual([true, "3px", "solid", "3px", "underline"]);
  await page.keyboard.press("Enter");
  await expect(heading).toBeFocused();
  const detail = panel.getByRole("article", { name: "Capability ARCH-C01" });
  await expect(detail.locator("dd code")).toHaveText(body.version);
  await expect(detail.locator("dd time")).toHaveAttribute("datetime", /Z$/);
  await expect(detail.locator("dd").nth(3)).toHaveText(
    `current grant, policy epoch ${body.policy_epoch}`,
  );
  const evidence = detail.getByRole("table", {
    name: "Evidence recorded for ARCH-C01",
  });
  await expect(
    evidence.getByRole("row", { name: "Implemented No" }),
  ).toHaveCount(1);
  await expect(
    evidence.getByRole("row", { name: "Runtime-verified Not recorded" }),
  ).toHaveCount(1);
  // The registration records evidence, not duties: no duty or owner is inferred.
  const unrecorded = detail.getByRole("region", {
    name: "Evidence not yet recorded as done",
  });
  await expect(unrecorded).toContainText(
    `Implemented — recorded as not done. Owner: not named by the registration (its operations' handler owners: ${owner.operation.handler_owner}).`,
  );
  await expect(panel).not.toContainText("Remaining duties");
  const operations = detail.getByRole("list", {
    name: "Operations of ARCH-C01",
  });
  await expect(operations).toContainText(
    `${owner.operation.operation_id} · Unavailable (unsupported): no handler is connected for this operation. Owner: ${owner.operation.handler_owner}.`,
  );
  // Only supported actions become controls; none is supported here.
  await expect(detail.getByRole("button", { name: /^Run/ })).toHaveCount(0);
  await page.locator("#activity summary").click();
  await expect(page.locator("#activity")).toContainText(
    "Blocked: Command receipts, job status and budgets cannot be read",
  );
  await expect(page.locator("#activity")).not.toContainText("receipt_id");
});

test("refusals replace inspected records with typed blocked, empty and restored states", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await overview(page, server.origin);
  const panel = inspection(page);
  await panel.getByRole("button", { name: "Inspect ARCH-C01" }).click();
  await expect(panel.getByRole("article")).toBeVisible();
  const notice = panel.locator("[data-state]").first();

  await server.command({ op: "deny_registration" });
  await expect(notice).toHaveText(
    "Blocked: Your current grant does not permit this read. Safe prerequisite owner: your access administrator.",
    poll,
  );
  // Non-disclosure: no capability, count or operation of the refused read stays.
  await expect(panel).not.toContainText("ARCH-C01");
  await expect(panel.locator("table, article, caption")).toHaveCount(0);
  await expect(panel).not.toContainText("disclosed");
  // The activity drawer reports the same refusal, not an empty registration.
  await page.locator("#activity summary").click();
  await expect(page.locator("#activity [data-state]")).toHaveText(
    "Blocked: Your current grant does not permit this read. Safe prerequisite owner: your access administrator.",
  );
  expect((await owner.direct()).status()).toBe(403);

  // A refused read stops polling (A1); the next state is read on reload.
  await server.command({ op: "disable" });
  await page.reload();
  await expect(notice).toHaveText(
    "Blocked: Current authority could not be verified. Safe prerequisite owner: the current-control service.",
    poll,
  );
  expect((await owner.direct()).status()).toBe(503);

  await owner.enable();
  // A lost connection is unknown, never empty; reloading retries the read.
  await page.route(owner.endpoint, (route) => route.abort());
  await page.reload();
  await expect(notice).toHaveText(
    "Unknown: Missing evidence: A response from the workbench (connection lost). Nothing is shown in its place.",
    poll,
  );
  await page.unroute(owner.endpoint);
  await page.reload();
  await expect(notice).toHaveText(/^Current:/, poll);
  await server.command({ op: "hide_capabilities" });
  await expect(panel.locator('[data-state="empty"]')).toHaveText(
    "No records: No records in the current registration.",
    poll,
  );
  // After the refusals and reloads no selection is shown.
  await expect(panel.getByRole("article")).toHaveCount(0);
});

test("pages, sort order, record view and the bounded graph select the same capability", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await server.command({ op: "widen" });
  await overview(page, server.origin);
  const panel = inspection(page);
  const total = Number(
    (await panel.locator("caption").textContent())!.match(/of (\d+)$/)![1],
  );
  expect(total).toBeGreaterThan(50);
  await expect(panel.locator("caption")).toHaveText(
    `Capabilities · Rows 1–50 of ${total}`,
  );
  await expect(panel.locator("tbody tr")).toHaveCount(50);
  // Inspection never reads on its own: paging, sorting and the record view
  // issue no request besides the shell's registration poll.
  let requests = 0;
  page.on("request", (r) => {
    if (r.url() !== owner.endpoint) requests++;
  });
  await panel.getByRole("button", { name: "Next page" }).click();
  await expect(panel.locator("caption")).toBeFocused();
  await expect(panel.locator("caption")).toHaveText(
    `Capabilities · Rows 51–${total} of ${total}`,
  );
  await panel.getByLabel("Rows per page").selectOption("200");
  await expect(panel.locator("tbody tr")).toHaveCount(total);
  const sort = panel.getByRole("button", { name: "Capability", exact: true });
  await sort.click();
  await sort.click();
  await expect(panel.locator("th[aria-sort=descending]")).toHaveCount(1);
  const ids = await panel.locator("tbody th[scope=row]").allTextContents();
  expect(ids).toEqual([...ids].sort((a, b) => b.localeCompare(a, "en")));
  await panel.getByRole("button", { name: "Record view" }).click();
  await expect(panel.locator("dl.record")).toHaveCount(total);
  await panel.getByRole("button", { name: "Record view" }).click();
  expect(requests).toBe(0);

  // The knowledge module has more capabilities than one graph request roots.
  await page.goto(server.origin + "/workbench/knowledge");
  const knowledge = inspection(page);
  await expect(knowledge.locator("caption")).toContainText("Rows 1–");
  const rows = await knowledge.locator("tbody tr").count();
  expect(rows).toBeGreaterThan(20);
  await knowledge.getByRole("button", { name: "Relations graph" }).click();
  const graph = knowledge.getByRole("region", {
    name: "Knowledge explorer & resolution graph",
    exact: true,
  });
  await expect(graph).toContainText(
    `${rows - 20} of ${rows} roots omitted: at most 20 roots per request.`,
  );
  await graph.getByRole("button", { name: "Expand one level" }).click();
  await expect(graph).toContainText("depth 2 of at most 3");
  const counts = (await graph.locator("p").first().textContent())!.match(
    /(\d+) nodes and (\d+) relations/,
  )!;
  expect(Number(counts[1])).toBeLessThanOrEqual(200);
  expect(Number(counts[2])).toBeLessThanOrEqual(500);
  // The node and edge cuts are exercised by the bounds unit tests; here the
  // root cut stays visible after the expansion.
  await expect(graph.locator('[data-state="partial"] li')).toHaveText([
    `${rows - 20} of ${rows} roots omitted: at most 20 roots per request.`,
  ]);
  // Graph and table actions select the same capability detail.
  const first = (await knowledge
    .locator("tbody th[scope=row]")
    .first()
    .textContent())!;
  await graph
    .getByRole("list", { name: /outline$/ })
    .getByRole("button", { name: "Select " + first, exact: true })
    .click();
  await expect(
    knowledge.getByRole("heading", { name: "Capability " + first }),
  ).toBeFocused();
  await knowledge.getByRole("button", { name: "Inspect " + first }).click();
  await expect(
    knowledge.getByRole("button", { name: "Inspect " + first }),
  ).toHaveAttribute("aria-pressed", "true");
  const relation = graph.getByRole("table", { name: /relations/ });
  const target = (await relation
    .locator("tbody tr td code")
    .first()
    .textContent())!;
  await relation
    .getByRole("button", { name: "Select " + target })
    .first()
    .click();
  await expect(
    graph
      .getByRole("list", { name: /outline$/ })
      .getByRole("button", { name: "Select " + target, exact: true })
      .first(),
  ).toHaveAttribute("aria-pressed", "true");
});

test("a draft survives a version conflict, errors link to their field and session end discards both", async ({
  owner,
  server,
}) => {
  const { page, context } = owner;
  await overview(page, server.origin);
  const panel = inspection(page);
  const field = panel.getByLabel("Capability ID contains", { exact: false });
  await field.fill("no spaces!");
  await panel.getByRole("button", { name: "Apply filter" }).click();
  const summary = panel.getByRole("alert");
  await expect(summary).toBeFocused();
  await expect(field).toHaveAttribute("aria-invalid", "true");
  await summary.getByRole("link").click();
  await expect(field).toBeFocused();

  // An ordinary conflict: the observation changes under the same authority.
  await panel.getByRole("button", { name: "Inspect ARCH-C01" }).click();
  await field.fill("ARCH-C0");
  await server.command({ op: "widen" });
  await expect(panel.locator('[data-state="conflict"]')).toContainText(
    "The base changed from observation 1 to observation 2 while you were editing. Your draft is kept",
    poll,
  );
  await expect(field).toHaveValue("ARCH-C0");
  // The changed observation is shown field by field against the earlier one.
  const detail = panel.getByRole("article", { name: "Capability ARCH-C01" });
  await detail.getByRole("button", { name: "Observed changes" }).click();
  await expect(
    detail.getByRole("row", { name: /^operation: arch_c01_1 added/ }),
  ).toHaveCount(1);
  await panel
    .getByRole("button", { name: "Apply filter to the current version" })
    .click();
  await expect(panel.locator('[data-state="conflict"]')).toHaveCount(0);
  const ids = await panel
    .getByRole("table", { name: /^Capabilities · / })
    .locator("tbody th[scope=row]")
    .allTextContents();
  expect(ids.length).toBeGreaterThan(1);
  expect(ids.filter((id) => !id.includes("ARCH-C0"))).toEqual([]);

  // A policy-epoch change is an authority change: the draft is discarded.
  await field.fill("ARCH-C1");
  await server.command({ op: "advance_epoch" });
  await expect(field).toHaveValue("", poll);
  await expect(panel.getByRole("article")).toHaveCount(0);
  // No observation of the earlier authority is kept to compare against.
  await panel.getByRole("button", { name: "Inspect ARCH-C01" }).click();
  await panel.getByRole("button", { name: "Observed changes" }).click();
  await expect(panel.locator("article [data-state]")).toHaveText(
    /^Unknown: Missing evidence: An earlier observation of this capability in this session/,
  );
  await expect(panel.locator("article")).not.toContainText("fixture-epoch,");

  // Ending the session elsewhere removes the detail and the draft.
  const other = await context.newPage();
  await other.goto(server.origin + ROUTES.logout);
  await other.getByRole("button", { name: "Sign out" }).click();
  await expect(panel.locator("[data-state]").first()).toHaveText(
    "Blocked: No current session is established for this page. Safe prerequisite owner: sign-in.",
    poll,
  );
  await expect(panel.locator("input, article, table")).toHaveCount(0);
});

test("a held observation turns stale with its observation time and base", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.clock.install();
  await overview(page, server.origin);
  const panel = inspection(page);
  await expect(panel.locator("[data-state]").first()).toHaveText(/^Current:/);
  // Every later read is held unanswered: no fresher observation arrives.
  await page.route(owner.endpoint, () => undefined);
  await page.clock.runFor(100_000);
  const stale = panel.locator('[data-state="stale"]');
  await expect(stale).toContainText("on base fixture-epoch, observation 1");
  await expect(stale.locator("time")).toHaveAttribute("datetime", /Z$/);
  // Stale disables submission until revalidation and is announced once.
  await expect(
    panel.getByRole("button", { name: "Apply filter" }),
  ).toBeDisabled();
  await expect(panel.locator("[aria-live]")).toHaveText(
    "The registration observation is stale.",
  );
  await expect(page.getByRole("status")).toHaveText(
    "Current registration checked.",
  );
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

test("a lost connection is an authority change: selection and draft are discarded, never shown as current", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await overview(page, server.origin);
  const panel = inspection(page);
  await panel.getByRole("button", { name: "Inspect ARCH-C01" }).click();
  const field = panel.getByLabel("Capability ID contains", { exact: false });
  await field.fill("ARCH");
  // No answer arrives. The client no longer knows the current authority (it
  // drops its policy epoch on every failed read), so nothing held is shown.
  await page.route(owner.endpoint, (route) => route.abort("connectionfailed"));
  await expect(page.getByRole("status")).toHaveText(
    "Connection lost. Current registration is unknown.",
    poll,
  );
  await expect(panel.locator("[data-state]")).toHaveText([
    "Unknown: Missing evidence: A response from the workbench (connection lost). Nothing is shown in its place.",
  ]);
  await expect(panel.locator("input, article, table, time")).toHaveCount(0);
  await expect(panel).not.toContainText("ARCH-C01");
  // Polling continues; the next answer starts a new observation.
  await page.unroute(owner.endpoint);
  await expect(page.getByRole("status")).toHaveText(
    "Current registration checked.",
    poll,
  );
  await expect(field).toHaveValue("");
  await expect(panel.getByRole("article")).toHaveCount(0);
  await expect(panel.locator('[data-state="current"]')).toHaveCount(1);
});

test("a malformed served module list is an unknown state, not an empty navigation", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.route(server.origin + "/workbench", async (route) => {
    const response = await route.fetch();
    const body = (await response.text()).replace(
      /(<script id="workbench-modules" type="application\/json">)[^<]*(<\/script>)/,
      '$1[["catalog","Catalog"],["catalog","Again"]]$2',
    );
    expect(body).toContain('"Again"');
    await route.fulfill({ response, body });
  });
  await overview(page, server.origin);
  const nav = page.getByRole("navigation", { name: "Workbench modules" });
  await expect(nav.locator('[data-state="unknown"]')).toHaveText(
    "Unknown: Missing evidence: The workbench module list this page serves could not be read; reload this page. Nothing is shown in its place.",
  );
  await expect(nav.getByRole("link", { name: "Again" })).toHaveCount(0);
  await page.unrouteAll({ behavior: "ignoreErrors" });
});

test("the inspection reflows at 320 px and 200% text with 44 px targets, visible focus and no violations", async ({
  owner,
  server,
}) => {
  const { page } = owner;
  await page.emulateMedia({ reducedMotion: "reduce" });
  await server.command({ op: "widen" });
  await page.goto(server.origin + "/workbench/operations");
  const panel = inspection(page);
  await panel
    .getByRole("button", { name: /^Inspect / })
    .first()
    .click();
  await panel.getByRole("button", { name: "Observed changes" }).click();
  await panel.getByRole("button", { name: "Relations graph" }).click();
  await page.locator("#activity summary").click();
  expect(await axeViolations(page)).toEqual([]);
  expect(await smallTargets(panel)).toEqual([]);
  const focused = panel.getByRole("button", { name: "Relations graph" });
  await focused.focus();
  expect(
    await focused.evaluate((el) => getComputedStyle(el).outlineWidth),
  ).toBe("3px");
  expect(await page.evaluate(() => document.getAnimations().length)).toBe(0);
  // The platform's own fonts, then a wide font stack (Verdana, else DejaVu
  // Sans, the hosted Linux default): font metrics differ by platform, and a
  // reflow that holds only for narrow glyphs does not hold.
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
        // A constructed sheet: the page's CSP refuses inline <style>.
        const sheet = new CSSStyleSheet();
        if (w)
          sheet.replaceSync(
            '* { font-family: Verdana, "DejaVu Sans", sans-serif !important; letter-spacing: 0.02em !important; }',
          );
        document.adoptedStyleSheets = [sheet];
      },
      [font, wide] as const,
    );
    const overflow = await pageOverflow(page);
    const conditions = `${width} px, ${font} text, ${wide ? "wide" : "platform"} fonts`;
    expect(overflow.offenders, conditions).toEqual([]);
    expect(
      overflow.scrollWidth,
      `${conditions}: ${JSON.stringify(overflow.offenders)}`,
    ).toBeLessThanOrEqual(overflow.innerWidth);
    // Wide data scrolls inside its labelled region, never the page.
    await expect(
      panel.getByRole("region", { name: /Operations & recovery capabilities/ }),
    ).toBeVisible();
    expect(await smallTargets(panel)).toEqual([]);
    expect(await smallTargets(page.locator("#activity"))).toEqual([]);
  }
  expect(await axeViolations(page)).toEqual([]);
});

test("shell and route payloads and local feedback are measured and recorded", async ({
  owner,
  server,
}) => {
  const { page, context } = owner;
  await server.command({ op: "widen" });
  const shell = await withPausedBody(
    page,
    server.origin + "/workbench",
    "navigation",
    () => page.goto(server.origin + "/workbench"),
  );
  const assets = await Promise.all(
    [ROUTES.script, ROUTES.stylesheet].map(async (path) =>
      (await context.request.get(server.origin + path)).body(),
    ),
  );
  const registration = await (await owner.direct()).body();
  const sizes = {
    shellHtml: [shell.bytes.length, gzipSync(shell.bytes).length],
    script: [assets[0]!.length, gzipSync(assets[0]!).length],
    stylesheet: [assets[1]!.length, gzipSync(assets[1]!).length],
    registration: [registration.length, gzipSync(registration).length],
  };
  const panel = inspection(page);
  await expect(panel.locator("caption")).toContainText("Rows 1–50");
  // Local feedback: activation to the rendered page range, in this browser.
  const samples: number[] = [];
  for (let i = 0; i < 6; i++) {
    const name = i % 2 ? "Previous page" : "Next page";
    samples.push(
      await panel.getByRole("button", { name }).evaluate(
        (button) =>
          new Promise<number>((resolve) => {
            const caption = document.querySelector("caption")!;
            const before = caption.textContent;
            const start = performance.now();
            const observer = new MutationObserver(() => {
              if (caption.textContent !== before) {
                observer.disconnect();
                requestAnimationFrame(() => resolve(performance.now() - start));
              }
            });
            observer.observe(caption, {
              subtree: true,
              characterData: true,
              childList: true,
            });
            (button as HTMLButtonElement).click();
          }),
      ),
    );
  }
  const record = {
    conditions:
      "headless Chromium, loopback fixture server, widened fixture registration",
    compressedBytes: sizes,
    shellCompressedTotal:
      sizes.shellHtml[1]! + sizes.script[1]! + sizes.stylesheet[1]!,
    shellDesignTarget: 153600,
    localFeedbackMs: samples,
    localFeedbackDesignTarget: 100,
    overTarget: samples.filter((ms) => ms > 100).length,
  };
  console.info("ADMIN-INSPECTION-METRICS " + JSON.stringify(record));
  expect(samples).toHaveLength(6);
  expect(record.shellCompressedTotal).toBeLessThanOrEqual(153600);
});
