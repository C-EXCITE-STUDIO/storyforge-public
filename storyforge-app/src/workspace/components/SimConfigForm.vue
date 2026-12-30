<template>
  <div class="flex justify-center pt-8">
    <div class="p-9 px-7 max-w-[650px]">
      <div class="text-center mb-7">
        <FlaskConical :size="40" class="mb-2 text-accent" />
        <h2 class="font-display text-[26px] mb-1.5">敘事模擬</h2>
        <p class="text-secondary-foreground max-w-[520px] mx-auto text-[13px] leading-relaxed">
          基於已建模的角色和關係圖譜，啟動多角色敘事推演。角色將在設定的世界觀中自主互動，生成故事時間線。
        </p>
      </div>

      <!-- Config Panel -->
      <div class="grid grid-cols-2 gap-3 mt-6">
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-muted-foreground">{{ config.narrativeStructure==='LINEAR' ? '模擬輪次' : '每條時間線的章數' }}</label>
          <input v-model.number="config.maxRounds" type="number" min="1" max="500" class="px-3.5 py-2.5 border border-border rounded-md bg-surface-glass/80 text-foreground text-[13px]" />
        </div>
        <div class="flex flex-col gap-1">
          <label class="text-xs font-semibold text-muted-foreground">時間跨度（每輪）</label>
          <select v-model="config.timePerRound" class="px-3.5 py-2.5 border border-border rounded-md bg-surface-glass/80 text-foreground text-[13px]">
            <option value="1h">1 小時</option>
            <option value="6h">6 小時</option>
            <option value="12h">半天</option>
            <option value="24h">一天</option>
            <option value="7d">一週</option>
          </select>
        </div>
        <div class="flex flex-col gap-1 col-span-2">
          <label class="text-xs font-semibold text-muted-foreground">敘事引導方向（可選）</label>
          <textarea v-model="config.narrativeDirection" rows="2" placeholder="例：角色之間的信任危機升級..." class="px-3.5 py-2.5 border border-border rounded-md bg-surface-glass/80 text-foreground text-[13px]" />
        </div>
        <div class="flex flex-col gap-1 col-span-2">
          <label class="text-xs font-semibold text-muted-foreground">初始事件（可選）</label>
          <input v-model="config.initialEvent" placeholder="例：王城傳來密信，北方軍隊已越過邊境" class="px-3.5 py-2.5 border border-border rounded-md bg-surface-glass/80 text-foreground text-[13px]" />
        </div>

        <!-- Narrative Style Section -->
        <div class="mt-4 pt-4 border-t border-dashed border-border col-span-2">
          <h4 class="text-sm font-semibold mb-3">敘事風格設定</h4>
          <div class="grid grid-cols-3 gap-3">
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-muted-foreground">寫作視角 (POV)</label>
              <select v-model="config.narrativeStyle.pov" class="px-3.5 py-2.5 border border-border rounded-md bg-surface-glass/80 text-foreground text-[13px]">
                <option value="第三人稱全知視角">第三人稱全知視角 (Omniscient)</option>
                <option value="第三人稱限制視角">第三人稱限制視角 (Limited)</option>
                <option value="第一人稱視角">第一人稱視角 (First Person)</option>
                <option value="第二人稱視角">第二人稱視局 (Second Person)</option>
              </select>
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-muted-foreground">文筆風格 (Prose)</label>
              <select v-model="config.narrativeStyle.prose" class="px-3.5 py-2.5 border border-border rounded-md bg-surface-glass/80 text-foreground text-[13px]">
                <option value="我式文體">我式文體（木之）</option>
                <option value="現代通俗文學">現代通俗文學</option>
                <option value="史詩莊嚴感">史詩莊嚴感</option>
                <option value="古風武俠">古風武俠</option>
                <option value="賽博朋克硬漢派">賽博朋克硬漢派</option>
                <option value="幽默諷刺">幽默諷刺</option>
                <option value="克蘇魯恐怖風格">克蘇魯恐怖風格</option>
              </select>
            </div>
            <div class="flex flex-col gap-1">
              <label class="text-xs font-semibold text-muted-foreground">敘事節奏 (Pacing)</label>
              <select v-model="config.narrativeStyle.pacing" class="px-3.5 py-2.5 border border-border rounded-md bg-surface-glass/80 text-foreground text-[13px]">
                <option value="情節與心理描寫並重">情節與心理描寫並重</option>
                <option value="快節奏, 動作導向">快節奏, 動作導向</option>
                <option value="慢節奏, 細膩心理描寫">慢節奏, 細膩心理描寫</option>
                <option value="意識流, 碎片化">意識流, 碎片化</option>
              </select>
            </div>
          </div>
        </div>
      </div>

      <!-- Narrative Structure & Thematic Spine -->
      <div class="mt-4 pt-4 border-t border-dashed border-border">
        <h4 class="text-sm font-semibold mb-3">📐 敘事結構 & 主題脊梁</h4>
        <div class="grid grid-cols-2 gap-3">
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-muted-foreground">敘事結構</label>
            <select v-model="config.narrativeStructure" class="px-3.5 py-2.5 border border-border rounded-md bg-surface-glass/80 text-foreground text-[13px]">
              <option value="LINEAR">LINEAR — 單線推進</option>
              <option value="PARALLEL">PARALLEL — 平行多線交替（三體）</option>
              <option value="NESTED">NESTED — 套娃回收結構（雲圖）</option>
              <option value="BRAIDED">BRAIDED — 編辮式交匯（權遊）</option>
            </select>
          </div>
          <div class="flex flex-col gap-1">
            <label class="text-xs font-semibold text-muted-foreground">主題母題</label>
            <input v-model="config.thematicSpine.primary_theme" placeholder="如：黑暗森林法則 / 壓迫與反抗" class="px-3.5 py-2.5 border border-border rounded-md bg-surface-glass/80 text-foreground text-[13px]" />
          </div>
          <div class="flex flex-col gap-1 col-span-2">
            <label class="text-xs font-semibold text-muted-foreground">子主題（逗號分隔）</label>
            <input v-model="config.subThemesStr" placeholder="如：技術的雙刃劍, 文明的道德困境" class="px-3.5 py-2.5 border border-border rounded-md bg-surface-glass/80 text-foreground text-[13px]" />
          </div>
        </div>
      </div>

      <!-- Multi-Timeline Config -->
      <div v-if="config.narrativeStructure !== 'LINEAR'" class="mt-4 pt-4 border-t border-dashed border-border">
        <h4 class="text-sm font-semibold mb-3">🌐 多時間線配置</h4>
        <div v-for="(sl, i) in config.storylineConfigs" :key="i" class="bg-surface-alt rounded-md p-3 mb-3 border border-border/50">
          <div class="flex items-center gap-2 mb-2">
            <span class="w-[22px] h-[22px] rounded-full bg-accent text-white flex items-center justify-center text-[11px] font-bold">{{ i + 1 }}</span>
            <input v-model="sl.title" placeholder="時間線名稱" class="flex-[2] px-2.5 py-1.5 rounded border border-border" />
            <input v-model="sl.era" placeholder="時代標籤" class="flex-1 px-2.5 py-1.5 rounded border border-border" />
            <button class="bg-transparent border border-border cursor-pointer px-1" @click="removeStoryline(i)" title="移除">✕</button>
          </div>
          <details class="mb-3">
            <summary class="cursor-pointer text-sm">連貫性與伏筆</summary>
            <p class="text-xs my-2">每行一條。固定設定全程提供給模型，禁用語句按字面檢查。</p>
            <label class="flex gap-2 items-center"><input type="checkbox" v-model="sl.semanticReview" />語義審稿與人物追蹤（需指定角色）</label>
            <p class="text-xs">開啟後每章另用同一模型核對人物與伏筆，含審稿及重試單次推進最多六次請求。判斷可能有誤，請對照引文。</p>
            <textarea v-model="sl.facts" placeholder="固定設定" class="w-full p-2 border rounded-md"></textarea>
            <textarea v-model="sl.forbidden" placeholder="禁用語句" class="w-full p-2 border rounded-md"></textarea>
            <div v-for="(h,k) in sl.hooks" :key="k" class="grid gap-2 my-2 p-2 border rounded-md">
              <input v-model="h.id" placeholder="伏筆名稱（各線唯一）" />
              <label>埋設章 <input type="number" min="1" v-model.number="h.plant" /></label>
              <input v-model="h.seed" placeholder="埋設時必須出現的原句" />
              <label>回收章 <input type="number" min="2" v-model.number="h.due" /></label>
              <input v-model="h.payoff" placeholder="回收時必須出現的原句" />
              <input v-model="h.deps" placeholder="前因伏筆名稱，以逗號分隔，可留空" />
              <input v-model="h.early" placeholder="回收前禁用的說法，以逗號分隔，可留空" />
              <button type="button" @click="sl.hooks.splice(k,1)">移除伏筆</button>
            </div>
            <Button variant="outline" @click="sl.hooks.push({plant:1,due:config.maxRounds})">新增回收條件</Button>
          </details>
          <input v-model="sl.actors" placeholder="本線角色，以逗號分隔（留空使用全部）" class="w-full p-2 border border-border rounded-md mb-2" />
          <textarea v-model="sl.world_context_override" placeholder="本線獨有的背景、限制及視角" class="w-full p-2 border border-border rounded-md mb-2"></textarea>
          <div class="flex gap-2">
            <select v-model="sl.pov" class="flex-1 px-2 py-1.5 rounded border border-border">
              <option value="">使用全局 POV</option>
              <option value="第三人稱全知視角">全知</option>
              <option value="第三人稱限制視角">限知</option>
              <option value="第一人稱視角">第一人稱</option>
            </select>
            <select v-model="sl.prose" class="flex-1 px-2 py-1.5 rounded border border-border">
              <option value="">使用全局文風</option>
              <option value="我式文體">我式文體</option>
              <option value="現代通俗文學">現代通俗</option>
              <option value="史詩莊嚴感">史詩莊嚴</option>
              <option value="古風武俠">古風武俠</option>
              <option value="賽博朋克硬漢派">賽博朋克</option>
              <option value="航海日誌體">航海日誌體</option>
              <option value="書信體">書信體</option>
              <option value="口述歷史">口述歷史</option>
            </select>
          </div>
        </div>
        <Button variant="outline" class="text-xs mt-2" @click="addStoryline">+ 新增時間線</Button>
      </div>

      <!-- Character preview -->
      <div v-if="profiles?.length" class="my-5">
        <div class="text-xs text-muted-foreground mb-2">
          參與角色（{{ profiles.length }}）
        </div>
        <div class="flex gap-1.5 flex-wrap">
          <span v-for="ch in profiles" :key="ch.name || ch" class="w-7 h-7 rounded-full bg-surface-alt border border-border flex items-center justify-center text-xs text-accent">
            {{ (ch.name || ch).charAt(0) }}
          </span>
        </div>
      </div>

      <div class="mt-6">
        <Button @click="handleStart" :disabled="starting">
          {{ starting ? '初始化中...' : '啟動模擬' }}
        </Button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { FlaskConical } from 'lucide-vue-next'
import { Button } from '@/components/ui/button'

const props = defineProps({
  profiles: { type: Array, default: () => [] },
  starting: { type: Boolean, default: false }
})

const emit = defineEmits(['start'])

const config = ref({
  maxRounds: 5,
  timePerRound: '24h',
  narrativeDirection: '',
  initialEvent: '',
  narrativeStructure: 'LINEAR',
  narrativeStyle: {
    pov: '第三人稱全知視角',
    prose: '現代通俗文學',
    pacing: '情節與心理描寫並重'
  },
  thematicSpine: { primary_theme: '', sub_themes: [] },
  subThemesStr: '',
  storylineConfigs: []
})

const addStoryline = () => {
  config.value.storylineConfigs.push({ title: '', era: '', pov: '', prose: '', active_characters: [], hooks: [] })
}

const removeStoryline = (i) => {
  config.value.storylineConfigs.splice(i, 1)
}

const handleStart = () => {
  emit('start', { ...config.value })
}
</script>
