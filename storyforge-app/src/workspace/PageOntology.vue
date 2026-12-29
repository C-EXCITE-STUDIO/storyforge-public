<template>
  <div style="max-width:1100px">
    <!-- Info Banner -->
    <div v-if="hasOntology" class="bg-accent/8 border border-accent/20 rounded-xl p-4 px-5">
      <h3 class="font-mono text-accent mb-1.5 text-[13px] font-semibold">ANALYSIS SUMMARY</h3>
      <p class="text-sm leading-relaxed text-secondary-foreground">
        {{ ontology.analysis_summary || '基於上傳文檔的分析，已識別世界觀中的實體類型和關係類型。' }}
      </p>
    </div>

    <!-- Empty State -->
    <div v-if="!hasOntology" class="text-center py-20">
      <div class="text-5xl text-muted-foreground mb-4">&#x1F4D6;</div>
      <h3 class="font-display text-xl mb-2">尚未生成本體分析</h3>
      <p class="text-sm text-secondary-foreground mb-5">請先返回上傳文檔，系統將自動分析並生成實體類型與關係類型。</p>
      <Button variant="outline" @click="$router.push({ name: 'upload' })">&larr; 返回上傳文檔</Button>
    </div>

    <!-- Ontology Content -->
    <div v-if="hasOntology" class="grid grid-cols-2 gap-6 mt-6">
      <!-- Entity Types -->
      <div>
        <div class="flex justify-between items-center mb-4">
          <h2 class="font-display text-2xl">實體類型</h2>
          <span class="font-mono text-[11px] text-muted-foreground">{{ entityTypes.length }} types</span>
        </div>
        <Card v-for="e in entityTypes" :key="e.name" class="cursor-pointer mb-2" @click="toggleDetail(e)">
          <div class="flex items-center gap-2 mb-1">
            <span class="w-2.5 h-2.5 rounded-full bg-accent shrink-0"></span>
            <strong class="text-sm">{{ e.name }}</strong>
            <span class="font-mono text-[11px] text-muted-foreground">{{ (e.attributes || []).length }} attrs</span>
          </div>
          <p class="text-[13px] text-secondary-foreground">{{ e.description }}</p>
          <div v-if="e.expanded" class="mt-2 pt-2 border-t border-border">
            <p v-if="e.attributes && e.attributes.length" class="font-mono text-[11px] mb-1">
              屬性: {{ e.attributes.map(a => typeof a === 'string' ? a : a.name).join(', ') }}
            </p>
            <div v-if="e.attributes && e.attributes.length" class="mb-2">
              <div v-for="attr in e.attributes" :key="attr.name" class="text-[11px] text-secondary-foreground my-0.5 pl-3">
                <span class="font-mono text-accent">{{ attr.name }}</span>
                <span class="text-muted-foreground"> ({{ attr.type }})</span>
                <span v-if="attr.description"> — {{ attr.description }}</span>
              </div>
            </div>
            <div v-if="e.examples && e.examples.length" class="flex gap-1 flex-wrap">
              <Badge v-for="ex in e.examples" :key="ex" variant="secondary">{{ ex }}</Badge>
            </div>
          </div>
        </Card>
        <div v-if="!entityTypes.length" class="text-center py-8 text-muted-foreground">
          <p class="text-[13px]">尚未識別到實體類型</p>
        </div>
      </div>

      <!-- Edge / Relation Types -->
      <div>
        <div class="flex justify-between items-center mb-4">
          <h2 class="font-display text-2xl">關係類型</h2>
          <span class="font-mono text-[11px] text-muted-foreground">{{ edgeTypes.length }} types</span>
        </div>
        <Card v-for="r in edgeTypes" :key="r.name" class="mb-2">
          <strong class="text-[13px] font-mono text-accent">{{ r.name }}</strong>
          <p class="text-[13px] text-secondary-foreground my-1">{{ r.description }}</p>
          <div v-if="r.source_targets && r.source_targets.length">
            <span v-for="st in r.source_targets" :key="st.source + st.target" class="font-mono text-[11px] block my-0.5">
              {{ st.source }} &rarr; {{ st.target }}
            </span>
          </div>
          <div v-if="r.attributes && r.attributes.length" class="mt-1.5">
            <span class="font-mono text-[11px] text-muted-foreground">屬性: {{ r.attributes.map(a => typeof a === 'string' ? a : a.name).join(', ') }}</span>
          </div>
        </Card>
        <div v-if="!edgeTypes.length" class="text-center py-8 text-muted-foreground">
          <p class="text-[13px]">尚未識別到關係類型</p>
        </div>
      </div>
    </div>

    <!-- Next Button -->
    <div v-if="hasOntology" class="mt-6 text-right">
      <Button @click="$router.push({ name: 'graph' })">構建圖譜 &rarr;</Button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useProjectStore } from '../store/projectStore'
import { storeToRefs } from 'pinia'
import { Button } from '@/components/ui/button'
import { Card } from '@/components/ui/card'
import { Badge } from '@/components/ui/badge'

const store = useProjectStore()
const { projectData } = storeToRefs(store)

const ontology = computed(() => projectData.value?.ontology || null)
const hasOntology = computed(() => {
  const o = ontology.value
  return o && ((o.entity_types && o.entity_types.length) || (o.edge_types && o.edge_types.length) || o.analysis_summary)
})

const entityTypes = computed(() => {
  const raw = ontology.value?.entity_types || []
  return raw.map(e => ({ ...e, expanded: !!expandedMap.value[e.name] }))
})

const edgeTypes = computed(() => {
  return ontology.value?.edge_types || []
})

const expandedMap = ref({})

const toggleDetail = (e) => {
  expandedMap.value[e.name] = !expandedMap.value[e.name]
}
</script>
