// Facts about text are kept separate from judgments about the original.
export function assess(book, weights = [3, 2, 1]) {
  const cs = book.chapters
  const lanes = new Map(), cast = new Map(), links = [], readings = []
  const turns = new Set(book.structure?.turns.map(x => x.chapter) || [])
  const rows = cs.map((c, i) => {
    const lane = lanes.get(c.line) || []
    lanes.set(c.line, lane)
    lane.push(i)
    const anchors = [...new Set((c.anchors || []).filter(x => x.trim()))]
    const lost = anchors.filter(q => !c.text.includes(q))
    const arcs = c.report?.arcs || []
    const names = new Set(arcs.map(x => x.name).filter(x => typeof x === 'string' && x.trim()))
    for (const name of names) {
      const key = JSON.stringify([c.line, name])
      if (!cast.has(key)) cast.set(key, { name, line:c.line, scenes:[], partners:new Map(), turns:0 })
      const card = cast.get(key)
      card.scenes.push(i)
      if (turns.has(i+1)) card.turns++
      for (const other of names) if (other !== name) {
        if (!card.partners.has(other)) card.partners.set(other, [])
        card.partners.get(other).push(i)
      }
    }
    if (c.depends) links.push({ from:c.depends-1, to:i, label:c.intent || '作者指定前因', kind:'前因' })
    return { i, anchors, lost, turn:turns.has(i+1), stale:c.original !== c.text,
      slow:['停滯','重複'].includes(c.report?.pace), unresolved:0, issues:0, reasons:[] }
  })
  for (const x of book.structure?.issues || []) {
    const from=x.related-1, to=x.chapter-1
    if (!rows[from] || !rows[to]) continue
    links.push({from, to, kind:'結構', label:x.why})
    rows[to].issues++
  }
  for (const [to,c] of cs.entries()) {
    for (const h of c.candidates || []) {
      // planted is a round within a timeline, never a global chapter index.
      const matches = h.seed ? rows.filter(r => r.i<to && cs[r.i].original.includes(h.seed)) : []
      const ordinal = matches.filter(r => lanes.get(cs[r.i].line)[Number(h.planted)-1] === r.i)
      const from = matches.length===1 ? matches[0].i : ordinal.length===1 ? ordinal[0].i : null
      const verdict=c.report?.payoffs.find(p => p.label===h.label)?.verdict || '未判定'
      const intact=from!==null && !!h.quote && cs[from].text.includes(h.seed) && c.text.includes(h.quote)
      const link={from,to,label:h.label,kind:'伏筆',verdict,intact,seed:h.seed,quote:h.quote}
      readings.push(link)
      links.push(link)
      if (!intact || ['部分成立','部分','未成立'].includes(verdict)) rows[to].unresolved++
    }
  }
  const paragraph = new Map()
  function duplicates(field) {
    paragraph.clear()
    const found=[]
    cs.forEach((c,i)=>{
      for(const line of c[field].split(/\n/)){
        const key=line.replace(/[\p{P}\s]/gu,'')
        if(key.length<16) continue
        if(!paragraph.has(key)) paragraph.set(key,i)
        else if(paragraph.get(key)!==i) found.push({from:paragraph.get(key),to:i,label:line.trim(),kind:'同段'})
      }
    })
    return found
  }
  const baseline=duplicates('original'), repeats=duplicates('text')
  links.push(...repeats)
  const repeated=new Set(repeats.map(x=>x.to))
  for (const r of rows) {
    const flags=[!!(r.lost.length || r.unresolved),!!r.issues,!!(r.slow || repeated.has(r.i))]
    r.reasons=['引文或伏筆','結構','節奏或同段'].filter((_,i)=>flags[i])
    r.priority=flags.reduce((s,on,i)=>s+(on?weights[i]:0),0)
  }
  return { rows, lanes:[...lanes], cards:[...cast.values()], links, readings, baseline, repeats,
    queue:rows.filter(r=>r.priority>0 && !cs[r.i].done).sort((a,b)=>b.priority-a.priority || a.i-b.i) }
}

export function frame(book) {
  const {lanes,rows,readings}=assess(book)
  const actors=new Map()
  const plan=rows.map(({i,turn})=>{
    const c=book.chapters[i]
    const lane=lanes.findIndex(([name])=>name===c.line)+1
    const cast=(c.report?.arcs || []).map(a=>{
      const key=JSON.stringify([lane,a.name])
      if(!actors.has(key)) actors.set(key,actors.size+1)
      return actors.get(key)
    })
    const t=c.report?.tension
    return {n:i+1,lane,cast,turn,tension:Number.isInteger(t)&&t>=1&&t<=5?t:0,
      plant:[],resolve:[],cause:c.depends||0}
  })
  let id=0
  for(const {from,to} of readings) if(from!==null) {
    plan[from].plant.push(++id)
    plan[to].resolve.push(id)
  }
  return plan
}

export function checkFrame(plan) {
  if (!Array.isArray(plan) || !plan.length || plan.length>300) throw Error('需要 1 至 300 章骨架')
  const int=(n,min,max)=>Number.isInteger(n)&&n>=min&&n<=max
  return plan.map((s,i)=>{
    if (!s || s.n!==i+1 || !int(s.lane,1,300) || !int(s.tension,0,5) ||
        !int(s.cause,0,i) || typeof s.turn!=='boolean' ||
        ![s.plant,s.resolve,s.cast].every(list=>Array.isArray(list)&&list.length<=300&&
          list.every(n=>int(n,1,90000)))) throw Error('骨架格式錯誤，第 '+(i+1)+' 章')
    const {n,lane,cast,turn,tension,plant,resolve,cause}=s
    return {n,lane,cast,turn,tension,plant,resolve,cause}
  })
}

export function batchRequest(v,rows) {
  const start=rows.length+1
  const end=Math.min(rows.length+6,v.plan.length)
  const goal=v.brief.split(/\r?\n/).find(s=>s.trim().startsWith(start+'-'+end+' ')) || ''
  const brief=v.brief+'\n目前只寫全書 '+v.plan.length+' 章中的第 '+start+' 至 '+end+' 章。'+
    (end===v.plan.length?'本批必須完整收束主衝突。':'本批結束後仍有後續，禁止提前完結。每條線要有新的不可逆行動，不可重演前批。')+
    '本批必達事件：'+goal
  if(brief.length>5000)throw Error('設定及本批目標合計超過 5000 字元，請精簡後重試')
  return {brief,plan:v.plan,previous:rows.map(r=>(r.title+'｜'+r.beat).slice(0,800))}
}

export function duplicateTitles(rows){
  const seen=new Set(),found=new Set()
  for(const r of rows){
    const key=r.title.trim()
    if(seen.has(key))found.add(key)
    seen.add(key)
  }
  return [...found]
}
