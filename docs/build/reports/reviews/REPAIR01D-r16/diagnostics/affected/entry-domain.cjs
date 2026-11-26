const {createRequire}=require("node:module"),path=require("node:path");
const {readFileSync}=require("node:fs");
const {chromium}=createRequire(path.join(process.cwd(),"frontend/package.json"))("playwright");
const assert=require("node:assert/strict");
(async()=>{const b=await chromium.launch();try{
 const ctx=await b.newContext({permissions:["clipboard-read","clipboard-write"]});
 const p=await ctx.newPage();
 const domain=[["TAB","\t"],["NUL","\0"],["VT","\u000b"],["NEL","\u0085"],["LS","\u2028"],["PS","\u2029"],["CR","\r"],["LF","\n"],["CRLF","\r\n"],["astral","🌗"]];
 const html=readFileSync(path.join(__dirname,"variants/signup-head.html"));
 await p.route("http://localhost:18334/**",r=>{
  const name=new URL(r.request().url()).pathname;
  if(name.endsWith(".js")||name.endsWith(".css"))return r.fulfill({path:path.resolve("frontend/dist",path.basename(name))});
  return r.fulfill({contentType:"text/html; charset=utf-8",body:html});
 });
 for(const [label,sep] of domain){
  await p.goto("http://localhost:18334/signup");
  const f=p.getByLabel("Password",{exact:true});
  const sample="source entry "+sep+" tail value";
  const check=async()=>f.evaluate((field,v)=>({exact:field.value===v,valid:field.checkValidity(),custom:field.validity.customError}),sample);
  await f.focus();await p.keyboard.insertText(sample);const insert=await check();await f.fill("");
  const clipboardExact=await p.evaluate(async s=>{await navigator.clipboard.writeText(s);return await navigator.clipboard.readText()===s;},sample);
  await f.focus();await p.keyboard.press(process.platform==="darwin"?"Meta+v":"Control+v");const paste=await check();
  const assignment=await f.evaluate((field,v)=>{field.value=v;field.dispatchEvent(new InputEvent("input",{bubbles:true,inputType:"insertReplacementText",data:v}));return {exact:field.value===v,valid:field.checkValidity(),custom:field.validity.customError}},sample);
  console.log(label,JSON.stringify({insert,clipboardExact,paste,assignment}));
 }
}finally{await b.close()}})().catch(e=>{console.error(e.message);process.exitCode=1});
