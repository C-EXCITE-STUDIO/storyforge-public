<template>
<main class="forge">
  <div class="line"><b>長篇工坊</b><button v-for="t in tabs" :class="{on:tab===t}" @click="tab=t">{{t}}</button></div>
  <p role="status">{{msg||'設定隨工程另存。批次執行時，進度也會保存在這台裝置。'}}</p>
  <button class="stop" v-if="busy" @click="stop=true">完成本次請求後暫停</button>
  <fieldset :disabled="busy">
  <div v-if="tab===tabs[0]">
    <div class="line">
      <label>故事線<select v-model.number="lane"><option v-for="l in lanes" :value="l">{{l}}</option></select></label>
      <button @click="fromLab">讀入本章人物與行動</button>
      <button @click="state.cast[lane]=initial();state.rounds[lane]=[]">清空本線假設</button>
    </div>
    <div class="columns">
      <section>
        <h3>決策時刻</h3>
        <label v-for="(v,k) in labels">{{v}}<input maxlength="500" :aria-label="v" v-model="person[k]" :list="k==='values'?'schools':undefined"></label>
        <datalist id="schools"><option v-for="v in values" :value="v"/></datalist>
        <small>可自訂混合信念。已知、資源、禁行用頓號分隔。每條線有獨立的資訊與資源。</small>
        <h3>過去行為 · {{person.actor}}</h3>
        <div v-for="w in weights">{{w.p}} <meter min="0" max="1" :value="w.weight"/> {{Math.round(100*w.weight)}}% · {{w.n}} 次</div>
        <small>各原則先給一次平滑計數，再加入作者確認的歷史。模擬結果不會自動成為史實。</small>
        <p v-for="(h,i) in state.history"><button @click="state.history.splice(i,1)">移除</button> #{{h.n}} {{h.actor}} · {{h.principle}}「{{h.quote}}」{{book.chapters[h.n-1]?.text.includes(h.quote)?'':'引文已變'}}</p>
      </section>
      <section v-for="(o,i) in person.options">
        <h3>行動 {{i+1}} · {{choices(person).includes(o)?'可行':'受限'}}</h3>
        <label v-for="(v,k) in optionLabels">{{v}}<input v-model="o[k]" :list="k==='principle'?'schools':undefined"></label>
        <label>歷史章號<input type="number" v-model.number="source" min="1" :max="book.chapters.length"></label>
        <label>原文引句<input v-model="quote"></label>
        <button @click="record(o)">校準這項行為</button>
      </section>
    </div>
    <details><summary>查看本次決策資料</summary><pre>{{preview}}</pre></details>
    <div class="line"><button class="on" @click="simulate(1)">Jev 推演一輪</button><button @click="simulate(3)">連推三輪</button><button @click="state.rounds[lane]=[]">重置推演</button></div>
    <p v-for="(r,i) in state.rounds[lane]">{{i+1}} · {{r.choice.action}} → {{r.choice.cost}} · {{r.result.probabilities.map(x=>Math.round(x*100)+'%').join(' / ')}} · 剩餘 {{r.after.resources||'無'}} · 已知 {{r.after.facts}}</p>
    <small>每輪從上一輪的後果接續。變更假設後請重置推演。排序機率依該輪可行選項順序顯示。</small>
  </div>
  <div v-if="tab===tabs[1]">
    <h3>骨架資產庫 · 這台裝置</h3>
    <p>只保留結構、前因、線索與自訂名稱。匯出前請核對名稱。拼接時保留同號時間線，重新編排人物與線索編號。</p>
    <div class="line"><input placeholder="骨架名稱" v-model="name"><button @click="collect">收藏本書</button><input placeholder="搜尋骨架" v-model="search"><label>匯入<input type="file" accept=".json" @change="importFrame"></label></div>
    <section v-for="(a,i) in library" v-show="a.name.includes(search)">
      <b>{{a.name}}</b> · {{a.plan.length}} 章 · {{new Set(a.plan.map(s=>s.lane)).size}} 線 · {{a.plan.filter(s=>s.turn).length}} 次轉折
      <div class="line"><button @click="useFrame(a)">套用至新批次</button><button @click="append(a)">接在目前骨架之後</button><button @click="download(a,'frame.json')">匯出骨架</button><button @click="remove(i)">移出收藏</button></div>
    </section>
    <p>目前使用 {{state.frame.name}} · {{state.frame.plan.length}} 章</p>
  </div>
  <div v-if="tab===tabs[2]">
    <h3>{{state.frame.name}} · {{state.frame.plan.length}} 章</h3>
    <div class="columns">
    <section>
      <label>新書名<input v-model="state.title"></label>
      <label>生成章數<input v-model.number="state.limit" type="number" min="1" :max="state.frame.plan.length"></label>
      <label>每章漢字下限<input v-model.number="state.minimum" type="number" min="300" max="2200"></label>
      <textarea maxlength="5000" aria-label="新書設定" placeholder="世界、角色、衝突、結局。請先在人物頁設定每條線。" v-model="state.brief"></textarea>
      <p v-for="l in lanes">線 {{l}} · {{state.cast[l].actor||'待設定'}} · {{state.cast[l].values}}</p>
      <details><summary>逐章決策情境 · 選填</summary><label v-for="s in slots">情境 #{{s.n}}<input v-model="state.events[s.n]" maxlength="500" placeholder="留白沿用前輪後果"></label></details>
      <details open><summary>伏筆名稱 · 正文逐字檢查</summary><label v-for="k in clueIds">伏筆 #{{k}}<input v-model="state.clues[k]" maxlength="60"></label></details>
    </section>
    <section>
      <h3>逐章存檔 · {{job?.rows.length||0}} / {{job?.config.limit||state.limit}}</h3>
      <progress :max="job?.config.limit||state.limit||1" :value="job?.rows.length||0"/>
      <p>Jev 決策 → GPT 6 Luna 寫章 → GPT 6 Luna 引文審讀。每階段成功即存入本機。關閉前另存工程，避免清除本機資料造成損失。</p>
      <details v-if="job"><summary>核對將要使用的設定</summary><pre>{{job.config}}</pre></details>
      <div class="line"><button @click="begin" class="on">建立新批次</button><button @click="recover">讀取本機進度</button></div>
      <template v-if="job">
        <p>{{job.config.title}} · {{phase}}。進行中的設定已鎖定，左側修改只影響新批次。</p>
        <p v-if="job.pending.choice">本章決策已保存 · {{job.pending.choice.action}}。再次生成從{{phase}}階段接續。</p>
        <p v-if="job.rows.length>=3&&new Set(job.rows.slice(-3).map(r=>r.choice.action)).size===1">連續三章採取相同行動，建議核對選項是否足以區分人物。</p>
        <div class="line"><button :disabled="complete" @click="produce(false)">生成下一章</button><button class="on" :disabled="complete" @click="produce(true)">連續生成</button>
        <button :disabled="!job.rows.length" @click="download(manuscript(job),'manuscript.storyforge.json')">下載新書工程</button></div>
        <details v-for="r in job.rows"><summary>#{{r.n}} {{r.title}} · {{count(r.text)}} 字 · {{r.review.scores.join(' / ')}}</summary>
          <p>{{r.choice.action}} → {{r.choice.cost}} · {{r.choice.principle}}</p><p>「{{r.review.quote}}」{{r.review.note}}</p><pre>{{r.text}}</pre>
        </details>
      </template>
    </section>
    </div>
  </div>
  <div v-if="tab===tabs[3]">
    <h3>離線試讀</h3>
    <p>每組為連續三章，最多十二組。下載的 HTML 包含所有組別的正文。讀者自行交回 JSON，資料留在本機。</p>
    <div class="line"><input placeholder="版本名" v-model="arm"><label>起始章<input type="number" min="1" v-model.number="first"></label>
      <button @click="sample(false)">加入原書</button><button :disabled="!job" @click="sample(true)">加入批次稿</button>
      <button @click="trial">建立試讀檔</button></div>
    <p v-for="(a,i) in samples">{{a.name}} · {{a.texts.map(count).join(' / ')}} 字 <button @click="samples.splice(i,1)">移除</button></p>
    <section v-for="t in state.trials"><b>{{t.names.join(' × ')}}</b>
      <label>匯入回執<input type="file" accept=".json" multiple @change="receive(t,$event)"></label>
      <p v-for="r in aggregate(t,t.rows).stats">{{r.name}} · 回執 {{r.total}} · 翻頁 {{r.page2}} · 完讀 {{r.done}} · 願續讀 {{r.yes}} · {{r.reasons}}</p>
      <button @click="download(t,'results.json')">匯出回饋</button>
    </section>
    <small>同一回執只記一次，重新開啟試讀可能產生另一份回執。未提交者不在統計中。</small>
  </div>
  </fieldset>
</main>
</template>
<script setup>
import {ref,computed,watch} from 'vue'
import service from '../../api/index'
import {frame} from '../assessment'
import {values,initial,asset,combine,profile,choices,query,advance,start,step,manuscript,count} from '../production'
import {checkpoint} from '../checkpoint'
import {receiptPage,aggregate} from '../readers'
const props=defineProps({book:Object,pos:Number,busy:Boolean})
const emit=defineEmits(['update','busy'])
const tabs=['價值與行動','骨架庫','長篇批次','讀者回饋'],tab=ref(tabs[0])
const labels={actor:'人物',goal:'欲望',values:'價值優先序',context:'情境',facts:'已知',resources:'資源',bans:'禁行'}
const optionLabels={action:'行動',principle:'依據',cost:'代價',need:'前提',have:'需要資源',use:'消耗',learn:'獲知',forbid:'行為標籤'}
const clone=x=>JSON.parse(JSON.stringify(x))
const book=props.book
const msg=ref(''),stop=ref(false),lane=ref(1),source=ref(props.pos+1),quote=ref('')
const state=ref(book.forge||{title:'',brief:'',frame:null,minimum:1300,limit:1,events:{},clues:{},cast:{},history:[],rounds:{},trials:[],job:null})
let writeKey=''
const localKey='storyforge.frames.v1'
const library=ref([]),name=ref(book.title),search=ref(''),samples=ref([]),arm=ref(''),first=ref(1)
const lanes=computed(()=>[...new Set(state.value.frame.plan.map(s=>s.lane))])
const person=computed(()=>state.value.cast[lane.value])
const slots=computed(()=>state.value.frame.plan.slice(0,state.value.limit))
const clueIds=computed(()=>[...new Set(slots.value.flatMap(s=>s.plant))])
const history=computed(()=>state.value.history.filter(h=>book.chapters[h.n-1]?.text.includes(h.quote)))
const weights=computed(()=>profile(history.value,person.value.actor,[...new Set(person.value.options.map(o=>o.principle))]))
const job=computed(()=>state.value.job)
const complete=computed(()=>job.value?.rows.length===job.value?.config.limit)
const phase=computed(()=>complete.value?'已完成':job.value?.pending.draft?'待審讀':job.value?.pending.choice?'待寫章':'待決策')
const preview=computed(()=>{try{return query(state.value.rounds[lane.value].at(-1)?.after||person.value,history.value)}catch(e){return e.message}})
function persist(){emit('update',{forge:state.value})}
function attempt(fn){try{fn()}catch(e){msg.value=e.message}}
function useFrame(a){
  state.value.frame=clone(a)
  lane.value=lanes.value[0]
  for(const l of lanes.value){state.value.cast[l]??=initial();state.value.rounds[l]??=[]}
  state.value.limit=a.plan.length
  msg.value='已套用 '+a.name+'。請核對人物與線索。'
}
const currentFrame=()=>asset(name.value||'未命名',book.blueprint||frame(book),book.lab?.scenes)
if(!state.value.frame){
  try{useFrame(currentFrame())}catch(e){
    useFrame(asset('未分析章序',book.chapters.map((c,i)=>({n:i+1,lane:1,tension:0,cast:[],plant:[],resolve:[],cause:0,turn:false}))))
    msg.value=e.message+'，僅載入章序'
  }
  state.value.limit=Math.min(6,book.chapters.length)
}else lane.value=lanes.value[0]
attempt(()=>{library.value=JSON.parse(localStorage.getItem(localKey)||'[]').map(a=>asset(a.name,a.plan,a.scenes))})
watch(state,persist,{deep:true})
function store(next){localStorage.setItem(localKey,JSON.stringify(next));library.value=next}
function collect(){attempt(()=>{store([...library.value,currentFrame()]);msg.value='已收藏'})}
function remove(i){if(confirm('從這台裝置移除這份收藏？'))attempt(()=>store(library.value.filter((_,j)=>j!==i)))}
function append(a){attempt(()=>useFrame(combine(state.value.frame,a)))}
async function importFrame(e){
  try{
    const f=e.target.files[0];if(!f)return
    if(f.size>2000000)throw Error('骨架過大')
    const a=JSON.parse(await f.text())
    store([...library.value,Array.isArray(a)?asset(f.name,a):asset(a.name,a.plan,a.scenes)])
  }catch(e){msg.value=e.message}finally{e.target.value=''}
}
function fromLab(){
  const scene=book.lab?.scenes.find(s=>s.n===props.pos+1)
  if(!scene?.actor){msg.value='本章尚無推演室記錄';return}
  const a=book.lab.people.filter(p=>p.name===scene.actor&&p.n<=props.pos+1).sort((a,b)=>b.n-a.n)[0]
  const p=initial()
  Object.assign(p,{actor:scene.actor,context:scene.context,goal:a?.goal||'',facts:a?.facts||'',resources:a?.assets||'',bans:a?.limit||''})
  p.options=scene.options.map((o,i)=>({action:o.title,cost:o.cost,need:o.need,have:o.spend,use:'',forbid:o.tags,learn:'',principle:values[i%values.length]}))
  state.value.cast[lane.value]=p;state.value.rounds[lane.value]=[]
  msg.value='已讀入，價值依據為初始假設，請逐項核對。'
}
function record(o){
  const n=source.value,actor=person.value.actor
  if(!actor.trim()||!o.action.trim()||!o.principle.trim()||!quote.value.trim()||!book.chapters[n-1]?.text.includes(quote.value)){msg.value='請填人物、行動及該章的原文引句';return}
  if(state.value.history.some(h=>h.n===n&&h.actor===actor&&h.quote===quote.value)){msg.value='已記錄此引句';return}
  state.value.history.push({n,actor,quote:quote.value,action:o.action,principle:o.principle});quote.value=''
}
async function call(op,data){
  if(op==='decision')return (await service({url:'/api/editor/decision',method:'post',timeout:40000,data})).data
  return (await service({url:'/api/editor/longform',method:'post',timeout:330000,data})).data
}
async function run(fn){
  if(props.busy)return
  stop.value=false;emit('busy',true)
  try{await fn()}catch(e){msg.value=e.response?.data?.error||e.message}finally{emit('busy',false)}
}
function simulate(times){
  if(!confirm('向 TypeSafe Jev 送出人物、當前及後續情境、價值觀、可行選項和限制，最多 '+times+' 次，可能計費。'))return
  run(async()=>{
    const list=state.value.rounds[lane.value]
    for(let i=0;i<times&&!stop.value;i++){
      const p=list.at(-1)?.after||person.value
      const data=query(p,history.value)
      msg.value='Jev 正在推演第 '+(list.length+1)+' 輪'
      const result=await call('decision',{...data,consent:true})
      const choice=choices(p)[result.index]
      list.push(clone({data,choice,result,after:advance(p,choice)}))
    }
    msg.value='已記錄 '+list.length+' 輪，請另存工程'
  })
}
function begin(){attempt(()=>{
  if(job.value&&!confirm('切換為新批次？請先另存目前工程。'))return
  const {frame,title,brief,limit,minimum,cast,events,clues}=state.value
  const next=start({frame,title,brief,limit,minimum,cast,events,clues,history:history.value})
  state.value.job=next
  writeKey=crypto.randomUUID()
  state.value.key=writeKey
  msg.value='批次已建立，請另存工程以保留本機恢復編號'
})}
function recover(){run(async()=>{
  const id=localStorage.getItem('forge.latest')||state.value.key
  const stored=id&&await checkpoint(id)
  if(!stored)throw Error('沒有可用的本機進度')
  if(confirm('讀入 '+stored.config.title+' 的 '+stored.rows.length+' 章進度？')){
    writeKey='';state.value.key=id;state.value.job=stored;msg.value='已接續本機進度'
  }
})}
async function save(j){
  // A project imported from disk must not overwrite an existing local job.
  if(!writeKey){writeKey=crypto.randomUUID();state.value.key=writeKey}
  await checkpoint(writeKey,j)
  localStorage.setItem('forge.latest',state.value.key)
  persist()
}
function produce(all){
  const j=job.value
  const max=all?j.config.limit-j.rows.length:1
  if(!confirm('本批最多 '+max+' 章。每章向 TypeSafe Jev 送出人物、選項及限制；向 GPT 6 Luna 送出設定、情境、前文片段及當章正文寫作與審讀。最多 '+max*3+' 次請求，可能計費，進度保存在本機。'))return
  run(async()=>{
    await save(j)
    const target=j.rows.length+max
    while(j.rows.length<target&&!stop.value){
      msg.value='第 '+(j.rows.length+1)+' 章 · '+phase.value
      await step(j,call,save)
    }
    msg.value='已存檔 '+j.rows.length+' 章 · '+phase.value
  })
}
function download(obj,file){
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([typeof obj==='string'?obj:JSON.stringify(obj)],{type:file.endsWith('.html')?'text/html;charset=utf-8':'application/json'}))
  a.download=file;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
function sample(batch){
  if(!Number.isInteger(first.value)||first.value<1){msg.value='請指定起始章';return}
  const rows=batch?job.value.rows:book.chapters
  const texts=rows.slice(first.value-1,first.value+2).map(c=>c.text)
  if(!arm.value.trim()||texts.length!==3||samples.value.some(s=>s.name===arm.value)){msg.value='請指定唯一版本名和連續三章';return}
  samples.value.push({name:arm.value,texts});arm.value=''
}
function trial(){attempt(()=>{
  const id=crypto.randomUUID()
  const html=receiptPage(id,samples.value.map(a=>a.texts))
  state.value.trials.push({id,names:samples.value.map(a=>a.name),rows:[]})
  download(html,'reading.html');msg.value='請另存工程，保留這次試讀的組別編號'
})}
async function receive(t,e){
  const rows=[...t.rows]
  for(const f of e.target.files){
    try{rows.push(f.size<5000?JSON.parse(await f.text()):null)}catch{rows.push(null)}
  }
  const result=aggregate(t,rows)
  t.rows=result.valid;msg.value='有效 '+t.rows.length+' 份 · 略過 '+result.skipped+' 份';e.target.value=''
}
</script>
<style scoped>
.forge{max-width:1240px;padding:20px clamp(12px,3vw,42px) 72px;margin:auto;overflow-wrap:anywhere}
.line,label{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin:9px 0}
.line b{font:600 23px serif;margin-right:18px}
fieldset{padding:0;border:none;min-width:0;margin:0}
.columns{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(280px,100%),1fr));gap:12px}
section{background:#fffdf5;border:1px solid #dcd6c4;border-radius:14px;padding:16px;min-width:0;margin-bottom:12px}
input,select,textarea,button{font:inherit;box-sizing:border-box;max-width:100%;min-width:0;border:1px solid #c3cdbf;border-radius:6px;padding:6px 9px;background:white;color:#153d30}
textarea{width:100%;min-height:150px}input{flex:1}
button,summary{cursor:pointer}.on,button:hover{background:#185746;color:white}.stop{background:#89402a;color:white}
button:disabled{opacity:.5}pre{white-space:pre-wrap;overflow:auto;max-height:50vh}details{padding:10px 0}progress{width:100%}
small{color:#45655a}h3{margin:0 0 12px}
</style>
