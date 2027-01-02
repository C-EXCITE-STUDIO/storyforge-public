// Author hypotheses, not measured personality traits or sales predictions.
export const axes = ['目標','冒險','守信','關係']
export const fields = {goal:'欲望', fear:'恐懼', belief:'信念', limit:'禁行標籤', facts:'已知', assets:'資源', quote:'原文證據'}
export const elements = {purpose:'場景功能', reveal:'揭露順序', roles:'人物職能', pressure:'張力來源', promise:'伏筆承諾', payoff:'回應', cost:'代價'}
export const tokens = s => [...new Set(s.split(/[,，、\n]/).map(x=>x.trim()).filter(Boolean))]
export function option(title=''){
  return {title, effects:[0,0,0,0], need:'', spend:'', tags:'', cost:'', path:[]}
}
export function scene(book,n){
  const c=book.chapters[n-1], a=c.report?.arcs?.[0]
  return {n,actor:a?.name||'', context:'', causes:c.depends?[c.depends]:[],
    purpose:c.intent||c.report?.beat||'', reveal:'', roles:a?.want||'', pressure:c.report?.reason||'',
    promise:'',payoff:c.report?.payoffs?.map(x=>x.label).join('、')||'',cost:'',
    keep:[],emotion:0, options:[option(a?.choice),option(),option()]}
}
export function character(book,n,name){
  const prior=book.lab?.people.filter(p=>p.name===name && p.n<=n).sort((a,b)=>b.n-a.n)[0]
  if(prior)return {...prior,n,values:[...prior.values]}
  const c=book.chapters[n-1]
  return {name,n,goal:c.report?.arcs.find(a=>a.name===name)?.want||'',fear:'',belief:'',
    limit:'',facts:'',assets:'',quote:c.anchors?.[0]||'',values:[70,50,50,50]}
}
export function relations(lab,n){
  const map=new Map()
  for(const e of lab.edges.filter(e=>e.n<=n).sort((a,b)=>a.n-b.n))map.set(JSON.stringify([e.from,e.to]),e)
  return [...map.values()]
}
export function rank(person,options,trust=0){
  const weights=person.values.map((v,i)=>i===3?Math.max(0,Math.min(100,v+trust/2)):v)
  return options.map((o,i)=>{
    const blocked=[]
    if(!o.title.trim())blocked.push('未命名')
    for(const [field,key,label] of [['need','facts','未知'],['spend','assets','缺少']]){
      for(const t of tokens(o[field]))if(!tokens(person[key]).includes(t))blocked.push(label+' '+t)
    }
    for(const t of tokens(o.tags))if(tokens(person.limit).includes(t))blocked.push('禁行 '+t)
    const parts=weights.map((w,j)=>Math.round(w*o.effects[j]/5))
    return {i,o,blocked,parts,score:blocked.length?null:parts.reduce((a,b)=>a+b,0)}
  }).sort((a,b)=>(b.score??-Infinity)-(a.score??-Infinity)||a.i-b.i)
}
export function packet(person,s,ranked){
  // Independent judgment: preserve author order, never send local scores, book or quotations.
  return {actor:person.name,goal:person.goal,context:s.context,
    limits:['恐懼 '+person.fear,'信念 '+person.belief,'禁行 '+person.limit,'已知 '+person.facts,'資源 '+person.assets].join('；'),
    options:ranked.filter(x=>!x.blocked.length).sort((a,b)=>a.i-b.i).map(({o})=>o.title+(o.cost?' / '+o.cost:''))}
}
export function graph(book,plan){
  const seeds=new Map()
  return plan.map((slot,i)=>{
    const s=book.lab?.scenes.find(x=>x.n===i+1)
    const causes=new Set([slot.cause,...(s?.causes||[]),...slot.resolve.map(id=>seeds.get(id))])
    slot.plant.forEach(id=>seeds.set(id,i+1))
    return [...causes].filter(x=>x>0&&x<=i).sort((a,b)=>a-b)
  })
}
export function impact(edges,n){
  const affected=new Set([n])
  edges.forEach((xs,i)=>{if(xs.some(x=>affected.has(x)))affected.add(i+1)})
  return [...affected]
}
export function applyPatch(book,rows,undo=false){
  if(!rows.length||new Set(rows.map(r=>r.n)).size!==rows.length)throw Error('無有效修訂')
  const changes=rows.map(r=>{
    const c=book.chapters[r.n-1], next=undo?r.before:r.after
    if(!c||c.text!==(undo?r.after:r.before)||!next.trim()||c.anchors.some(q=>!next.includes(q)))
      throw Error('第 '+r.n+' 章內容已變或缺少保護引文，整批未套用')
    return {c,next}
  })
  for(const {c,next} of changes){c.undo=c.text;c.text=next;c.proposal=null;c.done=false}
}
export function validateLab(lab,size){
  function check(ok){if(!ok)throw Error('推演室工程格式錯誤')}
  function arr(a,max){check(Array.isArray(a)&&a.length<=max);return a}
  function strings(o,keys){check(o&&keys.every(k=>typeof o[k]==='string'))}
  const valid=(n,max=size,min=1)=>Number.isInteger(n)&&n>=min&&n<=max
  function vector(a,min,max){check(arr(a,4).length===4&&a.every(x=>valid(x,max,min)))}
  check(lab?.version===2)
  for(const k of ['people','edges','scenes','undo']){
    const ids=new Set()
    for(const x of arr(lab[k],k==='people'||k==='edges'?30000:size)){
      check(valid(x?.n))
      const id=JSON.stringify([x.n,k==='people'?x.name:null,...(k==='edges'?[x.from,x.to]:[])])
      check(!ids.has(id));ids.add(id)
      if(k==='people'){strings(x,['name',...Object.keys(fields)]);vector(x.values,0,100)}
      if(k==='edges'){strings(x,['from','to','quote']);check(x.from!==x.to&&valid(x.trust,100,-100))}
      if(k==='undo')strings(x,['before','after'])
      if(k!=='scenes')continue
      strings(x,['actor','context',...Object.keys(elements)])
      check(valid(x.emotion,5,-5)&&arr(x.causes,size).every(v=>valid(v,x.n-1)))
      check(arr(x.keep,7).every(v=>Object.hasOwn(elements,v)))
      check(arr(x.options,8).length>=3)
      for(const o of x.options){
        strings(o,['title','cost','need','spend','tags'])
        vector(o.effects,-5,5)
        arr(o.path,5).forEach(r=>strings(r,['title','text']))
      }
    }
  }
  return lab
}
