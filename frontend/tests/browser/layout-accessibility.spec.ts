import axe from "axe-core";
import { createHash, randomUUID } from "node:crypto";
import { gzipSync } from "node:zlib";
import { checkAccountTarget } from "./support/account-flows.ts";
import { JOURNEY_OWNERS, expect, test } from "./support/fixtures.ts";
import { withPausedBody } from "./support/response-body/paused.ts";
import { ROUTES } from "./support/routes.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// The former journey ran these checks for each of its four account journeys
// (ADR-101 §3).
for (const { journey, credential, start } of JOURNEY_OWNERS) {
  test.describe(journey, () => {
    test.use({ credential, startBrowser: start });

    test("the command palette is keyboard-operable and the shell fits 320 px without violations", async ({
      owner,
    }) => {
      const { page } = owner;
      await page.keyboard.press("Control+k");
      await expect(page.getByRole("dialog")).toBeVisible();
      await page.keyboard.press("Escape");
      await expect(
        page.getByRole("button", { name: "Open command palette" }),
      ).toBeFocused();
      await page.setViewportSize({ width: 320, height: 800 });
      const longID = "e201_semantic_operator_registries_post";
      await expect(
        page.getByRole("listitem").filter({ hasText: longID }).first(),
      ).toBeVisible();
      await page.getByRole("button", { name: "Open command palette" }).click();
      const popup = page.getByRole("dialog");
      await expect(
        popup.getByRole("listitem").filter({ hasText: longID }),
      ).toBeVisible();
      expect
        .soft(await popup.evaluate((el) => el.scrollWidth <= el.clientWidth))
        .toBe(true);
      await page.keyboard.press("Escape");
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
      await page.evaluate(axe.source);
      const violations = await page.evaluate(async () =>
        (
          await window.axe.run(document, {
            runOnly: {
              type: "tag",
              values: ["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"],
            },
          })
        ).violations.map((v) => v.id),
      );
      expect(violations).toEqual([]);
    });

    test("the mounted HTML, JavaScript and CSS stay within the transfer budget", async ({
      owner,
      server,
    }) => {
      const { page, context } = owner;
      const shell = await withPausedBody(page, page.url(), "navigation", () =>
        page.reload(),
      );
      const bytes = await Promise.all([
        shell.bytes,
        ...(await Promise.all(
          [ROUTES.script, ROUTES.stylesheet].map(async (path) =>
            (await context.request.get(server.origin + path)).body(),
          ),
        )),
      ]);
      const sizes = bytes.map((b) => [b.length, gzipSync(b).length]);
      console.info("Mounted HTML/JS/CSS [raw,gzip]", sizes);
      console.info(
        "Served JavaScript SHA-256",
        createHash("sha256").update(bytes[1]!).digest("hex"),
      );
      expect(sizes.reduce((n, b) => n + b[1]!, 0)).toBeLessThanOrEqual(153600);
    });

    test("the record views loaded on demand stay within their own budget", async ({
      owner,
      server,
    }) => {
      for (const [name, most] of [
        ["record-views", 8192],
        ["record-panel", 4096],
      ] as const) {
        const asset = await owner.context.request.get(
          `${server.origin}/workbench/assets/${name}.js`,
        );
        expect(asset.status()).toBe(200);
        const size = gzipSync(await asset.body()).length;
        console.info(`${name} [gzip]`, size);
        expect(size).toBeLessThanOrEqual(most);
      }
    });

    test("the script names the licences of what is built into it, and they are served", async ({
      owner,
      server,
    }) => {
      const read = async (path: string) =>
        owner.context.request.get(server.origin + path);
      const notices = `${ROUTES.script}.LEGAL.txt`;
      const served = await (await read(ROUTES.script)).text();
      expect(served).toContain("workbench.js.LEGAL.txt");
      const licences = await read(notices);
      expect(licences.status()).toBe(200);
      expect(licences.headers()["content-type"]).toContain("text/plain");
      expect(await licences.text()).toContain("MIT license");
    });

    test("the shell reflows at 200% text in a 720 px viewport", async ({
      owner,
    }) => {
      const { page } = owner;
      await page.setViewportSize({ width: 720, height: 900 });
      const palette = page.getByRole("button", {
        name: "Open command palette",
      });
      const font = () =>
        palette.evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
      const originalFont = await font();
      const originalHeight = (await palette.boundingBox())!.height;
      await page.evaluate(() => {
        document.documentElement.style.fontSize = "200%";
      });
      expect(await font()).toBe(originalFont * 2);
      expect((await palette.boundingBox())!.height).toBeGreaterThan(
        originalHeight,
      );
      const search = page.getByRole("searchbox", {
        name: "Search permitted operations",
      });
      await search.focus();
      await page.keyboard.press("Tab");
      await expect(palette).toBeFocused();
      const checkControl = async (control: typeof palette) => {
        await expect(control).toBeInViewport({ ratio: 1 });
        expect(
          await control.evaluate((el) => {
            const rect = el.getBoundingClientRect();
            return (
              el.scrollWidth <= el.clientWidth &&
              el.scrollHeight <= el.clientHeight &&
              document.elementFromPoint(
                rect.x + rect.width / 2,
                rect.y + rect.height / 2,
              ) === el
            );
          }),
        ).toBe(true);
      };
      await checkControl(palette);
      await page.keyboard.press("Enter");
      await expect(page.getByRole("dialog")).toBeVisible();
      const dialogSearch = page.getByRole("searchbox", {
        name: "Find an operation or module",
      });
      await expect(dialogSearch).toBeFocused();
      await checkControl(dialogSearch);
      await page.keyboard.press("Escape");
      await expect(palette).toBeFocused();
      expect(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
      await page.evaluate(() =>
        document.documentElement.style.removeProperty("font-size"),
      );
    });
  });
}

test("account target is measured after a delayed linked stylesheet", async ({
  page,
  server,
}) => {
  await page.goto(server.origin + ROUTES.signup);
  await page.getByLabel("Email").fill(randomUUID() + "@example.invalid");
  await page.getByLabel("Password", { exact: true }).fill(randomUUID());
  const requested = page.waitForRequest(
    (r) => r.url() === server.origin + ROUTES.stylesheet,
  );
  let release!: () => void;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(
    server.origin + ROUTES.stylesheet,
    async (route) => {
      await held;
      await route.continue();
    },
    { times: 1 },
  );
  try {
    await page
      .locator("form")
      .evaluate((form: HTMLFormElement) => form.requestSubmit());
    await requested;
    await page.waitForFunction(
      () => document.querySelector('[data-state="accepted"]'),
      undefined,
      { polling: 20 },
    );
    const link = page.getByRole("link", {
      name: "Enter verification code",
      exact: true,
    });
    expect(await link.evaluate((el) => getComputedStyle(el).display)).toBe(
      "inline",
    );
    // Inject network latency only. The production journey measures when the CSSOM is ready.
    const timer = setTimeout(release, 300);
    try {
      await checkAccountTarget(page, "Enter verification code");
    } finally {
      clearTimeout(timer);
    }
    expect(await link.evaluate((el) => getComputedStyle(el).display)).toBe(
      "flex",
    );
  } finally {
    release();
  }
});
