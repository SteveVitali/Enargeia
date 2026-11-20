const {createRequire}=require('node:module');
const {resolve}=require('node:path');
const {once}=require('node:events');
const {createInterface}=require('node:readline');
const {spawn}=require('node:child_process');
const {randomUUID}=require('node:crypto');
const assert=require('node:assert/strict');
const tree=resolve(__dirname,'tree'), local=createRequire(resolve(tree,'frontend/package.json'));
const {chromium}=local('playwright');
async function main(){
 const server=spawn(resolve(tree,'.venv/bin/python'),['-u',resolve(__dirname,'status-fixture.py')],{cwd:tree,stdio:['pipe','pipe','inherit']});
 const done=once(server,'close'), lines=createInterface({input:server.stdout})[Symbol.asyncIterator]();
 const read=async()=>JSON.parse((await lines.next()).value);
 let browser;
 try{
 const {origin}=await read(); const cmd=async v=>{server.stdin.write(JSON.stringify(v)+'\n');return read()};
 browser=await chromium.launch(); assert.equal(browser.version(),'156.0.8078.4');
 console.log('Chromium',browser.version(),'Playwright',local.resolve('playwright'));
 const ctx=await browser.newContext({viewport:{width:320,height:700},serviceWorkers:'block'});
 await ctx.route('**/*',r=>new URL(r.request().url()).origin===origin?r.continue():r.abort());
 const p=await ctx.newPage();
 const mail=randomUUID()+'@example.invalid', pass=randomUUID();
 const go=path=>p.goto(origin+path);
 const probe=async(name)=>{
  const el=p.locator('input[type=password]');
  await p.evaluate(local('axe-core').source);
  const ids=await p.evaluate(async()=> (await window.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21aa','wcag22aa']}})).violations.map(x=>x.id));
  console.log('account axe',name,JSON.stringify(ids));
  if(name==='signup')console.log('signup reveal controls',await p.getByRole('button',{name:/show|reveal/i}).count());
  const eventAllowed=await el.evaluate(e=>{const dt=new DataTransfer();dt.setData('text/plain','synthetic');return e.dispatchEvent(new ClipboardEvent('paste',{clipboardData:dt,cancelable:true,bubbles:true}))});
  assert.equal(eventAllowed,true);
  const report=[];
  for(const [key,ch] of Object.entries({ordinary:'q',supplementary:'🟡',combining:'\u0301',space:' ',tab:'\t',lineSeparator:'\u2028',paragraphSeparator:'\u2029',cr:'\r',lf:'\n',crlf:'\r\n',nul:'\u0000'})){
    const proposed='local boundary'+ch+'tail';
    const x=await el.evaluate((e,s)=>{e.value=s;return [e.value===s,e.validity.valid]},proposed);
    report.push([key,...x]);
  }
  console.log(name,await el.getAttribute('autocomplete'),JSON.stringify(report));
  for(const [n,valid] of [[14,false],[15,true],[128,true],[129,false]]){
   const v='🟡'.repeat(n);
   await el.fill('');await el.focus();await p.keyboard.insertText(v);
   assert.equal((await el.inputValue())===v,true);assert.equal(await el.evaluate(e=>e.validity.valid),valid);
  }
  assert.equal(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
 };
 await go('/signup'); await probe('signup'); await p.locator('[name=email]').fill(mail);
 await p.locator('[name=password]').fill(pass); await p.getByRole('button',{name:'Create your account'}).click();
 assert.equal(await p.locator('[role=status]').getAttribute('data-state'),'accepted');
 await go('/verify'); const v=await cmd({op:'delivery',mailbox:mail,path:'/verify'});
 await p.locator('[name=token]').fill(v.code);await p.getByRole('button').click();
 assert.equal(await p.locator('[role=status]').getAttribute('data-state'),'active');
 await go('/recover');await probe('recover');await p.locator('[name=email]').fill(mail);await p.getByRole('button',{name:'Request password-setting code'}).click();
 await go('/recover');const reset=await cmd({op:'delivery',mailbox:mail,path:'/recover'});
 const newpw=randomUUID(); await p.locator('[name=token]').fill(reset.code);await p.locator('[name=new_password]').fill(newpw); await p.getByRole('button',{name:'Set password'}).click();
 assert.equal(await p.locator('[role=status]').getAttribute('data-state'),'active');
 await go('/signin?next=%2Fworkbench%2Fevaluation');await probe('signin');await p.locator('[name=email]').fill(mail);await p.locator('[name=password]').fill(newpw);await p.getByRole('button',{name:'Sign in',exact:true}).click();
 assert.equal(await p.getByRole('link',{name:'Continue to workbench'}).getAttribute('href'),'/workbench/evaluation');
 await go('/workbench/reauth');await probe('reauth');await p.locator('[name=password]').fill(newpw);await p.getByRole('button').click();
 assert.equal(await p.locator('[role=status]').getAttribute('data-state'),'reauthenticated');
 await cmd({op:'enable',mailbox:mail,password:newpw});
 await go('/workbench/access');await p.getByText('Current registration checked.',{exact:true}).waitFor();
 const path=origin+'/workbench/registration';
 const first=p.waitForResponse(r=>r.url()===path && r.status()===404);
 await cmd({op:'deny_registration'});
 await p.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));
 const response=await first;const responseBody=await response.json();
 await p.getByText('Connection lost. Current registration is unknown.',{exact:true}).waitFor();
 console.log('intact expired-scope HTTP',response.status(),responseBody.code,response.headers()['content-type'],response.headers()['cache-control'],'observed',await p.getByRole('status').innerText(),'times',await p.locator('time').count());
 await cmd({op:'enable',mailbox:mail,password:newpw});await p.reload();await p.getByText('Current registration checked.',{exact:true}).waitFor();
 await p.route(path,r=>r.abort('connectionfailed'));
 await p.evaluate(()=>document.dispatchEvent(new Event('visibilitychange')));
 await p.getByText('Connection lost. Current registration is unknown.',{exact:true}).waitFor();
 console.log('actual failed fetch',await p.getByRole('status').innerText());
 console.log('All four rendered forms, normal holder lifecycle, validated destination and width boundaries checked.');
 }finally{await browser?.close();server.stdin.end();await done;}
}
main().catch(e=>{console.error(e);process.exitCode=1});
