// Structural stress test. Only the ten volume lengths are observed data.
// All actors, facts, scenes, resets and dependencies below are synthetic.
// Source: https://fanqienovel.com/page/7143038691944959011
import assert from 'node:assert/strict'
import {asset,initial,choices,advance,query} from './production.js'

const lengths=[91,99,110,140,117,127,124,118,179,391]
let total=0,blocks=0,locked=0,unlocked=0
for(const [v,length] of lengths.entries()){
  const people=Array.from({length:9},(_,i)=>{
    const p={...initial(),actor:'站長'+i,goal:'復電',context:'孤島',facts:'私簽'+i+'號',resources:'電池'}
    p.options[0].need='證明'+v
    p.options[1].learn='證明'+v
    p.options[2].use='電池'
    return p
  })
  for(let offset=0;offset<length;offset+=300){
    const n=Math.min(300,length-offset)
    const slots=Array.from({length:n},(_,j)=>({n:j+1,lane:(j+offset)%9+1,turn:false,tension:3,
      cast:[(j+offset)%9+1],cause:j,plant:j===0?[1]:[],resolve:j===n-1?[1]:[]}))
    const f=asset('結構測試',slots)
    blocks++
    for(const s of f.plan){
      const i=s.lane-1,p=people[i]
      const data=query(p,[])
      assert.deepEqual(JSON.stringify(data).match(/私簽\d號/g),['私簽'+i+'號'])
      if(offset+s.n<=9){
        assert(!choices(p).includes(p.options[0]))
        people[i]=advance(p,p.options[1]);locked++
      }else{
        assert(choices(p).includes(p.options[0]));unlocked++
      }
      total++
    }
  }
}
assert.deepEqual([total,blocks,locked,unlocked],[1496,11,90,1406])
console.log({total,blocks,locked,unlocked})
