import assert from 'node:assert/strict'
import { pathToFileURL } from 'node:url'
import { resolve } from 'node:path'
const source = pathToFileURL(resolve(process.argv[3] || 'frontend/src/client.ts')).href
const { WorkbenchClient } = await import(source)
console.log('module', source)
const mode = process.argv[2]
assert.ok(['notice','body-cancel'].includes(mode))
const initial = {stage:'O208',version:'fixture-one'}
const replacement = {...initial,version:'fixture-two'}
let active = initial
let epoch = 'first'
let successor, finish, signal
let bodyRead
const pending = new Promise(resolve => { bodyRead = resolve })
const result = body => new Response(JSON.stringify(body), {headers:{'Content-Type':'application/json'}})
function replaceBinding() {
  active = replacement
  client.reset('same-scope','same-token',active)
  successor = client.registration()
  successor.catch(() => {})
}
let cancels = 0
const client = new WorkbenchClient('same-scope','same-token',async (path, init) => {
  if (path !== '/workbench/registration')
    return new Response(new ReadableStream({
      pull() { bodyRead() },
      cancel() {
        cancels++
        if (mode === 'body-cancel') replaceBinding()
      }
    },{highWaterMark:0}), {headers:{'Content-Type':'application/json'}})
  const value = {...active, policy_epoch:epoch,items:[]}
  if (active === replacement) {
    signal = init.signal
    await new Promise(resolve => { finish = resolve })
  }
  return result(value)
},initial)
await client.registration()
const old = Promise.allSettled([client.capabilities()])
await pending
if (mode === 'notice') {
  const off = client.onAuthorityChange(() => { off(); replaceBinding() })
}
epoch = 'second'
const [transition] = await Promise.allSettled([client.registration()])
assert.ok(successor && signal && finish)
finish()
const [next] = await Promise.allSettled([successor])
const describe = r => r.status === 'fulfilled' ? r.value : [r.reason.status, r.reason.message]
console.log(JSON.stringify({mode, cancelledBodies:cancels, old:describe((await old)[0]), transition:describe(transition), replacement:describe(next), replacementSignalAborted:signal.aborted, observation:client.observation('registration')?.status}))
assert.equal(cancels,1)
assert.equal(transition.status,'rejected')
assert.equal(signal.aborted,false,'replacement started after reset must retain its transport')
assert.equal(next.status,'fulfilled','independent valid replacement must complete')
assert.deepEqual(next.value,{...replacement,policy_epoch:epoch,items:[]})
assert.equal(client.observation('registration')?.status,200)
client.dispose()
