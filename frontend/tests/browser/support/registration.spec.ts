import { expect, test } from "@playwright/test";
import { once } from "node:events";
import {
  createServer,
  type IncomingMessage,
  type ServerResponse,
} from "node:http";
import type { AddressInfo } from "node:net";
import {
  DocumentVisibility,
  PendingReads,
  isRegistrationRead,
  trackRegistrationReads,
  withReloadedRegistration,
} from "./registration.ts";

// D-REPAIR01D-2 gap 3: a commit clears the tracker's pending reads, since a
// replaced document's reads never report.
test("a main-frame commit clears the pending registration reads", () => {
  const reads = new PendingReads<string>();
  reads.start("outgoing");
  reads.start("settled");
  reads.settle("settled");
  expect([reads.size, reads.started]).toEqual([1, 2]);
  reads.commit();
  expect([reads.size, reads.started]).toEqual([0, 2]);
  reads.start("incoming");
  expect(reads.size).toBe(1);
});

test("the hidden-document control reveals only a quiesced document", () => {
  const visibility = new DocumentVisibility();
  expect(visibility.state).toBe("shown");
  expect(() => visibility.reveal()).toThrow("Expected a quiesced document.");
  visibility.quiesce();
  expect(visibility.state).toBe("hidden");
  visibility.reveal();
  expect(visibility.state).toBe("shown");
  // A commit replaces the document: shown, or hidden while new documents are.
  visibility.quiesce();
  visibility.commit();
  expect(visibility.state).toBe("shown");
  visibility.hideNewDocuments(true);
  visibility.commit();
  expect(visibility.state).toBe("hidden");
  visibility.hideNewDocuments(false);
  visibility.commit();
  expect(visibility.state).toBe("shown");
});

// A loopback origin whose "/" document issues one GET of "/read" on load.
async function loopback(
  other: (request: IncomingMessage, response: ServerResponse) => void,
) {
  const server = createServer((request, response) => {
    if (request.url === "/") {
      response.setHeader("Content-Type", "text/html");
      response.end(
        '<script>void fetch("/read").then((r) => r.text())</script>',
      );
    } else other(request, response);
  });
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  return {
    origin: "http://127.0.0.1:" + (server.address() as AddressInfo).port,
    close: () => {
      server.closeAllConnections();
      return new Promise<void>((resolve, reject) =>
        server.close((error) => (error ? reject(error) : resolve())),
      );
    },
  };
}

const answer = (response: ServerResponse) => {
  const body = '{"items":[]}';
  response.writeHead(200, {
    "Content-Type": "application/json",
    "Content-Length": Buffer.byteLength(body),
    "Cache-Control": "no-store",
  });
  response.end(body);
};

// D-REPAIR01D-2 gap 3, wired (ADR-101 §1): the replaced document's read never
// reports, so only the tracker's commit lets the reloaded document quiesce.
test("a reload releases the replaced document's unreported read", async ({
  page,
}) => {
  const { origin, close } = await loopback((request, response) =>
    request.url === "/read" ? answer(response) : response.writeHead(404).end(),
  );
  try {
    const endpoint = origin + "/read";
    let routed = 0;
    // The first read is held and never answered; later reads continue.
    await page.route(endpoint, (route) =>
      routed++ === 0 ? undefined : route.continue(),
    );
    const reads = trackRegistrationReads(page, endpoint);
    const held = reads.nextRequest("Expected the first document's read.");
    await page.goto(origin + "/");
    await held;
    const answered = page.waitForEvent(
      "requestfinished",
      isRegistrationRead(page, endpoint),
    );
    await page.reload();
    await answered;
    expect(reads.started).toBe(2);
    await reads.quiesce();
  } finally {
    await page.unrouteAll({ behavior: "ignoreErrors" });
    await close();
  }
});

// D-REPAIR01D-2 gap 3, wired (ADR-101 §1): withReloadedRegistration binds its
// selection through bindReloadedRead. A reload whose first navigation is
// superseded requests two documents; Playwright still sees one commit and one
// read, so only the DevTools binding refuses it.
test("a reload binds its read to the one reloaded document", async ({
  page,
}) => {
  const { origin, close } = await loopback((request, response) => {
    if (request.url === "/read") answer(response);
    else if (request.url !== "/stall") response.writeHead(404).end();
    // "/stall" is held: its navigation never commits.
  });
  try {
    const endpoint = origin + "/read";
    const ready = async () => {
      const first = page.waitForResponse(endpoint);
      await page.goto(origin + "/");
      await (await first).finished();
    };
    await ready();
    const plain = await withReloadedRegistration(page, endpoint, () =>
      page.reload(),
    );
    expect(plain.registration.status()).toBe(200);
    await (await plain.registration.finished(), ready());
    await expect(
      withReloadedRegistration(page, endpoint, async () => {
        const stalled = page.waitForRequest(origin + "/stall");
        await page.evaluate(() => {
          location.href = "/stall";
        });
        await stalled;
        return page.goto(origin + "/");
      }),
    ).rejects.toThrow(
      "The selected registration read is not the reloaded document's own.",
    );
  } finally {
    await close();
  }
});
