<template>
  <section class="atlas">
    <div class="tools">
      <button :disabled="busy" @click="$emit('jump',index)">← 回到正文</button>
      <button v-for="x in ['結構','人物卡','評測','骨架再創作']" :aria-pressed="tab===x" @click="tab=x">{{ x }}</button>
      <button @click="report">下載評測 JSON</button>
    </div>
    <h2>{{ book.title }}　<small>{{ cs.length }} 章 · {{ a.lanes.length }} 線 · {{ a.cards.length }} 張人物卡</small></h2>
    <p>原稿審讀 {{ cs.filter(c=>c.report).length }} 章 · 已改 {{ a.rows.filter(r=>r.stale).length }} 章。人物、轉折、伏筆判斷沿用原稿，工作稿即時計算引文與同段。</p>
    <template v-if="tab==='結構'">
      <div class="tools"><strong>敘事線　按出場順序排列</strong> ◆ 轉折　○ 埋設　● 回應　橙框 待查　<button @click="turnsOnly=!turnsOnly">{{ turnsOnly?'顯示全部':'只看轉折' }}</button></div>
      <div class="lane" v-for="[line,ids] in a.lanes">
        <b>{{ line }}</b>
        <div class="track"><button v-for="i in ids.filter(i=>!turnsOnly||plan[i].turn)" :title="cs[i].title"
          :aria-pressed="i===index" :class="{alert:a.rows[i].reasons.length}" @click="index=i">
          {{ i+1 }}{{ plan[i].turn?'◆':'' }}{{ plan[i].plant.length?'○':'' }}{{ plan[i].resolve.length?'●':'' }}
          <span class="level" :style="{width:plan[i].tension*20+'%'}"></span>
        </button></div>
      </div>
      <div class="pair">
        <div><h3>第 {{ index+1 }} 章 · {{ active.title }}</h3>
          <p>{{ active.intent || active.report?.beat || active.text.slice(0,130) }}</p>
          <button :disabled="busy" @click="$emit('jump',index)">閱讀此章</button>
          <label>本章目的與代價<textarea aria-label="本章目的" :value="active.intent" @input="set('intent',$event.target.value)" maxlength="2000"></textarea></label>
          <label>作者指定前因
            <select :value="active.depends||0" @change="set('depends',+$event.target.value)">
              <option value="0">無</option><option v-for="n in index" :value="n">{{ n }} · {{ cs[n-1].title }}</option>
            </select>
          </label>
        </div>
        <div><h3>與本章相關 · {{ edges.length }}</h3>
          <p v-if="!edges.length">尚無連線。可指定前因，或先審讀原稿。</p>
          <div class="edge" v-for="x in edges">
            <b>{{ x.kind }}　</b>
            <button v-if="x.from!==null" @click="index=x.from">{{ x.from+1 }}</button><span v-else>來源待查</span>
            {{ x.kind==='結構'?' ↔ ':' → ' }}<button @click="index=x.to">{{ x.to+1 }}</button>
            <p>{{ x.label }}　{{ x.verdict }} {{ x.intact===false?' · 引文待查':'' }}</p>
            <small v-if="x.seed">{{ x.seed }} → {{ x.quote }}</small>
          </div>
        </div>
      </div>
    </template>
    <template v-if="tab==='人物卡'">
      <p>按線區分同名人物。僅統計審讀選出的主要行動者。共同出場不代表合作，也不代表讀者喜愛。</p>
      <p v-if="!a.cards.length">請先在全書頁審讀。</p>
      <div class="cards">
        <div v-for="card in a.cards"><small>{{ card.line }}</small><h3>{{ card.name }}</h3>
          <strong>{{ card.scenes.length }} 章 · {{ card.turns }} 轉折 · {{ card.partners.size }} 位同場人物</strong>
          <div class="tools"><button v-for="i in card.scenes" :title="cs[i].report.beat" @click="$emit('jump',i)">{{ i+1 }}</button></div>
          <details v-for="[other,ids] in card.partners"><summary>{{ other }} · 同場 {{ ids.length }} / {{ card.scenes.length }}</summary>
            <button v-for="i in ids" @click="$emit('jump',i)">{{ i+1 }}</button></details>
        </div>
      </div>
    </template>
    <template v-if="tab==='評測'">
      <div class="cards">
        <div><small>工作稿 · 原始引文逐字保留</small><h2>{{ anchors ? (anchors-lost)+' / '+anchors : '無引文' }}</h2></div>
        <div><small>原稿 · 伏筆成立 / 已判定</small><h2>{{ decided.length ? decided.filter(x=>x.verdict==='成立').length+' / '+decided.length : '未判定' }}</h2>候選 {{ a.readings.length }} 組，工作稿兩端可定位 {{ a.readings.filter(x=>x.intact).length }} 組</div>
        <div><small>跨章同段 · 原稿 → 工作稿</small><h2>{{ a.baseline.length }} → {{ a.repeats.length }}</h2>忽略標點、空白，至少 16 字，僅計完全相同。</div>
      </div>
      <h3>今天先看哪章 · {{ a.queue.length }} 章</h3>
      <p>拖動權重改變檢查順序。每類命中一次就加該項權重，零分隱藏。完成勾選可在正文取消。沒有審讀的項目不計分。</p>
      <div class="tools"><label v-for="(name,j) in ['引文或伏筆','結構','節奏或同段']">{{ name }} {{ weights[j] }}
        <input type="range" min="0" max="5" v-model.number="weights[j]" @change="$emit('update',{weights:[...weights]})"></label></div>
      <div class="edge" v-for="r in a.queue"><button @click="$emit('jump',r.i)">第 {{ r.i+1 }} 章</button>
       　{{ r.priority }} 點 · {{ r.reasons.join(' / ') }}　{{ cs[r.i].title }}
        <p v-for="q in r.lost">找不到「{{ q }}」</p></div>
    </template>
    <template v-if="tab==='骨架再創作'">
      <h3>保留敘事安排，重建故事內容</h3>
      <p>{{ plan.filter(s=>s.turn).length }} 次轉折 · {{ plan.reduce((n,s)=>n+s.plant.length,0) }} 組可定位伏筆 · {{ plan.filter(s=>s.cause).length }} 條作者前因。骨架只保留章號、線號、角色代號、張力及關係位置，不帶原文。未審讀章節的資料可能不完整。</p>
      <button @click="download(plan,'frame')">下載匿名骨架</button>
      <details><summary>查看章節安排</summary><p v-for="s in plan">{{ s.n }} · 線 {{ s.lane }} · 人物 {{ s.cast.join('、') || '—' }} · 張力 {{ s.tension || '—' }} {{ s.turn?'◆':'' }} · 埋 {{ s.plant.join('、') }} → 收 {{ s.resolve.join('、') }}</p></details>
      <p v-if="draft">本方案沿用首批生成時的骨架。變更前因後，請另起方案才會採用。</p>
      <label>新書名<input v-model="title" @input="remember"  maxlength="120" :disabled="!!draft"></label>
      <label>重建題材、人物與動機、機制、代價、結局<textarea v-model="brief" @input="remember" maxlength="5000" :disabled="!!draft" style="min-height:220px" placeholder="填寫各線與角色代號的新身份。第一線的主角必須做出什麼抉擇？"></textarea></label>
      <button v-if="book.lab" :disabled="!!draft" @click="addLocks">加入保留功能與前因</button>
      <button :disabled="!!draft" @click="addStages">加入分批目標欄位</button>
      <p>每行用章號範圍、半形空格和事件描述，例如「1-6 找出異常，暫不揭露原因」。先規劃最後一批才揭露的結果。生成時會再次強調當批目標。</p>
      <p v-if="draft && duplicateTitles(draft.rows).length">重複章名待查 · {{ duplicateTitles(draft.rows).join('、') }}</p>
      <p>每批最多六章。只傳送匿名骨架、新書設定及新書摘要至已設定的模型，可能產生費用。每批後另存工程保留進度。新書以獨立工程下載，請自行核對伏筆與人物。</p>
      <div class="tools">
        <button :disabled="busy || !title.trim() || !brief.trim() || draft?.rows.length===cs.length" @click="generate(false)">生成下一批</button>
        <button :disabled="busy || !title.trim() || !brief.trim() || draft?.rows.length===cs.length" @click="generate(true)">連續生成至完稿</button>
        <button v-if="busy" @click="stop=true">本批後停</button>
        <button v-if="draft?.rows.length" @click="saveNew">下載新書工程</button>
        <button v-if="draft" :disabled="busy" @click="reset">另起方案</button>
      </div>
      <p role="status">{{ draft?.rows.length||0 }} / {{ cs.length }} 章　{{ status }}</p>
      <details v-for="r in draft?.rows"><summary>{{ r.n }} · {{ r.title }}</summary><p style="white-space:pre-wrap">{{ r.text }}</p></details>
    </template>
  </section>
</template>
<script setup>
import { ref,computed } from 'vue'
import { assess,frame,batchRequest,duplicateTitles } from '../assessment'
import {elements} from '../decisions'
import service from '../../api/index'
const props=defineProps({book:Object,pos:Number,busy:Boolean})
const emit=defineEmits(['jump','update','busy'])
const cs=computed(()=>props.book.chapters)
const tab=ref('結構'),index=ref(props.pos),turnsOnly=ref(false)
const active=computed(()=>cs.value[index.value])
const weights=ref([...(props.book.weights||[3,2,1])])
const a=computed(()=>assess(props.book,weights.value))
const plan=computed(()=>props.book.blueprint?.map((s,i)=>({...s,cause:cs.value[i].depends??s.cause}))||frame(props.book))
const edges=computed(()=>a.value.links.filter(x=>x.from===index.value||x.to===index.value))
const decided=computed(()=>a.value.readings.filter(x=>x.verdict!=='未判定'))
const anchors=computed(()=>a.value.rows.reduce((s,r)=>s+r.anchors.length,0))
const lost=computed(()=>a.value.rows.reduce((s,r)=>s+r.lost.length,0))
function set(key,value){
  active.value[key]=value
  emit('update',{})
}
function download(obj,name){
  const node=document.createElement('a')
  node.href=URL.createObjectURL(new Blob([JSON.stringify(obj,null,2)],{type:'application/json'}))
  node.download=name+'.json'
  node.click()
  setTimeout(()=>URL.revokeObjectURL(node.href),30000)
}
function report(){
  const {rows,queue,readings,baseline,repeats}=a.value
  download({weights:weights.value,rows,order:queue.map(x=>x.i+1),readings,baseline,repeats},'review')
}
const draft=computed(()=>props.book.variant)
const title=ref(draft.value?.title||props.book.pitch?.title||''),brief=ref(draft.value?.brief||props.book.pitch?.brief||''),status=ref(''),stop=ref(false)
function addLocks(){
  const lines=brief.value.split('\n')
  for(const s of [...props.book.lab.scenes].sort((a,b)=>a.n-b.n)){
    const parts=s.keep.filter(k=>s[k]).map(k=>elements[k]+' '+s[k])
    if(s.causes.length)parts.push('前因章 '+s.causes.join('、'))
    const row='第 '+s.n+' 章保留 '+parts.join('；')
    if(parts.length&&!lines.includes(row))lines.push(row)
  }
  if(lines.join('\n').length>5000){status.value='超過設定長度，請先精簡保留功能';return}
  brief.value=lines.join('\n')
  status.value='已加入，送出前請核對是否包含原作名稱與引文。'
  remember()
}
function addStages(){
  const lines=brief.value.split('\n')
  for(let i=0;i<cs.value.length;i+=6){
    const key=(i+1)+'-'+Math.min(i+6,cs.value.length)+' '
    if(!lines.some(s=>s.startsWith(key)))lines.push(key)
  }
  brief.value=lines.join('\n')
  remember()
}
function remember(){emit('update',{pitch:{title:title.value,brief:brief.value}})}
function reset(){
  if(confirm('清除本工程中的新書進度？請先下載新書。')){
    emit('update',{variant:null})
    status.value=''
  }
}
async function generate(all){
  if(!confirm('將傳送新書設定、骨架及新書摘要。最多 '+(all?Math.ceil((cs.value.length-(draft.value?.rows.length||0))/6):1)+' 批，每批可能重試一次，確認繼續？'))return
  const v=draft.value||{title:title.value,brief:brief.value,plan:plan.value,rows:[]}
  emit('busy',true)
  stop.value=false
  try{
    let rows=v.rows
    for(let i=0;i<v.plan.length;i+=6)batchRequest(v,Array(i))
    do{
      status.value='生成中…'
      const {data}=await service({url:'/api/editor/adapt',method:'post',timeout:900000,
        data:batchRequest(v,rows)})
      rows=[...rows,...data]
      emit('update',{variant:{...v,rows}})
      status.value='本批完成，請另存工程。'
    }while(all&&!stop.value&&rows.length<v.plan.length)
  }catch(e){status.value=e.response?.data?.error||e.message}
  finally{emit('busy',false)}
}
function saveNew(){
  const {title,rows,plan}=draft.value
  download({title,author:'',chapters:rows.map(r=>({title:r.title,text:r.text,intent:r.beat,
    depends:plan[r.n-1].cause,line:'線 '+plan[r.n-1].lane}))},title+'.storyforge')
}
</script>
<style scoped>
.atlas{max-width:1300px;margin:auto;padding:24px 4% 100px;color:#153c39}
.tools,.track{display:flex;align-items:center;flex-wrap:wrap;gap:7px;margin:10px 0}
button,select,input,textarea{font:inherit;color:inherit;background:#fffdf7;border:1px solid #afc2b9;border-radius:6px;padding:5px 10px;max-width:100%}
button,summary{cursor:pointer}
button:hover,button[aria-pressed=true]{background:#155952;color:white}
button:disabled{opacity:.45}
h2,h3{font-family:serif;margin:12px 0}
small{font:14px system-ui;color:#526863}
.lane{border-top:1px solid #becdc2;padding-top:12px}
.track{display:grid;grid-template-columns:repeat(auto-fit,minmax(66px,1fr))}
.track button{position:relative;padding:8px 0;overflow:hidden}
.alert{border-color:#c4682e}
.level{position:absolute;bottom:0;left:0;height:4px;background:#55ad9d}
.pair,.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,295px),1fr));gap:16px;margin-top:20px}
.pair>div,.cards>div{background:#fffef8;border-radius:10px;padding:18px;border:1px solid #e4decd}
label{display:block;margin:12px 0}
textarea,input:not([type=range]),select{width:100%;display:block}
textarea{min-height:115px}
.edge{border-top:1px solid #cdd6ce;padding:10px 0}
details{margin:12px 0}
</style>
