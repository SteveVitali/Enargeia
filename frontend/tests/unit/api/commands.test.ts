// The command adapter: a lost or aborted submission is outcome_unknown (never
// failure or cancellation), only an exact valid authoritative absence permits
// resending, the resend is byte-identical, and no key is generated twice.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  CommandClient,
  retryPermitted,
  type PreparedCommand,
} from "../../../src/workbench-client.ts";
import type {
  CommandContext,
  CommandPrecondition,
  LookupResult,
  Operation,
} from "../../../src/wire.generated.ts";

const target = {
  operation_id: "e201_authoring_create",
  path_parameters: [],
  realm: "synthetic",
  tenant_id: "t",
  purpose: "p",
} as const;
const precondition: CommandPrecondition = {
  target: { ...target, path_parameters: [] },
  principal_id: "principal",
  admission_etag: '"admit-1"',
  target_etag: null,
  target_exists: false,
  policy_epoch: "3",
  control_generation: 3,
  capability_schema_digest: "a".repeat(64),
  issued_at: "2026-01-01T00:00:00Z",
  expires_at: "2026-01-01T00:05:00Z",
  required_permission: "engine.artifact.author",
  owner_head_refs: [],
  rule: "collection_admission",
  current_checks_still_required: true,
};
const context: CommandContext = {
  reason: "r",
  guard: {
    expected_policy_epoch: "3",
    expected_control_generation: 3,
    scope: {
      tenant_id: "t",
      realm: "synthetic",
      purpose: "p",
      source_refs: [],
      module_refs: [],
    },
    budget_root_id: "root",
    authority_refs: [],
  },
  evidence_refs: [],
};
const ref = {
  schema_uri: "u",
  kind: "k",
  id: "i",
  version: "1",
  digest: "b".repeat(64),
};
const operation: Operation = {
  operation_id: "op_1",
  command_id: "cmd_1",
  target_ref: ref,
  job_id: null,
  state: "succeeded",
  producer_state: "succeeded",
  progress: { completed: 1, total: 1, unit: "u", basis_ref: null },
  budget_root_id: "root",
  result_refs: [ref],
  failure: null,
  next_actions: [],
  status_url: "/v1/engine/operations/op_1",
  audit_ref: ref,
  etag: '"op_1-1"',
};

type Sent = { url: string; init: RequestInit };
function client(answers: (Response | Error)[], signedOut = () => {}) {
  const sent: Sent[] = [];
  const fetcher = (async (url: string, init: RequestInit) => {
    sent.push({ url, init });
    const next = answers.shift() ?? new Error("no answer");
    if (next instanceof Error) throw next;
    return next;
  }) as typeof fetch;
  let stopped = false;
  let session = 1;
  const authority = new EventTarget();
  const change = () => authority.dispatchEvent(new Event("change"));
  const commands = new CommandClient({
    fetcher,
    token: () => "csrf",
    stopped: () => stopped,
    signedOut: () => {
      stopped = true;
      session++;
      signedOut();
      change();
    },
    session: () => session,
    onAuthorityChange: (listener) => {
      authority.addEventListener("change", listener);
      return () => authority.removeEventListener("change", listener);
    },
  });
  return {
    commands,
    sent,
    stop: () => (stopped = true),
    /** A transient read failure or epoch change: same session. */
    authorityChanged: change,
    /** A session change (sign-out, another principal, a lost scope). */
    sessionChanged: () => {
      session++;
      change();
    },
  };
}
const json = (value: unknown, status = 200, type = "application/json") =>
  new Response(JSON.stringify(value), {
    status,
    headers: { "Content-Type": type },
  });
const problem = (status: number, code: string) =>
  json(
    {
      type: "urn:enargeia:engine:error",
      status,
      code,
      detail: "d",
      request_id: "r",
      operation_id: "e201_authoring_create",
      retryable: false,
      next_operation_ids: [],
      field_errors: [],
    },
    status,
    "application/problem+json",
  );

async function prepared(c: CommandClient): Promise<PreparedCommand> {
  return c.prepare(
    "e201_authoring_create",
    "/v1/engine/authoring-artifacts",
    precondition,
    context,
    {
      kind: "KnowledgeDefinition",
      body: {},
    },
  );
}
function absent(command: PreparedCommand, validFor = 60_000): LookupResult {
  return {
    state: "authoritative_absent",
    identity: {
      principal_id: command.principal_id,
      target: command.target,
      idempotency_key: command.idempotency_key,
      request_fingerprint: command.fingerprint,
    },
    checked_at: new Date().toISOString(),
    safe_to_retry_same_key: true,
    reason_code: "COMPLETE_RETAINED_NAMESPACE_ABSENT",
    absence: {
      ledger_scope_id: "t:synthetic",
      linearizable_read_revision: 1,
      retention_covers_since: new Date().toISOString(),
      owner_effect_reconciliation: "no_admitted_command_or_unsettled_effect",
      valid_until: new Date(Date.now() + validFor).toISOString(),
    },
  };
}

test("an admitted command returns its durable receipt with the fixed key and If-Match", async () => {
  const { commands, sent } = client([json(operation, 202)]);
  const command = await prepared(commands);
  const outcome = await commands.submit(command);
  assert.deepEqual(outcome, { kind: "admitted", operation });
  const headers = sent[0]!.init.headers as Record<string, string>;
  assert.equal(headers["Idempotency-Key"], command.idempotency_key);
  assert.equal(headers["If-Match"], '"admit-1"');
  assert.equal(headers["X-CSRF-Token"], "csrf");
  assert.equal(sent[0]!.init.body, command.body_text);
  assert.equal(sent[0]!.init.redirect, "error");
});

test("a lost, aborted, unreadable or server-failed submission is outcome_unknown", async () => {
  for (const answer of [
    new TypeError("network"),
    new DOMException("aborted", "AbortError"),
    new Response("{", {
      status: 202,
      headers: { "Content-Type": "application/json" },
    }),
    new Response("gateway", {
      status: 502,
      headers: { "Content-Type": "text/plain" },
    }),
    problem(503, "outcome_unknown"),
  ]) {
    const { commands, sent } = client([answer]);
    const command = await prepared(commands);
    const outcome = await commands.submit(command);
    assert.equal(outcome.kind, "outcome_unknown");
    assert.equal(sent.length, 1, "no automatic resend");
    assert.equal("command" in outcome && outcome.command, command);
  }
});

test("typed refusals and pre-handler transport refusals are not outcome_unknown", async () => {
  for (const [answer, kind] of [
    [problem(412, "stale_version"), "refused"],
    [problem(409, "conflict"), "refused"],
    [problem(503, "dependency_unavailable"), "refused"],
    [json({ code: "csrf_rejected" }, 403), "transport"],
  ] as const) {
    const { commands } = client([answer]);
    assert.equal((await commands.submit(await prepared(commands))).kind, kind);
  }
});

test("only an exact, still-valid authoritative absence permits the byte-identical resend", async () => {
  const { commands, sent } = client([
    new TypeError("lost"),
    json(operation, 202),
  ]);
  const command = await prepared(commands);
  assert.equal((await commands.submit(command)).kind, "outcome_unknown");
  const unknown = {
    ...absent(command),
    state: "unknown",
  } as unknown as LookupResult;
  const expired = absent(command, -1);
  const other = absent({ ...command, fingerprint: "c".repeat(64) });
  for (const result of [unknown, expired, other]) {
    assert.equal(retryPermitted(command, result), false);
    const refused = await commands.retry(command, result);
    assert.equal(refused.kind, "transport");
  }
  assert.equal(sent.length, 1, "a refused retry sends nothing");
  const retried = await commands.retry(command, absent(command));
  assert.equal(retried.kind, "admitted");
  assert.equal(sent.length, 2);
  assert.deepEqual(sent[1]!.init.headers, sent[0]!.init.headers);
  assert.equal(sent[1]!.init.body, sent[0]!.init.body);
});

test("each prepared command has its own key; preparing never reuses or regenerates one silently", async () => {
  const { commands } = client([]);
  const a = await prepared(commands);
  const b = await prepared(commands);
  assert.notEqual(a.idempotency_key, b.idempotency_key);
  assert.ok(Object.isFrozen(a));
});

test("a lookup names exactly the original command and a 401 ends the session", async () => {
  let ended = 0;
  const { commands, sent } = client(
    [problem(401, "unauthenticated")],
    () => ended++,
  );
  const command = await prepared(commands);
  const outcome = await commands.lookup(command);
  assert.equal(outcome.kind, "refused");
  assert.deepEqual(JSON.parse(String(sent[0]!.init.body)), {
    target: command.target,
    idempotency_key: command.idempotency_key,
    request_fingerprint: command.fingerprint,
  });
  assert.equal(ended, 1);
  assert.equal(
    (await commands.lookup(command)).kind,
    "transport",
    "stopped: no request",
  );
  assert.equal(sent.length, 1);
});

test("a malformed success body is never accepted as a receipt", async () => {
  const { commands } = client([json({ ...operation, extra: 1 }, 202)]);
  const outcome = await commands.submit(await prepared(commands));
  assert.equal(outcome.kind, "outcome_unknown");
});

test("a non-Problem 5xx answer after sending is outcome_unknown, whatever its body", async () => {
  for (const answer of [
    json({ code: "internal" }, 500),
    json({}, 504),
    json(operation, 503),
  ]) {
    const { commands } = client([answer]);
    const outcome = await commands.submit(await prepared(commands));
    assert.equal(outcome.kind, "outcome_unknown", String(answer.status));
  }
});

test("an absence read for another principal never licenses the resend", async () => {
  const { commands } = client([]);
  const command = await prepared(commands);
  const result = absent(command);
  const other = {
    ...result,
    identity: { ...result.identity, principal_id: "another-principal" },
  } as LookupResult;
  assert.equal(retryPermitted(command, result), true);
  assert.equal(retryPermitted(command, other), false);
});

test("the pending command keeps its identity through a transient authority change and is discarded at a session change", async () => {
  const answers: (Response | Error)[] = [new TypeError("lost")];
  const { commands, sent, authorityChanged, sessionChanged } = client(answers);
  const command = await prepared(commands);
  answers.push(json(absent(command)));
  let notified = 0;
  commands.subscribe(() => notified++);
  await commands.send(command);
  assert.deepEqual(commands.pending(), { step: "unknown", command });
  await commands.lookUpPending();
  const looked = commands.pending();
  assert.ok(looked?.step === "unknown" && looked.lookup !== undefined);
  assert.equal(retryPermitted(command, looked.lookup), true);
  // A failed registration read (same session): the identity stays, the
  // answer read under the earlier authority is no longer shown.
  authorityChanged();
  assert.deepEqual(commands.pending(), { step: "unknown", command });
  assert.equal(commands.pending()!.step, "unknown");
  assert.ok(notified >= 3);
  // Sign-out or another principal: nothing of it is shown or looked up.
  sessionChanged();
  assert.equal(commands.pending(), undefined);
  await commands.lookUpPending();
  assert.equal(sent.length, 2, "no lookup after the session changed");
});

test("a lookup answered after an authority change is not recorded", async () => {
  const answers: (Response | Error)[] = [new TypeError("lost")];
  const { commands, authorityChanged } = client(answers);
  const command = await prepared(commands);
  await commands.send(command);
  answers.push(json({ ...absent(command) }));
  const looking = commands.lookUpPending();
  authorityChanged();
  await looking;
  assert.deepEqual(commands.pending(), { step: "unknown", command });
});

test("one pending send at a time: a second send while sending sends nothing", async () => {
  const { commands, sent } = client([json(operation, 202)]);
  const command = await prepared(commands);
  const first = commands.send(command);
  const second = commands.send(command);
  await Promise.all([first, second]);
  assert.equal(sent.length, 1);
  assert.deepEqual(commands.pending(), { step: "admitted", operation });
});
