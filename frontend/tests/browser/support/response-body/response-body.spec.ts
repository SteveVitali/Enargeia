import { expect, test, type Request } from "@playwright/test";
import { once } from "node:events";
import { createServer, type ServerResponse } from "node:http";
import type { AddressInfo } from "node:net";
import { withPausedBody } from "./paused.ts";
import type { Capture } from "./observe.ts";
import {
  cancelledStreamBody,
  finishedStreamBody,
  streamedStrategy,
  withStreamedBody,
  type StreamRecord,
} from "./streamed.ts";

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
        const act = async () => {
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
        };
        const observation =
          kind === "fetch"
            ? withStreamedBody(page, endpoint, act, "single-json-value")
            : withPausedBody(page, endpoint, kind, act);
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
      const observation = withStreamedBody(
        page,
        endpoint,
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
        "single-json-value",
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
    withStreamedBody(page, "http://127.0.0.1/registration", async () => {
      await page.close();
      return null;
    }),
  ).rejects.toThrow(/^page closed \[fetch ordering:/);
});

// Chromium can cancel a fetch locally after delivering its whole body
// (ADR-068). Only a complete JSON body survives that cancellation: a prefix,
// a body shorter than its declared length, or a complete body whose exchange
// fails instead of being cancelled still fails the transfer check. So does a
// complete body whose caller states no single-value JSON contract (ADR-100).
const cancellationTitle = (mode: string) =>
  mode === "uncontracted"
    ? "a fetch cancelled after complete bytes without the single-value JSON contract"
    : `a fetch ${mode === "reset" ? "reset" : "cancelled"} after ${mode === "reset" ? "complete" : mode} bytes`;
for (const mode of [
  "complete",
  "prefix",
  "declared",
  "reset",
  "uncontracted",
] as const) {
  test(cancellationTitle(mode), async ({ page }) => {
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
      const observation = withStreamedBody(
        page,
        endpoint,
        () => {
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
        },
        mode === "uncontracted" ? undefined : "single-json-value",
      );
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

// D-REPAIR01D-2 gap 5: a streamed body is the bytes of every chunk, and it must
// equal the response's declared length.
test("a streamed body delivered in chunks equals its declared length", async ({
  page,
}) => {
  const parts = ['{"items":[', '"first"]}'];
  const body = parts.join("");
  const server = createServer((req, res) => {
    if (req.url === "/") {
      res.setHeader("Content-Type", "text/html");
      res.end("<p>ready</p>");
      return;
    }
    res.writeHead(200, {
      "Content-Type": "application/json",
      "Content-Length": Buffer.byteLength(body),
      "Cache-Control": "no-store",
    });
    res.write(parts[0], () => setTimeout(() => res.end(parts[1]), 50));
  });
  server.listen(0, "127.0.0.1");
  try {
    await once(server, "listening");
    const origin = "http://127.0.0.1:" + (server.address() as AddressInfo).port;
    const endpoint = origin + "/chunked";
    await page.goto(origin);
    const captured = await withStreamedBody(page, endpoint, async () => {
      const selected = page.waitForResponse((r) => r.url() === endpoint);
      await page.evaluate(async () => (await fetch("/chunked")).text());
      return selected;
    });
    expect(captured.bytes.toString("utf8")).toBe(body);
  } finally {
    server.closeAllConnections();
    await new Promise<void>((resolve, reject) =>
      server.close((error) => (error ? reject(error) : resolve())),
    );
  }
});

// The acceptance decisions as pure functions: each case flips one condition
// of an accepted neighbour, so removing that condition fails its case.
const json = { "content-type": "application/json" };
const object = Buffer.from('{"code":"origin_rejected"}');
const stream = (end: StreamRecord["end"], ...chunks: Buffer[]) => ({
  buffered: Buffer.alloc(0),
  chunks,
  end,
});
const finished = { kind: "finished", streaming: true } as const;
const cancelled = {
  kind: "failed",
  errorText: "net::ERR_ABORTED",
  canceled: true,
  streaming: true,
} as const;

test("a finished stream yields its bytes only at its declared length", () => {
  const halves = [object.subarray(0, 9), object.subarray(9)];
  const length = { ...json, "content-length": String(object.length) };
  expect(finishedStreamBody(stream(finished, ...halves), length)).toEqual(
    object,
  );
  // Close-delimited framing declares no length to compare.
  expect(finishedStreamBody(stream(finished, ...halves), json)).toEqual(object);
  // Seeded truncation: a chunk missing from the capture under a correct length.
  expect(String(finishedStreamBody(stream(finished, halves[1]!), length))).toBe(
    `Error: Captured ${halves[1]!.length} streamed bytes, but the response declares Content-Length ${object.length}.`,
  );
  // A content-coded body streams decoded bytes; its length is not comparable.
  expect(
    finishedStreamBody(stream(finished, ...halves), {
      ...length,
      "content-length": "3",
      "content-encoding": "gzip",
    }),
  ).toEqual(object);
  expect(finishedStreamBody(stream(cancelled, object), json)).toBeInstanceOf(
    Error,
  );
  expect(
    finishedStreamBody(stream({ ...finished, streaming: false }, object), json),
  ).toBeInstanceOf(Error);
});

test("a cancelled stream is accepted only under every condition", () => {
  const accept = (
    record: StreamRecord,
    headers: Record<string, string> = json,
    contract: "single-json-value" | undefined = "single-json-value",
  ) => cancelledStreamBody(record, headers, contract);
  expect(accept(stream(cancelled, object))).toEqual(object);
  // The caller's single-value JSON contract (gap 1).
  expect(
    cancelledStreamBody(stream(cancelled, object), json, undefined),
  ).toBeUndefined();
  // This stream's own loadingFailed reported canceled.
  expect(
    accept(stream({ ...cancelled, canceled: false }, object)),
  ).toBeUndefined();
  expect(
    accept(stream({ ...cancelled, errorText: "net::ERR_FAILED" }, object)),
  ).toBeUndefined();
  // DevTools saw this stream finish, not cancel (the old `cancelled.has`).
  expect(accept(stream(finished, object))).toBeUndefined();
  expect(
    accept(stream({ ...cancelled, streaming: false }, object)),
  ).toBeUndefined();
  // One JSON object or array: a scalar could be a prefix of a longer one.
  expect(accept(stream(cancelled, Buffer.from("12")))).toBeUndefined();
  expect(accept(stream(cancelled, Buffer.from("[1]")))).toEqual(
    Buffer.from("[1]"),
  );
  // A strict prefix of an object never parses.
  expect(accept(stream(cancelled, object.subarray(0, 12)))).toBeUndefined();
  // Strict UTF-8 and no content coding.
  expect(
    accept(stream(cancelled, Buffer.from([0x5b, 0x22, 0xff, 0x22, 0x5d]))),
  ).toBeUndefined();
  expect(
    accept(stream(cancelled, object), {
      ...json,
      "content-encoding": "gzip",
    }),
  ).toBeUndefined();
  expect(
    accept(stream(cancelled, object), {
      ...json,
      "content-encoding": "identity",
    }),
  ).toEqual(object);
  // A JSON media type and the declared length.
  expect(
    accept(stream(cancelled, object), { "content-type": "text/plain" }),
  ).toBeUndefined();
  expect(
    accept(stream(cancelled, object), {
      ...json,
      "content-length": String(object.length + 7),
    }),
  ).toBeUndefined();
  expect(
    accept(stream(cancelled, object), {
      "content-type": "application/problem+json",
      "content-length": String(object.length),
    }),
  ).toEqual(object);
});

// ADR-101 §1: the strategy's settle is the wiring of the two decisions above
// into the capture, so it is checked through a fake capture. Skipping either
// decision, or dropping the caller's contract, fails a case here.
test("the streamed strategy settles a capture through both decisions", () => {
  const noLog = () => undefined;
  const capture = (record: StreamRecord, headers: Record<string, string>) =>
    ({
      url: "http://localhost:1/read",
      status: 200,
      headers,
      result: Promise.resolve(Buffer.alloc(0)),
      stream: record,
    }) as Capture & { stream: StreamRecord };
  const length = { ...json, "content-length": String(object.length) };
  const halves = [object.subarray(0, 9), object.subarray(9)];
  const settle = (
    outcome: string,
    record: StreamRecord,
    headers: Record<string, string>,
    contract?: "single-json-value",
  ) =>
    streamedStrategy(contract).settle(
      outcome,
      capture(record, headers),
      Buffer.alloc(0),
      noLog,
    );
  // A finished capture is finishedStreamBody's: its bytes at their length.
  expect(settle("finished", stream(finished, ...halves), length)).toEqual(
    object,
  );
  expect(String(settle("finished", stream(finished, halves[1]!), length))).toBe(
    `Error: Captured ${halves[1]!.length} streamed bytes, but the response declares Content-Length ${object.length}.`,
  );
  expect(
    settle("finished", stream({ ...finished, streaming: false }, object), json),
  ).toBeInstanceOf(Error);
  // A cancelled capture is cancelledStreamBody's, under the caller's contract.
  const aborted = "failed net::ERR_ABORTED";
  expect(
    settle(aborted, stream(cancelled, object), json, "single-json-value"),
  ).toEqual(object);
  expect(settle(aborted, stream(cancelled, object), json)).toBeUndefined();
  expect(
    settle(
      aborted,
      stream(cancelled, object.subarray(0, 12)),
      json,
      "single-json-value",
    ),
  ).toBeUndefined();
  // A failed stream command fails a finished request and never settles a
  // cancelled one; only ERR_ABORTED may reach settle unfinished.
  const failure = Error("stream command failed");
  const strategy = streamedStrategy("single-json-value");
  const fake = capture(stream(finished, object), json);
  expect(strategy.settle("finished", fake, failure, noLog)).toBe(failure);
  expect(strategy.settle(aborted, fake, failure, noLog)).toBeUndefined();
  expect(strategy.accepts(aborted)).toBe(true);
  expect(strategy.accepts("failed net::ERR_FAILED")).toBe(false);
});
