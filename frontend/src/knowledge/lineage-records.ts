// The artifact lineage view: RES-C10 in the knowledge module. An artifact is an
// accepted assertion version. Its two questions change nothing, but E201 states
// them as admitted commands, so each is reviewed, sent once and answered by a
// receipt whose result references are what was found.
import type { RecordConfig } from "../catalog/record-panel.tsx";

type Ref = Readonly<Record<string, unknown>>;
type State = { links?: readonly { resource_id?: unknown }[] };

/** The GraphInput that asks about `root` as it stood at `cut`, unnarrowed. */
export const question = (root: Ref, cut: Ref, direction = "outbound") => ({
  root_refs: [root],
  direction,
  edge_kinds: [],
  max_depth: 3,
  max_nodes: 200,
  max_edges: 500,
  cut_ref: cut,
});

export const ARTIFACT_LINEAGE: RecordConfig = {
  title: "Artifact lineage",
  intro:
    "What an accepted assertion rests on, and which accepted assertions rest on it. Every answer is partial: it names only what you may be told, and no other kind of consumer has been asked. A question stands at the acceptance its cut_ref names, and what came later is not in the answer. An answer that names nothing never means that nothing is affected.",
  unavailable:
    "Artifact lineage is unavailable: the lineage owner is not connected.",
  service: "the artifact lineage service",
  families: { artifacts: [""] },
  commands: {
    res_c10_4: "artifacts/{id}/impact",
    res_c10_5: "artifacts/{id}/lineage",
  },
  listed: true,
  filter: "Find by the identifier of an assertion, a subject or a predicate",
  // A listed artifact is opened by the identifier its state links to.
  leads: (document) => {
    const id = (document.state as State | undefined)?.links?.[0]?.resource_id;
    return typeof id === "string"
      ? { family: "artifacts", part: "", id }
      : null;
  },
  // The question stands at the latest listed acceptance (the list is latest
  // first), else at the artifact's own.
  template: (operation, current, listed) => {
    const cut = [listed[0], current?.document]
      .flatMap((d) => (d?.related_refs as readonly Ref[] | undefined) ?? [])
      .find((ref) => ref.kind === "CommitGroupReceipt");
    return current && cut
      ? question(
          current.state.ref,
          cut,
          operation === "res_c10_5" ? "inbound" : "outbound",
        )
      : {};
  },
};
