const {createRequire} = require('node:module');
const {resolve,dirname} = require('node:path');
const {readFileSync} = require('node:fs');
const {createHash} = require('node:crypto');
const from = createRequire(resolve('frontend/package.json'));
const {chromium} = from('playwright');
const {build} = from('esbuild');
(async()=>{
  const file=readFileSync(resolve(dirname(__filename),'reviewer-reentrancy.mjs'),'utf8');
  const body=file.slice(file.indexOf('const initial ='));
  const shim=`
const assert = {
 equal(a,b,message){if(a!==b)throw Error((message || 'strict equality')+' actual='+a+' expected='+b)},
 ok(a){if(!a)throw Error('expected truthy')},
 deepEqual(a,b){if(JSON.stringify(a)!==JSON.stringify(b))throw Error('content mismatch')}
};
`;
  const bundle = await build({stdin:{contents:
    'import {WorkbenchClient} from "./src/client.ts";\nwindow.probe = async mode => {\n'+shim+body+'\n};',
    resolveDir:resolve('frontend')},format:'iife',platform:'browser',bundle:true,write:false});
  const bytes=bundle.outputFiles[0].contents;
  console.log('intact client plus probe bundle SHA256',createHash('sha256').update(bytes).digest('hex'));
  const browser=await chromium.launch();
  try {
    console.log('Chromium',browser.version());
    const page=await browser.newPage();
    page.on('console', m=>console.log(m.text()));
    await page.addScriptTag({content:Buffer.from(bytes).toString('utf8')});
    for(const mode of ['notice','body-cancel']){
      try { await page.evaluate(mode=>window.probe(mode),mode);console.log(mode,'PASS'); }
      catch(e){console.log(mode,e.message);process.exitCode=1;}
    }
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=2})
