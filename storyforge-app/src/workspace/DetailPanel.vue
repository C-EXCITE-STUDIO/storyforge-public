<template>
  <div v-if="selectedItem" class="absolute top-[60px] right-5 w-80 max-h-[calc(100%-100px)] bg-surface border border-border rounded-xl shadow-lg overflow-hidden font-[var(--font-body)] text-[13px] z-20 flex flex-col">
    <div class="flex justify-between items-center px-4 py-[14px] bg-surface-alt border-b border-border shrink-0">
      <span class="font-semibold text-foreground text-sm">{{ selectedItem.type === 'node' ? '節點詳情' : '關係詳情' }}</span>
      <span v-if="selectedItem.nodeType" class="px-[10px] py-1 rounded-full text-[11px] font-medium text-white ml-auto mr-3" :style="{ background: badgeColor }">
        {{ selectedItem.nodeType }}
      </span>
      <button class="bg-transparent border-none text-xl cursor-pointer text-muted-foreground leading-none p-0 transition-colors duration-200 hover:text-foreground" @click="$emit('close')">&times;</button>
    </div>

    <div class="p-4 overflow-y-auto flex-1">
      <!-- Node details -->
      <template v-if="selectedItem.type === 'node'">
        <div class="mb-3 flex flex-wrap gap-1">
          <span class="text-muted-foreground text-xs font-medium min-w-[60px]">名稱</span>
          <span class="text-foreground flex-1 break-words">{{ selectedItem.data.name || selectedItem.data.title || '未知' }}</span>
        </div>

        <div v-if="selectedItem.data.description" class="mt-[14px] pt-3 border-t border-border">
          <div class="text-[11px] font-semibold text-accent uppercase tracking-[0.5px] mb-2">描述</div>
          <p class="leading-relaxed text-secondary-foreground text-xs">{{ selectedItem.data.description }}</p>
        </div>

        <div v-if="selectedItem.data.attributes && Object.keys(selectedItem.data.attributes).length" class="mt-[14px] pt-3 border-t border-border">
          <div class="text-[11px] font-semibold text-accent uppercase tracking-[0.5px] mb-2">屬性</div>
          <div class="flex flex-col gap-[6px]">
            <div v-for="(v, k) in selectedItem.data.attributes" :key="k" class="flex gap-2 text-xs">
              <span class="text-muted-foreground font-medium min-w-[80px]">{{ k }}:</span>
              <span class="text-foreground flex-1">{{ v || '無' }}</span>
            </div>
          </div>
        </div>

        <!-- Character-specific -->
        <div v-if="selectedItem.data.motive" class="mt-[14px] pt-3 border-t border-border">
          <div class="text-[11px] font-semibold text-accent uppercase tracking-[0.5px] mb-2">動機</div>
          <p class="leading-relaxed text-secondary-foreground text-xs">{{ selectedItem.data.motive }}</p>
        </div>

        <div v-if="selectedItem.data.traits?.length" class="mt-[14px] pt-3 border-t border-border">
          <div class="text-[11px] font-semibold text-accent uppercase tracking-[0.5px] mb-2">特質</div>
          <div class="flex flex-wrap gap-[6px]">
            <span v-for="t in selectedItem.data.traits" :key="t" class="inline-block px-[10px] py-[3px] bg-surface-alt border border-border rounded-full text-[11px] text-secondary-foreground">{{ t }}</span>
          </div>
        </div>

        <!-- Faction-specific -->
        <div v-if="selectedItem.data.ideology" class="mt-[14px] pt-3 border-t border-border">
          <div class="text-[11px] font-semibold text-accent uppercase tracking-[0.5px] mb-2">意識形態</div>
          <p class="leading-relaxed text-secondary-foreground text-xs">{{ selectedItem.data.ideology }}</p>
        </div>

        <div v-if="selectedItem.data.members?.length" class="mt-[14px] pt-3 border-t border-border">
          <div class="text-[11px] font-semibold text-accent uppercase tracking-[0.5px] mb-2">成員 ({{ selectedItem.data.members.length }})</div>
          <div class="flex flex-wrap gap-[6px]">
            <span v-for="m in selectedItem.data.members.slice(0, 10)" :key="m" class="inline-block px-[10px] py-[3px] bg-surface-alt border border-border rounded-full text-[11px] text-secondary-foreground">{{ m }}</span>
          </div>
        </div>

        <!-- Event-specific -->
        <div v-if="selectedItem.data.event_time" class="mt-[14px] pt-3 border-t border-border">
          <div class="text-[11px] font-semibold text-accent uppercase tracking-[0.5px] mb-2">時間</div>
          <p class="font-mono text-[11px] text-secondary-foreground">{{ selectedItem.data.event_time }}</p>
        </div>

        <div v-if="selectedItem.data.consequences?.length" class="mt-[14px] pt-3 border-t border-border">
          <div class="text-[11px] font-semibold text-accent uppercase tracking-[0.5px] mb-2">後果</div>
          <ul class="pl-4 text-xs text-secondary-foreground leading-[1.8] list-disc">
            <li v-for="(c, i) in selectedItem.data.consequences" :key="i">{{ c }}</li>
          </ul>
        </div>

        <!-- World Law-specific -->
        <div v-if="selectedItem.data.content" class="mt-[14px] pt-3 border-t border-border">
          <div class="text-[11px] font-semibold text-accent uppercase tracking-[0.5px] mb-2">法則內容</div>
          <p class="leading-relaxed text-secondary-foreground text-xs italic border-l-2 border-accent pl-[10px]">"{{ selectedItem.data.content }}"</p>
        </div>

        <!-- Raw data toggle -->
        <div class="mt-[14px] pt-3 border-t border-border">
          <button class="bg-transparent border border-border px-[10px] py-1 rounded-md text-[11px] text-muted-foreground cursor-pointer transition-all duration-200 hover:border-accent hover:text-accent" @click="showRaw = !showRaw">
            {{ showRaw ? '隱藏' : '查看' }}原始數據
          </button>
          <pre v-if="showRaw" class="mt-2 p-[10px] bg-surface-alt rounded-md font-mono text-[10px] text-muted-foreground overflow-x-auto max-h-[200px] whitespace-pre-wrap">{{ JSON.stringify(selectedItem.data.rawData || selectedItem.data, null, 2) }}</pre>
        </div>
      </template>

      <!-- Edge details -->
      <template v-else>
        <div class="mb-3 flex flex-wrap gap-1">
          <span class="text-muted-foreground text-xs font-medium min-w-[60px]">關係</span>
          <span class="text-foreground flex-1 break-words">{{ selectedItem.data?.rawData?.name || selectedItem.data?.rawData?.fact_type || 'RELATED' }}</span>
        </div>
        <div v-if="selectedItem.data?.rawData?.fact" class="mt-[14px] pt-3 border-t border-border">
          <div class="text-[11px] font-semibold text-accent uppercase tracking-[0.5px] mb-2">事實</div>
          <p class="leading-relaxed text-secondary-foreground text-xs">{{ selectedItem.data.rawData.fact }}</p>
        </div>
        <div v-if="selectedItem.data?.rawData?.source_name" class="mb-3 flex flex-wrap gap-1">
          <span class="text-muted-foreground text-xs font-medium min-w-[60px]">源</span>
          <span class="text-foreground flex-1 break-words">{{ selectedItem.data.rawData.source_name }}</span>
        </div>
        <div v-if="selectedItem.data?.rawData?.target_name" class="mb-3 flex flex-wrap gap-1">
          <span class="text-muted-foreground text-xs font-medium min-w-[60px]">目標</span>
          <span class="text-foreground flex-1 break-words">{{ selectedItem.data.rawData.target_name }}</span>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'

const props = defineProps({
  selectedItem: Object
})

defineEmits(['close'])

const showRaw = ref(false)

const badgeColor = computed(() => {
  const type = props.selectedItem?.nodeType
  if (type === 'character') return '#C9A959'
  if (type === 'faction') return '#A55B5B'
  if (type === 'event') return '#4A7C59'
  if (type === 'world-law') return '#C8963E'
  return '#8B8680'
})
</script>
