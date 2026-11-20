const {createRequire}=require('node:module');
const {spawn}=require('node:child_process');
const {createInterface}=require('node:readline');
const {once}=require('node:events');
const {randomUUID,createHash}=require('node:crypto');
const assert=require('node:assert/strict');
const path=require('node:path'),fs=require('node:fs');
const w=process.cwd(), local=createRequire(path.join(w,'frontend/package.json'));
const {chromium}=local('playwright'), axe=local('axe-core');
async function run(){
 const fixture=spawn(path.join(w,'.venv/bin/python'),['-u','tests/engine/admin/admin01a1/browser_fixture.py'],{stdio:['pipe','pipe','inherit']});
 const end=once(fixture,'close');
 const output=createInterface({input:fixture.stdout})[Symbol.asyncIterator]();
 const result=async()=>JSON.parse((await output.next()).value);
 const cmd=async (op,details)=>{fixture.stdin.write(JSON.stringify({op,...details})+'\n');return result();};
 let browser;
 try {
  const {origin}=await result();
  browser=await chromium.launch();
  assert.equal(browser.version(),'156.0.8078.4');
  const page=await browser.newPage();
  await page.route('**/*',route=>new URL(route.request().url()).origin===origin?route.continue():route.abort());
  const cases=[],violations=[];
  async function audit(name){
    await page.waitForFunction(()=>!!document.querySelector('link[rel=stylesheet]')?.sheet?.cssRules.length);
    await page.evaluate(axe.source);
    for(const [width,size] of [[320,100],[800,200]]){
      await page.setViewportSize({width,height:1000});await page.evaluate(n=>document.documentElement.style.fontSize=n+'%',size);
      const facts=await page.evaluate(async()=>{
        const visible=e=>e.getClientRects().length>0;
        const violations=(await window.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}})).violations.map(v=>v.id);
        return {width:document.documentElement.scrollWidth,font:parseFloat(getComputedStyle(document.documentElement).fontSize),targets:[...document.querySelectorAll('button,form input:not([type=hidden]),main>a:not(.skip),main nav a')].filter(visible).filter(e=>{const b=e.getBoundingClientRect();return b.width<44||b.height<44;}).map(e=>e.tagName),violations};
      });
      cases.push({name,width,size,...facts});
      if(facts.width>width||facts.font!==16*size/100||facts.targets.length||facts.violations.length)violations.push(cases.at(-1));
    }
    await page.evaluate(()=>document.documentElement.style.removeProperty('font-size'));
  }
  const go=async p=>page.goto(origin+p);
  const click=async name=>{await Promise.all([page.waitForNavigation(),page.getByRole('button',{name,exact:true}).click()]);};
  const id=randomUUID()+'@example.invalid', secret=randomUUID()+'𝄞';
  await go('/signup');await audit('signup');
  const fetched=await page.request.get(origin+'/workbench/assets/account.js');
  assert.deepEqual(await fetched.body(),fs.readFileSync(path.join(w,'frontend/dist/account.js')));
  console.log('served account.js',createHash('sha256').update(await fetched.body()).digest('hex'));
  await page.getByLabel('Email').fill(id);await page.getByLabel('Password',{exact:true}).fill(randomUUID());await click('Create your account');await audit('accepted');
  const verified=(await cmd('delivery',{mailbox:id,path:'/verify'})).code;
  await go('/verify');await audit('verify');await page.getByLabel('Verification code').fill(verified);await click('Verify your mailbox');
  await go('/recover');await audit('recover');await page.getByLabel('Email').fill(id);await click('Request password-setting code');
  const reset=(await cmd('delivery',{mailbox:id,path:'/recover'})).code;await go('/recover');await page.getByLabel('Password-setting code',{exact:true}).fill(reset);await page.getByLabel('New password').fill(secret);await click('Set password');
  await go('/signin?next=/workbench/catalog');await audit('signin');await page.getByLabel('Email').fill(id);await page.getByLabel('Password',{exact:true}).fill(randomUUID());await click('Sign in');await audit('signin-retry');
  await page.getByLabel('Password',{exact:true}).fill(secret);await click('Sign in');assert.equal(await page.getByRole('link',{name:'Continue to workbench'}).getAttribute('href'),'/workbench/catalog');
  await go('/workbench/reauth');await audit('reauth');await page.getByLabel('Password',{exact:true}).fill(secret);await click('Confirm your password');
  await go('/workbench/logout');await audit('logout');await click('Sign out');
  console.log('ordinary mounted account/retry and continuation passed; independent layout/axe observations',cases.length,'issues',JSON.stringify(violations));
  assert.equal(violations.length,0);
 }finally{if(browser)await browser.close();fixture.stdin.end();const [code]=await end;assert.equal(code,0);}
}
run().catch(e=>{console.error(e);process.exitCode=1;});
