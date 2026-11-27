import { expect, test, type Request } from "@playwright/test";
import { once } from "node:events";
import { createServer, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";
import { withResponseBody } from "./support/response-body.ts";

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

const editions = ['{"items":["first"]}', '{"items":[]}'] as const;

// Two finite producers and a server-side gate give each response a distinct
// identity, even when both requests have identical method, URL and status.
for (const [first, second, selectedNumber] of [
  ["abort", "complete", 2],
  ["pending", "complete", 2],
  ["complete", "complete", 2],
  ["ambiguous", "complete", 2],
  ["complete", "short", 2],
  ["short", "complete", 1],
  ["complete", "short", 1],
] as const) {
  test(`correlates ${first} then ${second}, selected request ${selectedNumber}`, async ({
    page,
  }) => {
    const selectedShort = (selectedNumber === 1 ? first : second) === "short";
    let acceptFirst!: (peer: ServerResponse) => void;
    const firstPeer = new Promise<ServerResponse>((resolve) => {
      acceptFirst = resolve;
    });
    const reply = (peer: ServerResponse, id: 1 | 2) => {
      const body = editions[id - 1]!;
      const short = (id === 1 ? first : second) === "short";
      peer
        .writeHead(id === 1 && first !== "ambiguous" ? 201 : 200, {
          "Content-Type": "application/json",
          "Content-Length": Buffer.byteLength(body) + (short ? 7 : 0),
          "Cache-Control": "no-store",
          Connection: "close",
        })
        .end(body);
    };
    let calls = 0;
    const server = createServer((req, res) => {
      if (req.url === "/") {
        res.setHeader("Content-Type", "text/html");
        res.end(
          '<p id="items"></p><script>if(sessionStorage.reloadRead) fetch("/registration",{cache:"no-store"}).then(r=>r.json()).then(v=>document.querySelector("#items").textContent=JSON.stringify(v.items))</script>',
        );
      } else if (req.url !== "/registration") res.writeHead(404).end();
      else if (++calls === 1) acceptFirst(res);
      else reply(res, 2);
    });
    server.listen(0, "127.0.0.1");
    try {
      await once(server, "listening");
      const origin =
        "http://127.0.0.1:" + (server.address() as AddressInfo).port;
      const endpoint = origin + "/registration";
      await page.goto(origin);
      const matches = (request: Request) => request.url() === endpoint;
      let chosen: Request | undefined;
      const terminals = new Map<Request, string>();
      page.on("requestfinished", (r) => {
        if (matches(r)) terminals.set(r, "finished");
      });
      page.on("requestfailed", (r) => {
        if (matches(r)) terminals.set(r, r.failure()!.errorText);
      });
      const observation = withResponseBody(
        page,
        endpoint,
        "fetch",
        async () => {
          const earlier = page.waitForRequest(matches);
          await page.evaluate(() => {
            const controller = new AbortController();
            document.addEventListener("stop-first", () => controller.abort(), {
              once: true,
            });
            void fetch("/registration", {
              signal: controller.signal,
              cache: "no-store",
            })
              .then((r) => r.text())
              .catch(() => {});
          });
          const one = await earlier;
          const peer = await firstPeer;
          const failure = first === "short" || first === "abort";
          const terminal =
            first === "pending"
              ? undefined
              : failure
                ? page.waitForEvent("requestfailed", (r) => r === one)
                : page.waitForEvent("requestfinished", (r) => r === one);
          if (first === "abort")
            await page.evaluate(() =>
              document.dispatchEvent(new Event("stop-first")),
            );
          else if (first === "short" || first === "complete") reply(peer, 1);
          if (first !== "ambiguous") await terminal;
          const after = page.waitForResponse(
            (r) => matches(r.request()) && r.request() !== one,
          );
          if (first === "abort" || first === "pending") {
            await page.evaluate(() =>
              sessionStorage.setItem("reloadRead", "1"),
            );
            await page.reload();
            await expect(page.locator("#items")).toHaveText("[]");
          } else {
            await page.evaluate(async () => {
              try {
                await (
                  await fetch("/registration", { cache: "no-store" })
                ).text();
              } catch (error) {
                if (!(error instanceof TypeError)) throw error;
              }
            });
          }
          const two = await after;
          if (first === "ambiguous") {
            await two.finished();
            reply(peer, 1);
            await terminal;
          }
          chosen = selectedNumber === 1 ? one : two.request();
          return chosen.response();
        },
      );
      if (selectedShort) {
        await expect(observation).rejects.toThrow(
          new RegExp(
            `transfer did not finish successfully: request ${selectedNumber} failed net::ERR_CONTENT_LENGTH_MISMATCH`,
          ),
        );
      } else if (first === "ambiguous") {
        await expect(observation).rejects.toThrow(
          /ambiguous body provenance.*request 2 finished.*request 1 finished.*selected 2/,
        );
      } else {
        const captured = await observation;
        expect(captured.response.request()).toBe(chosen);
        expect(captured.bytes.toString()).toBe(editions[selectedNumber - 1]);
      }
      expect(terminals.get(chosen!)).toBe(
        selectedShort ? "net::ERR_CONTENT_LENGTH_MISMATCH" : "finished",
      );
      expect(calls).toBe(2);
    } finally {
      server.closeAllConnections();
      await new Promise<void>((resolve, reject) =>
        server.close((error) => (error ? reject(error) : resolve())),
      );
    }
  });
}

test("page closure preserves its cause through session detach", async ({
  page,
}) => {
  // No producer or response body is involved in this cleanup path.
  await expect(
    withResponseBody(
      page,
      "http://127.0.0.1/registration",
      "fetch",
      async () => {
        await page.close();
        return null;
      },
    ),
  ).rejects.toThrow(/^page closed \[fetch ordering:/);
});

// Chromium can cancel a fetch locally after delivering its whole body
// (ADR-068). Only a complete JSON body survives that cancellation: a prefix,
// a body shorter than its declared length, or a complete body whose exchange
// fails instead of being cancelled still fails the transfer check.
for (const mode of ["complete", "prefix", "declared", "reset"] as const) {
  test(`a fetch ${mode === "reset" ? "reset" : "cancelled"} after ${mode === "reset" ? "complete" : mode} bytes`, async ({
    page,
  }) => {
    const body = '{"code":"origin_rejected"}';
    const sent = mode === "prefix" ? body.slice(0, 12) : body;
    const server = createServer((req, res) => {
      if (req.url === "/") {
        res.setHeader("Content-Type", "text/html");
        res.end("<p>ready</p>");
        return;
      }
      if (req.url !== "/held") {
        res.writeHead(404).end();
        return;
      }
      // The exchange never ends; the page cancels it after reading `sent`.
      res.writeHead(403, {
        "Content-Type": "application/json",
        "Cache-Control": "no-store",
        ...(mode === "declared"
          ? { "Content-Length": Buffer.byteLength(body) + 7 }
          : {}),
      });
      res.write(sent, () => {
        if (mode === "reset") setTimeout(() => res.socket?.destroy(), 50);
      });
    });
    server.listen(0, "127.0.0.1");
    try {
      await once(server, "listening");
      const origin =
        "http://127.0.0.1:" + (server.address() as AddressInfo).port;
      const endpoint = origin + "/held";
      await page.goto(origin);
      const matches = (request: Request) => request.url() === endpoint;
      const terminal = page.waitForEvent("requestfailed", matches);
      let read: Promise<string> | undefined;
      const observation = withResponseBody(page, endpoint, "fetch", () => {
        const selected = page.waitForResponse((r) => matches(r.request()));
        read = page.evaluate(
          async ([expected, reset]) => {
            const response = await fetch("/held", { cache: "no-store" });
            const reader = response.body!.getReader();
            const decoder = new TextDecoder();
            let text = "";
            try {
              while (text.length < expected || reset) {
                const chunk = await reader.read();
                if (chunk.done) break;
                text += decoder.decode(chunk.value, { stream: true });
              }
            } catch (error) {
              if (!(error instanceof TypeError)) throw error;
              return text;
            }
            await reader.cancel();
            return text;
          },
          [sent.length, mode === "reset"] as const,
        );
        return selected;
      });
      if (mode === "complete") {
        const captured = await observation;
        expect(captured.response.status()).toBe(403);
        expect(captured.bytes.toString("utf8")).toBe(body);
      } else
        await expect(observation).rejects.toThrow(
          mode === "reset"
            ? /transfer did not finish successfully: request 1 failed net::ERR_/
            : /transfer did not finish successfully: request 1 failed net::ERR_ABORTED/,
        );
      expect(await read).toBe(sent);
      const failure = (await terminal).failure()?.errorText;
      if (mode === "reset") expect(failure).not.toBe("net::ERR_ABORTED");
      else expect(failure).toBe("net::ERR_ABORTED");
    } finally {
      server.closeAllConnections();
      await new Promise<void>((resolve, reject) =>
        server.close((error) => (error ? reject(error) : resolve())),
      );
    }
  });
}
