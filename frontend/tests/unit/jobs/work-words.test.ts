// Each work column states only its own evidence: an unknown time, wait or cash
// is unknown on its own and is never zero or another column's value.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  activeTime,
  age,
  cash,
  closeControl,
  elapsed,
  nextReadout,
  owner,
  waiting,
} from "../../../src/jobs/work-words.ts";
import { workInspection } from "../work-fixtures.ts";

const changed = (change: (i: ReturnType<typeof workInspection>) => void) => {
  const item = workInspection();
  change(item);
  return item;
};

test("an elapsed time keeps its two largest units", () => {
  assert.deepEqual([0, 59, 61, 3600, 90061].map(elapsed), [
    "0 s",
    "59 s",
    "1 min 1 s",
    "1 h 0 min",
    "1 d 1 h",
  ]);
});

test("the age runs from the original detection to the server's own check", () => {
  assert.equal(age(workInspection()), "1 d 2 h since 2026-11-12T12:01:00Z");
});

test("an unowned item says why, and a missing readout is none", () => {
  assert.equal(owner(workInspection()), "unowned: unassigned");
  assert.equal(owner(changed((i) => (i.work.owner_id = "p"))), "p");
  assert.equal(nextReadout(workInspection()), "2026-11-12T13:00:00Z");
  assert.equal(
    nextReadout(changed((i) => (i.work.next_readout_at = null))),
    "none scheduled",
  );
});

test("unknown active time is counted apart from the recorded time", () => {
  assert.equal(activeTime(workInspection()), "20 s in 1 of 1 entries");
  const mixed = changed((i) => {
    i.work_entries.push({
      ...i.work_entries[0]!,
      active_seconds: null,
      missing_reason: "not timed",
    });
  });
  assert.equal(
    activeTime(mixed),
    "20 s in 1 of 2 entries; unknown in 1 (not timed)",
  );
  const zero = changed((i) => (i.work_entries[0]!.active_seconds = 0));
  assert.equal(activeTime(zero), "0 s in 1 of 1 entries");
  const none = changed((i) => (i.work_entries = []));
  assert.equal(activeTime(none), "unknown: no activity is recorded");
});

test("a wait without evidence is unknown and an open one has no length", () => {
  assert.equal(
    waiting(workInspection()),
    "18 min 0 s in ended waits; outcome open",
  );
  const open = changed((i) => (i.wait_outcome.wait_intervals[0]!.end = null));
  assert.equal(
    waiting(open),
    "no ended wait; 1 still open, its length unknown; outcome open",
  );
  const unknown = changed((i) => {
    i.wait_outcome.wait_intervals = [];
    i.wait_outcome.outcome = "unknown";
  });
  assert.equal(waiting(unknown), "unknown: no wait is recorded");
});

test("cash is per status, direction and currency, and unlinked cash is unavailable", () => {
  const item = changed((i) => {
    const [entry] = i.cash_entries;
    i.cash_entries.push(
      { ...entry!, amount_minor: 66 },
      { ...entry!, currency: "CAD" },
      { ...entry!, status: "estimated" },
      { ...entry!, amount_minor: null },
    );
  });
  assert.equal(
    cash(item, []),
    "paid outflow USD 1300 minor units; paid outflow CAD 1234 minor units; " +
      "estimated outflow USD 1234 minor units; unknown amount in 1",
  );
  const none = changed((i) => (i.cash_entries = []));
  assert.equal(
    cash(none, ["cash_entries_unlinked"]),
    "unavailable: no cash entry can be linked to this work",
  );
  assert.equal(cash(none, []), "no cash entry recorded");
});

test("the close control says what is owed and never closes the effect", () => {
  assert.equal(
    closeControl(workInspection()),
    "closing is not allowed (1 unresolved required effects); it never closes the original effect",
  );
  assert.match(
    closeControl(changed((i) => (i.close_allowed = true))),
    /^closing is allowed; it never closes/,
  );
  assert.match(
    closeControl(changed((i) => (i.unresolved_required_effects = []))),
    /^closing is not allowed \(no required effect is unresolved; its origin, a child/,
  );
});
