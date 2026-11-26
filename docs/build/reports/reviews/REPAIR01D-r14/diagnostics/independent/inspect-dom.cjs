const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { chromium } = require(require.resolve('playwright',{paths:[join(process.cwd(),'frontend')]}));
(async () => {
 const browser = await chromium.launch();
 try {
  if(browser.version()!=='156.0.8078.4')throw Error(browser.version());
  const page = await browser.newPage({javaScriptEnabled:false});
  await page.route('**/*', route=>route.abort());
  const ids = {issuer:'req_review',escaped:'req_&<"',supplementary:'req_'+'🌍'.repeat(252),'carriage-return':'req_A\rB',nul:'req_A\0B',newline:'req_A\nB'};
  for(const [name,input] of Object.entries(ids)){
   await page.setContent(readFileSync(join(process.argv[2],name+'.html'),'utf8'));
   const output=await page.getByRole('status').getAttribute('data-request');
   const expected=input.replaceAll('\r','\n').replaceAll('\0','\uFFFD');
   if(output!==expected)throw Error('unexpected DOM comparison '+name);
   console.log(name, input===output?'exact match':'output differs',input===output?'':JSON.stringify(output));
  }
  console.log('browser',browser.version());
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
