import { expect, type Page } from "@playwright/test";
import { ROUTES } from "./routes.ts";
import type { WorkbenchServer } from "./workbench-server.ts";

/** Type a password through the keyboard and confirm the field kept all of it. */
export async function enterPassword(page: Page, label: string, value: string) {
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

/** The account link `name` is a 44 px target at 100 % and 200 % text. */
export async function checkAccountTarget(page: Page, name: string) {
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

/** Follow the page's sign-in action; it returns here after sign-in. */
export async function followSignIn(page: Page, actionName = "Sign in again") {
  const destination = new URL(page.url()).pathname;
  const action = page.getByRole("link", { name: actionName, exact: true });
  await expect(action).toBeVisible();
  await action.click();
  expect(new URL(page.url()).pathname).toBe(ROUTES.signin);
  expect(new URL(page.url()).searchParams.get("next")).toBe(destination);
  return destination;
}

/** A single-line password field refuses every observable line break. */
export async function checkLineBreakRefusal(page: Page, label: string) {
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

/**
 * The account forms' ordinary sequences against one workbench test server
 * (signup, mailbox verification, password setting and sign-in).
 */
export function accountFlows(server: WorkbenchServer) {
  const visit = (page: Page, path: string) => page.goto(server.origin + path);
  return {
    async signUp(page: Page, mailbox: string, password: string) {
      await visit(page, ROUTES.signup);
      await page.getByLabel("Email").fill(mailbox);
      await enterPassword(page, "Password", password);
      await page.getByRole("button", { name: "Create your account" }).click();
      await expect(page.getByRole("status")).toHaveAttribute(
        "data-state",
        "accepted",
      );
    },
    /** Redeem the mailbox's verification code on `page`'s /verify form. */
    async verify(page: Page, mailbox: string) {
      const proof = await server.command({
        op: "delivery",
        mailbox,
        path: ROUTES.verify,
      });
      await visit(page, ROUTES.verify);
      await page.getByLabel("Verification code").fill(proof.code!);
      await page.getByRole("button", { name: "Verify your mailbox" }).click();
      await expect(page.getByRole("status")).toHaveAttribute(
        "data-generation",
        "1",
      );
    },
    /**
     * Request a password-setting code and set `password` (credential
     * `generation`). `requested` runs once the code has been requested.
     */
    async setPassword(
      page: Page,
      mailbox: string,
      password: string,
      generation: string,
      requested?: () => Promise<unknown>,
    ) {
      await visit(page, ROUTES.recover);
      await page.getByLabel("Email").fill(mailbox);
      await page
        .getByRole("button", { name: "Request password-setting code" })
        .click();
      await requested?.();
      const reset = await server.command({
        op: "delivery",
        mailbox,
        path: ROUTES.recover,
      });
      await page
        .getByRole("link", { name: "Enter password-setting code" })
        .click();
      await page
        .getByLabel("Password-setting code", { exact: true })
        .fill(reset.code!);
      await enterPassword(page, "New password", password);
      await page
        .getByRole("button", { name: "Set password", exact: true })
        .click();
      await expect(page.getByRole("status")).toHaveAttribute(
        "data-generation",
        generation,
      );
    },
    async signIn(page: Page, mailbox: string, password: string) {
      await visit(page, ROUTES.signin);
      await page.getByLabel("Email").fill(mailbox);
      await enterPassword(page, "Password", password);
      await page.getByRole("button", { name: "Sign in", exact: true }).click();
    },
  };
}

export type AccountFlows = ReturnType<typeof accountFlows>;
