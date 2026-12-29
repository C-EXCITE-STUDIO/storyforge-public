<template>
  <div class="grid grid-cols-2 gap-6 max-w-[1100px]">
    <div>
      <h2 class="font-display text-[28px] mb-4">上傳文檔</h2>
      <div
        class="border-2 border-dashed border-border-dark rounded-xl p-12 px-6 text-center cursor-pointer transition-all duration-180"
        :class="{ '!border-accent': isDragOver }"
        @dragover.prevent="isDragOver = true"
        @dragleave.prevent="isDragOver = false"
        @drop.prevent="handleDrop"
        @click="triggerInput"
      >
        <input ref="fileInput" type="file" multiple accept=".pdf,.md,.txt" @change="handleSelect" style="display:none" :disabled="uploading" />
        <FileText :size="32" class="mb-2 text-muted-foreground" />
        <p class="text-[15px] text-secondary-foreground">拖拽文件到此處上傳</p>
        <p class="font-mono mt-1 text-xs text-muted-foreground">支持 PDF / Markdown / TXT</p>
      </div>
      <div class="mt-4" v-if="files.length">
        <h4 class="text-sm font-semibold mb-2">已上傳文件</h4>
        <div v-for="(f, i) in files" :key="i" class="flex items-center p-2 px-3 border border-border rounded-md mb-1.5">
          <Badge variant="secondary">{{ f.name.split('.').pop().toUpperCase() }}</Badge>
          <span class="flex-1 ml-2 text-[13px]">{{ f.name }}</span>
          <Button variant="ghost" size="sm" @click="files.splice(i,1)" aria-label="移除文件">&times;</Button>
        </div>
      </div>
    </div>
    <div>
      <h2 class="font-display text-[28px] mb-4">需求描述</h2>
      <label class="text-[13px] font-medium block mb-1 text-secondary-foreground">模擬需求</label>
      <textarea v-model="requirement" rows="6"
        class="w-full p-2.5 px-3 border border-border rounded-md bg-surface text-foreground resize-vertical"
        placeholder="描述你想模擬的故事場景..."
      ></textarea>
      <div class="mt-5 text-right">
        <Button @click="submitAndNext" :disabled="!canSubmit || uploading">
          {{ uploading ? '生成中...' : '生成本體 →' }}
        </Button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { FileText } from 'lucide-vue-next'
import { useProjectStore } from '../store/projectStore'
import { generateOntology } from '../api/ontology'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'

const router = useRouter()
const store = useProjectStore()

const files = ref([])
const requirement = ref('')
const uploading = ref(false)
const isDragOver = ref(false)
const fileInput = ref(null)

const canSubmit = computed(() => files.value.length > 0 && requirement.value.trim())

const triggerInput = () => { if (!uploading.value) fileInput.value?.click() }
const handleSelect = (e) => { files.value.push(...Array.from(e.target.files)) }
const handleDrop = (e) => {
  isDragOver.value = false
  if (!uploading.value) files.value.push(...Array.from(e.dataTransfer.files))
}

const submitAndNext = async () => {
  if (!canSubmit.value || uploading.value) return
  uploading.value = true
  try {
    const fd = new FormData()
    files.value.forEach(f => fd.append('files', f))
    fd.append('simulation_requirement', requirement.value)
    const res = await generateOntology(fd)
    if (res.success) {
      store.updateProjectData({ ...res.data, requirement: requirement.value })
      router.push({ name: 'ontology' })
    }
  } catch (e) {
    console.error('Upload failed:', e)
  } finally {
    uploading.value = false
  }
}
</script>
