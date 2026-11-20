const {createRequire}=require("node:module");
const {readFileSync}=require("node:fs");
const assert=require("node:assert/strict"),path=require("node:path");
const req=createRequire(path.join(process.cwd(),"frontend/package.json"));
const {chromium}=req("playwright");
(async()=>{
const b=await chromium.launch();
try{
 const p=await b.newPage({viewport:{width:320,height:840}});
 for(const variant of ["head","before","one-column"]){
  const css=readFileSync("frontend/dist/workbench.css","utf8")+(variant==="one-column"?".account label{grid-template-columns:minmax(0,1fr)}":"");
  await p.route("http://localhost:18771/**",r=>{
   const name=new URL(r.request().url()).pathname;
   if(name.endsWith(".css"))return r.fulfill({contentType:"text/css",body:css});
   if(name.endsWith(".js"))return r.fulfill({contentType:"text/javascript",body:readFileSync("frontend/dist/account.js")});
   return r.fulfill({contentType:"text/html",body:readFileSync(path.join(__dirname,"variants",variant==="before"?"signup-before.html":"signup-head.html"))});
  });
  await p.goto("http://localhost:18771/signup");
  await p.waitForFunction(()=>document.styleSheets[0]?.cssRules.length>0);
  const g=await p.evaluate(()=>{
   const metric=()=>({viewport:innerWidth,scroll:document.documentElement.scrollWidth,inputRight:document.querySelector("input[type=password]").getBoundingClientRect().right});
   const ordinary=metric();document.documentElement.style.fontSize="200%";return {ordinary,doubled:metric()};
  });
  console.log(variant,JSON.stringify(g));assert.equal(g.ordinary.scroll,320);
  assert.equal(g.doubled.scroll,variant==="one-column"?320:375);
  await p.unroute("http://localhost:18771/**");
 }
}finally{await b.close()}
})().catch(e=>{console.error(e.message);process.exitCode=1});
