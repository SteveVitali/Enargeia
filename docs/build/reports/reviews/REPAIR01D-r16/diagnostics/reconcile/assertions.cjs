const {createRequire}=require("node:module"),path=require("node:path"),{execFileSync}=require("node:child_process");
const requireFrontend=createRequire(path.resolve("frontend/package.json")), ts=requireFrontend("typescript");
const file="frontend/tests/shell.spec.ts";
const commits=["52d1128498cb6748feb27ace747888e1ca0704fd","071489fbb8002f6e433c18f0195fb787ca8228c0","e9535cd1e18c1c8bf30048ec291bc3cbb3acc3bd"];
function statements(commit){
 const doc=ts.createSourceFile(file,execFileSync("git",["show",commit+":"+file],{encoding:"utf8"}),ts.ScriptTarget.Latest,true);
 const printer=ts.createPrinter({removeComments:true});const matches=[];
 function walk(n){
  if(ts.isExpressionStatement(n)&& /^(?:await\s+)?expect\b/.test(n.getText(doc))){
   // Token stream retains every literal and operator, independent of trivia.
   const s=ts.createScanner(ts.ScriptTarget.Latest,true,ts.LanguageVariant.Standard,printer.printNode(ts.EmitHint.Expression,n.expression,doc));
   const tokens=[];while(s.scan()!==ts.SyntaxKind.EndOfFileToken)tokens.push(s.getTokenText());matches.push(JSON.stringify(tokens));
  }
  ts.forEachChild(n,walk);
 }
 walk(doc);return matches;
}
const current=statements(commits[2]);for(const c of commits.slice(0,2)){
 const old=statements(c);let i=0;for(const v of current)if(v===old[i])i++;
 console.log(c,"conserved in order",i,"of",old.length,"current",current.length);
 if(i!==old.length)process.exitCode=1;
}
