// The index view: ARCH-C10 in the operations module, and the components of a
// generation. All six kinds are always listed; one that nobody can build says why
// and who is to. A rebuild or a validation is a job: its receipt says that it was
// recorded, and the history what became of it.
import type { RecordConfig } from "../catalog/record-panel.tsx";

type Body = Readonly<Record<string, unknown>>;

export const INDEXES: RecordConfig = {
  title: "Indexes",
  intro:
    "What can be found of the accepted assertions, and as of which commits. A valid index agrees with everything accepted up to the last commit. It is not a published release. Rebuilding or validating an index does so for the whole generation that it is part of, and changes no accepted assertion. Rows that the served release rests on are kept: a rebuild that changes them names that release in its basis.",
  unavailable: "Indexes are unavailable: the index owner is not connected.",
  service: "the canonical projections",
  families: { indexes: [""], generations: ["components"] },
  commands: {
    arch_c10_4: "indexes/{id}/rebuild",
    arch_c10_5: "indexes/{id}/validate",
  },
  listed: ["indexes"],
  filter: "Find by the identifier of an index or a generation",
  shown: ({ document, state }) => {
    const generation = (document.generation_ref as Body | undefined)?.id;
    const built = state.links.some((link) => link.rel === "components");
    return {
      document: { ...document },
      opens:
        built && typeof generation === "string"
          ? [
              {
                family: "generations",
                part: "components",
                id: generation,
                label: "Show the components of its generation",
              },
            ]
          : [],
    };
  },
  // A command names the index at the generation that is shown.
  template: (_operation, current) => ({
    target_ref: current?.state.ref ?? null,
    checkpoint_ref: null,
    basis_refs: [],
  }),
};
