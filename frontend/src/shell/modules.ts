// The workbench modules, as [route key, label]. The server owns the list
// (engine.workbench.routes.MODULES) and serves it in the shell page as the
// JSON element `#workbench-modules`; the client declares no copy of it.
export type WorkbenchModule = readonly [key: string, label: string];

export const MODULES_ELEMENT = "workbench-modules";

/** The served module list; malformed or missing JSON yields no modules. */
export function servedModules(doc: Document): readonly WorkbenchModule[] {
  const text = doc.getElementById(MODULES_ELEMENT)?.textContent;
  if (!text) return [];
  try {
    const value: unknown = JSON.parse(text);
    if (
      Array.isArray(value) &&
      value.every(
        (pair: unknown) =>
          Array.isArray(pair) &&
          pair.length === 2 &&
          pair.every((part: unknown) => typeof part === "string" && part),
      )
    )
      return Object.freeze(
        value.map((pair: [string, string]) =>
          Object.freeze([pair[0], pair[1]] as const),
        ),
      );
  } catch {
    // An unreadable list is no list: the server-rendered links remain.
  }
  return [];
}
