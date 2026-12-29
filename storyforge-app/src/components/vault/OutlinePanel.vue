<template>
  <div class="flex flex-col h-full text-[13px] border-l border-border bg-surface">
    <div class="flex items-center justify-between px-3 py-2 border-b border-border">
      <span class="font-semibold text-foreground text-xs uppercase tracking-widest">大綱</span>
      <button
        class="text-[10px] px-1.5 py-0.5 border border-border rounded bg-transparent text-muted-foreground cursor-pointer"
        :class="showFrontmatter && 'bg-accent/12 text-accent !border-accent'"
        @click="showFrontmatter = !showFrontmatter"
        title="切換 Frontmatter 顯示"
      >YAML</button>
    </div>

    <!-- Frontmatter summary -->
    <div v-if="showFrontmatter && metadata && Object.keys(metadata).length" class="px-3 py-2 border-b border-border text-xs">
      <div v-for="(value, key) in metadata" :key="key" class="flex gap-2 py-0.5">
        <span class="text-accent font-mono min-w-[60px]">{{ key }}</span>
        <span class="text-muted-foreground overflow-hidden text-ellipsis whitespace-nowrap">{{ formatValue(value) }}</span>
      </div>
    </div>

    <!-- Headings outline -->
    <div class="flex-1 overflow-y-auto py-1">
      <a
        v-for="(heading, i) in headings"
        :key="i"
        class="flex items-center gap-1.5 py-1 px-2 cursor-pointer text-foreground no-underline rounded m-px mx-1 hover:bg-black/[0.04]"
        :style="{ paddingLeft: heading.level * 12 + 8 + 'px' }"
        @click="scrollToHeading(heading)"
      >
        <span class="text-muted-foreground text-[10px] font-semibold shrink-0">{{ '#'.repeat(heading.level) }}</span>
        <span class="overflow-hidden text-ellipsis whitespace-nowrap">{{ heading.text }}</span>
      </a>
      <div v-if="!headings.length" class="p-4 text-muted-foreground text-xs text-center">無標題結構</div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'

const props = defineProps({
  content: { type: String, default: '' },
  metadata: { type: Object, default: () => ({}) },
  editorView: { type: Object, default: null },
})

const showFrontmatter = ref(false)

const headings = computed(() => {
  if (!props.content) return []
  const lines = props.content.split('\n')
  const result = []
  for (const line of lines) {
    const match = line.match(/^(#{1,6})\s+(.+)/)
    if (match) {
      result.push({
        level: match[1].length,
        text: match[2].replace(/[*_`~]/g, ''),
        raw: line,
      })
    }
  }
  return result
})

function formatValue(value) {
  if (Array.isArray(value)) return value.join(', ') || '(empty)'
  if (typeof value === 'object' && value !== null) return JSON.stringify(value)
  if (value === '' || value === null || value === undefined) return '—'
  return String(value)
}

function scrollToHeading(heading) {
  if (!props.editorView) return
  const doc = props.editorView.state.doc
  const text = doc.toString()
  const lineIndex = text.indexOf(heading.raw)
  if (lineIndex >= 0) {
    const pos = lineIndex
    props.editorView.dispatch({
      selection: { anchor: pos },
      scrollIntoView: true,
    })
    props.editorView.focus()
  }
}
</script>
