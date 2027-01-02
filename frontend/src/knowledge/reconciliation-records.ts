// The assertion reconciliation view: RES-C08 in the knowledge module. A
// reconciliation is what the accepted assertions about one question say
// together, read again each time. It has no command: nothing is decided here.
// E201 gives a listed one no identifier, so it is opened by one of its
// assertions, whose inspection names it.
import type { RecordConfig } from "../catalog/record-panel.tsx";

const RECONCILIATIONS = "assertion-reconciliations";

export const ASSERTION_RECONCILIATION: RecordConfig = {
  title: "Assertion reconciliation",
  intro:
    "What the accepted assertions about one subject, predicate and time say together. The state is supported single, supported set, conflict, unknown or unavailable. Supported means that a source states it, not that it is true. No value is chosen by count or by arrival. The list covers the latest 1,000 accepted assertions.",
  unavailable:
    "Reconciliation is unavailable: the reconciliation owner is not connected.",
  service: "the reconciliation service",
  families: { [RECONCILIATIONS]: [""], assertions: ["reconciliation"] },
  commands: {},
  listed: [RECONCILIATIONS],
  filter:
    "Find by the identifier of a subject, a predicate, an assertion or a reconciliation",
  leads: (document) => {
    const [first] = Array.isArray(document.assertion_refs)
      ? (document.assertion_refs as readonly { id?: unknown }[])
      : [];
    return typeof first?.id === "string"
      ? { family: "assertions", part: "reconciliation", id: first.id }
      : null;
  },
  template: () => ({}),
};
