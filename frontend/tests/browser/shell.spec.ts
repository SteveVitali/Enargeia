import {
  test as base,
  expect,
  type Page,
  type Request,
} from "@playwright/test";
import { spawn } from "node:child_process";
import { createInterface } from "node:readline";
import { createHash, randomUUID } from "node:crypto";
import { once } from "node:events";
import { gzipSync } from "node:zlib";
import { resolve } from "node:path";
import axe from "axe-core";
import { checkRegistrationPresentation } from "./support/registration-presentation.ts";
import { checkPreviousDocumentRefusal } from "./support/registration-reload-race.ts";
import { trackRegistrationReads } from "./support/registration-quiescence.ts";
import { withReloadedRegistration } from "./support/reload-registration.ts";
import { withResponseBody } from "./support/response-body.ts";
import { checkSignInLayout } from "./support/signin-reflow.ts";

declare global {
  interface Window {
    axe: typeof axe;
    firstRegistrationBody?: Promise<unknown>;
    resetRace?: "armed" | "fired";
  }
}

type FixtureReply = {
  origin?: string;
  code?: string | null;
  html?: string;
  supported?: boolean;
  pending?: boolean;
  closed?: boolean;
  ok?: boolean;
};

// The Python test server, run as a module from the repository root
// (tests/support/workbench_server.py; tests/engine/workbench/test_workbench_server.py checks it).
const WORKBENCH_SERVER_MODULE = "tests.support.workbench_server";

type Fixture = {
  origin: string;
  command: (op: string, data?: Record<string, string>) => Promise<FixtureReply>;
};
const test = base.extend<{ fixture: Fixture }>({
  fixture: async ({}, use) => {
    const project = resolve("..");
    const proc = spawn(
      resolve(project, ".venv/bin/python"),
      ["-u", "-m", WORKBENCH_SERVER_MODULE],
      { cwd: project, stdio: ["pipe", "pipe", "inherit"] },
    );
    const lines = createInterface({ input: proc.stdout })[
      Symbol.asyncIterator
    ]();
    const read = async (): Promise<FixtureReply> => {
      const next = await lines.next();
      if (next.done) throw Error("Fixture closed");
      return JSON.parse(next.value);
    };
    const close = once(proc, "close");
    try {
      const { origin } = await read();
      if (!origin) throw Error("Missing test origin");
      await use({
        origin,
        command: async (op, data = {}) => {
          proc.stdin.write(JSON.stringify({ op, ...data }) + "\n");
          return read();
        },
      });
    } finally {
      proc.stdin.end();
      await close;
    }
  },
});

async function checkAccountTarget(page: Page, name: string) {
  const link = page.getByRole("link", { name, exact: true });
  const fontSize = () =>
    link.evaluate((el) => parseFloat(getComputedStyle(el).fontSize));
  await page.waitForFunction(() => {
    const stylesheet = document.querySelector<HTMLLinkElement>(
      'link[rel="stylesheet"][href="/workbench/assets/workbench.css"]',
    )?.sheet;
    return stylesheet && !stylesheet.disabled && stylesheet.cssRules.length > 0;
  });
  // Reading computed style flushes layout after the real linked sheet is installed.
  const initialFont = await fontSize();
  for (const scale of ["100%", "200%"]) {
    await page.evaluate((size) => {
      document.documentElement.style.fontSize = size;
    }, scale);
    expect(await fontSize()).toBe(initialFont * (scale === "100%" ? 1 : 2));
    const bounds = await link.boundingBox();
    expect(bounds!.height).toBeGreaterThanOrEqual(44);
    expect(bounds!.width).toBeGreaterThanOrEqual(44);
  }
  return link;
}

async function enterPassword(page: Page, label: string, value: string) {
  const field = page.getByLabel(label, { exact: true });
  await field.fill("");
  await field.focus();
  await page.keyboard.insertText(value);
  // Keep secret-bearing values out of assertion diagnostics.
  expect(
    (await field.inputValue()) === value,
    "complete password retained",
  ).toBe(true);
}

async function followSignIn(page: Page, actionName = "Sign in again") {
  const destination = new URL(page.url()).pathname;
  const action = page.getByRole("link", { name: actionName, exact: true });
  await expect(action).toBeVisible();
  await action.click();
  expect(new URL(page.url()).pathname).toBe("/signin");
  expect(new URL(page.url()).searchParams.get("next")).toBe(destination);
  return destination;
}

for (const journey of [
  "same browser account lifecycle",
  "holder changes browser",
  "separate initiating person and mailbox holder",
  "supplementary-character holder credential",
]) {
  const unicode = journey === "supplementary-character holder credential";
  const same = journey === "same browser account lifecycle" || unicode;
  test(journey, async ({ browser, fixture }) => {
    // The same-browser journeys run 26-39 s on a loaded host.
    if (same) test.setTimeout(120000);
    const first = await browser.newContext();
    const other = same ? first : await browser.newContext();
    const start = await first.newPage(),
      holder = same ? start : await other.newPage();
    const mailbox = randomUUID() + "@example.invalid",
      initial = unicode
        ? "🌍".repeat(80) + randomUUID().slice(0, 10)
        : randomUUID();
    const holderPassword = () =>
      unicode ? "🌷".repeat(80) + randomUUID().slice(0, 10) : randomUUID();
    let chosen = holderPassword();
    let outside = 0;
    for (const context of new Set([first, other])) {
      await context.route("**/*", (route) =>
        new URL(route.request().url()).origin === fixture.origin
          ? route.continue()
          : (++outside, route.abort()),
      );
    }
    const holderReads = same
      ? trackRegistrationReads(
          holder,
          fixture.origin + "/workbench/registration",
        )
      : undefined;
    try {
      await start.goto(fixture.origin + "/signup");
      await start.getByLabel("Email").fill(mailbox);
      if (same) {
        const password = start.getByLabel("Password", { exact: true });
        await expect(password).toHaveAttribute("type", "password");
        await enterPassword(start, "Password", initial);
        await password.focus();
        await start.keyboard.press("Tab");
        const show = start.getByRole("button", { name: "Show password" });
        await expect(show).toBeFocused();
        await start.keyboard.press("Space");
        await expect(password).toHaveAttribute("type", "text");
        expect((await password.inputValue()) === initial).toBe(true);
        await expect(
          start.getByRole("button", { name: "Hide password" }),
        ).toBeFocused();
        await start.keyboard.press("Enter");
        await expect(password).toHaveAttribute("type", "password");
        await expect(show).toBeFocused();
      }
      await enterPassword(start, "Password", initial);
      await start.getByRole("button", { name: "Create your account" }).click();
      await expect(start.getByRole("status")).toHaveAttribute(
        "data-state",
        "accepted",
      );
      await checkAccountTarget(start, "Enter verification code");
      const proof = await fixture.command("delivery", {
        mailbox,
        path: "/verify",
      });
      await holder.goto(fixture.origin + "/verify");
      await holder.getByLabel("Verification code").fill(proof.code!);
      await holder.getByRole("button", { name: "Verify your mailbox" }).click();
      await expect(holder.getByRole("status")).toHaveAttribute(
        "data-generation",
        "1",
      );
      await checkAccountTarget(holder, "Request password-setting code");
      await holder.goto(fixture.origin + "/workbench/knowledge");
      await expect(holder).toHaveURL(/\/signin\?next=/);
      await start.goto(fixture.origin + "/signin");
      await start.getByLabel("Email").fill(mailbox);
      await enterPassword(start, "Password", initial);
      await start.getByRole("button", { name: "Sign in" }).click();
      await expect(start.getByRole("alert")).toContainText(
        "could not sign you in",
      );
      await holder.goto(fixture.origin + "/recover");
      await holder.getByLabel("Email").fill(mailbox);
      await holder
        .getByRole("button", { name: "Request password-setting code" })
        .click();
      await checkAccountTarget(holder, "Enter password-setting code");
      const reset = await fixture.command("delivery", {
        mailbox,
        path: "/recover",
      });
      await holder
        .getByRole("link", { name: "Enter password-setting code" })
        .click();
      await holder
        .getByLabel("Password-setting code", { exact: true })
        .fill(reset.code!);
      await enterPassword(holder, "New password", chosen);
      await holder
        .getByRole("button", { name: "Set password", exact: true })
        .click();
      await expect(holder.getByRole("status")).toHaveAttribute(
        "data-generation",
        "2",
      );
      await checkAccountTarget(holder, "Continue");
      await holder.goto(fixture.origin + "/signin");
      await holder.getByLabel("Email").fill(mailbox);
      await enterPassword(holder, "Password", chosen);
      await holder
        .getByRole("button", { name: "Sign in", exact: true })
        .click();
      const continuation = await checkAccountTarget(
        holder,
        "Continue to workbench",
      );
      await continuation.focus();
      await holder.keyboard.press("Enter");
      await expect(holder.getByRole("status")).toContainText(
        "the current-control service is not connected",
      );
      const session = (await other.cookies()).find(
        (c) => c.name === "__Host-enargeia_session",
      );
      expect(
        session?.secure && session.httpOnly && session.sameSite === "Lax",
      ).toBe(true);
      const token = await holder
        .locator('meta[name="csrf-token"]')
        .getAttribute("content");
      const direct = await other.request.get(
        fixture.origin + "/workbench/registration",
        { headers: { Origin: fixture.origin, "X-CSRF-Token": token! } },
      );
      expect(direct.status()).toBe(503);
      expect((await direct.json()).code).toBe("current_authority_unknown");
      await fixture.command("enable", { mailbox, password: chosen });
      const api = await other.request.get(
        fixture.origin + "/workbench/registration",
        { headers: { Origin: fixture.origin, "X-CSRF-Token": token! } },
      );
      expect(api.status()).toBe(200);
      const permitted = await api.json();
      const visible = permitted.items
        .flatMap(
          (item: {
            operations: { operation_id: string; handler_owner: string }[];
          }) => item.operations,
        )
        .find(
          (op: { operation_id: string }) => op.operation_id === "arch_c01_4",
        );
      const { navigation: shell, registration } =
        await withReloadedRegistration(
          holder,
          fixture.origin + "/workbench/registration",
          () =>
            withResponseBody(holder, holder.url(), "navigation", () =>
              holder.reload(),
            ),
        );
      expect(registration.status()).toBe(200);
      await expect(holder.getByRole("status")).toHaveText(
        "Current registration checked.",
      );
      await expect(
        holder.getByRole("listitem").filter({
          hasText:
            visible.operation_id + " · Unavailable · " + visible.handler_owner,
        }),
      ).toBeVisible();
      expect(shell.response.headers()["cache-control"]).toContain("no-store");
      expect(shell.response.headers()["content-security-policy"]).not.toMatch(
        /unsafe-inline|unsafe-eval/,
      );
      await holder.keyboard.press("Control+k");
      await expect(holder.getByRole("dialog")).toBeVisible();
      await holder.keyboard.press("Escape");
      await expect(
        holder.getByRole("button", { name: "Open command palette" }),
      ).toBeFocused();
      await holder.setViewportSize({ width: 320, height: 800 });
      const longID = "e201_semantic_operator_registries_post";
      await expect(
        holder.getByRole("listitem").filter({ hasText: longID }).first(),
      ).toBeVisible();
      await holder
        .getByRole("button", { name: "Open command palette" })
        .click();
      const popup = holder.getByRole("dialog");
      await expect(
        popup.getByRole("listitem").filter({ hasText: longID }),
      ).toBeVisible();
      expect
        .soft(await popup.evaluate((el) => el.scrollWidth <= el.clientWidth))
        .toBe(true);
      await holder.keyboard.press("Escape");
      expect(
        await holder.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
      await holder.evaluate(axe.source);
      const violations = await holder.evaluate(async () =>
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
      const bytes = await Promise.all([
        shell.bytes,
        ...(await Promise.all(
          ["js", "css"].map(async (ext) =>
            (
              await other.request.get(
                fixture.origin + "/workbench/assets/workbench." + ext,
              )
            ).body(),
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
      await holder.setViewportSize({ width: 720, height: 900 });
      const palette = holder.getByRole("button", {
        name: "Open command palette",
      });
      const font = () =>
        palette.evaluate((e) => parseFloat(getComputedStyle(e).fontSize));
      const originalFont = await font();
      const originalHeight = (await palette.boundingBox())!.height;
      await holder.evaluate(() => {
        document.documentElement.style.fontSize = "200%";
      });
      expect(await font()).toBe(originalFont * 2);
      expect((await palette.boundingBox())!.height).toBeGreaterThan(
        originalHeight,
      );
      const search = holder.getByRole("searchbox", {
        name: "Search permitted operations",
      });
      await search.focus();
      await holder.keyboard.press("Tab");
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
      await holder.keyboard.press("Enter");
      await expect(holder.getByRole("dialog")).toBeVisible();
      const dialogSearch = holder.getByRole("searchbox", {
        name: "Find an operation or module",
      });
      await expect(dialogSearch).toBeFocused();
      await checkControl(dialogSearch);
      await holder.keyboard.press("Escape");
      await expect(palette).toBeFocused();
      expect(
        await holder.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      ).toBe(true);
      await holder.evaluate(() =>
        document.documentElement.style.removeProperty("font-size"),
      );
      // No-JavaScript navigation consumes the same server-held session.
      const passive = await browser.newContext({
        javaScriptEnabled: false,
        storageState: await other.storageState(),
      });
      try {
        const fallback = await passive.newPage();
        for (const name of [
          "catalog",
          "meaning",
          "knowledge",
          "evaluation",
          "operations",
          "access",
        ]) {
          await fallback.goto(fixture.origin + "/workbench/" + name);
          await expect(
            fallback
              .getByRole("navigation", { name: "Workbench modules" })
              .getByRole("link"),
          ).toHaveCount(6);
        }
      } finally {
        await passive.close();
      }
      if (same) {
        const route = fixture.origin + "/workbench/registration";
        const pollNow = () =>
          holder.evaluate(() =>
            document.dispatchEvent(new Event("visibilitychange")),
          );
        // Hold one transport completion across a visibility notification. Only the
        // later physical fetch can publish the resumed observation.
        let started!: () => void, release!: () => void;
        const firstStarted = new Promise<void>((ok) => {
          started = ok;
        });
        const held = new Promise<void>((ok) => {
          release = ok;
        });
        let requests = 0;
        // A cadence read must not take the held or resumed reply (ADR-065).
        // The held read stops the cadence until the second refresh replaces it.
        await holderReads!.quiesce();
        await holder.route(route, async (request) => {
          requests++;
          if (requests === 1) {
            started();
            await held;
            await request.abort().catch(() => undefined);
          } else {
            await request.fulfill({
              json: { ...permitted, policy_epoch: "resumed" },
            });
          }
        });
        try {
          await holderReads!.reveal();
          await firstStarted;
          await search.fill("selection before visibility refresh");
          await pollNow();
          await expect.poll(() => requests).toBeGreaterThanOrEqual(2);
          await expect(holder.getByRole("status")).toHaveText(
            "Current registration checked.",
          );
          await expect(search).toHaveValue("");
        } finally {
          release();
          await holder.unroute(route);
        }
        for (const change of [
          { version: "different-same-stage" },
          { policy_epoch: "" },
        ]) {
          await search.fill(visible.operation_id);
          const page = { ...permitted, ...change };
          page.items = permitted.items.map((row: { evidence: object }) => ({
            ...row,
            evidence: { ...row.evidence, version: page.version },
          }));
          await holder.route(route, (request) =>
            request.fulfill({ json: page }),
          );
          await pollNow();
          await expect(holder.getByRole("status")).toContainText("unknown");
          await expect(
            holder.getByText(visible.operation_id, { exact: false }),
          ).toHaveCount(0);
          await expect(holder.locator("time")).toHaveCount(0);
          await expect(search).toHaveValue("");
          await holder.unroute(route);
          await pollNow();
          await expect(holder.getByRole("status")).toHaveText(
            "Current registration checked.",
          );
        }
        await search.fill("previous epoch selection");
        await holder.route(route, (request) =>
          request.fulfill({
            json: { ...permitted, policy_epoch: "new-authorized-epoch" },
          }),
        );
        await pollNow();
        await expect(search).toHaveValue("");
        await expect(
          holder
            .getByRole("listitem")
            .filter({ hasText: visible.operation_id }),
        ).toBeVisible();
        await holder.unroute(route);
      }
      if (same) {
        // Reset from a separate preauthentication session while this permitted view is open.
        // No cadence read may race the refresh below (ADR-065; the forced race has its own test).
        await holderReads!.quiesce();
        const beforeReset = holderReads!.started;
        const recovery = await browser.newContext();
        try {
          const form = await recovery.newPage();
          await form.goto(fixture.origin + "/recover");
          await form.getByLabel("Email").fill(mailbox);
          await form
            .getByRole("button", { name: "Request password-setting code" })
            .click();
          const reset = await fixture.command("delivery", {
            mailbox,
            path: "/recover",
          });
          await form
            .getByRole("link", { name: "Enter password-setting code" })
            .click();
          chosen = holderPassword();
          await form
            .getByLabel("Password-setting code", { exact: true })
            .fill(reset.code!);
          await enterPassword(form, "New password", chosen);
          await form
            .getByRole("button", { name: "Set password", exact: true })
            .click();
          await expect(form.getByRole("status")).toHaveAttribute(
            "data-generation",
            "3",
          );
        } finally {
          await recovery.close();
        }
        const ended = holderReads!.nextRequest(
          "No registration GET followed the reset refresh.",
        );
        await holderReads!.reveal();
        expect((await (await ended).response())?.status()).toBe(401);
        await expect(holder.getByRole("status")).toHaveText(
          "Session ended. Sign in again.",
        );
        await expect(holder.locator("time")).toHaveCount(0);
        await expect(
          holder.getByText(visible.operation_id, { exact: false }),
        ).toHaveCount(0);
        expect(holderReads!.started - beforeReset).toBe(1);
        const returnTo = await followSignIn(holder);
        await holder.getByLabel("Email").fill(mailbox);
        await enterPassword(holder, "Password", chosen);
        await holder
          .getByRole("button", { name: "Sign in", exact: true })
          .click();
        // Keep the first mounted GET's complete body in this document while
        // Chromium still owns it. DevTools can discard its network buffer.
        const registrationURL = fixture.origin + "/workbench/registration";
        const observer = await holder.addInitScript((url) => {
          const nativeFetch = window.fetch;
          window.fetch = function observe(...args) {
            const result = nativeFetch.apply(this, args);
            const [path, init] = args;
            if (
              window.fetch === observe &&
              init?.method === "GET" &&
              typeof path === "string" &&
              new URL(path, location.href).href === url
            ) {
              window.fetch = nativeFetch;
              window.firstRegistrationBody = result.then((r) =>
                r.clone().json(),
              );
            }
            return result;
          };
        }, registrationURL);
        const checked = holder.waitForResponse(
          (r) =>
            r.url() === registrationURL &&
            r.request().method() === "GET" &&
            r.request().resourceType() === "fetch" &&
            r.frame() === holder.mainFrame(),
        );
        await holder
          .getByRole("link", { name: "Continue to workbench" })
          .click();
        expect(new URL(holder.url()).pathname).toBe(returnTo);
        const renewed = await checked;
        await observer.dispose();
        const csrf = await holder
          .locator('meta[name="csrf-token"]')
          .getAttribute("content");
        const direct = await other.request.get(
          fixture.origin + "/workbench/registration",
          {
            headers: { Origin: fixture.origin, "X-CSRF-Token": csrf! },
          },
        );
        expect(renewed.status()).toBe(200);
        expect(direct.status()).toBe(200);
        const mountedBody = await holder.evaluate(() => {
          const body = window.firstRegistrationBody;
          if (!body) throw Error("Missing mounted registration response.");
          delete window.firstRegistrationBody;
          return body;
        });
        expect(mountedBody).toEqual(await direct.json());
        await expect(holder.getByRole("status")).toHaveText(
          "Current registration checked.",
        );

        // A visible refresh can occur after refusal headers, before the body settles.
        const registrations: Request[] = [];
        const countRegistration = (request: Request) => {
          if (request.url() === registrationURL) registrations.push(request);
        };
        // A cadence read must not take the stalled refusal before the refresh
        // below retires it (ADR-067). The first refresh is the reveal.
        await holderReads!.quiesce();
        holder.on("request", countRegistration);
        await search.fill(visible.operation_id);
        const refused = holder.waitForResponse(
          (response) =>
            response.url() === registrationURL && response.status() === 503,
        );
        await fixture.command("stall_refusal");
        const refresh = () =>
          holder.evaluate(() => {
            if (document.hidden) throw Error("Expected visible document.");
            document.dispatchEvent(new Event("visibilitychange"));
          });
        await holderReads!.reveal();
        await expect(holder.getByRole("status")).toHaveText(
          "Checking current access…",
        );
        await expect(holder.locator("time")).toHaveCount(0);
        await expect(search).toHaveValue("");
        await expect(
          holder.getByText(visible.operation_id, { exact: false }),
        ).toHaveCount(0);
        const witnessed = await holder.evaluateHandle(() => {
          const event = { visible: false, status: "" };
          document.addEventListener(
            "visibilitychange",
            () => {
              event.visible = !document.hidden;
              event.status =
                document.querySelector('[role="status"]')?.textContent ?? "";
            },
            { once: true },
          );
          return event;
        });
        await refresh();
        expect(await witnessed.jsonValue()).toEqual({
          visible: true,
          status: "Checking current access…",
        });
        await witnessed.dispose();
        // The server has sent the genuine headers and can finish its body only
        // after this pipe command. A released or disconnected peer fails here.
        expect((await fixture.command("release_refusal")).pending).toBe(true);
        await expect(holder.getByRole("status")).not.toHaveText(
          "Checking current access…",
          { timeout: 12000 },
        );
        const refusalMessage = await holder.getByRole("status").innerText();
        holder.off("request", countRegistration);
        const unavailable = await other.request.get(registrationURL, {
          headers: { Origin: fixture.origin, "X-CSRF-Token": csrf! },
        });
        expect(unavailable.status()).toBe(503);
        expect((await unavailable.json()).code).toBe(
          "current_authority_unknown",
        );
        const firstRefusal = registrations.indexOf((await refused).request());
        expect(firstRefusal).toBeGreaterThanOrEqual(0);
        const refusalRequests = registrations.length - firstRefusal;
        expect(refusalRequests).toBe(1);
        expect(refusalMessage).toBe(
          "Current authority could not be verified: the current-control service is not connected.",
        );
        expect((await fixture.command("peer_closed")).closed).toBe(false);
        registrations.length = 0;
        holder.on("request", countRegistration);
        try {
          await refresh();
          await refresh();
          // Let the browser complete a real subsequent request before counting.
          expect(
            await holder.evaluate(async () => {
              const response = await fetch("/workbench/assets/workbench.css", {
                cache: "no-store",
              });
              return response.ok && (await response.text()).length > 0;
            }),
          ).toBe(true);
          await expect(holder.getByRole("status")).toHaveText(refusalMessage);
          expect(registrations).toHaveLength(0);
        } finally {
          holder.off("request", countRegistration);
        }
        await fixture.command("enable", { mailbox, password: chosen });
        await holder.reload();
        await expect(holder.getByRole("status")).toHaveText(
          "Current registration checked.",
        );

        // Run the real Shell pagehide cleanup within the refusal notification.
        await holder.evaluate(() => {
          const original = EventTarget.prototype.dispatchEvent;
          EventTarget.prototype.dispatchEvent = function (event) {
            if (this.constructor === EventTarget && event.type === "change") {
              EventTarget.prototype.dispatchEvent = original;
              window.dispatchEvent(new PageTransitionEvent("pagehide"));
            }
            return original.call(this, event);
          };
        });
        await fixture.command("stall_refusal");
        await holder.evaluate(() =>
          document.dispatchEvent(new Event("visibilitychange")),
        );
        await expect(holder.getByRole("status")).toContainText("Sign in again");
        await expect
          .poll(async () => (await fixture.command("peer_closed")).closed)
          .toBe(true);
        await fixture.command("enable", { mailbox, password: chosen });
        await holder.reload();
        await expect(holder.getByRole("status")).toHaveText(
          "Current registration checked.",
        );
      }
      if (same) {
        const registrationURL = fixture.origin + "/workbench/registration";
        // The reload must select the new document's GET (ADR-067).
        await holderReads!.quiesce();
        const fallback = await holder.addInitScript(() => {
          const send = window.fetch.bind(window);
          window.fetch = (input, init) =>
            send(input, { ...init, referrerPolicy: "no-referrer" });
        });
        const { registration: denied } = await withReloadedRegistration(
          holder,
          registrationURL,
          () => holder.reload(),
        );
        expect(denied.status()).toBe(403);
        await expect(holder.getByRole("status")).toContainText(
          "same-origin referrer",
        );
        await expect(holder.locator("time")).toHaveCount(0);
        await expect(
          holder.getByText(visible.operation_id, { exact: false }),
        ).toHaveCount(0);
        await fallback.dispose();
        await fixture.command("deny_registration");
        const { registration: restricted } = await withReloadedRegistration(
          holder,
          registrationURL,
          () => holder.reload(),
        );
        expect(restricted.status()).toBe(403);
        await expect(holder.getByRole("status")).toHaveText(
          "Current access is restricted.",
        );
        await expect(
          holder.getByRole("link", { name: "Sign in again" }),
        ).toHaveCount(0);
        await fixture.command("enable", { mailbox, password: chosen });
        await holder.reload();
        await expect(holder.getByRole("status")).toHaveText(
          "Current registration checked.",
        );
      }
      if (same) {
        const endpoint = fixture.origin + "/workbench/registration";
        if (!unicode) {
          await fixture.command("hide_capabilities");
          await checkRegistrationPresentation(holder, endpoint, holderReads!);
          await checkPreviousDocumentRefusal(holder, endpoint, holderReads!);
          await fixture.command("enable", { mailbox, password: chosen });
          await holder.reload();
          await expect(holder.getByRole("status")).toHaveText(
            "Current registration checked.",
          );
        }
        await holderReads!.quiesce();
        await fixture.command("expire_registration");
        const before = holderReads!.started;
        const result = await withResponseBody(
          holder,
          endpoint,
          "fetch",
          async () => {
            const absent = holder
              .waitForResponse(
                (r) => r.url() === endpoint && r.status() === 404,
                { timeout: 15000 },
              )
              .catch((cause: unknown) => {
                throw Error(
                  "No registration 404 followed the expiry refresh.",
                  {
                    cause,
                  },
                );
              });
            await holderReads!.reveal();
            return absent;
          },
        );
        expect(holderReads!.started - before).toBe(1);
        expect(result.response.headers()["content-type"]).toBe(
          "application/problem+json",
        );
        expect(JSON.parse(result.bytes.toString("utf8")).code).toBe("absent");
        await expect(holder.getByRole("status")).toHaveText(
          "Registration is inaccessible or absent.",
        );
        await expect(holder.locator("time")).toHaveCount(0);
        await fixture.command("enable", { mailbox, password: chosen });
        await holder.reload();
        await expect(holder.getByRole("status")).toHaveText(
          "Current registration checked.",
        );
        await holder.route(endpoint, (route) =>
          route.abort("connectionfailed"),
        );
        await holder.evaluate(() =>
          document.dispatchEvent(new Event("visibilitychange")),
        );
        await expect(holder.getByRole("status")).toHaveText(
          "Connection lost. Current registration is unknown.",
        );
        await holder.unroute(endpoint);
        await holder.reload();
        await expect(holder.getByRole("status")).toHaveText(
          "Current registration checked.",
        );
      }
      await fixture.command("disable");
      await expect(holder.getByRole("status")).toContainText(
        "the current-control service is not connected",
      );
      await expect(
        holder.getByText(visible.operation_id, { exact: false }),
      ).toHaveCount(0);
      const openBeforeStepUp = same ? await other.newPage() : undefined;
      const stepUpReads =
        openBeforeStepUp &&
        trackRegistrationReads(
          openBeforeStepUp,
          fixture.origin + "/workbench/registration",
        );
      if (openBeforeStepUp) {
        await fixture.command("enable", { mailbox, password: chosen });
        await openBeforeStepUp.goto(fixture.origin + "/workbench/evaluation");
        await expect(openBeforeStepUp.getByRole("status")).toHaveText(
          "Current registration checked.",
        );
        // No cadence read may consume or race the stale-token refusal below.
        await stepUpReads!.quiesce();
      }
      await holder.goto(fixture.origin + "/workbench/reauth");
      if (same) await checkLineBreakRefusal(holder, "Password");
      await enterPassword(holder, "Password", chosen);
      await holder
        .getByRole("button", { name: "Confirm your password" })
        .click();
      await expect(holder.getByRole("status")).toHaveAttribute(
        "data-state",
        "reauthenticated",
      );
      if (openBeforeStepUp) {
        await openBeforeStepUp.bringToFront();
        const endpoint = fixture.origin + "/workbench/registration";
        const before = stepUpReads!.started;
        const staleToken = await withResponseBody(
          openBeforeStepUp,
          endpoint,
          "fetch",
          async () => {
            const denied = stepUpReads!.nextRequest(
              "No registration GET followed the stale-token refresh.",
            );
            await stepUpReads!.reveal();
            const response = await (await denied).response();
            if (!response)
              throw Error("The stale-token registration GET had no response.");
            return response;
          },
        );
        expect(stepUpReads!.started - before).toBe(1);
        expect(staleToken.response.status()).toBe(403);
        expect(JSON.parse(staleToken.bytes.toString("utf8")).code).toBe(
          "csrf_rejected",
        );
        await openBeforeStepUp
          .getByRole("link", { name: "Reload this page" })
          .click();
        await expect(openBeforeStepUp).toHaveURL(
          fixture.origin + "/workbench/evaluation",
        );
        await expect(openBeforeStepUp.getByRole("status")).toHaveText(
          "Current registration checked.",
        );
        await openBeforeStepUp.close();
      }
      const sibling = same ? await other.newPage() : undefined;
      if (sibling) {
        await fixture.command("enable", { mailbox, password: chosen });
        await sibling.goto(fixture.origin + "/workbench/meaning");
        await expect(sibling.getByRole("status")).toHaveText(
          "Current registration checked.",
        );
      }
      await holder.goto(fixture.origin + "/workbench/logout");
      await holder.getByRole("button", { name: "Sign out" }).click();
      await holder.goto(fixture.origin + "/workbench");
      await expect(holder).toHaveURL(/\/signin\?next=/);
      if (sibling) {
        await sibling.bringToFront();
        await sibling.evaluate(() =>
          document.dispatchEvent(new Event("visibilitychange")),
        );
        await expect(sibling.getByRole("status")).toHaveText(
          "Reload this page to check your session. Sign in again if prompted.",
        );
        await expect(sibling.locator("time")).toHaveCount(0);
        await expect(
          sibling.getByText(visible.operation_id, { exact: false }),
        ).toHaveCount(0);
        const destination = await followSignIn(sibling, "Reload this page");
        // Both forms share a preauthentication session, but each has its own return.
        await holder.goto(fixture.origin + "/workbench/evaluation");
        expect(new URL(holder.url()).searchParams.get("next")).toBe(
          "/workbench/evaluation",
        );
        await checkSignInLayout(sibling, "form");
        await sibling.getByLabel("Email").fill(mailbox);
        await enterPassword(sibling, "Password", randomUUID());
        const failure = await withResponseBody(
          sibling,
          fixture.origin + "/signin",
          "submission",
          async () => {
            const [response] = await Promise.all([
              sibling.waitForResponse(
                (response) =>
                  response.request().isNavigationRequest() &&
                  response.request().method() === "POST" &&
                  new URL(response.url()).pathname === "/signin",
              ),
              sibling
                .getByRole("button", { name: "Sign in", exact: true })
                .click(),
            ]);
            return response;
          },
        );
        expect(failure.response.status()).toBe(401);
        const label = failure.bytes
          .toString("utf8")
          .match(/Request ID: req_[0-9a-f]{32}(?=<)/)?.[0];
        expect(
          label,
          "full generated request ID in the sign-in response",
        ).toBeDefined();
        const alert = sibling.getByRole("alert");
        await expect(alert).toBeFocused();
        await expect(alert).toHaveAttribute(
          "data-code",
          "authentication_failed",
        );
        const help = alert.getByRole("link", {
          name: "We could not sign you in. Check your details or use account recovery.",
        });
        await expect(help).toHaveAttribute("href", "#account-form");
        await checkSignInLayout(sibling, "retry", label);
        await help.focus();
        await sibling.keyboard.press("Enter");
        await expect(sibling.locator("#account-form")).toBeFocused();
        await expect(
          sibling.getByLabel("Password", { exact: true }),
        ).toHaveAccessibleDescription(/single-line entry/);
        await enterPassword(sibling, "Password", chosen);
        await sibling
          .getByRole("button", { name: "Sign in", exact: true })
          .click();
        await expect(sibling.getByRole("status")).toHaveText("Signed in.");
        await checkSignInLayout(sibling, "success");
        await sibling
          .getByRole("link", { name: "Continue to workbench" })
          .click();
        expect(new URL(sibling.url()).pathname).toBe(destination);
        await expect(sibling.getByRole("status")).toHaveText(
          "Current registration checked.",
        );
      }
      expect(outside).toBe(0);
    } finally {
      if (other !== first) await other.close();
      await first.close();
    }
  });
}

// F-039: a visible cadence read reaches the server after a cross-context reset
// and gets 401, and the server ends that session and rotates its CSRF token.
// Forced: the trigger below makes a fresh visibility refresh retire that read
// before the client handles it, and the replacement GET meets the rotated token.
// Unforced: the cadence 401 is handled directly. Both must end the session.
for (const forced of [true, false]) {
  test(`a cadence read meeting a cross-context reset ends the session (${forced ? "forced race" : "unforced"})`, async ({
    browser,
    fixture,
  }) => {
    test.setTimeout(90000);
    const context = await browser.newContext();
    const page = await context.newPage();
    const endpoint = fixture.origin + "/workbench/registration";
    const reads = trackRegistrationReads(page, endpoint);
    const requests: Request[] = [];
    page.on("request", (r) => {
      if (
        r.url() === endpoint &&
        r.method() === "GET" &&
        r.frame() === page.mainFrame()
      )
        requests.push(r);
    });
    await page.addInitScript(() => {
      const send = window.fetch;
      window.fetch = function (...args) {
        return send.apply(this, args).then((response) => {
          if (
            window.resetRace === "armed" &&
            response.status === 401 &&
            new URL(response.url).pathname === "/workbench/registration"
          ) {
            window.resetRace = "fired";
            document.dispatchEvent(new Event("visibilitychange"));
          }
          return response;
        });
      };
    });
    try {
      const mailbox = randomUUID() + "@example.invalid";
      const password = randomUUID();
      await page.goto(fixture.origin + "/signup");
      await page.getByLabel("Email").fill(mailbox);
      await enterPassword(page, "Password", password);
      await page.getByRole("button", { name: "Create your account" }).click();
      await expect(page.getByRole("status")).toHaveAttribute(
        "data-state",
        "accepted",
      );
      const proof = await fixture.command("delivery", {
        mailbox,
        path: "/verify",
      });
      await page.goto(fixture.origin + "/verify");
      await page.getByLabel("Verification code").fill(proof.code!);
      await page.getByRole("button", { name: "Verify your mailbox" }).click();
      await expect(page.getByRole("status")).toHaveAttribute(
        "data-generation",
        "1",
      );
      const setPassword = async (form: Page, generation: string) => {
        await form.goto(fixture.origin + "/recover");
        await form.getByLabel("Email").fill(mailbox);
        await form
          .getByRole("button", { name: "Request password-setting code" })
          .click();
        const reset = await fixture.command("delivery", {
          mailbox,
          path: "/recover",
        });
        await form
          .getByRole("link", { name: "Enter password-setting code" })
          .click();
        await form
          .getByLabel("Password-setting code", { exact: true })
          .fill(reset.code!);
        await enterPassword(form, "New password", password);
        await form
          .getByRole("button", { name: "Set password", exact: true })
          .click();
        await expect(form.getByRole("status")).toHaveAttribute(
          "data-generation",
          generation,
        );
      };
      await setPassword(page, "2");
      await page.goto(fixture.origin + "/signin");
      await page.getByLabel("Email").fill(mailbox);
      await enterPassword(page, "Password", password);
      await page.getByRole("button", { name: "Sign in", exact: true }).click();
      await page
        .getByRole("link", { name: "Continue to workbench", exact: true })
        .click();
      await expect(page.getByRole("status")).toContainText(
        "the current-control service is not connected",
      );
      await fixture.command("enable", { mailbox, password });
      await page.reload();
      await expect(page.getByRole("status")).toHaveText(
        "Current registration checked.",
      );
      const operation = page.getByText("arch_c01_4", { exact: false });
      await expect(operation.first()).toBeVisible();

      if (forced)
        await page.evaluate(() => {
          window.resetRace = "armed";
        });
      const from = requests.length;
      const recovery = await browser.newContext();
      try {
        await setPassword(await recovery.newPage(), "3");
      } finally {
        await recovery.close();
      }
      // The visible cadence (2 s) supplies the read that meets the reset.
      const status = async (request: Request) =>
        (await request.response())?.status();
      await expect
        .poll(
          async () => {
            for (const r of requests.slice(from))
              if ((await status(r)) === 401) return true;
            return false;
          },
          { timeout: 15000, message: "a registration GET met the reset" },
        )
        .toBe(true);
      await expect(page.getByRole("status")).toHaveText(
        "Session ended. Sign in again.",
      );
      // response() settles with null for a GET that failed before headers.
      const after = await Promise.all(requests.slice(from).map(status));
      const ended = after.indexOf(401);
      expect(after.slice(0, ended).every((s) => s === 200)).toBe(true);
      expect(after.indexOf(401, ended + 1)).toBe(-1);
      if (forced) {
        expect(await page.evaluate(() => window.resetRace)).toBe("fired");
        // The race happened: the refresh had already sent a replacement GET.
        // The client may cancel it before or after its stale-token 403.
        expect(after.length - ended).toBe(2);
        expect([undefined, 403]).toContain(after[ended + 1]);
      } else expect(after.length - ended).toBe(1);
      await expect(
        page.getByRole("link", { name: "Sign in again", exact: true }),
      ).toBeVisible();
      await expect(page.locator("time")).toHaveCount(0);
      await expect(operation).toHaveCount(0);

      // Reads stop: neither a refresh nor a completed later request adds a GET.
      const stopped = reads.started;
      await page.evaluate(() =>
        document.dispatchEvent(new Event("visibilitychange")),
      );
      expect(
        await page.evaluate(async () => {
          const response = await fetch("/workbench/assets/workbench.css", {
            cache: "no-store",
          });
          return response.ok && (await response.text()).length > 0;
        }),
      ).toBe(true);
      expect(reads.started).toBe(stopped);
      await expect(page.getByRole("status")).toHaveText(
        "Session ended. Sign in again.",
      );
      await page
        .getByRole("link", { name: "Sign in again", exact: true })
        .click();
      await expect(page).toHaveURL(/\/signin\?next=/);
      await expect(
        page.getByRole("button", { name: "Sign in", exact: true }),
      ).toBeVisible();
    } finally {
      await context.close();
    }
  });
}

test("account target is measured after a delayed linked stylesheet", async ({
  page,
  fixture,
}) => {
  await page.goto(fixture.origin + "/signup");
  await page.getByLabel("Email").fill(randomUUID() + "@example.invalid");
  await page.getByLabel("Password", { exact: true }).fill(randomUUID());
  const cssPath = "/workbench/assets/workbench.css";
  const requested = page.waitForRequest(
    (r) => r.url() === fixture.origin + cssPath,
  );
  let release!: () => void;
  const held = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(
    fixture.origin + cssPath,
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

test("password fields count complete characters without truncating input", async ({
  page,
  fixture,
}) => {
  for (const [path, label] of [
    ["/signup", "Password"],
    ["/recover", "New password"],
    ["/signin", "Password"],
  ] as const) {
    await page.goto(fixture.origin + path);
    const field = page.getByLabel(label, { exact: true });
    for (const char of ["x", "🌷"]) {
      for (const length of [14, 15, 128, 129]) {
        await enterPassword(page, label, char.repeat(length));
        const valid = await field.evaluate((input: HTMLInputElement) =>
          input.checkValidity(),
        );
        expect(valid, path + " " + length + " characters").toBe(
          length >= 15 && length <= 128,
        );
      }
    }
  }
});

test("public acknowledgement IDs survive the browser attribute parser", async ({
  page,
  fixture,
}) => {
  for (const [id, supported] of [
    ["req_issuer", true],
    ["req_&<\"'>", true],
    ["req_A\nB", true],
    ["req_" + "🌍".repeat(252), true],
    ["req_A\rB", false],
    ["req_A\0B", false],
  ] as const) {
    const rendered = await fixture.command("render_ack", { request_id: id });
    await page.setContent(rendered.html!);
    const actual = await page.getByRole("status").getAttribute("data-request");
    expect(actual === id).toBe(supported);
    expect(rendered.supported).toBe(supported);
  }
});

async function checkLineBreakRefusal(page: Page, label: string) {
  const field = page.getByLabel(label, { exact: true });
  for (const separator of ["\r", "\n", "\r\n"]) {
    const sample = "test entry" + separator + "with a break";
    for (const carrier of ["data", "dataTransfer"] as const) {
      const replaced = await field.evaluate(
        (element, { original, carrier }) => {
          const input = element as HTMLInputElement;
          input.value = original;
          const transfer = new DataTransfer();
          transfer.setData("text/plain", original);
          input.dispatchEvent(
            new InputEvent("input", {
              bubbles: true,
              inputType: "insertReplacementText",
              ...(carrier === "data"
                ? { data: original }
                : { dataTransfer: transfer }),
            }),
          );
          return [
            input.value === "",
            input.validity.customError,
            input.checkValidity(),
          ];
        },
        { original: sample, carrier },
      );
      expect(
        replaced,
        "observable replacement must refuse the transformed value",
      ).toEqual([true, true, false]);
    }
    await field.focus();
    // Chromium may replace breaks with spaces during insertion. Check before that happens.
    await page.keyboard.insertText(sample);
    expect((await field.inputValue()) === "").toBe(true);
    await expect(page.locator("#password-entry-status")).toHaveText(
      /entry was refused/,
    );
    // A rejected paste leaves the previous edit intact but cannot submit it as the new one.
    await enterPassword(page, label, "ordinary old value");
    const attempt = await field.evaluate((element, value) => {
      const input = element as HTMLInputElement;
      function paste(text: string) {
        const data = new DataTransfer();
        data.setData("text/plain", text);
        return input.dispatchEvent(
          new ClipboardEvent("paste", {
            clipboardData: data,
            bubbles: true,
            cancelable: true,
          }),
        );
      }
      return [
        paste("ordinary scalar 🔑"),
        paste(value),
        input.value === "ordinary old value",
        input.checkValidity(),
      ];
    }, sample);
    expect(attempt).toEqual([true, false, true, false]);
    await enterPassword(page, label, "single-line🔑 value");
    expect(
      await field.evaluate((element) =>
        (element as HTMLInputElement).checkValidity(),
      ),
    ).toBe(true);
    await field.fill("");
  }
}

test("single-line forms refuse observable breaks before submission", async ({
  page,
  fixture,
}) => {
  for (const [path, label] of [
    ["/signup", "Password"],
    ["/recover", "New password"],
    ["/signin", "Password"],
  ] as const) {
    await page.goto(fixture.origin + path);
    await checkLineBreakRefusal(page, label);
  }
});

test("a script-free holder can submit an ordinary single-line signup password", async ({
  browser,
  fixture,
}) => {
  const context = await browser.newContext({ javaScriptEnabled: false });
  try {
    const page = await context.newPage();
    await page.goto(fixture.origin + "/signup");
    await page.getByLabel("Email").fill(randomUUID() + "@example.invalid");
    await enterPassword(page, "Password", randomUUID());
    await expect(page.locator("#password-help")).toContainText(
      "single-line entry",
    );
    await page.getByRole("button", { name: "Create your account" }).click();
    await expect(page.getByRole("status")).toHaveAttribute(
      "data-state",
      "accepted",
    );
  } finally {
    await context.close();
  }
});

for (const javaScriptEnabled of [true, false]) {
  for (const [breakName, separator] of [
    ["CR", "\r"],
    ["LF", "\n"],
    ["CRLF", "\r\n"],
  ] as const) {
    test(`escaped ${breakName} holder entry with scripts ${javaScriptEnabled ? "on" : "off"}`, async ({
      browser,
      fixture,
    }) => {
      const context = await browser.newContext({ javaScriptEnabled });
      try {
        const page = await context.newPage();
        const mailbox = randomUUID() + "@example.invalid";
        // Same original value as the frozen native-assignment comparison on each form.
        const original = "discarded fixture" + separator + "sample";
        const encoded = JSON.stringify(original);
        const visit = (path: string) => page.goto(fixture.origin + path);
        async function choose(label: string) {
          const native = page.getByLabel(label, { exact: true });
          await expect(native).toHaveAttribute("type", "password");
          const select = page.getByRole("link", {
            name: "Use escaped password entry",
          });
          await select.focus();
          await page.keyboard.press("Enter");
          const field = page.getByLabel(label + " (escaped JSON string)", {
            exact: true,
          });
          await expect(field).toHaveAttribute("type", "password");
          await expect(field).toHaveAttribute("autocomplete", "off");
          await expect(field).toHaveAccessibleDescription(
            /double-quoted JSON string/,
          );
          await field.fill(encoded);
          expect(
            (await field.inputValue()) === encoded,
            "complete escaped text",
          ).toBe(true);
          return field;
        }
        async function submit(label: string, expected: number) {
          const response = page.waitForResponse(
            (r) =>
              r.request().isNavigationRequest() &&
              r.request().method() === "POST",
          );
          await page.getByRole("button", { name: label, exact: true }).click();
          const result = await response;
          expect(result.status()).toBe(expected);
          expect(result.headers()["cache-control"]).toContain("no-store");
          const url = new URL(result.url());
          const safeTarget =
            url.origin === fixture.origin &&
            [
              "/signup",
              "/verify",
              "/recover",
              "/signin",
              "/workbench/reauth",
            ].includes(url.pathname) &&
            !url.hash &&
            [...url.searchParams].every(
              ([key, value]) =>
                (key === "entry" && value === "escaped") ||
                (key === "next" && value === "/workbench/knowledge"),
            );
          expect(
            safeTarget,
            "only the fixed form route and navigation parameters",
          ).toBe(true);
          return result;
        }

        await visit("/signup");
        const signup = await choose("Password");
        const show = page.getByRole("button", { name: "Show password" });
        if (javaScriptEnabled) {
          await signup.focus();
          await page.keyboard.press("Tab");
          await expect(show).toBeFocused();
          await page.keyboard.press("Space");
          await expect(signup).toHaveAttribute("type", "text");
          expect((await signup.inputValue()) === encoded).toBe(true);
          await page.keyboard.press("Enter");
          await expect(signup).toHaveAttribute("type", "password");
        } else {
          await expect(show).toBeHidden();
        }
        await page.getByLabel("Email").fill(mailbox);
        await submit("Create your account", 202);
        const verification = await fixture.command("delivery", {
          mailbox,
          path: "/verify",
        });
        await page
          .getByRole("link", { name: "Enter verification code" })
          .click();
        await page.getByLabel("Verification code").fill(verification.code!);
        await submit("Verify your mailbox", 200);
        await page
          .getByRole("link", { name: "Request password-setting code" })
          .click();
        await page.getByLabel("Email").fill(mailbox);
        await submit("Request password-setting code", 202);
        const reset = await fixture.command("delivery", {
          mailbox,
          path: "/recover",
        });
        await page
          .getByRole("link", { name: "Enter password-setting code" })
          .click();
        await choose("New password");
        await page
          .getByLabel("Password-setting code", { exact: true })
          .fill(reset.code!);
        await submit("Set password", 200);

        await visit("/workbench/knowledge");
        const signin = await choose("Password");
        await page.getByLabel("Email").fill(mailbox);
        await signin.fill('"invalid JSON escape \\q"');
        const retry = await withResponseBody(
          page,
          fixture.origin + "/signin",
          "submission",
          () => submit("Sign in", 400),
        );
        const requestLabel = retry.bytes
          .toString("utf8")
          .match(/Request ID: req_[0-9a-f]{32}(?=<)/)?.[0];
        expect(requestLabel, "complete request identifier").toBeDefined();
        const alert = page.getByRole("alert");
        await expect(alert).toBeFocused();
        await alert.getByRole("link").click();
        await expect(signin).toBeFocused();
        expect((await signin.inputValue()) === "").toBe(true);
        await expect(signin).toHaveAttribute("aria-invalid", "true");
        await checkSignInLayout(page, "retry", requestLabel);
        if (javaScriptEnabled) {
          await page.evaluate(axe.source);
          const violations = await page.evaluate(async () =>
            (await window.axe.run()).violations.map((v) => v.id),
          );
          expect(violations).toEqual([]);
        }
        await signin.fill(encoded);
        await submit("Sign in", 200);
        // Real FUND03 login in the fixture independently checks the unescaped original.
        expect(
          (await fixture.command("enable", { mailbox, password: original })).ok,
        ).toBe(true);
        await page.getByRole("link", { name: "Continue to workbench" }).click();
        expect(new URL(page.url()).pathname).toBe("/workbench/knowledge");
        if (javaScriptEnabled) {
          await expect(page.getByRole("status")).toHaveText(
            "Current registration checked.",
          );
        }
        const token = await page
          .locator('meta[name="csrf-token"]')
          .getAttribute("content");
        const reply = await context.request.get(
          fixture.origin + "/workbench/registration",
          {
            headers: { Origin: fixture.origin, "X-CSRF-Token": token! },
          },
        );
        expect(reply.status()).toBe(200);
        expect((await reply.json()).items.length).toBeGreaterThan(0);
        await visit("/workbench/reauth");
        await choose("Password");
        await submit("Confirm your password", 200);
        await expect(page.getByRole("status")).toHaveAttribute(
          "data-state",
          "reauthenticated",
        );
      } finally {
        await context.close();
      }
    });
  }
}
