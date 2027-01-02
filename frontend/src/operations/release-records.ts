// The two views over the release owner: generations in the operations module
// (ARCH-C04), where one is validated and published, and releases and the serving
// head in the knowledge module (ARCH-C05). A publication sends the whole candidate
// that is shown; the server compares it with what it recorded. Nothing stands in
// for a review: its decision, rubric and impact are blank.
import type { RecordConfig } from "../catalog/record-panel.tsx";

type Body = Readonly<Record<string, unknown>>;

const D201 = "urn:enargeia:phase2:D201:contracts:1";
const E201 = "urn:enargeia:phase2:E201:contracts:1";

const release = (manifest: Body) => ({
  schema_uri: D201,
  kind: "EngineReleaseManifest",
  id: manifest.release_id,
  version: "1",
  digest: manifest.manifest_digest,
});

// The control scope a manifest is published in.
const home = (manifest: Body | undefined) => {
  const attempt = manifest?.publish_attempt as
    | { participants?: readonly { scope_id?: unknown }[] }
    | undefined;
  return attempt?.participants?.[0]?.scope_id ?? "";
};

export const GENERATIONS: RecordConfig = {
  title: "Generations",
  intro:
    "A generation is what was built of the accepted assertions as of one set of commits. Validating it compares every row with what it recorded and makes one candidate. Publishing that candidate puts it at the serving head of this installation. It is then delivered to nobody. A generation is listed once it has a candidate; to validate a new one, enter the identifier that the indexes show.",
  unavailable:
    "Generations are unavailable: the release owner is not connected.",
  service: "the release publisher",
  families: { generations: [""] },
  commands: {
    arch_c04_4: "generations/{id}/validate",
    arch_c04_5: "generations/{id}/publish",
    arch_c04_6: "generations",
  },
  listed: true,
  idMember: "generation_id",
  filter: "Find by the identifier of a generation or a release",
  template: (operation, current) => {
    const manifest = current?.document;
    if (operation === "arch_c04_4")
      return {
        target_ref: current?.state.ref ?? {
          schema_uri: D201,
          kind: "GenerationManifest",
          id: "",
          version: null,
          digest: null,
        },
        checkpoint_ref: null,
        basis_refs: [],
      };
    if (operation === "arch_c04_5")
      return {
        release_manifest: manifest ?? null,
        review: {
          candidate_ref: manifest ? release(manifest) : null,
          decision: null,
          rubric_ref: null,
          readout_refs: [],
          impact_ref: null,
          remaining_obligation_refs: [],
        },
      };
    // The revision of the serving head is on its record: nothing guesses it here.
    const scopes = manifest?.scope_vector as readonly unknown[] | undefined;
    return {
      scope: scopes?.[0] ?? null,
      component_refs: [],
      expected_heads: [
        {
          scope_id: home(manifest),
          kind: "release_head",
          object_id: home(manifest),
          version: manifest?.expected_prior_release ?? null,
          revision: null,
        },
      ],
      validation_plan_ref: {
        schema_uri: E201,
        kind: "ValidationPlan",
        id: "row-query/1",
        version: null,
        digest: null,
      },
    };
  },
};

export const RELEASES: RecordConfig = {
  title: "Releases",
  intro:
    "What was published, the latest first, and which one is served. Each pins the commits, references and components that it was validated with. A release that may not be told now is not listed. Published does not mean delivered, and whether the stored rows still agree with a release is not checked here.",
  unavailable: "Releases are unavailable: the release owner is not connected.",
  service: "the release publisher",
  families: { releases: [""], "serving-heads": [""] },
  commands: { arch_c05_4: "releases/compare" },
  listed: true,
  idMember: "release_id",
  filter: "Find by the identifier of a release or a generation",
  // A serving head is a release: it opens among the releases.
  leads: ({ release_id: id }) =>
    typeof id === "string" ? { family: "releases", part: "", id } : null,
  // The release that is open, compared with the one it took the place of.
  template: (_operation, current, listed) => {
    const prior = current?.document.expected_prior_release;
    const before =
      typeof prior === "string"
        ? listed.find((one) => one.release_id === prior)
        : undefined;
    return {
      before_ref: before ? release(before) : null,
      after_ref: current ? release(current.document) : null,
      query_ref: null,
      temporal_mode: "as_published",
      max_rows: 500,
    };
  },
};
