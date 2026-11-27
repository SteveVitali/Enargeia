import type { Request } from "@playwright/test";
import { randomUUID } from "node:crypto";
import { capabilityRead } from "../../src/wire.generated.ts";
import {
  checkLineBreakRefusal,
  enterPassword,
  followSignIn,
} from "./support/account-flows.ts";
import { expect, test } from "./support/fixtures.ts";
import { trackRegistrationReads } from "./support/registration.ts";
import { withPausedBody } from "./support/response-body/paused.ts";
import { withStreamedBody } from "./support/response-body/streamed.ts";
import { ROUTES, modulePage } from "./support/routes.ts";
import { checkSignInLayout } from "./support/sign-in-layout.ts";

declare global {
  interface Window {
    firstRegistrationBody?: Promise<unknown>;
    resetRace?: "armed" | "fired";
  }
}

const CHECKED = "Current registration checked.";

// Every credential entry of the session-end flows runs with an ordinary and a
// supplementary-character password.
for (const credential of ["ascii", "supplementary"] as const) {
  test.describe(`${credential} credential`, () => {
    test.use({ credential });

    test("a reset from another context ends the open session until sign-in", async ({
      owner,
    }) => {
      const { page, endpoint, operation, reads } = owner;
      // Reset from a separate preauthentication session while this permitted view is open.
      // No cadence read may race the refresh below (ADR-065; the forced race has its own test).
      await reads.quiesce();
      const beforeReset = reads.started;
      await owner.resetPassword("3");
      const ended = reads.nextRequest(
        "No registration GET followed the reset refresh.",
      );
      await reads.reveal();
      expect((await (await ended).response())?.status()).toBe(401);
      await expect(page.getByRole("status")).toHaveText(
        "Session ended. Sign in again.",
      );
      await expect(page.locator("time")).toHaveCount(0);
      await expect(
        page.getByText(operation.operation_id, { exact: false }),
      ).toHaveCount(0);
      expect(reads.started - beforeReset).toBe(1);
      const returnTo = await followSignIn(page);
      await page.getByLabel("Email").fill(owner.mailbox);
      await enterPassword(page, "Password", owner.password);
      await page.getByRole("button", { name: "Sign in", exact: true }).click();
      // Keep the first mounted GET's complete body in this document while
      // Chromium still owns it. DevTools can discard its network buffer.
      const observer = await page.addInitScript((url) => {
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
            window.firstRegistrationBody = result.then((r) => r.clone().json());
          }
          return result;
        };
      }, endpoint);
      const checked = page.waitForResponse(
        (r) =>
          r.url() === endpoint &&
          r.request().method() === "GET" &&
          r.request().resourceType() === "fetch" &&
          r.frame() === page.mainFrame(),
      );
      await page.getByRole("link", { name: "Continue to workbench" }).click();
      expect(new URL(page.url()).pathname).toBe(returnTo);
      const renewed = await checked;
      await observer.dispose();
      const direct = await owner.direct();
      expect(renewed.status()).toBe(200);
      expect(direct.status()).toBe(200);
      const mountedBody = await page.evaluate(() => {
        const body = window.firstRegistrationBody;
        if (!body) throw Error("Missing mounted registration response.");
        delete window.firstRegistrationBody;
        return body;
      });
      expect(mountedBody).toEqual(await direct.json());
      await expect(page.getByRole("status")).toHaveText(CHECKED);
    });

    test("a page opened before step-up refuses its stale token, then reloads", async ({
      owner,
      server,
    }) => {
      const { context, page, endpoint } = owner;
      const openBeforeStepUp = await context.newPage();
      const stepUpReads = trackRegistrationReads(openBeforeStepUp, endpoint);
      await openBeforeStepUp.goto(server.origin + modulePage("evaluation"));
      await expect(openBeforeStepUp.getByRole("status")).toHaveText(CHECKED);
      // No cadence read may consume or race the stale-token refusal below.
      await stepUpReads.quiesce();
      await page.goto(server.origin + ROUTES.reauth);
      await checkLineBreakRefusal(page, "Password");
      await enterPassword(page, "Password", owner.password);
      await page.getByRole("button", { name: "Confirm your password" }).click();
      await expect(page.getByRole("status")).toHaveAttribute(
        "data-state",
        "reauthenticated",
      );
      await openBeforeStepUp.bringToFront();
      const before = stepUpReads.started;
      const staleToken = await withStreamedBody(
        openBeforeStepUp,
        endpoint,
        async () => {
          const denied = stepUpReads.nextRequest(
            "No registration GET followed the stale-token refresh.",
          );
          await stepUpReads.reveal();
          const response = await (await denied).response();
          if (!response)
            throw Error("The stale-token registration GET had no response.");
          return response;
        },
        "single-json-value",
      );
      expect(stepUpReads.started - before).toBe(1);
      expect(staleToken.response.status()).toBe(403);
      expect(JSON.parse(staleToken.bytes.toString("utf8")).code).toBe(
        "csrf_rejected",
      );
      await openBeforeStepUp
        .getByRole("link", { name: "Reload this page" })
        .click();
      await expect(openBeforeStepUp).toHaveURL(
        server.origin + modulePage("evaluation"),
      );
      await expect(openBeforeStepUp.getByRole("status")).toHaveText(CHECKED);
      await openBeforeStepUp.close();
    });

    test("after sign-out a sibling page asks to reload and signs in again", async ({
      owner,
      server,
    }) => {
      const { context, page, operation } = owner;
      const sibling = await context.newPage();
      await sibling.goto(server.origin + modulePage("meaning"));
      await expect(sibling.getByRole("status")).toHaveText(CHECKED);
      await page.goto(server.origin + ROUTES.logout);
      await page.getByRole("button", { name: "Sign out" }).click();
      await page.goto(server.origin + ROUTES.workbench);
      await expect(page).toHaveURL(/\/signin\?next=/);
      await sibling.bringToFront();
      await sibling.evaluate(() =>
        document.dispatchEvent(new Event("visibilitychange")),
      );
      await expect(sibling.getByRole("status")).toHaveText(
        "Reload this page to check your session. Sign in again if prompted.",
      );
      await expect(sibling.locator("time")).toHaveCount(0);
      await expect(
        sibling.getByText(operation.operation_id, { exact: false }),
      ).toHaveCount(0);
      const destination = await followSignIn(sibling, "Reload this page");
      // Both forms share a preauthentication session, but each has its own return.
      await page.goto(server.origin + modulePage("evaluation"));
      expect(new URL(page.url()).searchParams.get("next")).toBe(
        modulePage("evaluation"),
      );
      await checkSignInLayout(sibling, "form");
      await sibling.getByLabel("Email").fill(owner.mailbox);
      await enterPassword(sibling, "Password", randomUUID());
      const failure = await withPausedBody(
        sibling,
        server.origin + ROUTES.signin,
        "submission",
        async () => {
          const [response] = await Promise.all([
            sibling.waitForResponse(
              (response) =>
                response.request().isNavigationRequest() &&
                response.request().method() === "POST" &&
                new URL(response.url()).pathname === ROUTES.signin,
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
      await expect(alert).toHaveAttribute("data-code", "authentication_failed");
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
      await enterPassword(sibling, "Password", owner.password);
      await sibling
        .getByRole("button", { name: "Sign in", exact: true })
        .click();
      await expect(sibling.getByRole("status")).toHaveText("Signed in.");
      await checkSignInLayout(sibling, "success");
      await sibling
        .getByRole("link", { name: "Continue to workbench" })
        .click();
      expect(new URL(sibling.url()).pathname).toBe(destination);
      await expect(sibling.getByRole("status")).toHaveText(CHECKED);
    });
  });
}

// F-039: a visible cadence read reaches the server after a cross-context reset
// and gets 401, and the server ends that session and rotates its CSRF token.
// Forced: the trigger below makes a fresh visibility refresh retire that read
// before the client handles it, and the replacement GET meets the rotated token.
// Unforced: the cadence 401 is handled directly. Both must end the session.
test.describe("cadence read meeting a reset", () => {
  // These ran without the journeys' origin-guard routing.
  test.use({ originGuard: false });
  for (const forced of [true, false]) {
    test(`a cadence read meeting a cross-context reset ends the session (${forced ? "forced race" : "unforced"})`, async ({
      owner,
    }) => {
      test.setTimeout(90000);
      const { page, endpoint, reads } = owner;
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
      // The trigger wraps fetch from the next document on.
      await page.reload();
      await expect(page.getByRole("status")).toHaveText(CHECKED);
      const operation = page.getByText(capabilityRead.operation, {
        exact: false,
      });
      await expect(operation.first()).toBeVisible();

      if (forced)
        await page.evaluate(() => {
          window.resetRace = "armed";
        });
      const from = requests.length;
      await owner.resetPassword("3");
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
    });
  }
});
