// The browser's http-command/1 fingerprint equals the server's: the pinned E201
// preimage vector, the in-domain pinned D201 codec vectors, and refusal (never
// a different encoding) for every value outside the workbench's JSON domain.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import {
  commandFingerprint,
  commandPreimage,
  FingerprintError,
  type CommandJson,
} from "../../../src/workbench-client.ts";
import { canonicalText } from "../../../src/api/fingerprint.ts";

const design = new URL(
  "../../../../docs/design/engine-phase2/",
  import.meta.url,
);
const read = (name: string) =>
  JSON.parse(readFileSync(new URL(name, design), "utf8")) as Record<
    string,
    unknown
  >;

test("the pinned E201 preimage vector reproduces byte for byte", async () => {
  const vector = read("E201-journeys.json").http_fingerprint_vector as {
    subject: Parameters<typeof commandPreimage>[0];
    preimage_utf8: string;
    sha256: string;
  };
  assert.equal(commandPreimage(vector.subject), vector.preimage_utf8);
  assert.equal(await commandFingerprint(vector.subject), vector.sha256);
});

test("every bound field changes the fingerprint; parameter order does not", async () => {
  const base = {
    principal_id: "p",
    tenant_id: "t",
    realm: "synthetic",
    method: "post",
    operation_id: "op",
    path_parameters: [
      { name: "a", value: "1" },
      { name: "b", value: "2" },
    ],
    if_match: '"admit-x"',
    input_body: { context: {}, input: { n: 3 } } as CommandJson,
  };
  const digest = await commandFingerprint(base);
  assert.equal(
    await commandFingerprint({
      ...base,
      path_parameters: [...base.path_parameters].reverse(),
    }),
    digest,
  );
  for (const change of [
    { if_match: '"admit-y"' },
    { operation_id: "op2" },
    { principal_id: "q" },
    { input_body: { context: {}, input: { n: 4 } } },
    { path_parameters: [{ name: "a", value: "9" }] },
  ])
    assert.notEqual(await commandFingerprint({ ...base, ...change }), digest);
});

type Positive = {
  id: string;
  input_json_text: string;
  expected_preimage_utf8: string;
};
const IN_DOMAIN = [
  "nested-key-array-order",
  "unicode-not-normalized",
  "unicode-key-scalar-order",
];

test("in-domain pinned D201 codec vectors encode exactly", () => {
  const vectors = (
    read("D201-contracts.json")["x-codec-vectors"] as {
      positive: Positive[];
    }
  ).positive;
  const run = vectors.filter((v) => IN_DOMAIN.includes(v.id));
  assert.equal(run.length, IN_DOMAIN.length);
  for (const v of run)
    assert.equal(
      canonicalText(JSON.parse(v.input_json_text) as CommandJson),
      v.expected_preimage_utf8,
      v.id,
    );
  // Out of domain (fractions): refused, never encoded differently.
  const decimal = vectors.find((v) => v.id === "decimal-equivalence")!;
  assert.throws(
    () => canonicalText(JSON.parse(decimal.input_json_text) as CommandJson),
    FingerprintError,
  );
});

test("values outside the workbench domain are refused", () => {
  for (const value of [
    0.5,
    Number.MAX_SAFE_INTEGER + 1,
    Number.NaN,
    Number.POSITIVE_INFINITY,
    "\ud800",
    { "\udfff": 1 },
  ])
    assert.throws(() => canonicalText(value as CommandJson), FingerprintError);
  assert.equal(canonicalText([-0, 0, 1200, -5, 10]), "[0,0,1.2e3,-5e0,1e1]");
});

test("sparse arrays and non-plain objects are refused, never encoded differently", () => {
  for (const value of [[, 1], new Date(0), { toJSON: () => 1 }, new Map()])
    assert.throws(() => canonicalText(value as never), FingerprintError);
  assert.equal(canonicalText(Object.create(null) as never), "{}");
});
