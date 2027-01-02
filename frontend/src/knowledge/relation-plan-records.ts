// The relation plan view: RES-C07 in the knowledge module. The server decides
// every plan from its checks; what a caller states as checks or decision is never
// kept. Applying one hands a prepared change to the one acceptance.
import type { RecordConfig } from "../catalog/record-panel.tsx";

type Body = Readonly<Record<string, unknown>>;
type Effect = { activation_ref?: Body } | null | undefined;

/** An exact E201 reference to a C202 record, which states no schema. */
const exact = ({ kind, id, version, digest }: Body) => ({
  schema_uri: "urn:enargeia:design:phase2:C202:contracts:1",
  kind,
  id,
  version,
  digest,
});

export const RELATION_PLANS: RecordConfig = {
  title: "Relation plans",
  intro:
    "One association between two subjects under one approved join contract, with its checks and what they decide: supported, candidate, abstained or contradicted. Supported means that the sources state it. It is not verified, and it never says that two subjects are the same. A later plan about the same question takes the place of an earlier one that was not applied. While the outcome of an apply is unknown, and once the relation is accepted, no other plan of it can be applied.",
  unavailable:
    "Relation plans are unavailable: the relation planner is not connected.",
  service: "the relation planner",
  families: { "relation-plans": [""] },
  commands: {
    res_c07_4: "relation-plans",
    res_c07_5: "relation-plans/{id}/apply",
  },
  listed: true,
  filter:
    "Find by the identifier of a plan, a subject, a predicate or a contract",
  leads: (document) => {
    const id = (document.artifact as Body | undefined)?.id;
    return typeof id === "string"
      ? { family: "relation-plans", part: "", id }
      : null;
  },
  // A new plan starts from the one that is open. Nothing stands in for what an
  // apply needs from others: its validation, reviews, impact and heads are blank.
  template: (operation, current) => {
    if (!current) return {};
    if (operation === "res_c07_4") return current.document;
    const activation = (current.document.effect as Effect)?.activation_ref;
    return {
      plan_ref: current.state.ref,
      validation_ref: null,
      review_refs: [],
      evaluation_refs: [],
      impact_ref: null,
      expected_heads: [],
      activation_binding_ref: activation ? exact(activation) : null,
    };
  },
};
