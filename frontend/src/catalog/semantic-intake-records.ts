// The meaning module's semantic packets (C201-UI14) and evidence views
// (SEM-C01): each closed C201 packet with its receipts (intake is never
// semantic activation) and history, and each task-scoped C202 evidence view
// with its exclusions and history. Redelivery and validation name the exact
// record; assembly is a closed E201 body. The dedicated assembly and evidence
// need forms are owed (D-SEM01A-6).
import type { RecordConfig } from "./record-panel.tsx";

export const SEMANTIC_INTAKE_RECORDS: RecordConfig = {
  title: "Semantic packets",
  intro: "Intake is not activation; an evidence need never fetches.",
  unavailable:
    "Semantic packets are unavailable: the semantic intake owner is not connected.",
  service: "the semantic intake service",
  families: {
    "semantic-inputs": ["", "history", "receipts"],
    "semantic/evidence-packets": ["", "history"],
  },
  commands: {
    c201_ui14_5: "semantic-inputs/{id}/redeliver",
    sem_c01_5: "semantic/evidence-packets/assemble",
    sem_c01_6: "semantic/evidence-packets/{id}/validate",
  },
  listed: true,
  template: (op, current) =>
    op === "sem_c01_5"
      ? {}
      : {
          target_ref: current?.state.ref,
          checkpoint_ref: null,
          basis_refs: [],
        },
};
