// Poll timing: the cadence by visibility and elapsed state, Retry-After parsing, the one-minute
// backoff and the producer's retry deadline.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  poll,
  pollDelay,
  type Observation,
  retryDelay,
} from "../../../src/workbench-client.ts";
import {
  flushMicrotasks,
  nextMacrotask,
  visibleDocument,
} from "../client-fakes.ts";

// The cadence (2 s visible, 10 s after a minute unchanged, 30 s hidden) is an independent copy of
// the poll's schedule, which exports no constant for it: the test states the expected values.
test("poll intervals respect elapsed state, hidden tabs and longer server delay", () => {
  assert.equal(pollDelay(false, 59999, 0), 2000);
  assert.equal(pollDelay(false, 60000, 0), 10000);
  assert.equal(pollDelay(true, 0, 0), 30000);
  assert.equal(pollDelay(true, 60001, 89000), 89000);
  assert.equal(retryDelay("120", 0), 120000);
  assert.equal(retryDelay("Thu, 01 Jan 1970 00:02:00 GMT", 30000), 90000);
  assert.equal(retryDelay("invalid", 0), 0);
});

test("poll schedules actual reads, respects Retry-After across visibility, stops on terminal", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const doc = visibleDocument();
  const observed: number[] = [];
  let reads = 0,
    terminal = false;
  const stop = poll(
    {
      standalone: async () => ({
        state: "active",
        terminal,
        retryAfter: ++reads === 1 ? 45000 : 0,
      }),
    },
    (_, at) => observed.push(at),
    (err) => {
      throw err;
    },
    doc,
  );
  try {
    await flushMicrotasks();
    doc.hidden = true;
    doc.dispatchEvent(new Event("visibilitychange"));
    t.mock.timers.tick(30000);
    await flushMicrotasks();
    assert.equal(reads, 1);
    doc.hidden = false;
    doc.dispatchEvent(new Event("visibilitychange"));
    t.mock.timers.tick(14999);
    await flushMicrotasks();
    assert.equal(reads, 1);
    t.mock.timers.tick(1);
    await flushMicrotasks();
    assert.equal(reads, 2);
    t.mock.timers.tick(2000);
    await flushMicrotasks();
    assert.equal(reads, 3);
    doc.dispatchEvent(new Event("visibilitychange"));
    await flushMicrotasks();
    assert.equal(reads, 4);
    terminal = true;
    t.mock.timers.tick(2000);
    await flushMicrotasks();
    assert.equal(reads, 5);
    assert.equal(observed.length, 5);
    doc.dispatchEvent(new Event("visibilitychange"));
    t.mock.timers.tick(90000);
    await flushMicrotasks();
    assert.equal(reads, 5);
  } finally {
    stop();
  }
});

test("a real state transition resets the one-minute backoff", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const doc = visibleDocument();
  let reads = 0,
    state = "waiting";
  const stop = poll(
    {
      standalone: async () => {
        reads++;
        return { state, terminal: false, retryAfter: 0 };
      },
    },
    () => {},
    () => {},
    doc,
  );
  try {
    await Promise.resolve();
    t.mock.timers.tick(60000);
    await Promise.resolve();
    assert.equal(reads, 2);
    state = "running";
    t.mock.timers.tick(9999);
    await Promise.resolve();
    assert.equal(reads, 2);
    t.mock.timers.tick(1);
    await Promise.resolve();
    assert.equal(reads, 3);
    t.mock.timers.tick(2000);
    await Promise.resolve();
    assert.equal(reads, 4);
  } finally {
    stop();
  }
});

test("observer mutation and reentrant visibility preserve the producer retry deadline", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const doc = visibleDocument();
  const times: number[] = [];
  const stop = poll<Observation>(
    {
      standalone: async () => {
        times.push(Date.now());
        return { state: "running", terminal: false, retryAfter: 67000 };
      },
    },
    (value) => {
      value.terminal = true;
      value.retryAfter = 0;
      doc.dispatchEvent(new Event("visibilitychange"));
    },
    (error) => assert.fail(String(error)),
    doc,
  );
  try {
    await nextMacrotask();
    t.mock.timers.tick(66999);
    await nextMacrotask();
    assert.deepEqual(times, [1]);
    t.mock.timers.tick(1);
    await nextMacrotask();
    assert.deepEqual(times, [1, 67001]);
  } finally {
    stop();
  }
});
