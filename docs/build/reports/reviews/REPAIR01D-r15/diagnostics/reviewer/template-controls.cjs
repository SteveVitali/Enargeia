const {chromium}=require('./tree/frontend/node_modules/playwright');
const {readFileSync}=require('node:fs');
const {resolve}=require('node:path');
const assert=require('node:assert/strict');
(async()=>{const browser=await chromium.launch();try{
 assert.equal(browser.version(),'156.0.8078.4');
 for(const name of ['head','before','narrow']){
  const p=await browser.newPage();const html=resolve(__dirname,'render-controls',name,'form.html');
  await p.setContent(readFileSync(html,'utf8')); const field=p.locator('[type=password]');
  for(const [which,value,wanted] of [['ASCII','x'.repeat(128),true],['scalar','🌠'.repeat(128),name==='head']]){
   await field.fill('');await field.focus();await p.keyboard.insertText(value);
   const result=(await field.inputValue())===value;assert.equal(result,wanted);
   console.log(name,which,result?'exact input preserved':'EXPECTED COMPARISON FAILED: native input truncated',html);
  } await p.close();
 }
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1})
