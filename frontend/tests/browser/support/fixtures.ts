import {
  test as base,
  expect,
  type APIResponse,
  type BrowserContext,
  type Page,
} from "@playwright/test";
import { randomUUID } from "node:crypto";
import { capabilityRead } from "../../../src/wire.generated.ts";
import { accountFlows, type AccountFlows } from "./account-flows.ts";
import {
  trackRegistrationReads,
  type RegistrationReads,
} from "./registration.ts";
import { ROUTES } from "./routes.ts";
import {
  startWorkbenchServer,
  type WorkbenchServer,
} from "./workbench-server.ts";

/** Which characters a test credential is made of. */
export type Credential = "ascii" | "supplementary";

/**
 * Where the account was started: in the owner's own browser, or in another
 * browser whose person then hands the mailbox to the owner (the holder).
 */
export type StartBrowser = "same" | "other";

/**
 * The four account journeys of the former shell journey, as owner options.
 * The shell, layout, accessibility, budget and script-free checks ran in each
 * of them, so their specs run once per journey owner (ADR-101 §3). The two
 * other-browser journeys differed only in name there, and do here.
 */
export const JOURNEY_OWNERS = [
  {
    journey: "same browser account lifecycle",
    credential: "ascii",
    start: "same",
  },
  { journey: "holder changes browser", credential: "ascii", start: "other" },
  {
    journey: "separate initiating person and mailbox holder",
    credential: "ascii",
    start: "other",
  },
  {
    journey: "supplementary-character holder credential",
    credential: "supplementary",
    start: "same",
  },
] as const satisfies readonly {
  journey: string;
  credential: Credential;
  start: StartBrowser;
}[];

export const newMailbox = () => randomUUID() + "@example.invalid";

/** A fresh password; a supplementary one is 80 astral characters plus 10. */
export const newPassword = (credential: Credential, glyph = "🌷") =>
  credential === "supplementary"
    ? glyph.repeat(80) + randomUUID().slice(0, 10)
    : randomUUID();

/** Abort every request of `context` outside `origin`, counting each. */
export async function guardOrigin(context: BrowserContext, origin: string) {
  const guard = { outside: 0 };
  await context.route("**/*", (route) =>
    new URL(route.request().url()).origin === origin
      ? route.continue()
      : (++guard.outside, route.abort()),
  );
  return guard;
}

/** The registration read made directly with a page's session and CSRF token. */
export async function readRegistration(page: Page, origin: string) {
  const token = await page
    .locator('meta[name="csrf-token"]')
    .getAttribute("content");
  return page.context().request.get(origin + ROUTES.registration, {
    headers: { Origin: origin, [capabilityRead.csrf]: token! },
  });
}

/** The workbench registration read's body, as far as these tests inspect it. */
export type RegistrationBody = {
  version: string;
  policy_epoch: string;
  items: {
    operations: { operation_id: string; handler_owner: string }[];
    evidence: Record<string, unknown>;
  }[];
};

/** The capability-read operation a permitted registration body lists. */
export function permittedOperation(body: RegistrationBody) {
  const operation = body.items
    .flatMap((item) => item.operations)
    .find((op) => op.operation_id === capabilityRead.operation);
  if (!operation) throw Error("The registration lists no capability read.");
  return operation;
}

/** A signed-in workbench owner with permitted current registration. */
export type Owner = {
  context: BrowserContext;
  page: Page;
  mailbox: string;
  /** The current password (`resetPassword` replaces it). */
  readonly password: string;
  /** The full registration endpoint URL. */
  endpoint: string;
  /** The page's registration read tracker, installed at page creation. */
  reads: RegistrationReads;
  /** The permitted registration page read directly after enabling. */
  permitted: RegistrationBody;
  /** The permitted capability-read operation the shell lists. */
  operation: { operation_id: string; handler_owner: string };
  /** Restore permitted current registration for the current password. */
  enable(): Promise<void>;
  /** Set a new password from a separate preauthentication context. */
  resetPassword(generation: string): Promise<void>;
  /** The registration read made directly with the owner's session. */
  direct(): Promise<APIResponse>;
};

type Fixtures = {
  server: WorkbenchServer;
  accountFlows: AccountFlows;
  credential: Credential;
  startBrowser: StartBrowser;
  originGuard: boolean;
  owner: Owner;
};

export const test = base.extend<Fixtures>({
  server: async ({}, use) => {
    const { server, stop } = await startWorkbenchServer();
    try {
      await use(server);
    } finally {
      await stop();
    }
  },
  accountFlows: async ({ server }, use) => {
    await use(accountFlows(server));
  },
  credential: ["ascii", { option: true }],
  startBrowser: ["same", { option: true }],
  // The journeys this fixture replaces routed every request (ADR-068 notes
  // the routing layer's timing). The F-039 tests ran without it.
  originGuard: [true, { option: true }],
  owner: async (
    {
      browser,
      server,
      accountFlows: flows,
      credential,
      startBrowser,
      originGuard,
    },
    use,
  ) => {
    const context = await browser.newContext();
    const start =
      startBrowser === "other" ? await browser.newContext() : undefined;
    try {
      const guard = originGuard
        ? await guardOrigin(context, server.origin)
        : undefined;
      const page = await context.newPage();
      const endpoint = server.origin + ROUTES.registration;
      const reads = trackRegistrationReads(page, endpoint);
      const mailbox = newMailbox();
      let password = newPassword(credential, "🌍");
      if (start) {
        // The account is started in another browser, which then closes.
        const startGuard = originGuard
          ? await guardOrigin(start, server.origin)
          : undefined;
        await flows.signUp(await start.newPage(), mailbox, password);
        if (startGuard)
          expect(startGuard.outside, "start requests outside the origin").toBe(
            0,
          );
        await start.close();
      } else await flows.signUp(page, mailbox, password);
      await flows.verify(page, mailbox);
      password = newPassword(credential);
      await flows.setPassword(page, mailbox, password, "2");
      await flows.signIn(page, mailbox, password);
      await page
        .getByRole("link", { name: "Continue to workbench", exact: true })
        .click();
      await expect(page.getByRole("status")).toContainText(
        "the current-control service is not connected",
      );
      const enable = async () => {
        await server.command({ op: "enable", mailbox, password });
      };
      await enable();
      await page.reload();
      await expect(page.getByRole("status")).toHaveText(
        "Current registration checked.",
      );
      const direct = () => readRegistration(page, server.origin);
      const permitted = (await (await direct()).json()) as RegistrationBody;
      const operation = permittedOperation(permitted);
      await use({
        context,
        page,
        mailbox,
        get password() {
          return password;
        },
        endpoint,
        reads,
        permitted,
        operation,
        enable,
        async resetPassword(generation) {
          const recovery = await browser.newContext();
          try {
            password = newPassword(credential);
            await flows.setPassword(
              await recovery.newPage(),
              mailbox,
              password,
              generation,
            );
          } finally {
            await recovery.close();
          }
        },
        direct,
      });
      if (guard) expect(guard.outside, "requests outside the origin").toBe(0);
    } finally {
      await start?.close();
      await context.close();
    }
  },
});

export { expect };
