import type { ReactNode, RefObject } from "react";
import type { WorkbenchModule } from "./modules.ts";

// The modal palette: the modules whose label matches the shared search, then
// the matching operations it is given.
export function CommandPalette({
  modules,
  dialog,
  onClose,
  search,
  onSearch,
  children,
}: {
  modules: readonly WorkbenchModule[];
  dialog: RefObject<HTMLDialogElement | null>;
  onClose: () => void;
  search: string;
  onSearch: (search: string) => void;
  children: ReactNode;
}) {
  return (
    <dialog ref={dialog} onClose={onClose} aria-labelledby="palette-title">
      <h2 id="palette-title">Command palette</h2>
      <label>
        Find an operation or module
        <input
          type="search"
          value={search}
          onChange={(e) => onSearch(e.target.value)}
        />
      </label>
      <nav aria-label="Matching modules">
        {modules
          .filter(([, label]) =>
            label.toLowerCase().includes(search.toLowerCase()),
          )
          .map(([key, label]) => (
            <a key={key} href={"/workbench/" + key}>
              {label}
            </a>
          ))}
      </nav>
      {children}
      <button onClick={() => dialog.current?.close()}>Close palette</button>
    </dialog>
  );
}
