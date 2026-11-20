import { expect, test, type Request } from "@playwright/test";
import { once } from "node:events";
import { createServer } from "node:http";
import type { AddressInfo } from "node:net";
import { withResponseBody } from "./response-body.ts";

for (const kind of ["fetch", "submission"] as const) {
  test(`finite ${kind} bytes require successful transfer of the selected request`, async ({
    page,
  }) => {
    const json = kind === "fetch";
    const status = json ? 403 : 401;
    const body = json
      ? '{"code":"origin_rejected"}'
      : '<p role="alert">Request ID: req_0123456789abcdef0123456789abcdef</p>';
    let exchanges = 0;
    const server = createServer((req, res) => {
      if (req.url === "/") {
        res.setHeader("Content-Type", "text/html");
        res.end('<form method="post"><button>Submit</button></form>');
        return;
      }
      if (req.url !== "/complete" && req.url !== "/partial") {
        res.writeHead(404).end();
        return;
      }
      exchanges++;
      res.writeHead(status, {
        "Content-Type": json ? "application/json" : "text/html",
        "Content-Length":
          Buffer.byteLength(body) + (req.url === "/partial" ? 23 : 0),
        Connection: "close",
      });
      res.end(body);
    });
    server.listen(0, "127.0.0.1");
    try {
      await once(server, "listening");
      const origin =
        "http://127.0.0.1:" + (server.address() as AddressInfo).port;
      for (const path of ["/complete", "/partial"]) {
        const endpoint = origin + path;
        await page.goto(origin);
        const selected = page.waitForResponse((r) => r.url() === endpoint);
        const matches = (request: Request) => request.url() === endpoint;
        const terminal =
          path === "/partial"
            ? page.waitForEvent("requestfailed", matches)
            : page.waitForEvent("requestfinished", matches);
        let consumed: Promise<string | null> | undefined;
        const observation = withResponseBody(page, endpoint, kind, async () => {
          if (json) {
            consumed = page.evaluate(async (url) => {
              const response = await fetch(url);
              try {
                return await response.text();
              } catch (error) {
                if (error instanceof TypeError) return null;
                throw error;
              }
            }, endpoint);
          } else {
            await page
              .locator("form")
              .evaluate((form: HTMLFormElement, url) => {
                form.action = url;
                form.requestSubmit();
              }, endpoint);
          }
          return selected;
        });
        if (path === "/partial") {
          await expect(observation).rejects.toThrow(/transfer did not finish/);
        } else {
          const captured = await observation;
          expect(captured.response).toBe(await selected);
          expect(captured.bytes.toString("utf8")).toBe(body);
        }
        if (consumed)
          expect(await consumed).toBe(path === "/partial" ? null : body);
        const request = await terminal;
        expect(request).toBe((await selected).request());
        expect(request.method()).toBe(json ? "GET" : "POST");
        expect((await selected).status()).toBe(status);
        if (path === "/partial")
          expect(request.failure()?.errorText).toContain(
            "ERR_CONTENT_LENGTH_MISMATCH",
          );
      }
      expect(exchanges).toBe(2);
    } finally {
      server.closeAllConnections();
      await new Promise<void>((resolve, reject) =>
        server.close((error) => (error ? reject(error) : resolve())),
      );
    }
  });
}
