// The accepted content view shows the bytes of a page as text, keeps every other
// member as it came, and opens only what the record's own state links to.
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  ACCEPTED_CONTENT,
  text,
} from "../../../src/knowledge/content-records.ts";

const link = (operation_id: string, resource_id: string) => ({
  rel: "x",
  operation_id,
  resource_id,
});
const found = (
  kind: string,
  document: Record<string, unknown>,
  links: readonly ReturnType<typeof link>[] = [],
  version = "1",
) =>
  ACCEPTED_CONTENT.shown!({
    document,
    state: { ref: { kind, version }, links },
  } as unknown as Parameters<NonNullable<typeof ACCEPTED_CONTENT.shown>>[0]);

test("a page's bytes are shown as text, and the page that follows is offered", () => {
  const chunk = Buffer.from('{"a":"é"}').toString("base64");
  const { document, opens } = found("PartitionContent", {
    chunk,
    byte_count: 10,
    next_cursor: "1.0.c",
  });
  assert.deepEqual(document, { byte_count: 10, text: '{"a":"é"}' });
  assert.deepEqual(opens, [
    {
      label: "Show the bytes that follow",
      part: "content-pages?kind=PartitionContent&version=1&cursor=1.0.c",
    },
  ]);
});

test("a character cut by the end of a page is marked, not dropped", () => {
  const bytes = Buffer.from("é");
  assert.equal(text(bytes.subarray(0, 1).toString("base64")), "\uFFFD");
  assert.equal(text(bytes.subarray(1).toString("base64")), "\uFFFD");
});

test("the last page offers none, and each link opens its own record", () => {
  const { document, opens } = found(
    "ContentManifest",
    { next_partition_cursor: null, missing_partition_count: 0 },
    [
      link("e201_artifact_content", "manifest"),
      link("e201_content_partition", "one"),
      link("e201_content_partition", "two"),
      link("e201_commit_content", "group"),
      link("arch_c03_2", "group"),
      link("arch_c03_3", "group"),
      link("arch_c03_4", "group"),
    ],
  );
  assert.deepEqual(document, { missing_partition_count: 0 });
  assert.deepEqual(
    opens.map((o) => [o.label, o.family, o.part, o.id]),
    [
      ["Read the exact bytes of this ContentManifest", "artifacts",
        "content-pages?kind=ContentManifest&version=1", "manifest"],
      ["Open partition 1 of those shown", "content-partitions", "", "one"],
      ["Open partition 2 of those shown", "content-partitions", "", "two"],
      ["Open the content of its commit", "commits", "content", "group"],
      ["Open the receipt of its commit", "commits", "", "group"],
      ["Open the history of its commit", "commits", "history", "group"],
    ],
  ); // prettier-ignore
});

test("a byte order mark at the start of a page is shown, not dropped", () => {
  const bytes = Buffer.from("\uFEFF{}");
  assert.equal(text(bytes.toString("base64")), "\uFEFF{}");
});

test("the bytes are those of the exact version, whatever it is called", () => {
  const { opens } = found(
    "PartitionContent",
    { next_cursor: "1.0.c" },
    [link("e201_artifact_content", "p")],
    "2 & 3",
  );
  assert.deepEqual(
    opens.map((o) => o.part),
    [
      "content-pages?kind=PartitionContent&version=2%20%26%203&cursor=1.0.c",
      "content-pages?kind=PartitionContent&version=2%20%26%203",
    ],
  );
});

test("the partitions that follow are of the same commit", () => {
  const { opens } = found("ContentManifest", {
    next_partition_cursor: "2.0.d",
  });
  assert.deepEqual(opens, [
    {
      label: "Show the partitions that follow",
      part: "content?cursor=2.0.d",
    },
  ]);
});
