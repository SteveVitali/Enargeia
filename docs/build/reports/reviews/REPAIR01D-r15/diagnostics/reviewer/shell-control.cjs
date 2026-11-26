const {readFileSync,writeFileSync,mkdirSync,copyFileSync}=require('node:fs');
const {execFileSync}=require('node:child_process');
const {resolve}=require('node:path');
const {createRequire}=require('node:module');
const {createHash}=require('node:crypto');
const assert=require('node:assert/strict');
const tree=resolve(__dirname,'tree'),deps=resolve(tree,'frontend/node_modules'),req=createRequire(resolve(tree,'frontend/package.json'));
const path='frontend/src/index.tsx',head=readFileSync(resolve(tree,path),'utf8');
const before=execFileSync('git',['show','52d1128498cb6748feb27ace747888e1ca0704fd:'+path],{cwd:tree,encoding:'utf8'});
const variants={head,before,misdirected:head.replace('encodeURIComponent(location.pathname)','encodeURIComponent("/workbench")')};
assert.notEqual(variants.misdirected,head);
(async()=>{const b=await req('playwright').chromium.launch();try{
assert.equal(b.version(),'156.0.8078.4');
for(const [name,source] of Object.entries(variants)){
 const dir=resolve(__dirname,'shell-control',name);mkdirSync(dir,{recursive:true});
 for(const file of ['client.ts','wire.generated.ts','workbench.css'])copyFileSync(resolve(tree,'frontend/src',file),resolve(dir,file));
 writeFileSync(resolve(dir,'index.tsx'),source);
 req('esbuild').buildSync({entryPoints:[resolve(dir,'index.tsx')],jsx:'automatic',bundle:true,minify:true,format:'esm',target:'es2022',nodePaths:[deps],outfile:resolve(dir,'dist/workbench.js')});
 const bytes=readFileSync(resolve(dir,'dist/workbench.js'));
 const p=await b.newPage();await p.route('**/*',route=>{
  const url=new URL(route.request().url());
  if(url.pathname.endsWith('.js'))return route.fulfill({contentType:'text/javascript',body:bytes});
  if(url.pathname.endsWith('/registration'))return route.fulfill({status:401,contentType:'application/problem+json',body:JSON.stringify({type:'urn:enargeia:engine:error',status:401,code:'unauthenticated',detail:'Unavailable',request_id:'fixture',operation_id:'arch_c01_4',retryable:false,next_operation_ids:[],field_errors:[]})});
  return route.fulfill({contentType:'text/html',body:'<meta name="csrf-token" content="fixture"><div id="workbench" data-realm="fixture" data-scope="fixture" data-catalog-stage="O208" data-catalog-version="fixture"></div><script type="module" src="/shell.js"></script>'});
 });
 await p.goto('http://localhost/workbench/evaluation');
 await p.getByRole('status').filter({hasText:'Session ended'}).waitFor();
 const link=p.getByRole('link',{name:'Sign in again',exact:true});
 const target=await link.count()?await link.getAttribute('href'):null;
 const expected='/signin?next=%2Fworkbench%2Fevaluation';assert.equal(target===expected,name==='head');
 console.log(name,dir,'served',createHash('sha256').update(bytes).digest('hex'),'401 banner intact','destination',JSON.stringify(target),'comparison',target===expected?'pass':'expected failure');
 await p.close();
}
}finally{await b.close()}})().catch(e=>{console.error(e);process.exitCode=1});
