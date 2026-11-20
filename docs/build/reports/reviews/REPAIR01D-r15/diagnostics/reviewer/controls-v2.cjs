const assert=require('node:assert/strict');
const {readFileSync,writeFileSync,mkdirSync}=require('node:fs');
const {spawnSync,execFileSync}=require('node:child_process');
const {resolve}=require('node:path');const {createRequire}=require('node:module');
const tree=resolve(__dirname,'tree'),dependencies=resolve(tree,'frontend/node_modules'),req=createRequire(resolve(tree,'frontend/package.json'));
assert.equal(process.version,'v26.13.0');assert.equal(execFileSync('npm',['-v'],{encoding:'utf8'}).trim(),'11.20.0');
const current=readFileSync(resolve(tree,'frontend/src/client.ts'),'utf8');
const prior=execFileSync('git',['show','52d1128498cb6748feb27ace747888e1ca0704fd:frontend/src/client.ts'],{cwd:tree,encoding:'utf8'});
const from='undefined,\n        body.code,';
assert.equal(current.split(from).length,2);
const test=`
import {WorkbenchClient,ReadError} from './client.ts';
const variants=[
 [403,'Application/JSON; charset=utf-8','{"code":"fetch_metadata_required"}','fetch_metadata_required'],
 [403,'application/json','{"code":"csrf_rejected"}','csrf_rejected'],
 [403,'application/json','{"code":"origin_rejected"}',undefined],
 [403,'application/json','{"code":"csrf_rejected","extension":true}',undefined],
 [403,'application/json','{"code":"csrf_rejected","code":"csrf_rejected"}',undefined],
 [401,'application/json','{"code":"csrf_rejected"}',undefined],
 [503,'application/problem+json','{}',undefined],
 [403,'text/plain','{"code":"csrf_rejected"}',undefined],
 [403,'application/json',' '.repeat(2*1024*1024)+'{"code":"csrf_rejected"}',undefined]
];
for(const [status,media,body,code] of variants){
const client=new WorkbenchClient('sample','sample',async()=>new Response(body,{status,headers:{'Content-Type':media,'Retry-After':'4'}}),{stage:'O208',version:'fixture'});
let changes=0;client.onAuthorityChange(()=>{changes++});
try{await client.registration();throw Error('unexpected success')}catch(e){
 if(!(e instanceof ReadError)||e.status!==status||e.retryAfter!==4000||e.problem!==undefined||changes!==1||e.message!=='Read refused.')throw Error('unrelated envelope/lifetime failure');
 if(e.transportCode!==code)throw Error('EXPECTED-COMPARISON: closed transport guidance');
}finally{client.dispose()}
}
console.log('9 status/media/body boundaries with exact code, retirement, retry and closed message passed');
`;
for(const [name,body,negative] of [['head',current,false],['before',prior,true],['presentation-only',current.replace(from,'undefined,\n        undefined,'),true]]){
 const dir=resolve(__dirname,'transport-control-v2',name);mkdirSync(dir,{recursive:true});
 writeFileSync(resolve(dir,'client.ts'),body);writeFileSync(resolve(dir,'wire.generated.ts'),readFileSync(resolve(tree,'frontend/src/wire.generated.ts')));
 writeFileSync(resolve(dir,'probe.ts'),test);
 req('esbuild').buildSync({entryPoints:[resolve(dir,'probe.ts')],bundle:true,platform:'node',mainFields:['module','main'],format:'esm',nodePaths:[dependencies],outfile:resolve(dir,'probe.mjs')});
 const result=spawnSync(process.execPath,[resolve(dir,'probe.mjs')],{encoding:'utf8'});
 const expected=result.status===1 && result.stderr.includes('Error: EXPECTED-COMPARISON: closed transport guidance');
 console.log(name,resolve(dir,'client.ts'),require('node:crypto').createHash('sha256').update(body).digest('hex'),'exit',result.status,negative?expected:result.stdout.trim());
 if(negative)assert.ok(expected);else assert.equal(result.status,0,result.stderr);
}
