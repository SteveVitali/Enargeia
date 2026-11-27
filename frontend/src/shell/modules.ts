// The workbench modules, as [route key, label]. The server owns the list
// (engine.workbench.routes.MODULES) and serves it in the shell page as the
// JSON element `#workbench-modules`; the client declares no copy of it.
export type WorkbenchModule = readonly [key: string, label: string];

export const MODULES_ELEMENT = "workbench-modules";

/** A route key: lower-case letters, digits and hyphens, starting with a letter. */
const ROUTE_KEY = /^[a-z][a-z0-9-]*$/;

/**
 * The served module list, or `null` when it is missing or malformed: not a
 * non-empty JSON array of [key, label] string pairs, a key that is not a route key, a
 * repeated key, or an empty label. The shell replaces the server-rendered
 * navigation when it mounts, so it reports a `null` list as an unknown state
 * instead of showing no modules.
 */
export function servedModules(
  doc: Document,
): readonly WorkbenchModule[] | null {
  const text = doc.getElementById(MODULES_ELEMENT)?.textContent;
  if (!text) return null;
  let value: unknown;
  try {
    value = JSON.parse(text);
  } catch {
    return null;
  }
  if (!Array.isArray(value) || !value.length) return null;
  const keys = new Set<string>();
  for (const pair of value as unknown[]) {
    if (
      !Array.isArray(pair) ||
      pair.length !== 2 ||
      typeof pair[0] !== "string" ||
      typeof pair[1] !== "string" ||
      !ROUTE_KEY.test(pair[0]) ||
      !pair[1] ||
      keys.has(pair[0])
    )
      return null;
    keys.add(pair[0]);
  }
  return Object.freeze(
    (value as [string, string][]).map((pair) =>
      Object.freeze([pair[0], pair[1]] as const),
    ),
  );
}
