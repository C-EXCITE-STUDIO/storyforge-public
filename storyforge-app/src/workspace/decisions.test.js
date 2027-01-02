import assert from 'node:assert/strict'
import {validateLab,scene,character,option,relations,rank,packet,graph,impact,applyPatch} from './decisions.js'

const chapters=Array.from({length:78},(_,i)=>({text:'key '+i,anchors:['key']}))
const lab={version:2,people:[],edges:[],scenes:[],undo:[]}
const book={chapters,lab}
const s=scene(book,3)
const p=character(book,3,'A')
p.limit='欺騙';p.assets='木船';p.facts='潮時';p.quote='key'
lab.people.push(p,{...p,n:6,facts:'真相'})
assert.equal(character(book,4,'A').facts,'潮時')
lab.edges.push({n:1,from:'A',to:'B',trust:20,quote:'key'},
  {n:2,from:'B',to:'A',trust:-30,quote:'key'},{n:4,from:'A',to:'B',trust:80,quote:'key'})
assert.deepEqual(relations(lab,2).map(x=>x.trust),[20,-30])
assert.deepEqual(relations(lab,4).map(x=>x.trust),[80,-30])
s.causes=[1,2]
lab.scenes.push(s)
s.options=['救','逃','留'].map(option)
const [a,b,c]=s.options
a.effects=[0,0,0,5];b.effects=[4,0,0,0];c.effects=[5,5,5,5]
c.tags='欺騙';c.need='真相';c.spend='鑰匙'
const r=rank(p,s.options,80)
assert.equal(r[0].i,0)
assert.equal(rank(p,s.options,-30)[0].i,1)
assert.equal(r[2].score,null)
assert.equal(r[2].blocked.length,3)
const data=packet(p,s,r)
assert.deepEqual(data.options,['救','逃'])
assert(!JSON.stringify(data).includes('key'))
const plan=chapters.map((_,i)=>({cause:i===7?6:0,plant:i===2?[1]:[],resolve:i===5?[1]:[]}))
const edges=graph(book,plan)
assert.deepEqual(impact(edges,2),[2,3,6,8])
validateLab(lab,78)
s.causes=[3]
assert.throws(()=>validateLab(lab,78))
s.causes=[1,2]
const before=chapters.map(c=>c.text)
const rows=impact(edges,2).map(n=>({n,before:chapters[n-1].text,after:'key new'}))
assert.throws(()=>applyPatch(book,[rows[0],{...rows[1],after:'bad'}]))
assert.deepEqual(chapters.map(c=>c.text),before)
applyPatch(book,rows)
assert.equal(chapters.filter((c,i)=>c.text===before[i]).length,74)
assert.throws(()=>applyPatch(book,rows))
applyPatch(book,rows,true)
assert.deepEqual(chapters.map(c=>c.text),before)
console.log('Decision, causal graph, privacy and rollback checks passed')
