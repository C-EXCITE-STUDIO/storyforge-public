import {checkFrame} from './assessment.js'
import {tokens} from './decisions.js'

export const values=['功利主義 · 減少總傷害','義務論 · 即使付出代價也遵守承諾','關懷倫理 · 優先照顧具體依賴者','自由主義 · 尊重個人自主','平等主義 · 不將代價轉嫁弱者','利己主義 · 優先自身生存']
export const split=s=>s.split('\n').map(x=>x.trim()).filter(Boolean)
export const count=t=>(t.match(/[一-鿿]/g)||[]).length

// History describes past acts, not what the character must do next.
export function profile(history,actor,principles){
  const events=history.filter(h=>h.actor===actor)
  const counts=principles.map(p=>events.filter(e=>e.principle===p).length)
  const total=counts.reduce((a,b)=>a+b,0)+principles.length
  return principles.map((p,i)=>({p,n:counts[i],weight:(counts[i]+1)/total}))
}
export function choices(state){
  return state.options.filter(o=>tokens(o.need).every(k=>tokens(state.facts).includes(k))&&
    [...tokens(o.use),...tokens(o.have||'')].every(k=>tokens(state.resources).includes(k))&&
    !tokens(o.forbid).some(k=>tokens(state.bans).includes(k)))
}
export function query(state,history){
  if(!state.actor.trim()||!state.goal.trim()||!state.context.trim())throw Error('請先設定人物、欲望與情境')
  const options=choices(state)
  if(options.some(o=>!o.action.trim()||!o.principle.trim()||!o.cost.trim()))throw Error('請填妥可行選項的行動、依據和代價')
  if(options.length<2)throw Error('至少需要兩個可行行動')
  const principles=[...new Set(state.options.map(x=>x.principle))]
  const weights=profile(history,state.actor,principles)
  const limits=['價值優先序 '+state.values,'從過去行為估計 '+weights.map(w=>w.p+' '+Math.round(100*w.weight)+'%').join('、'),
    '已知 '+state.facts,'資源 '+state.resources,'禁行 '+state.bans].join('；')
  return {actor:state.actor,goal:state.goal,limits,context:state.context,
    options:options.map(o=>o.action+'／代價 '+o.cost+'／依據 '+o.principle)}
}
export function advance(state,option){
  const remove=tokens(option.use)
  return {...state,facts:[...new Set([...tokens(state.facts),...tokens(option.learn)])].join('、'),
    resources:tokens(state.resources).filter(x=>!remove.includes(x)).join('、'),
    context:(state.context+' → '+option.action+'，代價 '+option.cost).slice(-480)}
}
export function action(i=0){
  return {action:['公開證物','遵守保密約定','先保護證人'][i]||'',cost:['暴露來源','延誤調查','失去先機'][i]||'',
    principle:values[i]||values[0],need:'',have:'',use:'',learn:'',forbid:''}
}
export const initial=()=>({actor:'',goal:'',context:'',facts:'',resources:'',bans:'',values:values[0],options:[0,1,2].map(action)})
export function asset(name,plan,scenes=[]){
  const slots=checkFrame(plan)
  if(!name?.trim()||!slots.length||slots.length>300)throw Error('請填骨架名稱，最多 300 章')
  const seen=new Set()
  const causes=slots.map(s=>{
    const extra=scenes.find(x=>x.n===s.n)?.causes||[]
    if(!Array.isArray(extra)||extra.some(i=>!Number.isInteger(i)||i<1||i>=s.n))throw Error('前因必須早於本章')
    for(const id of s.resolve)if(!seen.has(id))throw Error('尚未埋設的線索 '+id)
    s.plant.forEach(id=>seen.add(id))
    return {n:s.n,causes:[...new Set([s.cause,...extra].filter(Boolean))]}
  })
  return {name:name.trim(),plan:slots,scenes:causes}
}
export function combine(a,b){
  const max=k=>Math.max(0,...a.plan.map(s=>Math.max(0,...s[k])))
  const offset=a.plan.length,clue=max('plant'),cast=max('cast')
  const tail=b.plan.map(s=>({...s,n:s.n+offset,cause:s.cause?s.cause+offset:offset,
    cast:s.cast.map(i=>i+cast),plant:s.plant.map(i=>i+clue),resolve:s.resolve.map(i=>i+clue)}))
  return asset(a.name+' + '+b.name,[...a.plan,...tail],[...a.scenes,...b.scenes.map(s=>({n:s.n+offset,causes:s.causes.map(i=>i+offset)}))])
}
export function start(config){
  const {title,brief,minimum,limit,frame,cast,clues}=config
  if(!title.trim()||!brief.trim()||!Number.isInteger(minimum)||minimum<300||minimum>2200||
    !Number.isInteger(limit)||limit<1||limit>frame.plan.length)throw Error('請核對書名、設定、章數及漢字下限')
  for(const s of frame.plan.slice(0,limit)){
    const a=cast[s.lane]
    if(!a?.actor.trim()||!a.goal.trim()||!a.context.trim())throw Error('請設定線 '+s.lane+' 的決策人、欲望與情境')
    query(a,config.history||[])
    for(const k of [...s.plant,...s.resolve])if(!clues[k]?.trim())throw Error('請設定線索 '+k)
  }
  return JSON.parse(JSON.stringify({version:1,config,rows:[],pending:{},history:config.history||[]}))
}
export function prepare(job){
  const {rows,config:c,pending}=job
  const slot=c.frame.plan[rows.length],who=c.cast[slot.lane]
  const state=rows.filter(r=>r.lane===slot.lane).at(-1)?.after||who
  const decision=pending.choice?null:query({...state,context:(c.events?.[slot.n]||state.context)},job.history)
  const ids=c.frame.scenes[rows.length].causes
  const byId=n=>({n,beat:rows[n-1].beat})
  const clues=ids=>ids.map(i=>c.clues[i])
  const prior=rows.filter(r=>r.lane===slot.lane)
  const seeds=rows.filter(r=>c.frame.plan[r.n-1].plant.some(id=>slot.resolve.includes(id)))
  return {state,decision,write:{stage:'write',brief:c.brief,minimum:c.minimum,slot,total:c.limit,
    plant:clues(slot.plant),resolve:clues(slot.resolve),required:clues([...slot.plant,...slot.resolve]),
    causes:ids.map(byId),seeds:seeds.map(r=>{
      const terms=clues(c.frame.plan[r.n-1].plant.filter(k=>slot.resolve.includes(k)))
      return {...byId(r.n),evidence:terms.map(term=>{
        const index=r.text.indexOf(term)
        return index<0?term:r.text.slice(Math.max(0,index-55),index+term.length+55)
      })}
    }),known:state.facts,actor:state.actor,
    event:c.events?.[slot.n]||state.context,goal:state.goal,values:state.values,choice:pending.choice?.action,cost:pending.choice?.cost,
    earlier:prior.slice(-6).map(r=>byId(r.n)),tail:prior.at(-1)?.text.slice(-1000)||''}}
}
export async function step(job,call,save){
  const p=job.pending, {state,decision,write}=prepare(job)
  const {n,lane}=write.slot
  if(!p.choice){
    const result=await call('decision',{...decision,consent:true})
    const choice=choices(state)[result.index]
    if(!choice)throw Error('無法辨識決策')
    job.pending={choice,result}
  }else if(!p.draft){
    const draft=await call('longform',{...write,consent:true})
    if(job.rows.some(r=>r.text===draft.text||r.text.slice(0,90)===draft.text.slice(0,90)))throw Error('重複章首，暫停等待重試')
    p.draft=draft
  }else{
    const review=await call('longform',{stage:'review',text:p.draft.text,choice:p.choice.action,cost:p.choice.cost,consent:true})
    if(!p.draft.text.includes(review.quote))throw Error('引文錯配')
    const after=advance(state,p.choice)
    job.rows.push({...p.draft,n,lane,review,after,choice:p.choice,result:p.result})
    job.pending={}
  }
  await save(job)
}
export function manuscript(job){
  if(!job.rows.length)throw Error('尚無完稿')
  return {title:job.config.title,author:'',blueprint:job.config.frame.plan.slice(0,job.rows.length),
    chapters:job.rows.map(r=>({title:r.title,text:r.text,line:'線 '+r.lane,depends:job.config.frame.plan[r.n-1].cause,note:r.review.note}))}
}

export function validateForge(s){
  const check=b=>{if(!b)throw Error('長篇工坊資料不完整')}
  const list=(v,n=10000)=>{check(Array.isArray(v)&&v.length<=n);return v}
  const text=(o,keys)=>check(o&&keys.every(k=>typeof o[k]==='string'))
  const actor=a=>{
    text(a,['actor','goal','values','context','facts','resources','bans'])
    check(list(a.options,8).length>=2)
    a.options.forEach(o=>{o.have??='';text(o,Object.keys(action()))})
  }
  const audit=r=>{
    check(list(r.result.probabilities,8).every(p=>Number.isFinite(p)&&p>=0&&p<=1))
    r.choice.have??='';text(r.choice,Object.keys(action()))
    actor(r.after)
  }
  const history=h=>list(h).forEach(r=>{
    text(r,['actor','principle','action','quote'])
    check(Number.isInteger(r.n)&&r.n>0)
  })
  const config=c=>{
    text(c,['title','brief'])
    c.frame=asset(c.frame.name,c.frame.plan,c.frame.scenes)
    check(c.events&&c.clues&&c.cast)
    for(const obj of [c.events,c.clues])check(Object.values(obj).every(v=>typeof v==='string'))
    for(const l of new Set(c.frame.plan.map(x=>x.lane)))actor(c.cast[l])
    history(c.history)
  }
  config(s)
  for(const l of new Set(s.frame.plan.map(x=>x.lane)))list(s.rounds[l]).forEach(audit)
  list(s.trials).forEach(t=>{
    text(t,['id']);check(list(t.names,12).every(n=>typeof n==='string'));list(t.rows,50000)
  })
  if(s.job){
    const j=s.job
    check(j.version===1&&j.pending&&typeof s.key==='string')
    config(j.config);history(j.history)
    start(j.config)
    list(j.rows,j.config.limit).forEach((r,i)=>{
      check(r.n===i+1&&r.lane===j.config.frame.plan[i].lane)
      audit(r);text(r,['title','text','beat']);text(r.review,['quote','note'])
      check(r.text.includes(r.review.quote)&&list(r.review.scores,3).length===3)
    })
    if(j.pending.choice){j.pending.choice.have??='';text(j.pending.choice,Object.keys(action()))}
    if(j.pending.draft){check(j.pending.choice);text(j.pending.draft,['text','beat','title'])}
  }
  return s
}
