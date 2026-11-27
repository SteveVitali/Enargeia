import { expect, test } from "@playwright/test";
import { DocumentVisibility, PendingReads } from "./registration.ts";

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
