// The read scope's authority: one current policy epoch, reset and session loss, and reads retired
// by a reset or a visibility refresh.
import assert from "node:assert/strict";
import { test } from "node:test";
import { capabilityRead } from "../../../src/wire.generated.ts";
import { statusMessages } from "../../../src/shell/status.ts";
import {
  ReadError,
  refusalStatus,
  WorkbenchClient,
} from "../../../src/workbench-client.ts";
import {
  REGISTRATION_PATH,
  emptyCapabilityPage,
  flushMacrotasks,
  jsonResponse,
  racingRegistrationPoll,
  staleTokenRefusal,
} from "../client-fakes.ts";

test("a new current epoch discards earlier observations and in-flight reads", async () => {
  const binding = { stage: "O208", version: "fixture-version" };
  let epoch = "first",
    hold = false;
  let registrationSignal: AbortSignal | undefined;
  let pendingSignal: AbortSignal | undefined;
  let finish!: (value: Response) => void;
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async (url, init) => {
      assert.ok(init?.signal);
      if (url === REGISTRATION_PATH) {
        registrationSignal = init.signal;
        return jsonResponse({ ...binding, policy_epoch: epoch, items: [] });
      }
      if (hold) {
        pendingSignal = init.signal;
        return new Promise<Response>((resolve) => {
          finish = resolve;
        });
      }
      return jsonResponse(emptyCapabilityPage);
    },
    binding,
  );
  await client.registration();
  assert.equal(registrationSignal?.aborted, false);
  await client.capabilities();
  assert.equal(client.observation(capabilityRead.operation)?.status, 200);
  hold = true;
  const pending = client.capabilities({ cursor: "pending" });
  const refused = assert.rejects(pending, ReadError);
  epoch = "second";
  assert.equal((await client.registration()).policy_epoch, epoch);
  assert.equal(registrationSignal?.aborted, false);
  assert.equal(pendingSignal?.aborted, true);
  finish(jsonResponse(emptyCapabilityPage));
  await refused;
  assert.equal(client.observation(capabilityRead.operation), undefined);
  assert.equal(client.observation("registration")?.status, 200);
});

test("a retired read cannot detach a new pending registration or change its failure", async () => {
  const first = { stage: "O208", version: "one" };
  const second = { ...first, version: "two" };
  const releases: ((response: Response) => void)[] = [];
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    () => new Promise((resolve) => releases.push(resolve)),
    first,
  );
  const retired = assert.rejects(client.registration(), ReadError);
  client.reset("scope", "csrf", second);
  const fresh = client.registration();
  releases[0]!(jsonResponse({ ...first, policy_epoch: "e", items: [] }));
  await retired;
  const outcomes = Promise.allSettled([fresh, client.registration()]);
  releases[1]!(jsonResponse({ ...first, policy_epoch: "e", items: [] }));
  assert.deepEqual(
    (await outcomes).map((r) => r.status === "rejected" && r.reason.status),
    [502, 502],
  );
  assert.equal(releases.length, 2);
});

test("an outgoing transport cannot reclaim the shared promise after a synchronous reset", async () => {
  const binding = { stage: "O208", version: "catalog" };
  const page = { ...binding, policy_epoch: "current", items: [] };
  let calls = 0;
  let next: ReturnType<WorkbenchClient["registration"]> | undefined;
  let finish!: (response: Response) => void;
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async () => {
      if (++calls === 1) {
        client.reset("scope", "csrf", binding);
        next = client.registration();
        return jsonResponse({ ...page, policy_epoch: "previous" });
      }
      return new Promise<Response>((resolve) => {
        finish = resolve;
      });
    },
    binding,
  );
  const outgoing = assert.rejects(client.registration(), ReadError);
  assert.ok(next);
  assert.equal(client.registration(), next);
  finish(jsonResponse(page));
  await outgoing;
  assert.deepEqual(await next, page);
  assert.equal(calls, 2);
  client.dispose();
});

test("capability and registration reads share one current opaque epoch", async () => {
  const binding = { stage: "O208", version: "bound" };
  const oldEpoch = "z",
    newEpoch = "a";
  for (const [oldSurface, newSurface] of [
    ["capability", "capability"],
    ["registration", "capability"],
    ["capability", "registration"],
  ]) {
    for (const freshFirst of [false, true]) {
      const replies: ((r: Response) => void)[] = [];
      const c = new WorkbenchClient(
        "scope",
        "csrf",
        () => new Promise<Response>((resolve) => replies.push(resolve)),
        binding,
      );
      const reg = (epoch: string) =>
        jsonResponse({ ...binding, policy_epoch: epoch, items: [] });
      const cap = (epoch: string) =>
        jsonResponse({ ...emptyCapabilityPage, policy_epoch: epoch });
      const seed = c.registration();
      replies.shift()!(reg(oldEpoch));
      await seed;
      const old =
        oldSurface === "registration"
          ? c.registration()
          : c.capabilities({ cursor: "previous" });
      const oldResult = Promise.allSettled([old]);
      const latest = () =>
        newSurface === "registration"
          ? c.registration()
          : c.capabilities({ cursor: "latest" });
      const fresh = latest();
      const coalesced = latest();
      assert.equal(replies.length, 2);
      const [finishOld, finishFresh] = replies;
      if (!freshFirst) {
        finishOld!(
          oldSurface === "registration" ? reg(oldEpoch) : cap(oldEpoch),
        );
        assert.equal((await oldResult)[0].status, "fulfilled");
      }
      finishFresh!(
        newSurface === "registration" ? reg(newEpoch) : cap(newEpoch),
      );
      assert.deepEqual(
        (await Promise.all([fresh, coalesced])).map(
          (page) => page.policy_epoch,
        ),
        [newEpoch, newEpoch],
      );
      if (freshFirst) {
        finishOld!(
          oldSurface === "registration" ? reg(oldEpoch) : cap(oldEpoch),
        );
        assert.equal((await oldResult)[0].status, "rejected");
      }
      const registrationWon = newSurface === "registration";
      assert.equal(
        c.observation(
          registrationWon ? capabilityRead.operation : "registration",
        ),
        undefined,
      );
      assert.equal(
        c.observation(
          registrationWon ? "registration" : capabilityRead.operation,
        )?.status,
        200,
      );
      c.close();
    }
  }
});

test("a retired read's 401 ends the session once before its replacement refusal", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const binding = { stage: "O208", version: "pinned" };
  const race = racingRegistrationPoll(binding);
  try {
    assert.equal(race.replies.length, 1);
    race.replies[0]!(new Response(null, { status: 401 }));
    race.doc.dispatchEvent(new Event("visibilitychange"));
    assert.equal(race.replies.length, 2);
    await flushMacrotasks();
    assert.equal(race.notices(), 1);
    assert.deepEqual(race.seen, [401]);
    // The replacement's stale-token refusal cannot replace the 401.
    race.replies[1]!(staleTokenRefusal());
    await flushMacrotasks();
    t.mock.timers.tick(60000);
    await flushMacrotasks();
    assert.deepEqual(race.seen, [401]);
    assert.equal(race.notices(), 1);
    await assert.rejects(
      race.client.registration(),
      (e: unknown) => e instanceof ReadError && e.status === 401,
    );
    assert.equal(race.replies.length, 2);
  } finally {
    race.stop();
    race.client.close();
  }
});

test("a read aborted before its 401 headers ends in the safe reload outcome", async (t) => {
  // D-REPAIR01D-F039: the server ended the session (flushed it, rotated CSRF)
  // but the visibility refresh aborted the read before its headers, so the
  // 401 is never seen. The replacement's stale-token 403 is the outcome:
  // "reload this page" (ADR-104 §6), reads stop and nothing is shown.
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const binding = { stage: "O208", version: "pinned" };
  const race = racingRegistrationPoll(binding);
  try {
    assert.equal(race.replies.length, 1);
    race.doc.dispatchEvent(new Event("visibilitychange"));
    assert.equal(race.replies.length, 2, "the replacement read started");
    race.replies[1]!(staleTokenRefusal());
    await flushMacrotasks();
    assert.deepEqual(race.seen, [403]);
    // The 403 the shell receives is the session check: "Reload this page".
    assert.equal(race.errors.length, 1);
    assert.equal(refusalStatus(race.errors[0]), "sessionCheck");
    assert.match(statusMessages.sessionCheck, /^Reload this page/);
    let failure: unknown;
    await race.client.registration().catch((e: unknown) => (failure = e));
    assert.ok(failure instanceof ReadError);
    assert.equal(refusalStatus(failure), "signedOut");
    t.mock.timers.tick(60000);
    await flushMacrotasks();
    assert.equal(race.replies.length, 2, "no further read after the refusal");
  } finally {
    race.stop();
    race.client.close();
  }
});

test("a retired read's 403 or 200 is still discarded for its replacement", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const binding = { stage: "O208", version: "pinned" };
  for (const retired of [
    staleTokenRefusal,
    () => jsonResponse({ ...binding, items: [], policy_epoch: "before" }),
  ]) {
    const race = racingRegistrationPoll(binding);
    try {
      race.replies[0]!(retired());
      race.doc.dispatchEvent(new Event("visibilitychange"));
      assert.equal(race.replies.length, 2);
      race.replies[1]!(
        jsonResponse({ ...binding, items: [], policy_epoch: "visible" }),
      );
      await flushMacrotasks();
      assert.deepEqual(race.seen, ["visible"]);
      assert.equal(race.notices(), 0);
    } finally {
      race.stop();
      race.client.close();
    }
  }
});

test("a visibility-retired 401 handled after a reset cannot close the new session", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout", "Date"], now: 1 });
  const binding = { stage: "O208", version: "pinned" };
  const race = racingRegistrationPoll(binding);
  try {
    race.replies[0]!(new Response(null, { status: 401 }));
    race.doc.dispatchEvent(new Event("visibilitychange"));
    assert.equal(race.replies.length, 2);
    race.client.reset("next", "new");
    await flushMacrotasks();
    assert.equal(race.notices(), 1);
    const current = race.client.registration();
    assert.equal(race.replies.length, 3);
    race.replies[2]!(
      jsonResponse({ ...binding, items: [], policy_epoch: "next" }),
    );
    assert.equal((await current).policy_epoch, "next");
    assert.equal(race.notices(), 1);
  } finally {
    race.stop();
    race.client.close();
  }
});

test("a read retired by a reset cannot end the new session with its 401", async () => {
  const replies: ((r: Response) => void)[] = [];
  const binding = { stage: "O208", version: "pinned" };
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    () => new Promise<Response>((resolve) => replies.push(resolve)),
    binding,
  );
  let notices = 0;
  client.onAuthorityChange(() => notices++);
  const old = assert.rejects(client.registration());
  replies[0]!(new Response(null, { status: 401 }));
  client.reset("next", "new");
  await old;
  assert.equal(notices, 1);
  const current = client.registration();
  assert.equal(replies.length, 2);
  replies[1]!(jsonResponse({ ...binding, items: [], policy_epoch: "next" }));
  assert.equal((await current).policy_epoch, "next");
  assert.equal(notices, 1);
  client.close();
});

test("a capability epoch transition invalidates dependent views and allows the next registration", async () => {
  let epoch = "a";
  const binding = { stage: "O208", version: "fixed" };
  let delayed: ((value: Response) => void) | undefined;
  const client = new WorkbenchClient(
    "scope",
    "csrf",
    async (path) => {
      if (String(path).includes("capabilities"))
        return jsonResponse({ ...emptyCapabilityPage, policy_epoch: epoch });
      if (!delayed && epoch === "waiting")
        return new Promise<Response>((resolve) => {
          delayed = resolve;
        });
      return jsonResponse({ ...binding, policy_epoch: epoch, items: [] });
    },
    binding,
  );
  await client.registration();
  let changes = 0;
  const unbind = client.onAuthorityChange(() => changes++);
  epoch = "waiting";
  const retired = assert.rejects(
    client.registration(),
    (e: unknown) => e instanceof ReadError && e.status === 409,
  );
  epoch = "b";
  await client.capabilities();
  delayed!(jsonResponse({ ...binding, items: [], policy_epoch: "a" }));
  await retired;
  assert.equal(changes, 1);
  assert.equal((await client.registration()).policy_epoch, "b");
  unbind();
  epoch = "c";
  await client.capabilities();
  assert.equal(changes, 1);
});

test("an authority subscriber can close the session before a replacement page is published", async () => {
  let epoch = "initial";
  const client = new WorkbenchClient("scope", "csrf", async () =>
    jsonResponse({ ...emptyCapabilityPage, policy_epoch: epoch }),
  );
  await client.capabilities();
  const unsubscribe = client.onAuthorityChange(() => {
    unsubscribe();
    client.close();
  });
  epoch = "changed";
  await assert.rejects(
    client.capabilities(),
    (error: unknown) => error instanceof ReadError && error.status === 401,
  );
  assert.equal(client.observation(capabilityRead.operation), undefined);
});

test("missing bootstrap binding retires prior observations once and permits a new capability read", async () => {
  const client = new WorkbenchClient("scope", "csrf", async () =>
    jsonResponse(emptyCapabilityPage),
  );
  await client.capabilities();
  let notices = 0;
  client.onAuthorityChange(() => {
    notices++;
  });
  await assert.rejects(client.registration(), ReadError);
  await assert.rejects(client.registration(), ReadError);
  assert.equal(notices, 1);
  assert.equal(client.observation(capabilityRead.operation), undefined);
  assert.deepEqual(await client.capabilities(), emptyCapabilityPage);
});

test("a subscriber reset supersedes even a typed diagnostic from invalid registration", async () => {
  const binding = { stage: "O208", version: "fixture" };
  const conflict = {
    type: "urn:enargeia:engine:error",
    status: 409,
    code: "conflict",
    detail: "Old read",
    request_id: "old",
    operation_id: null,
    retryable: false,
    next_operation_ids: [],
    field_errors: [],
  };
  let replacement = false;
  const client = new WorkbenchClient(
    "original",
    "csrf",
    async (path) =>
      path !== REGISTRATION_PATH
        ? jsonResponse(emptyCapabilityPage)
        : replacement
          ? jsonResponse({ ...binding, items: [], policy_epoch: "new" })
          : new Response(JSON.stringify(conflict), {
              status: 409,
              headers: { "Content-Type": capabilityRead.problem },
            }),
    binding,
  );
  await client.capabilities();
  const unbind = client.onAuthorityChange(() => {
    unbind();
    replacement = true;
    client.reset("replacement", "new", binding);
  });
  await assert.rejects(
    client.registration(),
    (error: unknown) =>
      error instanceof ReadError &&
      error.status === 401 &&
      error.problem === undefined,
  );
  assert.equal((await client.registration()).policy_epoch, "new");
});
