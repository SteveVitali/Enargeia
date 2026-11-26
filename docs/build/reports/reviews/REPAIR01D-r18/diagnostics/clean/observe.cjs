const assert = require('node:assert/strict');
const {spawn} = require('node:child_process');
const {createInterface} = require('node:readline');
const {once} = require('node:events');
const path = require('node:path');
const fs = require('node:fs');
const {createHash, randomUUID} = require('node:crypto');
const {createRequire} = require('node:module');
const req = createRequire(path.resolve('frontend/package.json'));
const {chromium} = req('playwright');
const axe = req('axe-core');
const sha = b=>createHash('sha256').update(b).digest('hex');
const mode = process.argv[2];
async function run() {
  const fixture = path.resolve('tests/engine/admin/admin01a1/browser_fixture.py');
  const child = spawn(path.resolve('.venv/bin/python'), ['-u',fixture], {stdio:['pipe','pipe','inherit']});
  const exited = once(child,'close');
  const pipe = createInterface({input:child.stdout})[Symbol.asyncIterator]();
  async function read(){const v=await pipe.next();assert(!v.done);return JSON.parse(v.value);}
  const {origin}=await read();assert.equal(new URL(origin).hostname,'localhost');
  const browser=await chromium.launch();
  try {
    assert.equal(browser.version(),'156.0.8078.4');
    const ctx=await browser.newContext({serviceWorkers:'block'});
    const p=await ctx.newPage();p.setDefaultTimeout(6000);
    const fixtureCSS=fs.readFileSync(path.join(__dirname,'css',mode,'compiled.css'));
    console.log(JSON.stringify({mode,browser:browser.version(),playwright:req.resolve('playwright'),fixture,css:sha(fixtureCSS)}));
    await ctx.route('**/*',async route=>{
      const u=new URL(route.request().url());assert.equal(u.origin,origin);
      if(mode!=='intact' && u.pathname==='/workbench/assets/workbench.css') {
        return route.fulfill({status:200,contentType:'text/css',body:fixtureCSS});
      }
      return route.continue();
    });
    const hits=[];
    const go=r=>p.goto(origin+r,{waitUntil:'networkidle'});
    const mail=randomUUID()+'@example.invalid',pass=randomUUID();
    async function submit(name){
      const [response]=await Promise.all([p.waitForResponse(r=>r.request().isNavigationRequest()&&r.request().method()==='POST'),p.getByRole('button',{name,exact:true}).click()]);
      await p.waitForLoadState('networkidle'); return response;
    }
    async function delivery(route){child.stdin.write(JSON.stringify({op:'delivery',mailbox:mail,path:route})+'\n');return (await read()).code;}
    await go('/signup');await p.getByLabel('Email').fill(mail);await p.getByLabel('Password',{exact:true}).fill(randomUUID());
    assert.equal((await submit('Create your account')).status(),202);
    await go('/verify');await p.getByLabel('Verification code').fill(await delivery('/verify'));
    assert.equal((await submit('Verify your mailbox')).status(),200);
    await go('/recover');await p.getByLabel('Email').fill(mail);
    assert.equal((await submit('Request password-setting code')).status(),202);
    await go('/recover');await p.getByLabel('Password-setting code',{exact:true}).fill(await delivery('/recover'));
    await p.getByLabel('New password',{exact:true}).fill(pass);
    assert.equal((await submit('Set password')).status(),200);
    const pathTo='/workbench/catalog';
    await go(pathTo);
    assert.equal(new URL(p.url()).searchParams.get('next'),pathTo);
    const another=await ctx.newPage();await another.goto(origin+'/workbench/operations');await another.close();
    const records=[];
    async function measure(state,requestLabel) {
      await p.waitForFunction(()=>document.styleSheets[0]?.cssRules.length>0);
      for(const [width,scale] of [[320,1],[800,2]]) {
        await p.setViewportSize({width,height:900});
        const rec=await p.evaluate(({scale,requestLabel})=>{
          document.documentElement.style.fontSize=scale*100+'%';
          const el=document.querySelector('[role=alert] span');
          const container=el?.parentElement?.getBoundingClientRect();
          const bounds=[];
          if(el){const node=el.firstChild;for(let i=0;i<node.length;i++){
            const r=new Range();r.setStart(node,i);r.setEnd(node,i+1);
            const rect=r.getBoundingClientRect();bounds.push(rect);
          }}
          const relevant=[...document.querySelectorAll('input:not([type=hidden]),button:not([hidden]),nav a,main>a')].filter(e=>e.getClientRects().length);
          return {width:innerWidth,doc:document.documentElement.scrollWidth,font:getComputedStyle(document.body).fontSize,
            targets:relevant.map(e=>{const r=e.getBoundingClientRect();return [Math.round(r.width),Math.round(r.height)]}),
            complete:!el||el.textContent===requestLabel,
            idContained:!el||bounds.every(r=>r.left>=container.left&&r.right<=container.right&&r.top>=container.top&&r.bottom<=container.bottom),
            rightmost:el?Math.max(...bounds.map(r=>r.right)):null,alertRight:container?.right,lineCount:el?new Set(bounds.map(r=>r.top)).size:null,
            focused:document.activeElement?.getAttribute('role'),wrap:el&&getComputedStyle(el).overflowWrap};
        },{scale,requestLabel});
        assert.equal(rec.width,width);assert.equal(rec.font,16*scale+'px');assert(rec.complete);
        assert(rec.targets.length>0&&rec.targets.every(([w,h])=>w>=44&&h>=44));
        await p.evaluate(axe.source);
        const violations=await p.evaluate(async()=>(await window.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}})).violations.map(v=>v.id));
        records.push({state,...rec,violations});console.log(JSON.stringify({state,...rec,violations}));assert.deepEqual(violations,[]);
      }
    }
    await measure('form');
    await p.getByLabel('Email').fill(mail);await p.getByLabel('Password',{exact:true}).fill(randomUUID());
    const bad=await submit('Sign in');assert.equal(bad.status(),401);
    assert(bad.headers()['cache-control'].includes('no-store'));
    const responseBody=await bad.body(), label=responseBody.toString().match(/Request ID: req_[0-9a-f]{32}(?=<)/)?.[0];assert(label);
    console.log(JSON.stringify({errorHtmlSHA256:sha(responseBody),bytes:responseBody.length}));
    const alert=p.getByRole('alert');assert.equal(await alert.getAttribute('data-code'),'authentication_failed');
    assert(await alert.evaluate(e=>e===document.activeElement));assert.equal(await p.getByLabel('Password',{exact:true}).inputValue(),'');assert((await p.getByLabel('Email').inputValue())===mail);
    await measure('retry',label);
    const guidance=p.getByRole('link',{name:'We could not sign you in. Check your details or use account recovery.'});
    assert.equal(await guidance.getAttribute('href'),'#account-form');
    await p.keyboard.press('Tab');assert(await guidance.evaluate(e=>e===document.activeElement));await p.keyboard.press('Enter');
    assert.equal(await p.evaluate(()=>document.activeElement.id),'account-form');
    for(const file of ['account.js','workbench.css']) {
      const bytes=await p.evaluate(async f=>Array.from(new Uint8Array(await (await fetch('/workbench/assets/'+f)).arrayBuffer())),file);
      const digest=sha(Buffer.from(bytes));
      assert.equal(digest,sha(file.endsWith('css')?fixtureCSS:fs.readFileSync(path.resolve('frontend/dist',file))));
      console.log(file,digest);
    }
    await p.getByLabel('Password',{exact:true}).fill(pass);assert.equal((await submit('Sign in')).status(),200);
    assert.equal(await p.getByRole('status').textContent(),'Signed in.');
    await measure('success');
    const cont=p.getByRole('link',{name:'Continue to workbench'});assert.equal(await cont.getAttribute('href'),pathTo);
    await cont.focus();await p.keyboard.press('Enter');await p.waitForURL(origin+pathTo);
    console.log('neighbors passed: genuine holder recovery, neutral rejection, focus/Enter retry, success, originating module');
    for(const rec of records) if(rec.state!=='retry')assert.equal(rec.doc,rec.width);
    const narrow=records.find(r=>r.state==='retry'&&r.width===320);
    assert(narrow.idContained&&narrow.doc===320,'320px retry must contain every request-label glyph inside alert and page');
    assert(records.every(r=>r.doc===r.width&&r.idContained),'all required states contain full label within layout');
  } finally {await browser.close();child.stdin.end();const [code]=await exited;assert.equal(code,0);}
}
run().catch(e=>{console.error(e.message);process.exitCode=1;});
