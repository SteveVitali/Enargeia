// Server-renders the inspection, command and shell components in node:test. Node runs
// .ts but not JSX, so the components are bundled with the project's esbuild
// (React included, production build) into a CommonJS module in a scratch
// directory and loaded from there. Tests build elements with `createElement`
// and read static markup: no DOM, no effects.
import { build } from "esbuild";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import type { createElement as CreateElement } from "react";
import type { renderToStaticMarkup as RenderToStaticMarkup } from "react-dom/server";
import type * as Commands from "../../src/workbench-commands.ts";
import type * as Inspection from "../../src/workbench-inspection.ts";
import type { Shell as ShellComponent } from "../../src/shell/shell.tsx";

const FRONTEND = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

export type Rendered = typeof Inspection &
  typeof Commands & {
    createElement: typeof CreateElement;
    renderToStaticMarkup: typeof RenderToStaticMarkup;
    Shell: typeof ShellComponent;
  };

/** The bundled components (one build per call). */
export async function components(): Promise<Rendered> {
  const out = await build({
    stdin: {
      contents: [
        'export * from "./src/workbench-inspection.ts";',
        'export * from "./src/workbench-commands.ts";',
        'export { Shell } from "./src/shell/shell.tsx";',
        'export { createElement } from "react";',
        'export { renderToStaticMarkup } from "react-dom/server";',
      ].join("\n"),
      resolveDir: FRONTEND,
      loader: "ts",
    },
    bundle: true,
    write: false,
    format: "cjs",
    platform: "node",
    // The browser bundle's resolution (jsonc-parser's UMD build requires
    // relative files at run time; its ESM build does not).
    mainFields: ["module", "main"],
    jsx: "automatic",
    loader: { ".css": "empty" },
    define: { "process.env.NODE_ENV": '"production"' },
    logLevel: "silent",
  });
  const scratch = mkdtempSync(join(tmpdir(), "enargeia-render-"));
  try {
    const file = join(scratch, "components.cjs");
    writeFileSync(file, out.outputFiles[0]!.contents);
    return createRequire(file)(file) as Rendered;
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
}
