// The repair view: RES-C09 and RES-C14 in the knowledge module. A repair withholds
// what it names until it is completed or another one takes over what it owes, and
// each obligation is an action that somebody still has to take. Nothing here says
// that a repair is complete because its changes were accepted, and a pause, which no
// transition of a repair is, is offered as blocked.
import type { RecordConfig } from "../catalog/record-panel.tsx";

type Body = Readonly<Record<string, unknown>>;

const D202 = "urn:enargeia:engine-phase2:D202:contracts:1";
const OBLIGATION = "res_c14_2";

export const REPAIRS: RecordConfig = {
  title: "Repairs",
  intro:
    "A repair withholds what it names until it is completed or another repair takes over what it owes. Accepting its changes does not complete it: each obligation is settled by itself. Resume takes up a repair that was only asked for, or interrupted, behind a serving barrier. To cancel one that still owes something, name the repair that takes over. To plan again, name the new plan. An open obligation is settled only with the receipt of what was done.",
  unavailable: "Repairs are unavailable: the repair owner is not connected.",
  service: "the repair runs",
  families: {
    "repair-runs": ["", "history", "obligations"],
    "repair-obligations": [""],
  },
  commands: {
    res_c09_4: "repair-runs",
    res_c09_5: "repair-runs/{id}/pause",
    res_c09_6: "repair-runs/{id}/resume",
    res_c09_7: "repair-runs/{id}/cancel",
    res_c09_8: "repair-runs/{id}/replan",
    res_c14_5: "repair-obligations/{id}/disposition",
  },
  listed: true,
  idMember: "run_id",
  filter: "Find by a run, a state, a plan, an effect or a layer",
  // An obligation states no identifier: its page says beside it what opens it.
  leads: ({ run_id: run }, codes = [], number = 0) => {
    if (typeof run === "string")
      return { family: "repair-runs", part: "", id: run };
    const named = `item ${number}: `;
    const id = codes.find((c) => c.startsWith(named))?.slice(named.length);
    return id ? { family: "repair-obligations", part: "", id } : null;
  },
  shown: ({ document, state }) => {
    const { obligations, ...rest } = document;
    const owed = (Array.isArray(obligations) ? obligations : []) as Body[];
    return {
      document: {
        ...rest,
        ...Object.fromEntries(
          owed.map((one) => [
            `obligation ${String(one.layer)}: ${String(one.action_id)}`,
            one,
          ]),
        ),
      },
      opens: state.links
        .filter((link) => link.operation_id === OBLIGATION)
        .map((link) => ({
          family: "repair-obligations",
          part: "",
          id: link.resource_id,
          label: `Open ${link.rel}`,
        })),
    };
  },
  // Nothing stands in for what a step rests on: the plan, the barrier, the repair
  // that takes over, the receipt and who has the next step are blank.
  template: (operation, current) => {
    const ref = current?.state.ref ?? null;
    if (operation === "res_c09_4") return current?.document.plan ?? {};
    if (operation === "res_c14_5")
      return {
        obligation_ref: ref,
        owner_id: "",
        next_due_at: "",
        disposition: "assigned",
        effect_receipt_refs: [],
        remaining_children: [],
      };
    const plan = { schema_uri: D202, kind: "RepairPlan", id: "", version: "" };
    return {
      target_ref: ref,
      checkpoint_ref: null,
      basis_refs: operation === "res_c09_8" ? [{ ...plan, digest: "" }] : [],
    };
  },
};
