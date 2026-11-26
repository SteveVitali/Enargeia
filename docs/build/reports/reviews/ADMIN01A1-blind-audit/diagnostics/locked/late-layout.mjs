import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {spawn} from 'node:child_process';
import {once} from 'node:events';
import {createInterface} from 'node:readline';
import {randomUUID} from 'node:crypto';
import assert from 'node:assert/strict';
const {chromium}=createRequire(resolve('package.json'))('playwright');
const project=resolve('..');
const proc=spawn(project+'/.venv/bin/python',['-u',project+'/tests/engine/admin/admin01a1/browser_fixture.py'],{cwd:project,stdio:['pipe','pipe','inherit']});
const done=once(proc,'close'),lines=createInterface({input:proc.stdout})[Symbol.asyncIterator]();
let browser;
try {
 const {origin}=JSON.parse((await lines.next()).value);

 browser=await chromium.launch();const page=await browser.newPage();
 for(const [width,size] of [[320,100],[720,200],[320,200]]){
 await page.setViewportSize({width,height:900});await page.goto(origin+'/signup');
 await page.waitForFunction(()=>document.querySelector('link[rel="stylesheet"]').sheet?.cssRules.length);
 const result=await page.evaluate(n=>{document.documentElement.style.fontSize=n+'%';return {width:innerWidth,root:document.documentElement.scrollWidth,font:getComputedStyle(document.documentElement).fontSize,email:document.querySelector('input[type=email]').getBoundingClientRect().width}},size);
 console.log(JSON.stringify(result));
 }
}finally{await browser?.close();proc.stdin.end();const [status,signal]=await done;assert.equal(status,0);assert.equal(signal,null)}
