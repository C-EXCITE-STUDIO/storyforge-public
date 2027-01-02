<template>
  <Teleport to="body">
    <div class="desk" role="dialog" aria-label="全書編輯室" aria-modal="true">
      <header>
        <strong>全書編輯室</strong>
        <button v-if="chapters.length" :disabled="busy" @click="forgeOpen=false;labOpen=false;atlas=!atlas">{{ atlas?'返回書稿':'故事地圖' }}</button>
        <button v-if="chapters.length" :disabled="busy" @click="forgeOpen=false;atlas=false;labOpen=!labOpen">{{ labOpen?'離開推演室':'推演室' }}</button>
        <button v-if="chapters.length" :disabled="busy" @click="labOpen=false;atlas=false;forgeOpen=!forgeOpen">{{ forgeOpen?'離開工坊':'長篇工坊' }}</button>
        <button v-if="chapters.length" :disabled="busy" @click="toggleCache">{{ caching?'停用暫存':'啟用暫存' }}</button>
        <button v-if="saved" :disabled="busy" @click="resume">接續暫存</button>
        <button v-if="saved" :disabled="busy" @click="erase">清除暫存</button>
        <label class="pick">開啟書稿<input type="file" accept=".json,.md,.txt" hidden :disabled="busy" @change="openFile" /></label>
        <button :disabled="busy || !chapters.length" @click="save">另存工程</button>
        <button v-for="fmt in ['epub','docx']" :key="fmt" :disabled="busy || !chapters.length" @click="publish(fmt)">{{ fmt.toUpperCase() }}</button>
        <button :disabled="busy" @click="close">關閉</button>
      </header>
      <div v-if="message" role="status" class="notice">{{ message }}</div>
      <div v-if="!chapters.length" class="empty">
        <small>STORYFORGE　／　編輯與出版</small><h1>把章節讀成一本書</h1>
        <p>選擇「開啟書稿」載入匿名骨架、工程 JSON、純文字，或用 ## 分章的 Markdown。亦可從多時間線推演直接開啟。</p>
        <p>改稿獨立於推演存檔。離開前請另存工程，保留原文、審稿與修改。</p>
      </div>
      <ProductionDesk v-else-if="forgeOpen" :book="book" :pos="pos" :busy="busy" @busy="busy=$event" @update="update"/>
      <NarrativeLab v-else-if="labOpen" :book="book" :pos="pos" :busy="busy" @busy="busy=$event" @update="update" @jump="jump" />
      <StoryAtlas v-else-if="atlas" :book="book" :pos="pos" :busy="busy" @busy="busy=$event"
        @update="update" @jump="jump" />
      <div v-else class="spread">
        <aside>
          <input aria-label="書名" v-model="book.title" @input="dirty=true" placeholder="書名" />
          <input aria-label="作者" v-model="book.author" @input="dirty=true" placeholder="作者（選填）" />
          <p>{{ chapters.length }} 章 · {{ size.toLocaleString() }} 字元</p>
          <input aria-label="搜尋全書" v-model="search" placeholder="搜尋章名或內文" />
          <nav><button v-for="i in filtered" :key="i" :aria-current="i===pos" @click="go(i)">{{ i+1 }}　{{ chapters[i].title }} {{ chapters[i].text!==chapters[i].original?'✎':'' }}</button></nav>
        </aside>
        <main>
          <div class="row"><button :disabled="!pos" @click="go(pos-1)">上一章</button>
            <select aria-label="選擇章節" :value="pos" @change="go(+$event.target.value)"><option v-for="(c,i) in chapters" :key="i" :value="i">{{ i+1 }} · {{ c.title }}</option></select>
            <button :disabled="pos===chapters.length-1" @click="go(pos+1)">下一章</button>
          </div>
          <div class="row"><button v-for="t in ['閱讀','編輯','原稿']" :key="t" :aria-current="mode===t" @click="mode=t">{{ t }}</button>
            <button @click="font=Math.max(15,font-1)">A−</button><button @click="font=Math.min(30,font+1)">A＋</button>
            <button :disabled="busy || !current.undo" @click="swap">撤銷／重做</button>
            <button :disabled="busy || current.original===current.text" @click="replace(current.original)">還原</button>
          </div>
          <div class="row">
            <label><input type="checkbox" v-model="current.star" @change="dirty=true"> 書籤</label>
            <label><input type="checkbox" v-model="current.done" @change="dirty=true"> 已核對</label>
            <button @click="bookmarks=!bookmarks">{{ bookmarks?'所有章節':'只看書籤' }}</button>
          </div>
          <input aria-label="作者筆記" placeholder="給下次寫作的筆記…" v-model="current.note" @input="dirty=true" />
          <h2>{{ current.title }}</h2>
          <textarea v-if="mode==='編輯'" aria-label="章節正文" :disabled="busy" :style="{fontSize:font+'px'}" :value="current.text" @focus="before=current.text" @input="typing" />
          <article v-else ref="paper" :style="{fontSize:font+'px'}">{{ mode==='原稿'?current.original:current.text }}</article>
        </main>
        <aside>
          <div class="row"><button v-for="t in ['全書','本章','人物','修訂']" :key="t" @click="tab=t" :aria-current="tab===t">{{ t }}</button></div>
          <p v-if="changed">分析以修改前的原稿為準。匯出使用目前正文。</p>
          <template v-if="tab==='全書'">
            <h3>張力與節奏 · {{ analyzed }} / {{ chapters.length }}</h3>
            <div class="bars" :style="{gridTemplateColumns:'repeat('+Math.min(26,chapters.length)+',1fr)'}"><button v-for="(c,i) in chapters" :key="i" :aria-label="c.title" :title="c.title+' · '+(c.report?.pace||'未分析')" :style="{height:(c.report?.tension||0.35)*12+'px'}" :class="{slow:c.report && c.report.pace!=='推進'}" @click="go(i);tab='本章'"></button></div>
            <p>每列最多 26 章。橙色代表重複或停滯。分析會把原稿與線索送至已配置的模型，按線分批計費，失敗可續跑。</p>
            <button v-if="!busy" class="primary" @click="analyze">{{ book.structure?'重評全書結構':'分析原稿' }}</button>
            <button v-else @click="stop=true">本批後停止</button>
            <template v-if="book.structure">
              <p>{{ book.structure.summary }}</p>
              <h3>轉折</h3><button class="item" v-for="t in book.structure.turns" @click="go(t.chapter-1)">第 {{ t.chapter }} 章 · {{ t.why }}</button>
              <h3>結構與拖沓</h3><div class="card" v-for="t in book.structure.issues">
                <button @click="go(t.related-1)">第 {{ t.related }} 章</button> ↔ <button @click="go(t.chapter-1)">第 {{ t.chapter }} 章</button>
                <p>{{ t.why }}</p>{{ t.fix }}
                <button class="item" @click="go(t.chapter-1);tab='修訂'">查看修訂</button>
              </div>
              <h3>相似段落 · {{ book.structure.matches.length }}</h3>
              <button class="item" v-for="m in book.structure.matches" @click="go(m.chapter-1)">第 {{ m.related }}、{{ m.chapter }} 章 · {{ Math.round(m.score*100) }}%　{{ m.quote }}</button>
            </template>
          </template>
          <template v-if="tab==='人物'">
            <select aria-label="人物" v-model="person"><option value="">選擇角色</option><option v-for="n in people">{{ n }}</option></select>
            <div v-if="person" class="card">
              <label>合併別名（只限目前時間線 {{ current.title }}）
                <input v-model="alias" placeholder="輸入正式姓名" />
              </label>
              <button :disabled="busy || !alias.trim() || !arc.some(a=>chapters[a.i].line===current.line)" @click="merge">合併至正式姓名</button>
            </div>
            <p>{{ book.structure?.characters.find(c=>c.name===person)?.arc }}</p>
            <button class="item" v-for="a in arc" @click="go(a.i)">第 {{ a.i+1 }} 章 · {{ a.want }}<br/>心理　{{ a.shift }}<br/>選擇　{{ a.choice }}</button>
          </template>
          <template v-if="tab==='本章'">
            <p v-if="!current.report">先在「全書」執行分析。</p>
            <template v-else><h3>{{ current.report.pace }} · 張力 {{ current.report.tension }}/5</h3>
              <p>{{ current.report.beat }}</p><p>{{ current.report.reason }}</p>
              <button class="item" v-for="a in current.report.arcs" @click="person=a.name;tab='人物'">{{ a.name }} · {{ a.shift }}</button>
            </template>
            <h3>伏筆回收 · {{ current.candidates.length }}</h3>
            <div class="card" v-for="(h,i) in current.candidates">
              <b>{{ h.label }} · {{ current.report?.payoffs[i]?.verdict || '待判讀' }}</b>
              <p>埋設　{{ h.seed }}</p><p>回應　{{ h.quote }}</p>{{ current.report?.payoffs[i]?.why }}
            </div>
          </template>
          <template v-if="tab==='修訂'">
            <p>模型會接收待修正文與建議，可能產生費用。受保護引文保持原樣。批次只產生建議，逐章確認才套用。</p>
            <p>{{ instruction(current,pos) }}</p>
            <button :disabled="busy" @click="propose([pos])">自動修訂本章</button>
            <button v-if="!busy" :disabled="!targets.length" @click="propose(targets)">批次修訂 {{ targets.length }} 章</button>
            <button v-else @click="stop=true">本章後停止</button>
            <button v-for="i in pending" @click="go(i)">草案 {{ i+1 }}</button>
            <template v-if="current.proposal">
              <div class="card" v-for="p in current.proposal.changes"><del>{{ p.before }}</del><p>{{ p.after }}</p><small>{{ p.why }}</small></div>
              <button class="primary" :disabled="busy" @click="replace(current.proposal.draft)">套用草案</button>
              <button :disabled="busy" @click="current.proposal=null;dirty=true">捨棄</button>
            </template>
          </template>
        </aside>
      </div>
    </div>
  </Teleport>
</template>
<script setup>
import { checkFrame } from '../assessment'
import ProductionDesk from './ProductionDesk.vue'
import {validateForge} from '../production'
import NarrativeLab from './NarrativeLab.vue'
import {validateLab} from '../decisions'
import StoryAtlas from './StoryAtlas.vue'
import { computed, ref, watch, nextTick, onMounted, onUnmounted } from 'vue'
import service from '../../api/index'
import { getStorylines } from '../../api/simulation'

const props = defineProps({ session: Object, lines: Array, projectId: String })
const emit = defineEmits(['close'])
const book = ref({title:'未命名', author:'', chapters:[]})
const chapters = computed(()=>book.value.chapters)
const pos=ref(0), tab=ref('全書'), mode=ref('閱讀'), font=ref(19), paper=ref(null)
const current=computed(()=>chapters.value[pos.value])
const message=ref(''), search=ref(''), person=ref(''), before=ref('')
const busy=ref(false), dirty=ref(false), stop=ref(false)
const size=computed(()=>chapters.value.reduce((s,c)=>s+c.text.length,0))
const changed=computed(()=>chapters.value.some(c=>c.text!==c.original))
const analyzed=computed(()=>chapters.value.filter(c=>c.report).length)
const indices=fn=>chapters.value.map((c,i)=>i).filter(i=>fn(chapters.value[i],i))
const filtered=computed(()=>indices(c=>(!bookmarks.value||c.star)&&(c.title+c.text+(c.note||'')).includes(search.value)))
const pending=computed(()=>indices(c=>c.proposal))
const targets=computed(()=>indices((c,i)=>!c.proposal && c.text===c.original &&
  (book.value.structure?.issues.some(x=>x.chapter===i+1) || ['停滯','重複'].includes(c.report?.pace))))
const people=computed(()=>[...new Set(chapters.value.flatMap(c=>c.report?.arcs.map(a=>a.name)||[]))])
const arc=computed(()=>chapters.value.flatMap((c,i)=>(c.report?.arcs||[]).filter(a=>a.name===person.value).map(a=>({...a,i}))))
const alias=ref('')
function merge(){
  const name=alias.value.trim()
  if(name===person.value || !confirm('將本線的「'+person.value+'」記為「'+name+'」，並清除舊結構評估以便重評？'))return
  for(const c of chapters.value.filter(x=>x.line===current.value.line)){
    for(const a of c.report?.arcs||[])if(a.name===person.value)a.name=name
  }
  person.value=name;alias.value='';book.value.structure=null;dirty.value=true
}
function go(i){
  if(!Number.isInteger(i)||!chapters.value[i]) return
  pos.value=i
  mode.value='閱讀'
  nextTick(()=>{if(paper.value) paper.value.scrollTop=0})
}
function replace(text){
  const c=current.value
  c.undo=c.text;c.done=false;c.text=text;c.proposal=null;dirty.value=true
}
function swap(){replace(current.value.undo)}
function typing(e){
  const c=current.value
  c.undo=before.value;c.done=false;c.text=e.target.value;c.proposal=null;dirty.value=true
}
function instruction(c,i){
  return book.value.structure?.issues.find(x=>x.chapter===i+1)?.fix ||
    c.report?.reason || '刪減重複交代，以人物行動呈現心理轉變。'
}
async function run(fn){
  if(busy.value)return
  busy.value=true;stop.value=false;message.value=''
  try{await fn()}catch(e){message.value=e.response?.data?.error||e.message}
  finally{busy.value=false}
}
function load(b){
  snapshot()
  if(!b || !Array.isArray(b.chapters)||!b.chapters.length||b.chapters.length>300)throw Error('需要 1 到 300 章')
  if(typeof b.title!=='string'||(b.author!=null && typeof b.author!=='string'))throw Error('書名或作者格式錯誤')
  for(const c of b.chapters){
    if(typeof c.text!=='string'||!c.text.trim()||typeof c.title!=='string')throw Error('章節格式錯誤')
    c.original??=c.text;c.line??='正文';c.candidates??=[];c.anchors??=[]
    if(typeof c.original!=='string'||!Array.isArray(c.candidates)||!Array.isArray(c.anchors)
      || (c.report&&(!Array.isArray(c.report.arcs)||!Array.isArray(c.report.payoffs)))
      || (c.proposal&&(!Array.isArray(c.proposal.changes)||typeof c.proposal.draft!=='string')))throw Error('審稿格式錯誤')
    const valid=items=>items.every(x=>x&&typeof x==='object'&&!Array.isArray(x))
    if(!valid(c.candidates)||!c.anchors.every(x=>typeof x==='string')||
       (c.report&&(!valid(c.report.arcs)||!valid(c.report.payoffs)))||
       (c.proposal&&!valid(c.proposal.changes)))throw Error('無效的工程資料')
  }
  if(b.structure&&!['characters','turns','issues','matches'].every(k=>Array.isArray(b.structure[k])))throw Error('結構資料不完整')
  if(b.structure&&['characters','turns','issues','matches'].some(k=>b.structure[k].some(x=>!x||typeof x!=='object')))throw Error('結構格式錯誤')
  if(b.weights && (!Array.isArray(b.weights)||b.weights.length!==3||b.weights.some(n=>!Number.isInteger(n)||n<0||n>5)))throw Error('權重格式錯誤')
  if(b.forge!=null)validateForge(b.forge)
  if(b.lab!=null)validateLab(b.lab,b.chapters.length)
  if(b.blueprint){
    b.blueprint=checkFrame(b.blueprint)
    if(b.blueprint.length!==b.chapters.length)throw Error('提綱章數不符')
  }
  if(b.variant){
    b.variant.plan=checkFrame(b.variant.plan)
    const v=b.variant
    if(typeof v.title!=='string'||typeof v.brief!=='string'||!Array.isArray(v.plan)||!Array.isArray(v.rows)
      ||v.plan.length!==b.chapters.length||v.rows.length>v.plan.length||v.plan.some((s,i)=>!s||s.n!==i+1)
      ||v.rows.some((r,i)=>!r||r.n!==i+1||['text','title','beat'].some(k=>typeof r[k]!=='string')))throw Error('新書進度錯誤')
  }
  b.chapters.forEach((c,i)=>{
    if(typeof c.line==='number')c.line=String(c.line)
    if(typeof c.line!=='string' || (c.depends!=null&&(!Number.isInteger(c.depends)||c.depends<0||c.depends>i)))throw Error('時間線或前因格式錯誤')
  })
  caching.value=false;clearTimeout(timer);forgeOpen.value=false;labOpen.value=false;atlas.value=false;bookmarks.value=false
  book.value=b;alias.value='';search.value='';person.value='';dirty.value=false;tab.value='全書';go(0)
}
function safeLeave(){return !dirty.value||confirm('未另存的變更會遺失。仍要離開目前書稿嗎？')}
function close(){if(safeLeave())emit('close')}
async function openFile(e){
  const f=e.target.files[0];e.target.value=''
  if(!f||busy.value||!safeLeave())return
  if(f.size>16000000){message.value='檔案超過 16 MB';return}
  await run(async()=>{
    const text=(await f.text()).replace(/\r\n?/g,'\n')
    if(/\.json$/i.test(f.name)){
      const data=JSON.parse(text)
      if(!Array.isArray(data))return load(data)
      const blueprint=checkFrame(data)
      load({title:'匿名骨架',blueprint,chapters:blueprint.map(s=>({
        title:'第 '+s.n+' 章',line:'線 '+s.lane,depends:s.cause,
        text:'【章節提綱】人物 '+s.cast.join('、')+' · 張力 '+s.tension+(s.turn?' · 轉折':'')+
          ' · 埋設 '+s.plant.join('、')+' · 回應 '+s.resolve.join('、')
      }))})
      atlas.value=true
      message.value='已載入匿名骨架，請至「骨架再創作」設定新故事。此書稿只有提綱。'
      return
    }
    const parts=text.split(/^##[ \t]+/m),intro=parts.shift()
    if(parts.length && intro.replace(/^# [^\n]*/,'').trim())parts.unshift('序章\n'+intro.replace(/^# [^\n]*/,'').trim())
    const title=intro.match(/^# (.+)$/m)?.[1]||f.name.replace(/\.[^.]+$/,'')
    load({title,author:'',chapters:parts.length?parts.map(p=>({title:p.split('\n')[0],text:p.slice(p.indexOf('\n')+1).trim()})):[{title,text}]})
  })
}
function download(blob,name){
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}
function save(){
  if(chapters.value.some(c=>!c.text.trim())){message.value='另存前請補齊空白章節';return}
  download(new Blob([JSON.stringify(book.value)],{type:'application/json'}),book.value.title+'.storyforge.json')
  dirty.value=false;message.value='已請求下載工程，請確認檔案已儲存。'
}
function post(action,data){
  const timeout=900000
  if(action==='read')return service({url:'/api/editor/read',method:'post',data,timeout})
  if(action==='structure')return service({url:'/api/editor/structure',method:'post',data,timeout})
  return service({url:'/api/editor/revise',method:'post',data,timeout})
}
function analyze(){
  run(async()=>{
    for(const line of new Set(chapters.value.map(c=>c.line))){
      const group=chapters.value.filter(c=>c.line===line)
      for(let i=0;i<group.length;i+=4){
        const batch=group.slice(i,i+4)
        if(batch.every(c=>c.report))continue
        if(stop.value){message.value='已暫停，可另存工程後繼續。';return}
        message.value='逐章分析　'+analyzed.value+' / '+chapters.value.length
        const {data}=await post('read',{previous:group.slice(0,i).map(c=>c.report.beat),
          chapters:batch.map(c=>({title:c.title,text:c.original,candidates:c.candidates}))})
        batch.forEach((c,j)=>c.report=data[j]);dirty.value=true
      }
    }
    if(stop.value){message.value='已暫停';return}
    message.value='正在分析全書結構…'
    const {data}=await post('structure',{chapters:chapters.value.map(c=>({title:c.title,text:c.original,report:c.report}))})
    book.value.structure=data;dirty.value=true;message.value='結構分析完成，請另存工程。'
  })
}
function propose(ids){
  run(async()=>{
    for(const i of ids){
      if(stop.value){message.value='已停止，既有草案保留。';return}
      const c=chapters.value[i];message.value='修訂　'+c.title
      if(c.anchors.some(a=>!c.text.includes(a)))throw Error('引文已變更，請先核對或還原原稿：'+c.title)
      const {data}=await post('revise',{text:c.text,anchors:c.anchors,instruction:instruction(c,i)})
      c.proposal=data;dirty.value=true
    }
    message.value='草案已備妥，請逐章確認。'
  })
}
function publish(format){
  run(async()=>{
    if(!book.value.title.trim()||chapters.value.some(c=>!c.text.trim()))throw Error('匯出前請補齊書名和空白章節')
    const blob=await service({url:'/api/editor/export',method:'post',responseType:'blob',
      data:{format,title:book.value.title,author:book.value.author,chapters:chapters.value.map(({title,text})=>({title,text}))}})
    download(blob,book.value.title+'.'+format)
  })
}
const forgeOpen=ref(false),labOpen=ref(false),atlas=ref(false),bookmarks=ref(false),caching=ref(false),saved=ref(false)
const key='storyforge.editor.snapshot.v1'
let timer,stamp=''
try{saved.value=!!localStorage.getItem(key)}catch{}
function jump(i){
  if(busy.value)return
  forgeOpen.value=false;labOpen.value=false;atlas.value=false;bookmarks.value=false;search.value='';go(i)
}
function update(fields){Object.assign(book.value,fields);dirty.value=true}
function snapshot(){
  if(!caching.value)return
  try{
    const old=localStorage.getItem(key)
    if((old?JSON.parse(old).stamp:'')!==stamp)throw Error()
    const id=crypto.randomUUID()
    localStorage.setItem(key,JSON.stringify({stamp:id,book:book.value,pos:pos.value,font:font.value}))
    stamp=id;saved.value=true
  }catch{caching.value=false;message.value='暫存衝突、空間不足或儲存不可用，請另存工程。'}
}
function toggleCache(){
  if(caching.value){snapshot();caching.value=false;return}
  if(!confirm('啟用後將覆蓋唯一的本機暫存，包含未加密的全文及筆記。共用裝置請勿使用。'))return
  try{stamp=JSON.parse(localStorage.getItem(key)||'{}').stamp||''}catch{message.value='暫存無法讀取';return}
  caching.value=true;snapshot()
}
function resume(){
  if(!safeLeave())return
  snapshot()
  try{
    const data=JSON.parse(localStorage.getItem(key))
    load(data.book);stamp=data.stamp;caching.value=true
    if(Number.isInteger(data.pos)&&chapters.value[data.pos])go(data.pos)
    font.value=Math.max(15,Math.min(30,Number(data.font)||19))
    dirty.value=true;message.value='已接續暫存，請另存工程。'
  }catch{message.value='無法讀取暫存，請從工程檔開啟。'}
}
function erase(){
  if(!confirm('清除本機暫存？已下載的工程不受影響。'))return
  try{localStorage.removeItem(key);caching.value=false;saved.value=false}catch{message.value='無法清除暫存'}
}
watch([book,pos,font],()=>{
  clearTimeout(timer)
  if(caching.value)timer=setTimeout(snapshot,600)
},{deep:true})
function shortcut(e){
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='s'){
    e.preventDefault()
    if(chapters.value.length&&!busy.value)save()
  }
}
onMounted(()=>window.addEventListener('keydown',shortcut))
onUnmounted(()=>{clearTimeout(timer);snapshot();window.removeEventListener('keydown',shortcut)})
function warn(e){snapshot();if(dirty.value){e.preventDefault();e.returnValue=''}}
onMounted(()=>{
  window.addEventListener('beforeunload',warn)
  if(props.session)run(async()=>{
    const list=[]
    for(const l of props.lines.filter(l=>!l.parent)){
      const {data}=await getStorylines(props.session.id,{project_id:props.projectId,storyline_id:l.id})
      for(const r of data){
        const candidates=[]
        for(const h of r.review?.resolved||[]){
          const seed=data.find(x=>x.round_num===h.planted)?.review?.seeds.find(x=>x.label===h.label)
          if(seed)candidates.push({...h,seed:seed.quote})
        }
        for(const h of (r.evidence||[]).filter(x=>x.kind==='payoff')){
          const seed=data.flatMap(t=>t.evidence||[]).find(x=>x.kind==='seed'&&x.id===h.id)
          if(seed)candidates.push({label:h.id,seed:seed.quote,quote:h.quote})
        }
        const anchors=[...(r.evidence||[]),...(r.review?.states||[]),...(r.review?.resolved||[]),...(r.review?.seeds||[])].map(h=>h.quote)
        list.push({line:l.id,title:l.title+' · '+r.round_num,n:r.round_num,text:r.narrative,anchors,candidates})
      }
    }
    load({title:'推演書稿',author:'',chapters:list.sort((a,b)=>a.n-b.n)})
  })
})
onUnmounted(()=>window.removeEventListener('beforeunload',warn))
</script>
<style scoped>
.desk{position:fixed;inset:0;z-index:9999;background:#f7f4eb;color:#183830;overflow:auto;font:15px/1.75 system-ui,sans-serif;color-scheme:light}
.desk *{box-sizing:border-box;min-width:0;overflow-wrap:anywhere}
header,.row{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
header{background:#143f3d;color:#faf6ea;padding:14px 3%;gap:10px}
header strong{margin-right:auto;letter-spacing:.14em;font-size:19px}
button,input,select,.pick{border:1px solid #98a99e;border-radius:6px;padding:6px 10px;background:transparent;font:inherit;color:inherit}
button,.pick{cursor:pointer}
button:hover,.pick:hover,button[aria-current=true],.primary{background:#176359;color:white}
button:disabled{opacity:.48;cursor:default}
.empty{max-width:640px;margin:12vh auto;padding:24px}
h1,h2{font:600 28px/1.5 serif;margin:18px 0}
h3{font-size:16px;margin:18px 0 8px;font-weight:650}
p{margin:10px 0}
.notice{background:#f5e5c3;padding:8px 3%}
.spread{display:grid;grid-template-columns:clamp(190px,19%,320px) 1fr clamp(290px,26%,440px);height:calc(100dvh - 76px)}
main input[type=checkbox]{width:auto}
main input[aria-label]{width:100%}
aside,main{padding:18px;overflow:auto}
aside{background:#eeefe6;font-size:14px}
main{padding:18px 5%}
aside input,aside select,.item,nav button{display:block;width:100%;margin-bottom:7px;text-align:left}
nav button{border-color:transparent}
.row select{flex:1;max-width:100%}
article,textarea{display:block;white-space:pre-wrap;font:19px/2.05 "Noto Serif TC","Songti TC",serif;width:100%;height:calc(100dvh - 300px);min-height:280px;overflow:auto;padding:0 10px 70px 0}
textarea{background:white;color:#183830;padding:14px;border:1px solid #9daea0;resize:vertical}
.card{padding:12px;border-left:3px solid #b77e43;background:#fffdf6;margin:12px 0}
.card del{color:#955039}
.bars{display:grid;align-items:end;grid-auto-rows:64px;gap:2px}
.bars button{padding:0;border:0;border-radius:2px;flex:1 0 6px;min-width:0;background:#267566}
.bars .slow{background:#b4592b}
@media(max-width:920px){.spread{display:block;height:auto}nav{max-height:110px;overflow:auto}aside{padding:14px}article,textarea{height:56vh}header strong{width:100%}.desk{font-size:14px}}
</style>
