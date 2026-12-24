// The catalog module's mounted refresh schedules (C201-UI08), acquisition runs
// (C201-UI09) and evidence (C201-UI11). Refresh is separate from discovery: a
// schedule names one qualified stream. Each read shows the producer's whole
// document and its state (lag, missed and coalesced slots, partitions,
// coverage, unknown outcomes); every command is a closed E201 body sent through
// the shared protocol, and the server decides.
import {
  ACQUISITION_COMMANDS,
  ACQUISITION_FAMILIES,
  type CommandClient,
} from "../workbench-client.ts";
import type { CommandScope } from "../workbench-commands.ts";
import { RecordPanel, type RecordConfig } from "./record-panel.tsx";

const ACQUISITION: RecordConfig = {
  title: "Refresh and acquisition",
  intro: "Refresh schedules are separate from discovery campaigns.",
  unavailable:
    "Refresh and acquisition are unavailable: the acquisition owner is not connected.",
  service: "the source acquisition service",
  families: Object.fromEntries(
    Object.entries(ACQUISITION_FAMILIES).map(([f, subs]) => [f, ["", ...subs]]),
  ),
  commands: ACQUISITION_COMMANDS,
  listed: true,
  template: (op, current) =>
    op === "c201_ui08_5"
      ? { ...current?.document, expected_previous: current?.state.ref }
      : ACQUISITION_COMMANDS[op]?.includes("{id}")
        ? {
            target_ref: current?.state.ref,
            checkpoint_ref: null,
            basis_refs: [],
          }
        : {},
};

export function AcquisitionPanel(props: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
}) {
  return <RecordPanel {...props} config={ACQUISITION} />;
}
