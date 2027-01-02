import { createRoot } from "react-dom/client";
import { servedModules } from "./shell/modules.ts";
import { Shell } from "./shell/shell.tsx";
import { WorkbenchClient } from "./workbench-client.ts";
import "./workbench.css";

// For the components that are loaded on demand (`build.ts`).
export * from "./shell/shared.ts";

const root = document.getElementById("workbench");
if (root) {
  const csrf =
    document.querySelector<HTMLMetaElement>('meta[name="csrf-token"]')
      ?.content ?? "";
  const client = new WorkbenchClient(
    [root.dataset.realm, root.dataset.scope].join("/"),
    csrf,
    fetch,
    {
      stage: root.dataset.catalogStage ?? "",
      version: root.dataset.catalogVersion ?? "",
    },
  );
  createRoot(root).render(
    <Shell root={root} client={client} modules={servedModules(document)} />,
  );
}
