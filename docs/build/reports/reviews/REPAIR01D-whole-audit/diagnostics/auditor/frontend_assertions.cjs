const cp=require('node:child_process');
const fs=require('node:fs');
const path=require('node:path');
const root=fs.realpathSync(process.cwd());
const ts=require(path.join(root,'frontend/node_modules/typescript'));
function extract(file, source) {
  const ast=ts.createSourceFile(file,source,ts.ScriptTarget.Latest,true);
  const statements=[];
  const printer=ts.createPrinter({removeComments:true});
  function check(node){
    if(ts.isExpressionStatement(node)){
      const name=node.expression.getText(ast).replace(/^await\s+/,'');
      if(/^(?:assert\.|expect[.(])/.test(name)){
        statements.push(printer.printNode(ts.EmitHint.Unspecified,node,ast));return;
      }
    }
    ts.forEachChild(node,check);
  }
  check(ast);return statements;
}
const rows=[];
for(const file of ['frontend/tests/client.test.ts','frontend/tests/shell.spec.ts']){
  const before=extract(file,cp.execFileSync('git',['show','aaeb1491:'+file],{encoding:'utf8'}));
  const after=extract(file,fs.readFileSync(file,'utf8'));let from=0;
  for(const item of before){const pos=after.indexOf(item,from);if(pos<0)throw Error('missing statement '+item);from=pos+1;}
  rows.push({file,original:before.length,final:after.length,allOriginalInOrder:true});
}
console.log(JSON.stringify(rows));
