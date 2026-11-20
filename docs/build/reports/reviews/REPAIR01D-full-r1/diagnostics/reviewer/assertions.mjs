import {createRequire} from 'node:module';
import {readFileSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
const require=createRequire(resolve('frontend/package.json'));const ts=require('typescript');
for (const file of ['frontend/tests/client.test.ts','frontend/tests/shell.spec.ts']){
 const before=execFileSync('git',['show','aaeb1491:'+file],{encoding:'utf8'}),after=readFileSync(file,'utf8');
 function checks(src){
 const tree=ts.createSourceFile(file,src,ts.ScriptTarget.Latest,true),result=new Map();
 function visit(x){
 if(ts.isCallExpression(x)&&ts.isPropertyAccessExpression(x.expression) && ts.isIdentifier(x.expression.expression)&&x.expression.expression.escapedText==='assert'||ts.isCallExpression(x)&&ts.isIdentifier(x.expression)&&x.expression.escapedText==='expect'){
 const v=x.getText(tree).replace(/\s+/g,' ');result.set(v,(result.get(v)??0)+1);}
 ts.forEachChild(x,visit);}
 visit(tree);return result;}
 const left=checks(before),right=checks(after);const missing=[...left.entries()].filter(([e,n])=>(right.get(e)??0)<n);
 console.log(file,'prior expression occurrences',[...left.values()].reduce((a,b)=>a+b,0),'missing or syntactically edited',missing.length);
 for(const [e,n] of missing)console.log(e.slice(0,230),n,right.get(e));
 assert.equal(missing.length,0);
}

