// Splits frontend/tests/unit/client.test.ts into behaviour files (scratch tool for CODEORG13B).
// Moves each test statement verbatim; renames the shared helpers by symbol; replaces the
// listed wire literals and the inline flush/document fakes; writes nothing else.
import ts from "/Users/stevenvitali/Enargeia-wt/codeorg13b/frontend/node_modules/typescript/lib/typescript.js";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
const [, , frontend, assignPath, renamesOut] = process.argv;
const srcPath = join(frontend, "tests/unit/client.test.ts");
const text = readFileSync(srcPath, "utf8");
const program = ts.createProgram([srcPath], { allowImportingTsExtensions: true, noEmit: true, module: ts.ModuleKind.ESNext, moduleResolution: ts.ModuleResolutionKind.Bundler, target: ts.ScriptTarget.ES2022 });
const checker = program.getTypeChecker();
const sf = program.getSourceFile(srcPath);
const line = (p) => sf.getLineAndCharacterOfPosition(p).line + 1;
const RENAME = { wire: "emptyCapabilityPage", json: "jsonResponse", settle: "flushMacrotasks", racing: "racingRegistrationPoll", staleToken: "staleTokenRefusal", barrier: "deferred", turn: "nextMacrotask", pollDocument: "visibleDocument", pollPage: "registrationResponse", summary: "terminalObservation", visibleAgain: "dispatchVisibilityChange", delayedResponse: "responseWithRetryAfter" };
const KEEP = ["observeFailure", "failureDetails", "dependencyProblem", "dependencyRefusal", "pollBinding", "capacityProblem", "requestLimited", "unexpected"];
// top-level helper declarations
const helperDecls = new Map(); // decl node -> new name
for (const st of sf.statements) {
  const decls = ts.isVariableStatement(st) ? st.declarationList.declarations : ts.isFunctionDeclaration(st) ? [st] : [];
  for (const d of decls) { const n = d.name.getText(); if (n in RENAME) helperDecls.set(d, RENAME[n]); else if (KEEP.includes(n)) helperDecls.set(d, n); }
}
const edits = []; // [start, end, replacement]
const usedHelpers = new Map(); // statement start line -> Set(new names)
let current = null;
function visit(node) {
  if (ts.isIdentifier(node)) {
    const sym = checker.getSymbolAtLocation(node);
    const decl = sym?.declarations?.[0];
    if (decl && helperDecls.has(decl) && decl.name !== node) {
      const nn = helperDecls.get(decl);
      if (nn !== node.text) edits.push([node.getStart(), node.end, nn]);
      current?.add(nn);
    }
  } else if (ts.isStringLiteral(node)) {
    const parentIsImport = ts.isImportDeclaration(node.parent);
    if (!parentIsImport) {
      if (node.text === "arch_c01_4") { edits.push([node.getStart(), node.end, "capabilityRead.operation"]); current?.add("capabilityRead"); }
      else if (node.text === "/workbench/registration") { edits.push([node.getStart(), node.end, "REGISTRATION_PATH"]); current?.add("REGISTRATION_PATH"); }
      else if (node.text === "/v1/engine/capabilities?limit=200&cursor=c&filter_ref=ref") { edits.push([node.getStart(), node.end, "`${capabilityRead.path}?limit=200&cursor=c&filter_ref=ref`"]); current?.add("capabilityRead"); }
    }
  }
  ts.forEachChild(node, visit);
}
const assign = JSON.parse(readFileSync(assignPath, "utf8"));
const byLine = new Map();
for (const [file, v] of Object.entries(assign)) for (const l of v.lines) byLine.set(l, file);
const stmts = [];
for (const st of sf.statements) {
  const start = line(st.getStart());
  current = new Set();
  visit(st);
  stmts.push({ st, start, used: current });
}
// apply edits per statement (with full leading trivia so comments travel)
function render(st) {
  const s = st.getFullStart(), e = st.end;
  let out = text.slice(s, e);
  const mine = edits.filter(([a, b]) => a >= s && b <= e).sort((x, y) => y[0] - x[0]);
  for (const [a, b, r] of mine) out = out.slice(0, a - s) + r + out.slice(b - s);
  return out.replace(/^\s*\n/, "");
}
const WC = ["poll", "pollDelay", "PollRequest", "Observation", "ReadError", "retryDelay", "strictJSON", "WorkbenchClient"];
const TYPES = new Set(["PollRequest", "Observation"]);
const FAKES = new Set([...Object.values(RENAME), ...KEEP, "REGISTRATION_PATH", "flushMicrotasks"]);
const report = {};
for (const [file, v] of Object.entries(assign)) {
  const mine = stmts.filter((x) => byLine.get(x.start) === file);
  let body = mine.map((x) => render(x.st)).join("\n\n");
  // inline fakes that equal a shared helper
  body = body.replaceAll("await new Promise((resolve) => setImmediate(resolve));", "await nextMacrotask();");
  body = body.replaceAll("Object.assign(new EventTarget(), { hidden: false })", "visibleDocument()");
  const ids = new Set(body.match(/[A-Za-z_$][A-Za-z0-9_$]*/g));
  const fakes = [...FAKES].filter((n) => ids.has(n)).sort();
  const wc = WC.filter((n) => new RegExp(`\\b${n}\\b`).test(body.replace(/"(?:[^"\\]|\\.)*"|`(?:[^`\\]|\\.)*`/g, "")));
  const depth = file.split("/").length; // api/x.test.ts -> 2
  const up = "../".repeat(depth);
  const imports = [
    `// ${v.doc}`,
    `import assert from "node:assert/strict";`,
    `import { test } from "node:test";`,
    ...(ids.has("capabilityRead") ? [`import { capabilityRead } from "${up}../src/wire.generated.ts";`] : []),
    `import { ${wc.map((n) => (TYPES.has(n) ? `type ${n}` : n)).join(", ")} } from "${up}../src/workbench-client.ts";`,
    ...(fakes.length ? [`import { ${fakes.join(", ")} } from "${"../".repeat(depth - 1) || "./"}client-fakes.ts";`] : []),
  ];
  const out = imports.join("\n") + "\n\n" + body + "\n";
  mkdirSync(dirname(join(frontend, "tests/unit", file)), { recursive: true });
  writeFileSync(join(frontend, "tests/unit", file), out);
  report[file] = { tests: mine.map((x) => x.start), fakes, wc };
}
writeFileSync(renamesOut, JSON.stringify({ RENAME, KEEP, literalEdits: edits.filter(e=>!/^[A-Za-z]+$/.test(e[2])).length, identifierEdits: edits.filter(e=>/^[A-Za-z]+$/.test(e[2])).length, report }, null, 1));
