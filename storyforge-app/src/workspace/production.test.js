import assert from 'node:assert/strict'
import {asset,combine,initial,advance,query,choices,profile,start,step,manuscript,validateForge} from './production.js'
import {receiptPage,aggregate} from './readers.js'

const slots=Array.from({length:78},(_,i)=>({n:i+1,lane:i%3+1,tension:3,turn:false,cast:[1],cause:i,
  plant:i===0?[1]:[],resolve:i===3?[1]:[]}))
const frame=asset('A',slots)
assert.throws(()=>asset('A',slots,[{n:1,causes:[1]}]))
assert.throws(()=>asset('A',[{...slots[0],resolve:[3]}]))
const joined=combine(frame,frame)
assert.equal(joined.plan[78].cause,78)
assert.deepEqual(joined.plan[81].resolve,[2])
const a={...initial(),actor:'甲',goal:'守約',context:'站台',facts:'時間',resources:'票'}
a.options[0].have='票';a.options[1].use='票';a.options[2].need='證據'
a.options[1].learn='證據'
assert.equal(choices(a).length,2)
assert.equal(advance(a,a.options[0]).resources,'票')
const changed=advance(a,a.options[1])
assert.deepEqual(choices(changed),[a.options[2]])
assert.throws(()=>query(changed,[]))
assert.equal(profile([{actor:'甲',principle:'守約'}],'甲',['守約','救援'])[0].weight,2/3)
const cast=Object.fromEntries([1,2,3].map(l=>[l,{...initial(),actor:'人'+l,context:'危機',goal:'逃走',facts:'私密'+l}]))
const config={title:'測試',brief:'火車',minimum:300,limit:78,frame,cast,events:{},clues:{1:'煙'},history:[]}
let job=start(config),n=0,previous=''
const save=j=>{previous=JSON.stringify(j)}
const call=async(op,d)=>{
  n++
  const i=job.rows.length
  if(op==='decision'){
    assert(!JSON.stringify(d).includes('私密'+((i+1)%3+1)))
    return {index:0,probabilities:[.5,.3,.2]}
  }
  if(d.stage==='write'){
    if(i===3)assert.equal(d.seeds[0].n,1)
    return {title:'章'+i,beat:'選擇',text:i+'煙'.repeat(301)}
  }
  return {scores:[4,4,4],quote:'煙'.repeat(8),note:'檢查'}
}
await step(job,call,save)
await assert.rejects(step(job,async()=>{throw Error('中斷')},save))
assert.equal(job.pending.choice.action,cast[1].options[0].action)
while(job.rows.length<78){
  job=JSON.parse(previous)
  await step(job,call,save)
}
assert.equal(n,234)
assert.equal(manuscript(job).chapters.length,78)
const desk={...config,job,key:'test',rounds:{1:[],2:[],3:[]},trials:[]}
validateForge(desk)
job.rows[1].n=7
assert.throws(()=>validateForge(desk))
const rec={id:'t',arm:0,page:2,done:false,intent:'會',why:'規則',code:'1-2-3'}
const result=aggregate({id:'t',names:['A']},[rec,rec,{...rec,id:'u'},null])
assert.equal(result.skipped,3)
assert.equal(result.stats[0].yes,1)
assert(!receiptPage('t',[['</script><script>bad','b','c']]).includes('<script>bad'))
console.log('PASS 78 chapters, 234 checkpoints, knowledge, frames, receipts')
