// Prints every string literal, template chunk and JSX text in the given
// TypeScript sources as JSON lines {file, line, text}. Run from frontend/.
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";

// The TypeScript of the frontend being scanned (the working directory).
const ts = createRequire(process.cwd() + "/")("typescript");

for (const file of process.argv.slice(2)) {
  const text = readFileSync(file, "utf8");
  const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true,
    file.endsWith(".tsx") ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
  const visit = (node) => {
    if (ts.isStringLiteralLike(node) || ts.isJsxText(node) || ts.isTemplateHead(node) ||
        ts.isTemplateMiddle(node) || ts.isTemplateTail(node)) {
      const line = source.getLineAndCharacterOfPosition(node.getStart()).line + 1;
      console.log(JSON.stringify({ file, line, text: node.text ?? node.getText() }));
    }
    ts.forEachChild(node, visit);
  };
  visit(source);
}
