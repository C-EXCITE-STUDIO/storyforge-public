<template>
  <main class="lab">
    <div class="bar">
      <select aria-label="章節" :value="n" @change="go(+$event.target.value)">
        <option v-for="(c,i) in book.chapters" :value="i+1">{{i+1}} · {{c.title}}</option>
      </select>
      <button @click="emit('jump',n-1)">回到正文 ↗</button>
      <button v-for="t in tabs" :class="{active:tab===t}" @click="tab=t">{{t}}</button>
    </div>
    <div class="ribbon" aria-label="逐章張力與情緒">
      <button v-for="(r,i) in plan" :title="(i+1)+' · '+book.chapters[i].title" :class="{here:r.n===n}" @click="go(i+1)">
        <i :style="{height:6+r.tension*8+'px'}"></i>
        <b :style="{bottom:25+4*(scenes.get(i+1)?.emotion||0)+'px'}"></b>
      </button>
    </div>
    <small>切換章節或離開前請記錄人物、關係與場景，再另存工程。柱為原稿張力 · 圓點為作者標記情緒 · 第 {{n}} 章 · {{chapter.line}} · {{lab.scenes.length}} 個已記錄場景</small>
    <p v-if="msg" role="status">{{msg}}</p>
    <fieldset :disabled="busy">
    <div v-if="tab===tabs[0]" class="grid">
      <section>
        <h3>人物狀態 · 第 {{n}} 章</h3>
        <label>人物姓名<input list="names" :value="s.actor" @change="switchActor($event.target.value.trim())"></label>
        <datalist id="names"><option v-for="a in names" :value="a"/></datalist>
        <div class="bar"><button v-for="a in names.slice(0,12)" :class="{active:a===s.actor}" @click="switchActor(a)">{{a}}</button></div>
        <label v-for="(label,k) in fields">{{label}}<input v-model="person[k]"></label>
        <small>標籤、已知、資源用頓號隔開。量表為作者假設。證據須逐字見於本章。</small>
        <label v-for="(axis,i) in axes">{{axis}} {{person.values[i]}}<input type="range" min="0" max="100" v-model.number="person.values[i]"></label>
        <button class="primary" @click="savePerson">記錄人物</button>
        <p v-for="a in history"><button @click="go(a.n,a.name)">第 {{a.n}} 章</button> {{a.values.join(' / ')}} · {{a.goal}} <br>「{{a.quote}}」{{book.chapters[a.n-1].text.includes(a.quote)?'':'（引文已變）'}}</p>
      </section>
      <section>
        <h3>有向關係 · 截至本章</h3>
        <label>對象<input list="names" v-model.trim="target"></label>
        <label>信任 {{trust}}<input type="range" min="-100" max="100" v-model.number="trust"></label>
        <label>原文證據<input v-model="evidence"></label>
        <button @click="saveEdge">記錄關係</button>
        <div v-for="e in network" class="edge">
          <button @click="switchActor(e.from);target=e.to">{{e.from}} → {{e.to}}</button>
          <meter min="-100" max="100" :value="e.trust"/> {{e.trust}}
          <button @click="go(e.n,e.from)">#{{e.n}}</button><small>{{e.quote}}</small>
        </div>
        <details open><summary>本章取證</summary><p class="excerpt">{{chapter.text}}</p></details>
      </section>
    </div>
    <div v-if="tab===tabs[1]">
      <h3>{{s.actor||'請先建立人物'}} · {{person.goal}}</h3>
      <label>當下情境<input v-model="s.context"></label>
      <label>關係對象<select v-model="target"><option value="">無</option><option v-for="e in network.filter(e=>e.from===s.actor)">{{e.to}}</option></select></label>
      <small>每項貢獻 = 人物權重 × 效果 ÷ 5，四捨五入。關係權重加上信任值一半後限制在 0–100。分數是偏好，非機率。</small>
      <div class="grid">
        <section v-for="(o,i) in s.options" :key="i">
          <h3>行動 {{i+1}} · {{rating(i).score??'不可行'}}</h3>
          <label v-for="(label,k) in choiceFields">{{label}}<input v-model="o[k]"></label>
          <label v-for="(axis,j) in axes">{{axis}} {{o.effects[j]}}<input type="range" min="-5" max="5" v-model.number="o.effects[j]"></label>
          <strong>{{rating(i).blocked.join('、')||'貢獻 '+rating(i).parts.join(' / ')}}</strong>
          <details v-for="r in o.path"><summary>{{r.title}}</summary><p class="excerpt">{{r.text}}</p></details>
          <button :disabled="rating(i).score===null" @click="branch(o)">推演三章</button>
        </section>
      </div>
      <p>本機排序 · {{available.map(r=>r.o.title+' '+r.score).join(' ＞ ')||'尚無可行行動'}} {{available.length>1&&available[0].score-available[1].score<=10?'｜接近，宜保留雙案':''}}</p>
      <button class="primary" @click="saveScene">記錄場景</button>
      <details>
        <summary>第二意見 · TypeSafe Jev（選用）</summary>
        <p>只送下列內容。需後端設定 TYPESAFE_API_KEY，可能產生費用。數值為模型偏好，與市場反應無關。</p>
        <pre>{{JSON.stringify(payload,null,2)}}</pre>
        <button :disabled="available.length<2" @click="judge">確認傳送給 Jev</button>
        <p v-if="answer">Jev 選擇 {{payload.options[answer.index]}} · 按原順序 {{answer.probabilities.map(x=>Math.round(x*100)+'%').join(' / ')}} · {{answer.usage}}</p>
      </details>
    </div>
    <div v-if="tab===tabs[2]" class="grid">
      <section>
        <h3>Story DNA 2.0 · 鎖定要保留的功能</h3>
        <label v-for="(label,k) in elements">{{label}}<span><input type="checkbox" v-model="s.keep" :value="k"><input v-model="s[k]"></span></label>
        <label>情緒 {{s.emotion}}<input type="range" min="-5" max="5" v-model.number="s.emotion"></label>
        <label>新增前因章<input v-model="parents" placeholder="以頓號分隔，例如 1、3"></label>
        <button class="primary" @click="saveScene">記錄場景</button>
        <p>原始前因與伏筆連線會保留。以下按已記錄資料推算。</p>
        <div class="bar"><button v-for="a in edges[n-1]" @click="go(a)">#{{a}} →</button><strong>第 {{n}} 章</strong><button v-for="a in scope.slice(1)" @click="go(a)">→ #{{a}}</button></div>
        <p>埋設 {{plan[n-1].plant.join('、')||'—'}} · 回收 {{plan[n-1].resolve.join('、')||'—'}}</p>
      </section>
      <section>
        <h3>局部改寫 · 影響 {{scope.length}} 章</h3>
        <label>替換指示<input v-model="instruction" placeholder="將索賠憑據換成一段失真的錄音"></label>
        <p>只向已設定的寫作模型送出勾選章稿、保護引文和指示。請核對功能是否保留。</p>
        <div class="bar"><label v-for="a in scope"><input type="checkbox" v-model="selected" :value="a">#{{a}}</label></div>
        <button @click="draft">預覽改寫</button>
        <button v-if="patch.length" @click="apply(false)">套用整批</button>
        <button v-if="lab.undo.length" @click="apply(true)">撤銷上批</button>
        <div v-for="r in patch"><h4>第 {{r.n}} 章</h4><div v-for="d in r.changes"><del>{{d.before}}</del><p>{{d.after}}</p><small>{{d.why}}</small></div></div>
      </section>
    </div>
    </fieldset>
  </main>
</template>
<script setup>
import {computed,ref,watch} from 'vue'
import service from '../../api/index'
import {frame} from '../assessment'
import {axes,fields,elements,tokens,character,scene,relations,rank,packet,graph,impact,applyPatch,validateLab} from '../decisions'
const props=defineProps({book:Object,pos:Number,busy:Boolean})
const emit=defineEmits(['jump','update','busy'])
const tabs=['人物與關係','決策與分支','因果與改寫'],tab=ref(tabs[0])
const choiceFields={title:'行動',need:'需要已知',spend:'需要資源',tags:'行為標籤',cost:'代價'}
const copy=x=>JSON.parse(JSON.stringify(x))
const lab=computed(()=>props.book.lab||{version:2,people:[],edges:[],scenes:[],undo:[]})
const plan=computed(()=>props.book.blueprint||frame(props.book))
const scenes=computed(()=>new Map(lab.value.scenes.map(x=>[x.n,x])))
const n=ref(1),s=ref(),person=ref(),target=ref(''),trust=ref(0),evidence=ref(''),msg=ref('')
const parents=ref(''),instruction=ref(''),selected=ref([]),patch=ref([]),answer=ref(null)
const chapter=computed(()=>props.book.chapters[n.value-1])
const names=computed(()=>[...new Set([...lab.value.people.map(p=>p.name),...props.book.chapters.flatMap(c=>c.report?.arcs.map(a=>a.name)||[])])])
const network=computed(()=>relations(lab.value,n.value))
const history=computed(()=>lab.value.people.filter(p=>p.name===s.value.actor).sort((a,b)=>a.n-b.n))
const edge=computed(()=>network.value.find(e=>e.from===s.value.actor&&e.to===target.value))
const ranked=computed(()=>rank(person.value,s.value.options,edge.value?.trust||0))
const rating=i=>ranked.value.find(x=>x.i===i)
const available=computed(()=>ranked.value.filter(x=>x.score!==null))
const payload=computed(()=>packet(person.value,s.value,ranked.value))
const edges=computed(()=>graph(props.book,plan.value))
const scope=computed(()=>impact(edges.value,n.value))
go(props.pos+1)
watch([edge,target],()=>{trust.value=edge.value?.trust||0;evidence.value=edge.value?.n===n.value?edge.value.quote:''})
watch(payload,()=>answer.value=null)
function switchActor(name){
  s.value.actor=name
  person.value=character(props.book,n.value,name)
  if(!history.value.some(a=>a.n===n.value))person.value.quote=chapter.value.anchors?.[0]||''
  target.value=network.value.find(e=>e.from===name)?.to||''
}
function go(id,actor){
  if(props.busy)return
  n.value=id
  s.value=copy(scenes.value.get(id)||scene(props.book,id))
  parents.value=s.value.causes.join('、')
  switchActor(actor||s.value.actor)
  msg.value='';patch.value=[];selected.value=[id];answer.value=null
}
function commit(fields){
  const value=validateLab({...lab.value,...fields},props.book.chapters.length)
  emit('update',{lab:value})
  msg.value='已記錄，請另存工程。'
}
function cited(q){return q.trim()&&chapter.value.text.includes(q)}
function savePerson(){
  const p=person.value
  if(!p.name||!cited(p.quote)){msg.value='請填姓名與本章原文證據';return}
  commit({people:[...lab.value.people.filter(a=>a.n!==n.value||a.name!==p.name),copy(p)]})
}
function saveEdge(){
  const from=s.value.actor,to=target.value
  if(!from||!to||from===to||!cited(evidence.value)){msg.value='請選不同人物，填寫本章原文證據';return}
  commit({edges:[...lab.value.edges.filter(e=>e.n!==n.value||e.from!==from||e.to!==to),
    {n:n.value,from,to,trust:trust.value,quote:evidence.value}]})
}
function saveScene(){
  const causes=tokens(parents.value).map(Number)
  if(causes.some(x=>!Number.isInteger(x)||x<=0||x>=n.value)){msg.value='前因必須早於本章';return false}
  s.value.causes=causes
  commit({scenes:[...lab.value.scenes.filter(x=>x.n!==n.value),copy(s.value)]})
  patch.value=[]
  return true
}
async function run(fn){
  if(props.busy)return
  emit('busy',true);msg.value='處理中…'
  try{await fn()}catch(e){msg.value=e.response?.data?.error||e.message||'操作失敗，請檢查設定'}finally{emit('busy',false)}
}
function judge(){
  if(!s.value.context.trim()||!person.value.goal.trim()||!s.value.actor){msg.value='請填人物、欲望與情境';return}
  run(async()=>{
    answer.value=null
    const {data}=await service({url:'/api/editor/decision',method:'post',timeout:40000,data:{...payload.value,consent:true}})
    answer.value=data;msg.value='已取得第二意見，未變更原稿。'
  })
}
function branch(o){
  if(!s.value.context||!confirm('送出情境、人物資料與選項至寫作模型，成功後替換此行動的試寫？'))return
  run(async()=>{
    const brief='從同一決策點推演三章，先行動、再反制、再兌現代價。'+JSON.stringify({...payload.value,action:o.title,cost:o.cost})
    const rows=[1,2,3].map(i=>({n:i,lane:1,cast:[1],turn:i===1,tension:2+i,plant:i===1?[1]:[],resolve:i===3?[1]:[],cause:i-1}))
    const {data}=await service({url:'/api/editor/adapt',method:'post',timeout:900000,data:{plan:rows,brief,previous:[]}})
    o.path=data
    saveScene()
  })
}
function draft(){
  if(!instruction.value.trim()||!selected.value.length){msg.value='請勾選章節並填寫指示';return}
  if(!confirm('送出已勾選的 '+selected.value.length+' 章給寫作模型預覽？'))return
  run(async()=>{
    patch.value=[]
    const rows=[]
    for(const id of scope.value.filter(x=>selected.value.includes(x))){
      const c=props.book.chapters[id-1],a=scenes.value.get(id)
      const locks=a?.keep.map(k=>elements[k]+'：'+a[k])||[]
      const {data}=await service({url:'/api/editor/revise',method:'post',timeout:900000,
        data:{text:c.text,anchors:c.anchors,instruction:instruction.value+'。保留：'+locks.join('、')}})
      rows.push({n:id,before:c.text,after:data.draft,changes:data.changes})
    }
    patch.value=rows;msg.value='請逐項比對，套用後可撤銷最近一批。'
  })
}
function apply(undo){
  try{
    const rows=undo?lab.value.undo:patch.value
    applyPatch(props.book,rows,undo)
    commit({undo:undo?[]:rows.map(({n,before,after})=>({n,before,after}))})
    patch.value=[]
  }catch(e){msg.value=e.message}
}
</script>
<style scoped>
.lab{max-width:1260px;margin:auto;padding:18px clamp(12px,3vw,42px) 64px;overflow-wrap:anywhere}
fieldset{border:0;padding:0;min-width:0;margin:0}
.bar,.edge{display:flex;align-items:center;flex-wrap:wrap;gap:8px}
select,input,button{box-sizing:border-box;max-width:100%;background:#fffdf6;color:#173d35;border:1px solid #bdcfc4;padding:7px;border-radius:6px;font:inherit}
button,summary{cursor:pointer}
button:hover,.active,.primary{background:#185746;color:white}
button:disabled{opacity:.5}
input,select{min-width:0;accent-color:#206355}
label{display:flex;align-items:center;gap:9px;margin:8px 0}
label>input:not([type=checkbox]),label>span,label>span>input:not([type=checkbox]){flex:1;min-width:0}
label>span{display:flex}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(310px,100%),1fr));gap:14px;margin:15px 0}
section,details{min-width:0;background:#fffcf4;border:1px solid #dcd7c8;border-radius:12px;padding:15px;margin-top:12px}
h3{margin:0 0 12px}small{display:block;color:#52695f}.edge{padding:10px 0;border-bottom:1px solid #ddd}
.edge small{width:100%}.excerpt,pre{max-height:42vh;overflow:auto;white-space:pre-wrap}
.ribbon{display:flex;align-items:end;overflow:auto;height:68px;margin-top:8px;background:#e8e9dd;border-radius:7px}
.ribbon button{position:relative;flex:1;min-width:10px;height:100%;border:0;padding:1px;background:transparent}
.ribbon i,.ribbon b{position:absolute;bottom:0;left:10%;width:80%;background:#75998a}
.ribbon b{width:6px;height:6px;border-radius:50%;background:#ba592c;left:calc(50% - 3px)}
.ribbon .here,.ribbon button:hover{background:#f2c78f}.here i{background:#125445}
</style>
