// Builds the assets into dist/ (or the directory given): the shell, the account
// forms, and what the shell loads only when a module that needs it is open.
//
// An asset that holds components runs in the page of the shell, with the shell's
// own React: a second one would have hooks and contexts of its own. So what it
// takes from `src/shell/shared.ts`, and what JSX compiles to, is not built into
// it: it is imported from the running shell, which exports `shared.ts` whole. A
// module is loaded once for each URL, so this is the one that runs.
import { build, type Plugin } from "esbuild";

const SHELL = "/workbench/assets/workbench.js";
const options = {
  bundle: true,
  minify: true,
  format: "esm",
  target: "es2022",
  legalComments: "linked", // served beside the asset, which names the file
  outdir: process.argv[2] ?? "dist",
} as const;
const fromShell: Plugin = {
  name: "from-shell",
  setup: ({ onResolve }) => {
    onResolve({ filter: /\/shell\/shared\.ts$|^react\/jsx-runtime$/ }, () => ({
      path: SHELL,
      external: true,
    }));
    // A module with hooks of its own would bring a second React with it.
    onResolve({ filter: /^react(-dom)?(\/client)?$/ }, ({ importer }) => ({
      errors: [{ text: `Take it from src/shell/shared.ts: ${importer}` }],
    }));
  },
};

await build({
  ...options,
  entryPoints: {
    workbench: "src/index.tsx",
    account: "src/account.ts",
    "record-views": "src/catalog/record-views.ts",
  },
});
await build({
  ...options,
  entryPoints: { "record-panel": "src/catalog/record-panel.tsx" },
  plugins: [fromShell],
});
