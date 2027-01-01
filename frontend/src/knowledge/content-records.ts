// The accepted content view: ARCH-C03 and RES-C09 in the knowledge module. A
// commit's content is found by the ID of its group; its partitions and the bytes
// of its artifacts are opened from there, one page at a time and only when asked
// for. It has no command: nothing is accepted, changed or staged here.
import type { RecordConfig } from "../catalog/record-panel.tsx";

type Opens = ReturnType<NonNullable<RecordConfig["shown"]>>["opens"][number];
const COMMITS = "commits";
const CONTENT = "content";
const PARTITIONS = "content-partitions";
const ARTIFACTS = "artifacts";
const pages = (kind: string, version = "1") =>
  `content-pages?kind=${kind}&version=${encodeURIComponent(version)}`;
const KINDS = ["ContentManifest", "PartitionContent", "SupportAttachment"];

/** The bytes of one page as text, a byte order mark too. A character that the end
 * of a page cuts shows as a replacement mark in both pages; the bytes themselves
 * are whole. */
export function text(chunk: string): string {
  const bytes = Uint8Array.from(atob(chunk), (c) => c.charCodeAt(0));
  return new TextDecoder("utf-8", { ignoreBOM: true }).decode(bytes);
}

// The reads of the commit itself, which another owner serves.
const OF_COMMIT: Readonly<Record<string, readonly [string, string]>> = {
  e201_commit_content: ["Open the content of its commit", CONTENT],
  arch_c03_2: ["Open the receipt of its commit", ""],
  arch_c03_3: ["Open the history of its commit", "history"],
};

/** What each link of a record opens, in the words of its button; `exact`: where
 * the bytes of this very version are. */
function linked(
  links: readonly { operation_id: string; resource_id: string }[],
  kind: string,
  exact: string,
): Opens[] {
  let partitions = 0;
  return links.flatMap(({ operation_id, resource_id: id }) => {
    if (operation_id === "e201_content_partition") {
      partitions += 1;
      const label = `Open partition ${partitions} of those shown`;
      return { label, family: PARTITIONS, part: "", id };
    }
    if (operation_id === "e201_artifact_content")
      return {
        label: `Read the exact bytes of this ${kind}`,
        family: ARTIFACTS,
        part: exact,
        id,
      };
    const [label, part] = OF_COMMIT[operation_id] ?? [];
    return label === undefined || part === undefined
      ? []
      : { label, family: COMMITS, part, id };
  });
}

/** The page that follows, of the same record. */
function following(cursor: unknown, label: string, part: string): Opens[] {
  const join = part.includes("?") ? "&" : "?";
  return typeof cursor === "string"
    ? [{ label, part: `${part}${join}cursor=${cursor}` }]
    : [];
}

export const ACCEPTED_CONTENT: RecordConfig = {
  title: "Accepted content",
  intro:
    "Exactly what one commit accepted, as it is stored: its manifest, its partitions and their bytes. A content is shown whole or not at all: when one record of a commit may not be told to you, nothing of its content is, and the answer is the same as for a commit that never was. Accepted means that a source states it, not that it is true. Find a commit by the ID of its group.",
  unavailable:
    "Accepted content is unavailable: the content owner is not connected.",
  service: "the accepted content service",
  families: {
    [COMMITS]: [CONTENT, "", "history"],
    [PARTITIONS]: [""],
    [ARTIFACTS]: KINDS.map((kind) => pages(kind)),
  },
  commands: {},
  listed: false,
  shown: ({ state, document }) => {
    const { chunk, next_cursor, next_partition_cursor, ...rest } = document;
    const { kind } = state.ref;
    const exact = pages(
      kind,
      "version" in state.ref ? state.ref.version : undefined,
    );
    return {
      document:
        typeof chunk === "string" ? { ...rest, text: text(chunk) } : rest,
      opens: [
        ...following(
          next_partition_cursor,
          "Show the partitions that follow",
          CONTENT,
        ),
        ...following(next_cursor, "Show the bytes that follow", exact),
        ...linked(state.links, kind, exact),
      ],
    };
  },
  template: () => ({}),
};
