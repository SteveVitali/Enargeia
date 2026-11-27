import { expect, test } from "@playwright/test";
import { bindReloadedRead, type NetworkRecord } from "./cdp.ts";

const endpoint = "http://localhost:1/workbench/registration";
const read = (loaderId: string, status: number): NetworkRecord => ({
  type: "Fetch",
  method: "GET",
  url: endpoint,
  loaderId,
  status,
});
const reload = (records: [string, NetworkRecord][]) =>
  new Map<string, NetworkRecord>([
    ["new", { type: "Document", method: "GET", url: "/", loaderId: "new" }],
    ...records,
  ]);

// D-REPAIR01D-2 gaps 3 and 4: the reloaded document's read is found by its own
// record's loader ID, wherever it sits in either event stream.
test("the reloaded document's read binds by its own loader ID", () => {
  expect(
    bindReloadedRead(
      reload([
        ["old-read", read("old", 403)],
        ["new-read", read("new", 200)],
      ]),
      endpoint,
      200,
      "new",
    ),
  ).toBe("new-read");
  // Order does not matter: the outgoing read arrives after the new one.
  expect(
    bindReloadedRead(
      reload([
        ["new-read", read("new", 200)],
        ["old-read", read("old", 403)],
      ]),
      endpoint,
      200,
      "new",
    ),
  ).toBe("new-read");
});

test("a read of another document, or an ambiguous one, does not bind", () => {
  const refused = /not the reloaded document's own/;
  // The outgoing document's read with the selected status.
  expect(() =>
    bindReloadedRead(
      reload([["old-read", read("old", 200)]]),
      endpoint,
      200,
      "new",
    ),
  ).toThrow(refused);
  // Two reads with the selected status cannot be told apart.
  expect(() =>
    bindReloadedRead(
      reload([
        ["old-read", read("old", 200)],
        ["new-read", read("new", 200)],
      ]),
      endpoint,
      200,
      "new",
    ),
  ).toThrow(refused);
  // The document requested during the reload must be the frame's document.
  const elsewhere = new Map<string, NetworkRecord>([
    [
      "elsewhere",
      { type: "Document", method: "GET", url: "/", loaderId: "elsewhere" },
    ],
    ["new-read", read("new", 200)],
  ]);
  expect(() => bindReloadedRead(elsewhere, endpoint, 200, "new")).toThrow(
    refused,
  );
  // Exactly one document request during the reload.
  const twice = reload([["new-read", read("new", 200)]]);
  twice.set("again", {
    type: "Document",
    method: "GET",
    url: "/",
    loaderId: "new",
  });
  expect(() => bindReloadedRead(twice, endpoint, 200, "new")).toThrow(refused);
  // No read with the selected status.
  expect(() =>
    bindReloadedRead(
      reload([["new-read", read("new", 403)]]),
      endpoint,
      200,
      "new",
    ),
  ).toThrow(refused);
});
