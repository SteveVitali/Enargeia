// The command panels render what the server returned and nothing more: a
// requested pause or cancel stays a request, no job is invented, each lookup
// state has its own words, observed values are inert text, and without a
// connected command service each panel is a typed blocked state.
import assert from "node:assert/strict";
import { test } from "node:test";
import type { FunctionComponent, ReactNode } from "react";
import type { LookupResult, Operation } from "../../../src/wire.generated.ts";
import { CommandClient } from "../../../src/workbench-client.ts";
import { components } from "../render-components.ts";

const c = await components();
function html<P extends object>(type: (props: P) => ReactNode, props: P) {
  return c.renderToStaticMarkup(
    c.createElement(type as FunctionComponent<P>, props),
  );
}
const IMG = '<img src=x onerror="alert(1)">';
const ref = {
  schema_uri: "u",
  kind: "AuditReceipt",
  id: IMG,
  version: "1",
  digest: "b".repeat(64),
};
const operation = (state: Operation["state"]): Operation => ({
  operation_id: "op_1",
  command_id: "cmd_1",
  target_ref: null,
  job_id: null,
  state,
  producer_state: state === "paused" ? "suspended" : state,
  progress: {
    completed: 0,
    total: null,
    unit: "fixture command",
    basis_ref: null,
  },
  budget_root_id: "root",
  result_refs: [],
  failure: null,
  next_actions: [],
  status_url: "/v1/engine/operations/op_1",
  audit_ref: ref,
  etag: '"op_1-1"',
});
const unused = new CommandClient({
  fetcher: () => Promise.reject(new Error("no request expected")),
  token: () => "",
  stopped: () => true,
  signedOut: () => undefined,
  session: () => 0,
  onAuthorityChange: () => () => undefined,
});

test("a requested pause or cancel is shown as a request, beside the producer state", () => {
  const paused = html(c.ReceiptPanel, {
    operation: operation("pause_requested"),
  });
  assert.match(paused, /Pause is requested; the owner has not yet reported/);
  const cancel = html(c.ReceiptPanel, {
    operation: operation("cancel_requested"),
  });
  assert.match(cancel, /Committed effects stay committed/);
  const mapped = html(c.ReceiptPanel, { operation: operation("paused") });
  assert.match(mapped, /<dd>paused<\/dd>.*<dd>suspended<\/dd>/);
  assert.doesNotMatch(mapped, /requested/);
  assert.match(mapped, /<dt>Job<\/dt><dd>No job<\/dd>/);
  assert.doesNotMatch(mapped, /job service/);
  assert.match(mapped, /the total is not disclosed/);
  assert.ok(!mapped.includes("<img") && mapped.includes("&lt;img"));
});

test("each lookup state has its own words and only absence mentions a resend", () => {
  const identity = {
    principal_id: "p",
    target: {
      operation_id: "o",
      path_parameters: [],
      realm: "synthetic" as const,
      tenant_id: "t",
      purpose: "p",
    },
    idempotency_key: "k",
    request_fingerprint: "a".repeat(64),
  };
  const base = {
    identity,
    checked_at: "2026-01-01T00:00:00Z",
    reason_code: "R",
  };
  const results: LookupResult[] = [
    {
      ...base,
      state: "unknown",
      safe_to_retry_same_key: false,
      next_action: "wait_and_repeat_lookup",
    },
    {
      ...base,
      state: "expired",
      safe_to_retry_same_key: false,
      next_action: "owner_reconciliation_required",
    },
    {
      ...base,
      state: "denied",
      safe_to_retry_same_key: false,
      next_action: "obtain_current_authority",
    },
    {
      ...base,
      state: "conflict",
      safe_to_retry_same_key: false,
      next_action: "resolve_key_conflict",
    },
    {
      ...base,
      state: "found",
      safe_to_retry_same_key: false,
      operation: operation("succeeded"),
      result_visibility: "restricted",
    },
  ];
  const texts = results.map((result) => html(c.LookupResultView, { result }));
  assert.equal(new Set(texts).size, texts.length);
  for (const text of texts) assert.doesNotMatch(text, /may be resent/);
  assert.match(texts[1]!, /not a retry license/);
  assert.match(texts[4]!, /Result visibility: restricted/);
});

test("without a connected command service both panels are blocked and send nothing", () => {
  for (const panel of [c.AuthoringPanel, c.RecoveryPanel]) {
    const out = html(panel, {
      client: unused,
      scope: { tenant: "t", realm: "" },
    });
    assert.match(out, /data-state="blocked"/);
    assert.match(out, /the command service is not connected/);
    assert.doesNotMatch(out, /<button/);
  }
});

test("the authoring panel offers exactly the closed kinds and no submit before a precondition", () => {
  const out = html(c.AuthoringPanel, {
    client: unused,
    scope: { tenant: "t", realm: "synthetic" },
  });
  assert.match(out, /<option selected="">KnowledgeDefinition<\/option>/);
  assert.match(out, /<option>MilestoneProtocolV1<\/option>/);
  assert.doesNotMatch(out, /Submit this command/);
  assert.match(out, /Read the command precondition/);
});

test("the lookup identity shows every field a lookup names, as inert text", () => {
  const command = {
    operation_id: "e201_authoring_create",
    path: "/v1/engine/authoring-artifacts",
    target: {
      operation_id: "e201_authoring_create",
      path_parameters: [{ name: "id", value: IMG }],
      realm: "synthetic" as const,
      tenant_id: "tenant-1",
      purpose: "fixture purpose",
    },
    principal_id: "principal-1",
    idempotency_key: "key-1",
    if_match: '"admit-1"',
    body_text: '{"context":{},"input":{"body":"' + IMG + '"}}',
    fingerprint: "f".repeat(64),
  };
  const out = html(c.CommandIdentity, { command });
  for (const text of [
    "e201_authoring_create",
    "synthetic / tenant-1",
    "fixture purpose",
    "principal-1",
    "key-1",
    "f".repeat(64),
    "&quot;admit-1&quot;",
  ])
    assert.ok(out.includes(text), text);
  assert.ok(!out.includes("<img") && out.includes("&lt;img"));
});
