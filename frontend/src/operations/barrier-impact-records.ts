// Barrier impact (`arch_c16_4`) in the operations module: the barriers again,
// each with its whole document, and the one question about it. The answer is of
// the whole scope: nobody can yet say which records inside it are affected.
import type { RecordConfig } from "../catalog/record-panel.tsx";
import { question } from "../knowledge/lineage-records.ts";

type Ref = Readonly<Record<string, unknown>>;

export const BARRIER_IMPACT: RecordConfig = {
  title: "Barrier impact",
  intro:
    "What must be held while a barrier contains a scope. The answer is the whole scope on every kind of consumer, never a list of the affected records. Asking changes nothing, and a barrier does not reopen on this answer.",
  unavailable:
    "Barrier impact is unavailable: the current-control controller is not connected.",
  service: "the operations controller",
  families: { barriers: [""] },
  commands: { arch_c16_4: "barriers/{id}/impact" },
  listed: true,
  template: (_, current) => {
    if (!current) return {};
    // The base is the scope's last recorded control, else the scope itself.
    const last = (
      current.document.evidence_refs as readonly Ref[] | undefined
    )?.find((ref) => ref.kind === "G5.ControlMutation");
    return question(current.state.ref, last ?? current.state.ref);
  },
};
