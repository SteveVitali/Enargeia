// The ontology families the server serves in the shell page as the JSON element
// `#workbench-ontology-families` (owner: engine.ontology): the eight horizon
// families H1–H8 (held ones marked) and the separate D1–D8 application map
// (D8 the cross-domain record/change service). The client declares no copy.
export type Horizon = readonly [id: string, label: string, held: boolean];
export type Application = readonly [
  id: string,
  title: string,
  horizons: readonly string[],
  crossDomainService: boolean,
];
export type Families = {
  readonly horizons: readonly Horizon[];
  readonly applications: readonly Application[];
};

export const FAMILIES_ELEMENT = "workbench-ontology-families";

const isText = (v: unknown): v is string => typeof v === "string" && !!v;

/** The served families, or `null` when the element is missing or malformed. */
export function servedFamilies(doc: Document): Families | null {
  const raw = doc.getElementById(FAMILIES_ELEMENT)?.textContent;
  if (!raw) return null;
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    return null;
  }
  if (
    typeof value !== "object" ||
    value === null ||
    Array.isArray(value) ||
    Object.keys(value).sort().join() !== "applications,horizons"
  )
    return null;
  const { horizons, applications } = value as Record<string, unknown>;
  const horizonOk =
    Array.isArray(horizons) &&
    horizons.length === 8 &&
    horizons.every(
      (h: unknown) =>
        Array.isArray(h) &&
        h.length === 3 &&
        isText(h[0]) &&
        isText(h[1]) &&
        typeof h[2] === "boolean",
    );
  const applicationOk =
    Array.isArray(applications) &&
    applications.every(
      (a: unknown) =>
        Array.isArray(a) &&
        a.length === 4 &&
        isText(a[0]) &&
        isText(a[1]) &&
        Array.isArray(a[2]) &&
        (a[2] as unknown[]).every(isText) &&
        typeof a[3] === "boolean",
    );
  if (!horizonOk || !applicationOk) return null;
  return value as Families;
}
