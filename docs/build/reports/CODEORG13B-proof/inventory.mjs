// Assertion inventory: for every test registration, the normalized source of each assert.* call.
import ts from "/Users/stevenvitali/Enargeia-wt/codeorg13b/frontend/node_modules/typescript/lib/typescript.js";
import { readFileSync } from "node:fs";
const out = {};
for (const path of process.argv.slice(2)) {
  const sf = ts.createSourceFile(path, readFileSync(path, "utf8"), ts.ScriptTarget.Latest, true);
  const norm = (s) => s.replace(/\s+/g, " ").replace(/,\s*([)\]}])/g, "$1").replace(/\(\s+/g, "(").replace(/\s+\)/g, ")").replace(/\[\s+/g, "[").replace(/\s+\]/g, "]");
  const visitTop = (node) => {
    if (ts.isCallExpression(node) && ts.isIdentifier(node.expression) && node.expression.text === "test") {
      const a0 = node.arguments[0];
      const title = ts.isStringLiteralLike(a0) ? a0.text : a0.getText();
      const asserts = [];
      const walk = (n) => {
        if (ts.isCallExpression(n) && /^assert(\.|$)/.test(n.expression.getText())) asserts.push(norm(n.getText()));
        ts.forEachChild(n, walk);
      };
      ts.forEachChild(node, walk);
      (out[title] ??= []).push({ file: path.split("/tests/unit/")[1], asserts });
      return;
    }
    ts.forEachChild(node, visitTop);
  };
  visitTop(sf);
}
console.log(JSON.stringify(out));
