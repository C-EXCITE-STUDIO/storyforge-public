<template>
  <div class="flex-1 h-full overflow-hidden" ref="editorContainer"></div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { createEditorState, EditorView } from '@/utils/codemirror-setup.js'

const props = defineProps({
  content: { type: String, default: '' },
  filePath: { type: String, default: '' },
})

const emit = defineEmits(['save', 'change'])

const editorContainer = ref(null)
let editorView = null
let saveTimer = null
let ignoreNextChange = false

onMounted(() => {
  const isDark = document.documentElement.getAttribute('data-theme') === 'dark'
  const state = createEditorState(props.content, isDark)

  editorView = new EditorView({
    state,
    parent: editorContainer.value,
    dispatch: (tr) => {
      editorView.update([tr])
      if (tr.docChanged && !ignoreNextChange) {
        const newContent = tr.state.doc.toString()
        emit('change', newContent)
        scheduleSave(newContent)
      }
    },
  })

  // Watch for external content changes
  watch(() => props.content, (newContent) => {
    if (editorView && newContent !== editorView.state.doc.toString()) {
      ignoreNextChange = true
      editorView.dispatch({
        changes: { from: 0, to: editorView.state.doc.length, insert: newContent },
      })
      ignoreNextChange = false
    }
  })
})

function scheduleSave(content) {
  if (saveTimer) clearTimeout(saveTimer)
  saveTimer = setTimeout(() => {
    emit('save', content)
  }, 2000)
}

onBeforeUnmount(() => {
  if (saveTimer) {
    clearTimeout(saveTimer)
    if (editorView) {
      emit('save', editorView.state.doc.toString())
    }
  }
  if (editorView) {
    editorView.destroy()
  }
})

defineExpose({
  getEditorView: () => editorView,
})
</script>

<style scoped>
/* CodeMirror deep styles cannot be inlined into Tailwind — kept here */
.flex-1 :deep(.cm-editor) {
  height: 100%;
  font-size: 14px;
  font-family: 'Inter', 'Noto Serif SC', sans-serif;
}
.flex-1 :deep(.cm-scroller) {
  font-family: 'JetBrains Mono', 'Fira Code', monospace;
  line-height: 1.6;
}
.flex-1 :deep(.cm-content) {
  padding: 16px 0;
}
.flex-1 :deep(.cm-focused) {
  outline: none;
}
</style>
