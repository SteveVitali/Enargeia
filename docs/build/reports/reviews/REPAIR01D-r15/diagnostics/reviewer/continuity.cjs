const ts=require('./tree/frontend/node_modules/typescript');
const {execFileSync}=require('node:child_process');
const {resolve}=require('node:path');
const assert=require('node:assert/strict');
const path='frontend/tests/shell.spec.ts';
const parse=ref=>{
 const body=execFileSync('git',['show',ref+':'+path],{cwd:resolve(__dirname,'tree'),encoding:'utf8'});
 const file=ts.createSourceFile(path,body,ts.ScriptTarget.Latest,true);
 const checks=[];
 function visit(n){
  if(ts.isExpressionStatement(n)&&/^(await\s+)?expect\s*[.(]/.test(n.getText(file)))checks.push(n.getText(file).replace(/\s+/g,''));
  ts.forEachChild(n,visit)
 }visit(file);return checks
};
const base=parse('52d1128498cb6748feb27ace747888e1ca0704fd'),head=parse('071489fbb8002f6e433c18f0195fb787ca8228c0');
let i=0;for(const claim of head)if(claim===base[i])++i;
assert.equal(i,base.length);console.log('Predecessor expressions',base.length,'matched in original order',i,'head expressions',head.length);
