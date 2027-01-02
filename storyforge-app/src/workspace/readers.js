// No remote assets, storage, tracking or submission. Only the displayed excerpts are embedded.
export function receiptPage(id,samples){
  if(!samples.length||samples.length>12||samples.some(x=>x.length!==3||x.some(t=>!t.trim())))throw Error('每組需要三段非空試讀文字')
  const input=JSON.stringify({id,samples}).replaceAll('<','\\u003c')
  return `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>匿名試讀</title><style>body{max-width:36em;margin:6vh auto;padding:18px;background:#faf6eb;color:#174639;font:19px/1.95 serif}article{white-space:pre-wrap}button,select{font:inherit;margin:6px;padding:5px 15px;background:white;color:inherit;border:1px solid;border-radius:8px}</style>
<main><h2>匿名試讀</h2>隨機閱讀一組三段文字，可隨時停下。全程離線，下載的回執只含試讀編號、隨機碼、組別、進度與你的選擇。請自行決定是否交給作者。</main>
<script>
const {id,samples}=${input}
const root=document.querySelector('main')
function add(tag,t){const e=document.createElement(tag);e.textContent=t;root.append(e);return e}
function button(text,fn){add('button',text).onclick=fn}
const rng=()=>crypto.getRandomValues(new Uint32Array(1))[0]
const r={id,code:[rng(),rng(),rng()].join('-'),arm:Math.floor(rng()/4294967296*samples.length),page:0}
function read(){
 root.replaceChildren();scrollTo(0,0)
 add('h2','試讀 '+(r.page+1)+' / 3')
 add('article',samples[r.arm][r.page++])
 if(r.page<3)button('繼續讀',read)
 else button('讀完了',()=>finish(true))
 button('停在這裡',()=>finish(false))
}
function finish(done){
 r.done=done;root.replaceChildren()
 add('p','最想追下去的是什麼？')
 const why=add('select','')
 for(const t of ['未選擇','人物','規則','懸念','情感','其他','沒有'])addOption(t)
 function addOption(t){const o=document.createElement('option');o.textContent=t;why.append(o)}
 add('p','明天還會主動打開嗎？')
 for(const t of ['會','不確定','不會'])button(t,()=>{
  r.intent=t;r.why=why.value;root.replaceChildren();add('p','謝謝。請只回傳一次。')
  button('下載回執',()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(r)]));a.download='reader-'+r.code+'.json';a.click()})
 })
}
button('開始試讀',read)
</script>`
}
export function aggregate(trial,rows){
  const seen=new Set(),valid=[]
  const stats=trial.names.map(name=>({name,total:0,page2:0,done:0,yes:0,reasons:{}}))
  for(const r of rows){
    if(!r||r.id!==trial.id||typeof r.code!=='string'||!/^\d{1,10}-\d{1,10}-\d{1,10}$/.test(r.code)||seen.has(r.code)||
      !Number.isInteger(r.arm)||!stats[r.arm]||![1,2,3].includes(r.page)||typeof r.done!=='boolean'||(r.done&&r.page!==3)||
      !['會','不會','不確定'].includes(r.intent)||!['未選擇','人物','規則','懸念','情感','其他','沒有'].includes(r.why))continue
    const {id,code,arm,page,done,intent,why}=r
    seen.add(code);valid.push({id,code,arm,page,done,intent,why})
    const s=stats[arm];s.total++;s.page2+=Number(page>=2);s.done+=Number(done);s.yes+=Number(intent==='會')
    s.reasons[why]=(s.reasons[why]||0)+1
  }
  return {stats,valid,skipped:rows.length-valid.length}
}
