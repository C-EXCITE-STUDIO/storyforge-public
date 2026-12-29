<template>
  <div class="font-mono text-xs leading-relaxed overflow-x-auto">
    <div v-if="!diffText" class="text-center py-10 px-5 text-muted-foreground">選擇提交以查看差異</div>
    <div v-else class="bg-surface-alt rounded-md py-2">
      <div
        v-for="(line, i) in diffLines"
        :key="i"
        class="flex px-3 min-h-5"
        :class="{
          'bg-success/8': line.type === 'add',
          'bg-error/8': line.type === 'remove',
          'text-accent font-semibold py-1 my-1 bg-accent/5 px-3': line.type === 'hunk',
        }"
      >
        <span class="w-10 text-right text-muted-foreground shrink-0 select-none">{{ line.num }}</span>
        <span
          class="w-4 shrink-0 font-semibold"
          :class="{
            'text-success': line.type === 'add',
            'text-error': line.type === 'remove',
          }"
        >{{ line.prefix }}</span>
        <span class="flex-1 whitespace-pre-wrap break-all">{{ line.text }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  diffText: { type: String, default: '' }
})

const diffLines = computed(() => {
  if (!props.diffText) return []
  const raw = props.diffText.split('\n')
  let num = 0
  return raw.map((line, i) => {
    const prefix = line.charAt(0)
    const text = line.slice(1)
    if (prefix === '@' || prefix === '\\') {
      return { num: '', prefix: '', text: line, type: 'hunk' }
    }
    if (prefix === '+') return { num: '', prefix: '+', text, type: 'add' }
    if (prefix === '-') return { num: '', prefix: '-', text, type: 'remove' }
    num++
    return { num, prefix: ' ', text, type: 'context' }
  })
})

function lineClass(line) {
  return `diff-line--${line.type}`
}
</script>
