// The forms of the generation and release views: a publication sends exactly the
// candidate that is shown and approves nothing by itself, and a comparison starts
// from the release that was replaced.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  GENERATIONS,
  RELEASES,
} from "../../../src/operations/release-records.ts";

type Current = NonNullable<Parameters<typeof GENERATIONS.template>[1]>;
const ref = { kind: "GenerationManifest", id: "generation-1" };
const manifest = (id: string, prior: string | null = null) => ({
  release_id: id,
  manifest_digest: `digest-of-${id}`,
  expected_prior_release: prior,
  scope_vector: [{ scope_id: "A" }, { scope_id: "B" }],
  publish_attempt: { participants: [{ scope_id: "publication" }] },
});
const shown = (document: object) =>
  ({ document, state: { ref, links: [] } }) as unknown as Current;
// E201 has a reference with a version and a digest, or with neither: never with null.
const named = (id: string, kind = "EngineReleaseManifest") => ({
  schema_uri: "urn:enargeia:phase2:D201:contracts:1",
  kind,
  id,
});

test("a publication sends the shown candidate, and its review is blank", () => {
  const candidate = manifest("release-1");
  const sent = GENERATIONS.template("arch_c04_5", shown(candidate), []);
  assert.deepEqual(sent, {
    release_manifest: candidate,
    review: {
      candidate_ref: {
        ...named("release-1"),
        version: "1",
        digest: "digest-of-release-1",
      },
      decision: null,
      rubric_ref: null,
      readout_refs: [],
      impact_ref: null,
      remaining_obligation_refs: [],
    },
  });
});

test("a validation names the shown generation, or one still to be named", () => {
  type Sent = { target_ref: { id: string } };
  const asked = (current: Current | null) =>
    (GENERATIONS.template("arch_c04_4", current, []) as Sent).target_ref;
  assert.equal(asked(shown(manifest("release-1"))), ref);
  assert.deepEqual(asked(null), named("", "GenerationManifest"));
});

test("a build does not guess the serving head or its revision", () => {
  const sent = GENERATIONS.template(
    "arch_c04_6",
    shown(manifest("release-2", "release-1")),
    [],
  ) as Record<"scope" | "expected_heads" | "validation_plan_ref", unknown>;
  assert.deepEqual(sent.scope, { scope_id: "A" });
  assert.deepEqual(sent.expected_heads, [
    {
      scope_id: "publication",
      kind: "release_head",
      object_id: "publication",
      version: null,
      revision: null,
    },
  ]);
  assert.deepEqual(Object.keys(sent.validation_plan_ref as object), [
    "schema_uri",
    "kind",
    "id",
  ]);
});

test("a comparison is with the release that was replaced, if it is listed", () => {
  const before = manifest("release-1");
  const current = shown(manifest("release-2", "release-1"));
  type Sent = { before_ref: unknown; after_ref: unknown };
  const sent = (listed: readonly object[]) =>
    RELEASES.template(
      "arch_c05_4",
      current,
      listed as Parameters<typeof RELEASES.template>[2],
    ) as Sent;
  assert.deepEqual(sent([before]).before_ref, named("release-1"));
  // The open release by the reference that its record states.
  assert.equal(sent([before]).after_ref, ref);
  assert.equal(sent([]).before_ref, null);
});

test("a serving head opens among the releases", () => {
  assert.deepEqual(RELEASES.leads!(manifest("release-1")), {
    family: "releases",
    part: "",
    id: "release-1",
  });
  assert.equal(RELEASES.leads!({}), null);
});
