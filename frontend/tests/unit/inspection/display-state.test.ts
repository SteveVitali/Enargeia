// Display states: each shell read status maps to one typed state with a safe
// reason and owner; a held observation turns stale only after its bound.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  STALE_AFTER_MS,
  ageText,
  observationState,
  readDisplay,
  stateLabels,
  stateText,
} from "../../../src/inspection/display-state.ts";
import { statusMessages } from "../../../src/shell/status.ts";
import type { ReadStatus } from "../../../src/workbench-client.ts";

const statuses = Object.keys(statusMessages) as ReadStatus[];

test("every read status maps to a typed state; only a current read shows records", () => {
  const kinds = new Map(statuses.map((s) => [s, readDisplay(s).kind]));
  assert.equal(kinds.get("current"), "current");
  assert.equal(kinds.get("checking"), "loading");
  assert.deepEqual(
    statuses.filter((s) => kinds.get(s) === "current"),
    ["current"],
  );
  // A refusal is never an empty frame or a completion.
  for (const s of statuses)
    assert.ok(!["empty", "completed"].includes(kinds.get(s)!), s);
});

test("refusals name their safe prerequisite owner and never the ticket that will supply it", () => {
  const blocked = statuses
    .map((s) => readDisplay(s))
    .filter((d) => d.kind === "blocked");
  assert.ok(blocked.length >= 4);
  for (const d of blocked) {
    assert.ok(d.reason.length > 0 && d.owner.length > 0);
    assert.doesNotMatch(d.owner + d.reason, /[A-Z]{3,}\d/);
  }
  assert.deepEqual(readDisplay("unavailable"), {
    kind: "blocked",
    reason: "Current authority could not be verified.",
    owner: "the current-control service",
  });
  assert.equal(readDisplay("absent").kind, "no_safe_answer");
  assert.equal(readDisplay("unknown").kind, "unknown");
  assert.equal(readDisplay("unverified").kind, "unknown");
});

test("an observation is current until its stale bound has passed, then stale with its time and base", () => {
  assert.deepEqual(observationState(1000, "b", 1000 + STALE_AFTER_MS), {
    kind: "current",
  });
  assert.deepEqual(observationState(1000, "b", 1001 + STALE_AFTER_MS), {
    kind: "stale",
    observedAt: 1000,
    base: "b",
  });
  assert.equal(observationState(0, "b", 50, 10).kind, "stale");
});

test("ages are stated in words and never rounded down to now after a second", () => {
  assert.equal(ageText(0, 999), "observed just now");
  assert.equal(ageText(0, 1000), "observed 1 s ago");
  assert.equal(ageText(0, 119_999), "observed 119 s ago");
  assert.equal(ageText(0, 180_000), "observed 3 min ago");
  assert.equal(ageText(5000, 0), "observed just now");
});

test("every state has a text label", () => {
  for (const label of Object.values(stateLabels)) assert.ok(label.length > 0);
});

test("an unknown outcome is neither a failure nor retried; a completion lists its remaining duties", () => {
  const unknown = stateText({
    kind: "outcome_unknown",
    effect: "publish v2",
    reconcile: "read the command status.",
  });
  assert.match(
    unknown,
    /outcome is unknown; it is not reported as failed and is not retried/,
  );
  assert.doesNotMatch(unknown, /\b(failed|succeeded)\.$/);
  assert.equal(
    stateText({
      kind: "completed",
      effect: "e",
      remaining: ["notify", "review"],
    }),
    "Effect: e. Remaining duties: notify; review.",
  );
  assert.equal(
    stateText({ kind: "completed", effect: "e", remaining: [] }),
    "Effect: e. Remaining duties: none recorded.",
  );
});

test("a partial state keeps an undisclosed denominator undisclosed; empty and no-safe-answer differ", () => {
  assert.equal(
    stateText({
      kind: "partial",
      shown: 3,
      denominator: null,
      omission: "o.",
      next: "n.",
    }),
    "Showing 3 of an undisclosed total. Omitted: o. Next: n.",
  );
  assert.equal(
    stateText({
      kind: "partial",
      shown: 3,
      denominator: 9,
      omission: "o.",
      next: "n.",
    }),
    "Showing 3 of 9. Omitted: o. Next: n.",
  );
  assert.notEqual(
    stateText({ kind: "empty", frame: "the frame" }),
    stateText({ kind: "no_safe_answer", reason: "the frame" }),
  );
});
