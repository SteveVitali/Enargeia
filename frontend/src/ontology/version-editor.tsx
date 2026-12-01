// The typed module version editor of the ontology registry: families, types
// (each with its grain), predicates (subject type, an object type or a literal
// type, cardinality, temporal mode, evidence requirement) and the compatibility
// declaration. It builds an exact E201 OntologyVersion with the registry's
// reference conventions (ADR-122 §2): a type of this version is named
// `<module>/<type>` unversioned; a reference loaded from an existing version
// (another module's exact type, a dependency) is kept exactly as served. The
// server validates every field; its field errors come back on the refusal.
import { useState } from "react";
import type { Ref } from "../wire.generated.ts";
import {
  HORIZON_IDS,
  type CommandClient,
  type CommandJson,
  type OntologyVersion,
  type PredicateSignature,
} from "../workbench-client.ts";
import {
  CommandReview,
  prepare,
  type CommandScope,
} from "../workbench-commands.ts";
import type { Families } from "./families.ts";

const E201 = "urn:enargeia:phase2:E201:contracts:1";
const LITERAL_TYPES = [
  "text",
  "decimal",
  "boolean",
  "concept",
  "temporal",
  "identifier",
];
const TEMPORAL_MODES = ["point", "state_interval", "change_window", "unknown"];
const PLANS = ["InitialVersion", "CompatibleAddition", "BreakingMigration"];

type TypeRow = {
  type_id: string;
  definition: string;
  grain: string;
  parents: Ref[];
};
type PredicateRow = {
  predicate_id: string;
  definition: string;
  subject: string; // own type id, or "" when `subjectRef` is kept exactly
  subjectRef: Ref | null;
  object: string; // own type id, "" for a literal predicate
  objectRef: Ref | null;
  literal: string;
  cardinality: "one" | "many";
  mode: string;
  evidence: string;
};

const policy = (kind: string, id: string): Ref => ({
  schema_uri: E201,
  kind,
  id,
});

function rowsOf(doc: OntologyVersion | null): {
  types: TypeRow[];
  predicates: PredicateRow[];
} {
  if (!doc) return { types: [], predicates: [] };
  const own = (ref: Ref | null) =>
    ref && !("version" in ref) && ref.id.startsWith(doc.module_id + "/")
      ? ref.id.slice(doc.module_id.length + 1)
      : "";
  return {
    types: doc.type_signatures.map((t) => ({
      type_id: t.type_id,
      definition: t.definition,
      grain: t.identity_policy_ref.id,
      parents: t.parent_type_refs,
    })),
    predicates: doc.predicate_signatures.map((p: PredicateSignature) => ({
      predicate_id: p.predicate_id,
      definition: p.definition,
      subject: own(p.subject_type_ref),
      subjectRef: own(p.subject_type_ref) ? null : p.subject_type_ref,
      object: own(p.object_type_ref),
      objectRef:
        p.object_type_ref && !own(p.object_type_ref) ? p.object_type_ref : null,
      literal: p.literal_type ?? "",
      cardinality: p.cardinality,
      mode: p.temporal_policy_ref.id,
      evidence: p.evidence_requirement_ref.id,
    })),
  };
}

/** Create a module (no `base`) or revise one from its exact head `base`. */
export function VersionEditor({
  client,
  scope,
  purpose,
  families,
  base,
  parent,
  onSent,
}: {
  client: CommandClient;
  scope: CommandScope;
  purpose: string;
  families: Families;
  base: OntologyVersion | null;
  parent: Ref | null;
  onSent: () => void;
}) {
  const start = rowsOf(base);
  const [moduleId, setModuleId] = useState(base?.module_id ?? "");
  const [version, setVersion] = useState("");
  const [horizons, setHorizons] = useState<string[]>(base?.horizon_ids ?? []);
  const [types, setTypes] = useState<TypeRow[]>(start.types);
  const [predicates, setPredicates] = useState<PredicateRow[]>(
    start.predicates,
  );
  const [plan, setPlan] = useState(
    base ? "CompatibleAddition" : "InitialVersion",
  );
  const [planId, setPlanId] = useState("");
  const [planVersion, setPlanVersion] = useState("");
  const [planDigest, setPlanDigest] = useState("");
  const [budgetRoot, setBudgetRoot] = useState("");
  const [reason, setReason] = useState("");
  const typeRef = (id: string): Ref =>
    policy("OntologyType", `${moduleId}/${id}`);
  const document = (): OntologyVersion => ({
    module_id: moduleId,
    version,
    parent_ref: parent,
    horizon_ids: horizons,
    type_signatures: types.map((t) => ({
      type_id: t.type_id,
      definition: t.definition,
      parent_type_refs: t.parents,
      identity_policy_ref: policy("IdentityPolicy", t.grain),
    })),
    predicate_signatures: predicates.map((p) => ({
      predicate_id: p.predicate_id,
      definition: p.definition,
      subject_type_ref: p.subjectRef ?? typeRef(p.subject),
      object_type_ref: p.objectRef ?? (p.object ? typeRef(p.object) : null),
      literal_type: p.objectRef || p.object ? null : p.literal || null,
      cardinality: p.cardinality,
      temporal_policy_ref: policy("TemporalPolicy", p.mode),
      evidence_requirement_ref: policy("EvidenceRequirement", p.evidence),
    })),
    dependency_refs: base?.dependency_refs ?? [],
    compatibility_plan_ref:
      plan === "BreakingMigration"
        ? { ...policy(plan, planId), version: planVersion, digest: planDigest }
        : policy(plan, planId || `${moduleId}-${version}`),
  });
  const setType = (i: number, change: Partial<TypeRow>) =>
    setTypes(types.map((t, j) => (j === i ? { ...t, ...change } : t)));
  const setPredicate = (i: number, change: Partial<PredicateRow>) =>
    setPredicates(
      predicates.map((p, j) => (j === i ? { ...p, ...change } : p)),
    );
  const ownTypes = types.map((t) => t.type_id).filter(Boolean);
  const operation = base ? "ont_reg_5" : "ont_reg_4";
  const path = base
    ? "/v1/engine/ontology/modules/" +
      encodeURIComponent(moduleId) +
      "/revisions"
    : "/v1/engine/ontology/modules";
  return (
    <fieldset className="version-editor">
      <legend>
        {base
          ? `Propose a new version of ${base.module_id}`
          : "Register a new module"}
      </legend>
      {!base && (
        <label>
          Module ID
          <input
            value={moduleId}
            onChange={(e) => setModuleId(e.target.value)}
          />
        </label>
      )}
      <label>
        New version
        <input value={version} onChange={(e) => setVersion(e.target.value)} />
      </label>
      <fieldset>
        <legend>Ontology families</legend>
        {HORIZON_IDS.map((h) => {
          const known = families.horizons.find(([id]) => id === h);
          return (
            <label key={h}>
              <input
                type="checkbox"
                checked={horizons.includes(h)}
                onChange={(e) =>
                  setHorizons(
                    e.target.checked
                      ? [...horizons, h]
                      : horizons.filter((x) => x !== h),
                  )
                }
              />
              {h} {known ? known[1] : ""}
              {known?.[2] ? " (held: design only, never activated)" : ""}
            </label>
          );
        })}
      </fieldset>
      <fieldset>
        <legend>Types</legend>
        {types.map((t, i) => (
          <fieldset key={i} aria-label={`Type ${i + 1}`}>
            <label>
              Type ID
              <input
                value={t.type_id}
                onChange={(e) => setType(i, { type_id: e.target.value })}
              />
            </label>
            <label>
              Grain (identity policy)
              <input
                value={t.grain}
                onChange={(e) => setType(i, { grain: e.target.value })}
              />
            </label>
            <label>
              Definition
              <input
                value={t.definition}
                onChange={(e) => setType(i, { definition: e.target.value })}
              />
            </label>
          </fieldset>
        ))}
        <button
          type="button"
          onClick={() =>
            setTypes([
              ...types,
              { type_id: "", definition: "", grain: "", parents: [] },
            ])
          }
        >
          Add a type
        </button>
      </fieldset>
      <fieldset>
        <legend>Predicates</legend>
        {predicates.map((p, i) => (
          <fieldset key={i} aria-label={`Predicate ${i + 1}`}>
            <label>
              Predicate ID
              <input
                value={p.predicate_id}
                onChange={(e) =>
                  setPredicate(i, { predicate_id: e.target.value })
                }
              />
            </label>
            <label>
              Definition
              <input
                value={p.definition}
                onChange={(e) =>
                  setPredicate(i, { definition: e.target.value })
                }
              />
            </label>
            <label>
              Subject type
              <select
                value={p.subjectRef ? "@kept" : p.subject}
                onChange={(e) =>
                  setPredicate(i, { subject: e.target.value, subjectRef: null })
                }
              >
                <option value="">Choose a type</option>
                {p.subjectRef && (
                  <option value="@kept">{p.subjectRef.id} (exact, kept)</option>
                )}
                {ownTypes.map((id) => (
                  <option key={id} value={id}>
                    {id}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Value: object type
              <select
                value={p.objectRef ? "@kept" : p.object}
                onChange={(e) =>
                  setPredicate(i, { object: e.target.value, objectRef: null })
                }
              >
                <option value="">No object (a literal value)</option>
                {p.objectRef && (
                  <option value="@kept">{p.objectRef.id} (exact, kept)</option>
                )}
                {ownTypes.map((id) => (
                  <option key={id} value={id}>
                    {id}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Value: literal type
              <select
                value={p.literal}
                disabled={!!(p.object || p.objectRef)}
                onChange={(e) => setPredicate(i, { literal: e.target.value })}
              >
                <option value="">Choose a literal type</option>
                {LITERAL_TYPES.map((l) => (
                  <option key={l}>{l}</option>
                ))}
              </select>
            </label>
            <label>
              Cardinality
              <select
                value={p.cardinality}
                onChange={(e) =>
                  setPredicate(i, {
                    cardinality: e.target.value === "one" ? "one" : "many",
                  })
                }
              >
                <option>one</option>
                <option>many</option>
              </select>
            </label>
            <label>
              Temporal mode
              <select
                value={p.mode}
                onChange={(e) => setPredicate(i, { mode: e.target.value })}
              >
                {TEMPORAL_MODES.map((m) => (
                  <option key={m}>{m}</option>
                ))}
              </select>
            </label>
            <label>
              Evidence requirement
              <input
                value={p.evidence}
                onChange={(e) => setPredicate(i, { evidence: e.target.value })}
              />
            </label>
          </fieldset>
        ))}
        <button
          type="button"
          onClick={() =>
            setPredicates([
              ...predicates,
              {
                predicate_id: "",
                definition: "",
                subject: "",
                subjectRef: null,
                object: "",
                objectRef: null,
                literal: "",
                cardinality: "many",
                mode: "point",
                evidence: "source_locator",
              },
            ])
          }
        >
          Add a predicate
        </button>
      </fieldset>
      <label>
        Compatibility declaration
        <select value={plan} onChange={(e) => setPlan(e.target.value)}>
          {PLANS.map((k) => (
            <option key={k}>{k}</option>
          ))}
        </select>
      </label>
      {plan === "BreakingMigration" && (
        <fieldset>
          <legend>The exact migration declaration</legend>
          <label>
            Migration ID
            <input value={planId} onChange={(e) => setPlanId(e.target.value)} />
          </label>
          <label>
            Migration version
            <input
              value={planVersion}
              onChange={(e) => setPlanVersion(e.target.value)}
            />
          </label>
          <label>
            Migration digest
            <input
              value={planDigest}
              onChange={(e) => setPlanDigest(e.target.value)}
            />
          </label>
        </fieldset>
      )}
      <label>
        Budget root
        <input
          value={budgetRoot}
          onChange={(e) => setBudgetRoot(e.target.value)}
        />
      </label>
      <label>
        Reason
        <input value={reason} onChange={(e) => setReason(e.target.value)} />
      </label>
      <CommandReview
        client={client}
        label={
          base
            ? "Review the revision command"
            : "Review the registration command"
        }
        disabled={!moduleId || !version || !reason || !budgetRoot}
        build={() =>
          prepare(
            client,
            scope,
            purpose,
            operation,
            path,
            base ? moduleId : null,
            document() as unknown as CommandJson,
            reason,
            budgetRoot,
          )
        }
        onSent={onSent}
      />
    </fieldset>
  );
}
