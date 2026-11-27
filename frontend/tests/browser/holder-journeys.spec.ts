import { checkAccountTarget, enterPassword } from "./support/account-flows.ts";
import {
  expect,
  guardOrigin,
  newMailbox,
  newPassword,
  permittedOperation,
  readRegistration,
  test,
} from "./support/fixtures.ts";
import { ROUTES } from "./support/routes.ts";

// The account is started in one browser and its mailbox is held in another:
// the holder verifies, sets the password, signs in and uses the workbench.
// Each browser keeps to the test origin.
for (const journey of [
  "holder changes browser",
  "separate initiating person and mailbox holder",
]) {
  test(journey, async ({ browser, server, accountFlows }) => {
    const first = await browser.newContext();
    const other = await browser.newContext();
    try {
      const guards = [
        await guardOrigin(first, server.origin),
        await guardOrigin(other, server.origin),
      ];
      const start = await first.newPage();
      const holder = await other.newPage();
      const mailbox = newMailbox();
      const initial = newPassword("ascii");
      const chosen = newPassword("ascii");
      await accountFlows.signUp(start, mailbox, initial);
      await checkAccountTarget(start, "Enter verification code");
      await accountFlows.verify(holder, mailbox);
      await checkAccountTarget(holder, "Request password-setting code");
      await holder.goto(server.origin + "/workbench/knowledge");
      await expect(holder).toHaveURL(/\/signin\?next=/);
      await accountFlows.signIn(start, mailbox, initial);
      await expect(start.getByRole("alert")).toContainText(
        "could not sign you in",
      );
      await accountFlows.setPassword(holder, mailbox, chosen, "2", () =>
        checkAccountTarget(holder, "Enter password-setting code"),
      );
      await checkAccountTarget(holder, "Continue");
      await accountFlows.signIn(holder, mailbox, chosen);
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
      const direct = await readRegistration(holder, server.origin);
      expect(direct.status()).toBe(503);
      expect((await direct.json()).code).toBe("current_authority_unknown");
      await server.command({ op: "enable", mailbox, password: chosen });
      const api = await readRegistration(holder, server.origin);
      expect(api.status()).toBe(200);
      const visible = permittedOperation(await api.json());
      await holder.reload();
      await expect(holder.getByRole("status")).toHaveText(
        "Current registration checked.",
      );
      await expect(
        holder.getByRole("listitem").filter({
          hasText:
            visible.operation_id + " · Unavailable · " + visible.handler_owner,
        }),
      ).toBeVisible();
      await server.command({ op: "disable" });
      await expect(holder.getByRole("status")).toContainText(
        "the current-control service is not connected",
      );
      await expect(
        holder.getByText(visible.operation_id, { exact: false }),
      ).toHaveCount(0);
      await holder.goto(server.origin + ROUTES.reauth);
      await enterPassword(holder, "Password", chosen);
      await holder
        .getByRole("button", { name: "Confirm your password" })
        .click();
      await expect(holder.getByRole("status")).toHaveAttribute(
        "data-state",
        "reauthenticated",
      );
      await holder.goto(server.origin + ROUTES.logout);
      await holder.getByRole("button", { name: "Sign out" }).click();
      await holder.goto(server.origin + ROUTES.workbench);
      await expect(holder).toHaveURL(/\/signin\?next=/);
      expect(guards.map((g) => g.outside)).toEqual([0, 0]);
    } finally {
      await other.close();
      await first.close();
    }
  });
}
