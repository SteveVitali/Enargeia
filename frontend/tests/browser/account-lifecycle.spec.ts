import { randomUUID } from "node:crypto";
import axe from "axe-core";
import {
  checkAccountTarget,
  checkLineBreakRefusal,
  enterPassword,
} from "./support/account-flows.ts";
import {
  expect,
  guardOrigin,
  newMailbox,
  newPassword,
  permittedOperation,
  readRegistration,
  test,
  type Credential,
} from "./support/fixtures.ts";
import { ROUTES } from "./support/routes.ts";
import { withPausedBody } from "./support/response-body/paused.ts";
import { checkSignInLayout } from "./support/sign-in-layout.ts";

declare global {
  interface Window {
    axe: typeof axe;
  }
}

// One browser holds the whole account lifecycle: signup, mailbox
// verification, password setting, sign-in, step-up and sign-out. The
// cross-browser holders are holder-journeys.spec.ts; what the signed-in shell
// does is in the feature specs over the signed-in-owner fixture.
for (const [journey, credential] of [
  ["same browser account lifecycle", "ascii"],
  ["supplementary-character holder credential", "supplementary"],
] as const satisfies readonly (readonly [string, Credential])[]) {
  test(journey, async ({ browser, server, accountFlows }) => {
    const context = await browser.newContext();
    try {
      const guard = await guardOrigin(context, server.origin);
      const page = await context.newPage();
      const mailbox = newMailbox();
      const initial = newPassword(credential, "🌍");
      const chosen = newPassword(credential);
      await page.goto(server.origin + ROUTES.signup);
      await page.getByLabel("Email").fill(mailbox);
      const password = page.getByLabel("Password", { exact: true });
      await expect(password).toHaveAttribute("type", "password");
      await enterPassword(page, "Password", initial);
      await password.focus();
      await page.keyboard.press("Tab");
      const show = page.getByRole("button", { name: "Show password" });
      await expect(show).toBeFocused();
      await page.keyboard.press("Space");
      await expect(password).toHaveAttribute("type", "text");
      expect((await password.inputValue()) === initial).toBe(true);
      await expect(
        page.getByRole("button", { name: "Hide password" }),
      ).toBeFocused();
      await page.keyboard.press("Enter");
      await expect(password).toHaveAttribute("type", "password");
      await expect(show).toBeFocused();
      await enterPassword(page, "Password", initial);
      await page.getByRole("button", { name: "Create your account" }).click();
      await expect(page.getByRole("status")).toHaveAttribute(
        "data-state",
        "accepted",
      );
      await checkAccountTarget(page, "Enter verification code");
      await accountFlows.verify(page, mailbox);
      await checkAccountTarget(page, "Request password-setting code");
      await page.goto(server.origin + "/workbench/knowledge");
      await expect(page).toHaveURL(/\/signin\?next=/);
      await accountFlows.signIn(page, mailbox, initial);
      await expect(page.getByRole("alert")).toContainText(
        "could not sign you in",
      );
      await accountFlows.setPassword(page, mailbox, chosen, "2", () =>
        checkAccountTarget(page, "Enter password-setting code"),
      );
      await checkAccountTarget(page, "Continue");
      await accountFlows.signIn(page, mailbox, chosen);
      const continuation = await checkAccountTarget(
        page,
        "Continue to workbench",
      );
      await continuation.focus();
      await page.keyboard.press("Enter");
      await expect(page.getByRole("status")).toContainText(
        "the current-control service is not connected",
      );
      const session = (await context.cookies()).find(
        (c) => c.name === "__Host-enargeia_session",
      );
      expect(
        session?.secure && session.httpOnly && session.sameSite === "Lax",
      ).toBe(true);
      const direct = await readRegistration(page, server.origin);
      expect(direct.status()).toBe(503);
      expect((await direct.json()).code).toBe("current_authority_unknown");
      await server.command({ op: "enable", mailbox, password: chosen });
      const api = await readRegistration(page, server.origin);
      expect(api.status()).toBe(200);
      const visible = permittedOperation(await api.json());
      await page.reload();
      await expect(page.getByRole("status")).toHaveText(
        "Current registration checked.",
      );
      await expect(
        page.getByRole("listitem").filter({
          hasText:
            visible.operation_id + " · Unavailable · " + visible.handler_owner,
        }),
      ).toBeVisible();
      await server.command({ op: "disable" });
      await expect(page.getByRole("status")).toContainText(
        "the current-control service is not connected",
      );
      await expect(
        page.getByText(visible.operation_id, { exact: false }),
      ).toHaveCount(0);
      await page.goto(server.origin + ROUTES.reauth);
      await checkLineBreakRefusal(page, "Password");
      await enterPassword(page, "Password", chosen);
      await page.getByRole("button", { name: "Confirm your password" }).click();
      await expect(page.getByRole("status")).toHaveAttribute(
        "data-state",
        "reauthenticated",
      );
      await page.goto(server.origin + ROUTES.logout);
      await page.getByRole("button", { name: "Sign out" }).click();
      await page.goto(server.origin + ROUTES.workbench);
      await expect(page).toHaveURL(/\/signin\?next=/);
      expect(guard.outside).toBe(0);
    } finally {
      await context.close();
    }
  });
}

test("password fields count complete characters without truncating input", async ({
  page,
  server,
}) => {
  for (const [path, label] of [
    [ROUTES.signup, "Password"],
    [ROUTES.recover, "New password"],
    [ROUTES.signin, "Password"],
  ] as const) {
    await page.goto(server.origin + path);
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
  server,
}) => {
  for (const [id, supported] of [
    ["req_issuer", true],
    ["req_&<\"'>", true],
    ["req_A\nB", true],
    ["req_" + "🌍".repeat(252), true],
    ["req_A\rB", false],
    ["req_A\0B", false],
  ] as const) {
    const rendered = await server.command({ op: "render_ack", request_id: id });
    await page.setContent(rendered.html);
    const actual = await page.getByRole("status").getAttribute("data-request");
    expect(actual === id).toBe(supported);
    expect(rendered.supported).toBe(supported);
  }
});

test("single-line forms refuse observable breaks before submission", async ({
  page,
  server,
}) => {
  for (const [path, label] of [
    [ROUTES.signup, "Password"],
    [ROUTES.recover, "New password"],
    [ROUTES.signin, "Password"],
  ] as const) {
    await page.goto(server.origin + path);
    await checkLineBreakRefusal(page, label);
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
      server,
    }) => {
      const context = await browser.newContext({ javaScriptEnabled });
      try {
        const page = await context.newPage();
        const mailbox = randomUUID() + "@example.invalid";
        // Same original value as the frozen native-assignment comparison on each form.
        const original = "discarded fixture" + separator + "sample";
        const encoded = JSON.stringify(original);
        const visit = (path: string) => page.goto(server.origin + path);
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
            url.origin === server.origin &&
            [
              ROUTES.signup,
              ROUTES.verify,
              ROUTES.recover,
              ROUTES.signin,
              ROUTES.reauth,
            ].includes(url.pathname as never) &&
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

        await visit(ROUTES.signup);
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
        const verification = await server.command({
          op: "delivery",
          mailbox,
          path: ROUTES.verify,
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
        const reset = await server.command({
          op: "delivery",
          mailbox,
          path: ROUTES.recover,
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
        const retry = await withPausedBody(
          page,
          server.origin + ROUTES.signin,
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
          (
            await server.command({
              op: "enable",
              mailbox,
              password: original,
            })
          ).ok,
        ).toBe(true);
        await page.getByRole("link", { name: "Continue to workbench" }).click();
        expect(new URL(page.url()).pathname).toBe("/workbench/knowledge");
        if (javaScriptEnabled) {
          await expect(page.getByRole("status")).toHaveText(
            "Current registration checked.",
          );
        }
        const reply = await readRegistration(page, server.origin);
        expect(reply.status()).toBe(200);
        expect((await reply.json()).items.length).toBeGreaterThan(0);
        await visit(ROUTES.reauth);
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
